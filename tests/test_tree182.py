"""Headless tests for source evidence, native-tree and matching guards."""
from pathlib import Path
import sys,unittest,copy,tempfile,json
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'sw/solidworks-automation/scripts/tree190/refine182'
sys.path[:0]=[str(S),str(S.parent),str(ROOT.parent/'EngineeringTokens')]
from verify182 import constrain,assembly_pose
from ledger182 import additions
from views182 import paths
class Tree182(unittest.TestCase):
    def test_synthetic_fixed_masquerading_as_driver(self):
        row=dict(status=3,error=0,warn=False,sketch='Blank',relations=[1,3],drivers={'X@Blank@Member.Part':.004})
        self.assertEqual(len(constrain(dict(rows=[row]))),1)
        for delta in (dict(relations=[17,1]),dict(relations=[70]),dict(status=2),dict(drivers={}),dict(error=2),
                      dict(warn=True),dict(drivers={'Wrong@Other@Member.Part':.004})):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                constrain(dict(rows=[dict(row,**delta)]))
    def test_unordered_vertices(self):
        profile=dict(outline=[dict(kind='line',start=[-20.,10.]),dict(kind='arc',start=[12.,3.],diameter=4.)],openings=[])
        xy={'CornerX01@BlankSketch':12.,'CornerY01@BlankSketch':3.,'CornerX02@BlankSketch':20.,'CornerY02@BlankSketch':10.}
        result=additions(profile,xy)
        self.assertEqual(result['CornerR01@BlankSketch'],2.)
        with self.assertRaises(ValueError):additions(profile,{**xy,'CornerX02@BlankSketch':20.02})
    @staticmethod
    def assembly():
        plate=dict(id='A',kind='plate',offset=[0,0,10])
        pin=dict(id='B',kind='pin',offset=[15,24,23],anchor='hole')
        sleeve=dict(id='C',kind='sleeve',offset=[15,24,20],anchor='hole')
        plan=dict(parts=[plate,pin,sleeve]);rows=[]
        for item in plan['parts']:
            links=[dict(kind=k,owners=[a,b]) for k,a,b in [(0,'A','C'),(0,'B','C'),(1,'A','B'),(1,'B','C')] if item['id'] in (a,b)]
            tf=[1,0,0,0,1,0,0,0,1,*[q*.001 for q in item['offset']],1,0,0,0]
            rows.append(dict(id=item['id'],fixedPlacement=item==plate,constrained=3 if item==plate else 2,transform=tf,pairs=links))
        return rows,plan
    def test_contacts_and_drift(self):
        rows,plan=self.assembly();self.assertEqual(assembly_pose(rows,plan)['axes'],2)
        for row in rows[1:]:row['transform'][11]+=.001
        self.assertEqual(assembly_pose(rows,plan,1.)['planes'],2)
        with self.assertRaisesRegex(ValueError,'wrong station'):assembly_pose(rows,plan,0)
        rows[1]['transform'][11]-=.001
        with self.assertRaisesRegex(ValueError,'wrong station'):assembly_pose(rows,plan,1.)
    def test_misleading_mates(self):
        for mode in range(4):
            rows,plan=self.assembly()
            if mode==0:rows[1]['fixedPlacement']=True
            if mode==1:rows[1]['pairs'].pop()
            if mode==2:rows[1]['pairs'][-1]['kind']=0
            if mode==3:rows[1]['transform'][8]=-1
            with self.subTest(mode=mode),self.assertRaises(ValueError):assembly_pose(rows,plan)
    def test_native_view_stream(self):
        raw=[0,0,0,0,-1,1,-1,0,2,-.01,.01,0,.02,.01,0]
        row=dict(raw=raw,required=len(raw),polyline_count=1,refs=1,scale=.5)
        data=paths(row,[.1,.2])
        self.assertAlmostEqual(data[0]['points_mm'][0][0],95.)
        for bad in (dict(refs=0),dict(raw=raw[:-1]),dict(required=0),dict(polyline_count=2)):
            with self.assertRaises(ValueError):paths(dict(row,**bad),[.1,.2])
if __name__=='__main__':unittest.main()
