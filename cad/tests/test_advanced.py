"""Executable geometry counterexamples and controls. Uses no vendor samples."""
import sys,unittest,tempfile
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'cad-draw-2d'
sys.path[:0]=[str(D/'scripts'),str(D/'assets')]
from layout14 import sh,np,best,encode,table
from derive14 import segments,load
from auto14 import derive
from native14 import read
from studio14 import sheet
from review14_cli import pages
from views14 import sw_route
from demo14 import generate

class Advanced(unittest.TestCase):
    def test_offset_intersection(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'fixture';generate(root);spec=read(root/'spec.json')
            d=derive(root/'plate.step','offset',spec['route'])
            self.assertAlmostEqual(d['info']['section_mm2'],(100-10-12)*18,places=4)
            self.assertAlmostEqual(d['info']['route_mm'],110)
            cut=sh.union_all([sh.Polygon(r['outer'],r['holes']) for r in d['rings']])
            self.assertAlmostEqual(cut.area,1404,places=3)
            self.assertEqual(len(d['rings']),3)
            self.assertEqual(sorted((round(r.bounds[0]-5),round(r.bounds[2]-5)) for r in cut.geoms),[(0,15),(25,64),(76,100)])
            self.assertEqual(cut.boundary.intersection(sh.LineString([(45,0),(45,18)])).length,0)
            pre=sheet(d,spec,root/'a.dxf')
            self.assertEqual(pre['dimensions'],[100.,50.])
            spec['gdt'][0]['point_mm']=[105,500]
            with self.assertRaises(ValueError):sheet(d,spec,root/'b.dxf')
    def test_aligned(self):
        path=[[-15,15*np.sqrt(3)],[0,0],[50,0]]
        arms=list(segments(path,'aligned'))
        self.assertAlmostEqual(sum(v[2] for v in arms),80)
        p=np.array([-10,10*np.sqrt(3)])
        self.assertAlmostEqual(np.dot(p-arms[0][0],arms[0][1])-arms[1][3],-20)
    def test_sw_reversed(self):
        path=sw_route([.04,0,0,0,0,0,.04,.02,0,.04,0,0,.1,.02,0,.04,.02,0])
        self.assertAlmostEqual(sum(i[2] for i in segments(path,'offset')),100)
    def test_bad_route(self):
        with self.assertRaises(ValueError):list(segments([[0,0],[15,0],[16,20],[40,20]],'offset'))
        with self.assertRaises(ValueError):list(segments([[0,0],[1,0],[3,0]],'aligned'))
    def test_avoidance(self):
        rect=sh.box(40,0,60,20)
        opts=[(x,y,20,6) for x,y in [(50,10),(80,10),(50,30),(20,30),(50,24.5)]]
        b,l,r=best((30,10),opts,[rect])
        self.assertEqual((r['feasible'],r['selected'],l.length),(2,4,17))
        self.assertIsNone(best((30,10),opts,[rect],12))
    def test_datum_order(self):
        f=dict(kind='position',value_mm=.05,modifier='M',diameter=True,datums=['A','B','C'],basis='test',target='test')
        self.assertEqual(encode(f,'ABC')[0],r'{\Fgdt;j}%%v{\Fgdt;n}0.05{\Fgdt;m}%%vA%%vB%%vC')
        self.assertNotEqual(encode(f,'ABC')[0],encode(dict(f,datums=['B','A','C']),'ABC')[0])
        for diff in (dict(datums=['A','A']),dict(kind='flatness'),dict(basis=''),dict(modifier='X'),dict(value_mm=-.2),dict(additional_frame=1)):
            with self.assertRaises(ValueError):encode(dict(f,**diff),'ABC')
    def test_bom(self):
        rows=[dict(item=str(i),part='P'+str(i),qty=i) for i in range(1,38)]
        spec=dict(bom=rows,bom_basis='fixture')
        self.assertEqual([len(s['bom']) for s in pages(spec)],[19,18])
        p=pages(spec)[0]
        before=table(p,[])[0];p['bom'][0]['qty'],p['bom'][1]['qty']=2,1
        after=table(p,[])[0];self.assertNotEqual(before,after)
        self.assertEqual(sorted(t[-1] for t in before),sorted(t[-1] for t in after))
        with self.assertRaises(ValueError):pages(dict(spec,bom=rows+[rows[0]]))
        with self.assertRaises(ValueError):table(dict(p,balloons={'98':[0,0]}),[])
    def test_unknown(self):
        with self.assertRaises(ValueError):table(dict(bom=[dict(item='1',part='1',qty=0)],bom_basis='T'),[])
        with self.assertRaises(ValueError):list(segments([[0,0],[1,1],[1,2],[2,3]],'offset'))
if __name__=='__main__':unittest.main(verbosity=2)
