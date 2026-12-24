"""Drawing review must be explicitly requested, per invocation, with readback left intact."""
from pathlib import Path
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
DRAW=ROOT/'cad/cad-draw-2d'
SW=ROOT/'sw/solidworks-automation/scripts'
sys.path[:0]=[str(DRAW/'scripts'),str(ROOT/'shared'),str(ROOT.parent/'EngineeringTokens')]
import cad
import native14
import review181
from engtokens import new,add

def read(path):
    return json.loads(path.read_text('utf-8'))

class ReviewOptIn(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir=Path(directory.name)
        self.job=DRAW/'assets/part.json'

    def test_default_does_not_call_engine(self):
        out=self.dir/'default'
        with patch.object(review181,'handoff',side_effect=AssertionError('implicit review')):
            result=cad.process(cad.load(self.job),out)
        self.assertEqual(result['engineering_review'],{'status':'NOT_REQUESTED','approved':False})
        self.assertEqual(result['status'],'ROUNDTRIP_OK')
        self.assertTrue(result['dxf']['checks'])
        self.assertIn('draft_observation',result)
        self.assertFalse((out/'review181').exists())

    def test_explicit_switch_is_not_sticky(self):
        env=dict(os.environ,PYTHONUTF8='1',PYTHONPATH='',CAD_REVIEW='1')
        for name,flags in [('requested',['--review']),('next',[])]:
            out=self.dir/name
            cmd=[sys.executable,'-B',str(DRAW/'scripts/cad.py'),str(self.job),'--out',str(out),*flags]
            r=subprocess.run(cmd,env=env,capture_output=True)
            self.assertEqual(r.returncode,2 if flags else 0,r.stderr[-300:])
            status=read(out/'audit.json')
            self.assertEqual(status['engineering_review']['status'],'HOLD' if flags else 'NOT_REQUESTED')
            self.assertEqual((out/'review181/report.json').exists(),bool(flags))
            if flags:
                self.assertEqual(status['release'],'HOLD')
                self.assertIn('NO_MODEL_REFERENCE',read(out/'review181/report.json')['notes'])

    def test_existing_drawing_can_be_reviewed_separately(self):
        draft=self.dir/'draft';dest=self.dir/'review'
        cad.process(cad.load(self.job),draft)
        before=(draft/'drawing.dxf').read_bytes()
        cmd=[sys.executable,'-B',str(DRAW/'review.py'),'review','--dxf',str(draft/'drawing.dxf'),'--out',str(dest)]
        r=subprocess.run(cmd,capture_output=True)
        self.assertEqual(r.returncode,2,r.stderr[-300:])
        self.assertEqual(read(dest/'report.json')['status'],'HOLD')
        self.assertEqual(before,(draft/'drawing.dxf').read_bytes())
        self.assertFalse((draft/'review181').exists())

    def test_native_api_opt_in_is_keyword_only(self):
        for fn in [cad.process,native14.backend]:
            flag=inspect.signature(fn).parameters['review']
            self.assertIs(flag.default,False)
            self.assertEqual(flag.kind,inspect.Parameter.KEYWORD_ONLY)

    def test_solidworks_capture_still_writes_et(self):
        spec=importlib.util.spec_from_file_location('capture_test',SW/'engineering-tokens/capture.py')
        capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
        model=self.dir/'part.SLDPRT';model.write_bytes(b'fixture')
        snapshot=new('review','capture-test',{},dict(source=capture.file_hash(model)))
        add(snapshot,'test','review_item',dict(status='OK'))
        with patch.object(capture.subprocess,'run'),patch.object(capture,'solidworks',return_value=snapshot), \
             patch.object(review181,'handoff',return_value={'status':'HOLD','approved':False}) as invoke:
            for i,kw in enumerate([{},dict(review=True),{}]):
                out=self.dir/str(i);data=capture.run([model],out,self.dir/'reader.exe',**kw)
                self.assertTrue((out/'part.et.json').is_file())
                self.assertEqual(invoke.call_count,1 if kw else 0)
                self.assertEqual(data['independent_review'],'HOLD' if kw else 'NOT_REQUESTED')
                self.assertEqual('review181' in data,bool(kw))
                invoke.reset_mock()
if __name__=='__main__':unittest.main()
