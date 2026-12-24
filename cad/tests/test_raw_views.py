"""Registration tests from generated asymmetric linework, without licensed CAD."""
import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
import numpy as np,shapely as sh,ezdxf
from raw_review import check_scope,run_dxf
from free_match import segment_bank,correspond,sample
from native14 import digest

class OnDemand(unittest.TestCase):
    def setUp(self):
        self.d=ezdxf.new('R2018',units=4);self.d.layers.add('ZB');self.d.layers.add('RIM')
        self.m=self.d.modelspace()
        self.models=[]
        for i in (0,1):
            p=[[[x*3+1,x*x%11],[x*3+2+.7*i,x*.43+15+(x%4)*i]] for x in range(16)]
            self.models.append(dict(id=('x','y')[i],view='XY',tol=.01,geom=sh.MultiLineString(p)))
        self.index=segment_bank(self.models)
    def draw(self,i,a,o,scale=1.,absent=(),flip=False):
        c=np.cos(np.radians(a));s=np.sin(np.radians(a))
        for j,p in enumerate(self.index[i]['paths']):
            if j in absent:continue
            q=p.copy()
            if flip:q[:,0]*=-1
            q=q@np.array([[c,s],[-s,c]])*scale+o
            self.m.add_line(*q,dxfattribs={'layer':'ZB'})
    def go(self,allow='ZB'):return check_scope(self.d,self.index,allow)
    def test_rotation(self):
        self.draw(0,33.72619,[100,206]);r=self.go()
        self.assertEqual(r['status'],'MATCHED_SCOPE')
        self.assertAlmostEqual(r['views'][0]['angle_deg'],33.72619,places=6)
    def test_intersection(self):
        self.draw(0,24.986,[50,80],absent=(1,5,8,11,15))
        self.draw(1,100.127,[53,79],absent=(2,3,4,11,14))
        r=self.go()
        self.assertEqual(len(r['views']),2);self.assertEqual(len(r['applied']),10)
        self.assertEqual(self.go()['status'],'MATCHED_SCOPE')
    def test_circle(self):
        self.draw(0,42.05,[10,10]);self.draw(1,351.04,[160,100],2.23,(1,5,8))
        self.m.add_circle([160,100],65,dxfattribs={'layer':'RIM'})
        r=self.go()
        self.assertEqual(len(r['applied']),3)
        self.assertAlmostEqual(r['views'][-1]['scale'],2.23)
    def test_empty_rim(self):
        self.draw(0,12,[12,55]);self.m.add_circle([120,100],51,dxfattribs={'layer':'RIM'})
        self.assertIn('UNRESOLVED_DETAIL',self.go()['pending'])
    def test_blank(self):
        self.draw(0,42.05,[10,10],absent=range(12))
        self.assertEqual(self.go()['status'],'HOLD')
    def test_mirror(self):
        self.draw(1,16,[10,10],flip=True)
        self.assertIn('REFLECTION_REVIEW',self.go()['pending'])
    def test_missing_source(self):
        self.draw(1,8,[50,70])
        self.assertEqual(check_scope(self.d,self.index[:1],'ZB')['status'],'HOLD')
    def test_readonly(self):
        self.draw(1,-7.269,[50,80],absent=[0,9])
        r=self.go(None);self.assertEqual(len(r['proposed']),2);self.assertFalse(r['applied'])
    def test_alternative_revision(self):
        self.draw(0,31.02,[80,82])
        self.index.append(dict(self.index[0],id='other'))
        self.assertIn('COMPETING_GEOMETRY',self.go()['pending'])
    def test_numerically_close_duplicate(self):
        p=sh.LineString([[0,0],[12,4]]);q=sh.LineString([[0,0],[12,4.00004]])
        hits,used=correspond([p,q],sample([(None,p),(None,sh.reverse(p))]),.05)
        self.assertEqual(len(used),1)
    def test_readback(self):
        self.draw(1,17.51,[70,82],absent=[1,2,3,7,10])
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'in.dxf';self.d.saveas(f);sha=digest(f)
            r=run_dxf(f,Path(t)/'out',self.index,'ZB')
            self.assertEqual(r['status'],'REPAIRED_REVIEW')
            self.assertEqual(digest(f),sha)
            self.assertEqual(r['reopened']['post_edits'],0)
    def test_obstruction(self):
        self.draw(1,17.51,[70,82])
        self.m.add_line((2,4),(3,4),dxfattribs={'layer':'ZB','color':3})
        self.assertIn('PROTECTED_OBJECT',self.go()['pending'])
if __name__=='__main__':unittest.main()
