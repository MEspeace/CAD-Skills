"""Automatic program checks and host AI tasks. Only the human checklist is opt-in."""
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
from review190.workflow import answer
from engtokens import new,add

def read(path):
    return json.loads(path.read_text('utf-8'))

class ReviewOptIn(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.job=DRAW/'assets/part.json'

    def test_default_runs_engine_and_prepares_ai(self):
        out=self.dir/'default'
        with patch('review190.visual.collect',side_effect=AssertionError('unauthorized transfer')):
            result=cad.process(cad.load(self.job),out)
        review=result['engineering_review']
        self.assertEqual(review['human_review'],'NOT_REQUESTED')
        self.assertEqual(review['ai'],'PENDING')
        self.assertFalse((out/'review181/human-review.md').exists())
        self.assertIn('NO_MODEL_REFERENCE',read(out/'review181/report.json')['notes'])
        self.assertEqual(result['status'],'ROUNDTRIP_OK')
        self.assertTrue(result['dxf']['checks'])
        self.assertIn('draft_observation',result)
        self.assertEqual(len(read(out/'review181/visual.json')['tasks']),4)

    def test_explicit_switch_is_not_sticky(self):
        env=dict(os.environ,PYTHONUTF8='1',PYTHONPATH='',CAD_REVIEW='1')
        for name,flags in [('human',['--human-review']),('next',[]),('legacy',['--review'])]:
            out=self.dir/name
            cmd=[sys.executable,'-B',str(DRAW/'scripts/cad.py'),str(self.job),'--out',str(out),*flags]
            r=subprocess.run(cmd,env=env,capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr[-300:])
            info=read(out/'audit.json')['engineering_review']
            self.assertEqual(info['human_review'],'REQUESTED' if name=='human' else 'NOT_REQUESTED')
            self.assertEqual((out/'review181/human-review.md').exists(),name=='human')
            self.assertEqual(info['status'],'HOLD')
            self.assertEqual(info['ai'],'PENDING')

    def test_existing_drawing_and_host_response(self):
        draft=self.dir/'draft';dest=self.dir/'review'
        cad.process(cad.load(self.job),draft)
        before=(draft/'drawing.dxf').read_bytes()
        cmd=[sys.executable,'-B',str(DRAW/'review.py')]
        r=subprocess.run(cmd+['review','--dxf',str(draft/'drawing.dxf'),'--out',str(dest),'--human-review'],capture_output=True)
        self.assertEqual(r.returncode,2,r.stderr[-300:])
        self.assertTrue((dest/'human-review.md').is_file())
        packet=read(dest/'visual.json')
        response=dict(revision=packet['revision'],answers=[[t['id'],t['token'],'OK','Dimension checked'] for t in packet['tasks']])
        file=self.dir/'response.json';result=self.dir/'decision.json'
        file.write_text(json.dumps(response),'utf8')
        r=subprocess.run(cmd+['respond','--folder',str(dest),'--response',str(file),'--out',str(result)],capture_output=True)
        self.assertEqual(r.returncode,2)
        decision=read(result)
        self.assertEqual(decision['ai']['status'],'REVIEW')
        self.assertEqual(decision['status'],'HOLD')
        self.assertFalse(decision['approved'])
        response['answers'].pop()
        self.assertTrue(answer(dest,response)['ai']['missing'])
        response['revision']='stale'
        with self.assertRaisesRegex(ValueError,'STALE_AI_REPLY'):answer(dest,response)
        self.assertEqual(before,(draft/'drawing.dxf').read_bytes())

    def test_human_switch_has_no_control_over_ai(self):
        for fn in [cad.process,native14.backend]:
            flag=inspect.signature(fn).parameters['human_review']
            self.assertIs(flag.default,False)
            self.assertEqual(flag.kind,inspect.Parameter.KEYWORD_ONLY)
        for enabled in (False,True):
            with patch('review190.visual.collect',side_effect=ValueError('missing reply')) as collect:
                out=self.dir/str(enabled)
                result=cad.process(cad.load(self.job),out,human_review=enabled,claude=Path(sys.executable))
                collect.assert_called_once()
                self.assertEqual(result['engineering_review']['ai'],'INCOMPLETE')
                self.assertEqual(result['release'],'HOLD')
                self.assertEqual((out/'review181/human-review.md').exists(),enabled)

    def test_solidworks_capture_keeps_automatic_checks(self):
        spec=importlib.util.spec_from_file_location('capture_test',SW/'engineering-tokens/capture.py')
        capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
        model=self.dir/'part.SLDPRT';model.write_bytes(b'fixture')
        snapshot=new('review','capture-test',{},dict(source=capture.file_hash(model)))
        add(snapshot,'test','review_item',dict(status='OK'))
        with patch.object(capture.subprocess,'run'),patch.object(capture,'solidworks',return_value=snapshot), \
             patch.object(review181,'handoff',return_value={'status':'HOLD','approved':False}) as invoke:
            for i,kw in enumerate([{},dict(human_review=True),{}]):
                out=self.dir/str(i);data=capture.run([model],out,self.dir/'reader.exe',**kw)
                self.assertTrue((out/'part.et.json').is_file())
                invoke.assert_called_once()
                self.assertIs(invoke.call_args.kwargs['human_review'],bool(kw))
                self.assertEqual(data['independent_review'],'HOLD')
                invoke.reset_mock()

if __name__=='__main__':unittest.main()
