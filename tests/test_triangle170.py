"""Three-pass review policy, artifact binding and STEP-before-drawing tests."""
import unittest,sys,tempfile,copy
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from verdict170 import decide, EDGES
from triangle170 import inspect
from brief161 import execute
from native14 import read

class Triangle170(unittest.TestCase):
    def setUp(self):
        ends=dict(model='a'*64,drawing='b'*64,source='c'*64)
        self.rows=[dict(edge=k,status='PASS',observed={n:ends[n] for n in v}) for k,v in EDGES.items()]

    def test_no_approval(self):
        x=decide(self.rows[::-1])
        self.assertEqual(x['status'],'REVIEW');self.assertFalse(x['approved'])

    def test_block_incomplete(self):
        for data in (None,{},self.rows[:-1],self.rows+self.rows[:1],[{},4],['PASS']*3):
            self.assertEqual(decide(data)['status'],'HOLD')

    def test_unknown_not_pass(self):
        for value in [True,'pass','UNKNOWN','FAIL','']:
            self.rows[0]['status']=value
            self.assertEqual(decide(self.rows)['status'],'HOLD')

    def test_mixed_jobs(self):
        self.rows[1]['observed']['drawing']='f'*64
        self.assertEqual(decide(self.rows)['reason'],'BINDING_MISMATCH')

    def test_bad_hash(self):
        for d in ['','0'*63,'0'*65,123]:
            self.rows[1]['observed']['source']=d
            self.assertEqual(decide(self.rows)['reason'],'DIGEST_INVALID')

    def test_coherent_error_is_held(self):
        self.rows[0]['status']=self.rows[1]['status']='FAIL'
        self.assertEqual(decide(self.rows)['status'],'HOLD')
        self.assertEqual(decide(self.rows)['suspect'],['source'])

    def test_missing_artifacts(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            r=inspect('incomplete',root/'none.step',root,'CN-M','first')
            self.assertEqual(r['status'],'HOLD');self.assertEqual(len(r['unknown']),3)

    def test_model_before_ink(self):
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'original.txt';out=Path(t)/'test'
            src.write_text('单位毫米。画一块长 180 宽 104 厚 16 的底板。以毛坯左下角为原点。中心在 (63,63) 开总长 56 宽 14 的水平腰形通槽。','utf8')
            with patch('intent170.model',side_effect=ValueError('wrong solid')) as gate,patch('projection170.export') as writer:
                result=execute(src,out,'CN-M','first',Path('dummy.dll'))
                self.assertEqual(result['status'],'HOLD')
                gate.assert_called_once();writer.assert_not_called()
                self.assertTrue((out/'plate.step').exists());self.assertFalse((out/'page').exists())
                self.assertEqual(read(out/'recipe.json')['stock_mm'],[180,104,16])
