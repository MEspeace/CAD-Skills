"""Independent review of a controlled STEP with a blind bore, counterbore and obround."""
from pathlib import Path
import copy,sys,tempfile,unittest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeCone
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse
from OCP.STEPControl import STEPControl_AsIs,STEPControl_Writer
from OCP.IFSelect import IFSelect_RetDone
from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import size159,sizecheck159
from draft_check import check_page

def export(path,body):
    w=STEPControl_Writer()
    if w.Transfer(body,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(path))!=IFSelect_RetDone:
        raise ValueError('STEP test fixture')
    return path

def cutter(x,y,z,r,h):
    direction=gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1),gp_Dir(0,1,0))
    return BRepPrimAPI_MakeCylinder(direction,r,h).Shape()

def part():
    s=BRepPrimAPI_MakeBox(gp_Pnt(12,8,3),120,82,24).Shape()
    for tool in [cutter(27,26,2,5,26),cutter(27,26,1,9,8),cutter(55,30,2,5,13),
                 cutter(86,30,18,4,12),cutter(116,28,2,4,26),
                 BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(116,28,21),gp_Dir(0,0,1)),4,11,7).Shape()]:
        s=BRepAlgoAPI_Cut(s,tool).Shape()
    slot=BRepPrimAPI_MakeBox(gp_Pnt(51,57,2),44,12,26).Shape()
    for x in [51,95]:slot=BRepAlgoAPI_Fuse(slot,cutter(x,63,2,6,26)).Shape()
    return BRepAlgoAPI_Cut(s,slot).Shape()

class Machining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(tmp.cleanup)
        cls.base=Path(tmp.name)
        cls.step=export(cls.base/'study.step',part())
        cls.reg=size159.register(cls.step)

    def test_closed_ends(self):
        verdict=sizecheck159._register(self.step,self.reg)
        self.assertEqual(verdict['statuses'].get('STOP -'),1)
        self.assertEqual(verdict['statuses'].get('STOP +'),1)

    def test_counterbore(self):
        c=next(t for t in self.reg['features'] if t['form']=='STEP -')
        self.assertEqual(c['uv'],[15.,18.])
        self.assertEqual(c['values'],[18.,10.,24.])
        self.assertEqual(c['segments'][0]['end'],6.)
        self.assertEqual(c['state'],'CLEAR')

    def test_taper(self):
        t=next(t for t in self.reg['features'] if t['kind']=='cone')
        self.assertAlmostEqual(t['angle'],90.)
        self.assertEqual(t['state'],'CHECK')
        self.assertTrue(set(t['faces'])<=set(self.reg['review_faces']))

    def test_slot(self):
        hits=[t for t in self.reg['features'] if t['kind']=='slot']
        self.assertEqual(len(hits),1)
        self.assertEqual(hits[0]['values'],[12.,44.,56.])

    def test_false_clear(self):
        wrong=copy.deepcopy(self.reg)
        next(t for t in wrong['features'] if t['state']=='STOP +')['state']='CLEAR'
        with self.assertRaisesRegex(ValueError,'AXIS_PATH'):sizecheck159._register(self.step,wrong)

    def test_shifted_shoulder(self):
        wrong=copy.deepcopy(self.reg)
        c=next(t for t in wrong['features'] if t['form']=='STEP -')
        c['segments'][0]['end']+=1;c['segments'][1]['start']+=1
        with self.assertRaisesRegex(ValueError,'WALL'):sizecheck159._register(self.step,wrong)

    def test_untracked_face(self):
        wrong=copy.deepcopy(self.reg);wrong['faces'].pop()
        with self.assertRaisesRegex(ValueError,'FACE_TOTAL'):sizecheck159._register(self.step,wrong)

    def test_wrong_cone(self):
        wrong=copy.deepcopy(self.reg)
        next(t for t in wrong['features'] if t['kind']=='cone')['angle']+=1
        with self.assertRaisesRegex(ValueError,'CONE_ANGLE'):sizecheck159._register(self.step,wrong)

    def test_units(self):
        for key,unit in [('CN-M','mm'),('US-M','in')]:
            pp,info=size159.pages(self.step,key,'SYNTHETIC',5)
            folder=self.base/key
            plan=pp[0].build(folder)
            self.assertEqual(plan['unit'],unit)
            self.assertTrue((folder/'machining159.json').is_file())
            self.assertGreater(check_page(folder,plan,False)['dimensions'],0)

if __name__=='__main__':unittest.main()
