"""Single-sheet regression on locally generated shapes only."""
from pathlib import Path
import sys,unittest,tempfile
import ezdxf
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from sheet_relations import PathIndex,bridge,canonical,interfaces,labels,geometric
from single_sheet import review
from symmetry_scan import scan
from wall_evidence import hints,overlay

class Native(unittest.TestCase):
    def test_rounding_and_reverse(self):
        index=PathIndex()
        a=np.array([[0,0],[1.0000049999,1],[2,4]])
        b=a.copy()
        b[1,0]+=2e-10
        self.assertEqual(index.key(a),index.key(b[::-1]))
        self.assertNotEqual(index.key(a),index.key(a+.002))

    def test_anchored_chain(self):
        a=((0,0),(0,1))
        b=((4,1),(4,0))
        c=((0,1),(1,2))
        d=((1,2),(4,1))
        rows={a:{0:[1],1:[1]},b:{1:[1],2:[1]},c:{0:[1]},d:{0:[1]}}
        self.assertEqual(bridge(rows)[1],{c,d})
        rows[((1,2),(2,3))]={0:[1]}
        self.assertFalse(bridge(rows)[1])

    def test_same_view_duplicates_do_not_vote(self):
        self.assertFalse(bridge({((1,2),(3,4)):{0:[1,1,1]}})[0])

    def test_units(self):
        doc=ezdxf.new(units=1)
        e=doc.modelspace().add_circle((3,1),.5)
        self.assertAlmostEqual(geometric(e,25.4)['r'],12.7)
        doc.units=0
        with self.assertRaises(ValueError):scan(doc)

    def test_block_exception(self):
        q=ezdxf.new()
        q.blocks.new('UNIT').add_circle((0,0),1)
        for i in range(3):q.modelspace().add_blockref('UNIT',(i*5,0))
        with self.assertRaisesRegex(ValueError,'UNRESOLVED_INSTANCE'):labels(q)

    def test_complementary_diameters(self):
        doc=ezdxf.new(units=4)
        doc.layers.add('SEAT')
        m=doc.modelspace()
        for c in [(0,0),(100,0)]:m.add_circle(c,35,dxfattribs={'layer':'SEAT'})
        m.add_text('F1 6X D10 THRU EQ SP PCD 50').set_placement((-25,44))
        t=m.add_text('G1 6X D12 MATCH F1 CENTRES').set_placement((75,44))
        m.add_text('HORIZONTAL DATUM / START AT 0 DEG').set_placement((0,-50))
        dim=dict(axis=0,amount=50,a=np.array([-25,0]),b=np.array([25,0]),handle='D')
        _,g,_=interfaces(doc,True,labels(doc)[0],dim)
        self.assertEqual([x[0]['r'] for x in g],[5,6])
        t.dxf.text='G1 8X D12 MATCH F1 CENTRES'
        with self.assertRaisesRegex(ValueError,'QUANTITY'):interfaces(doc,True,labels(doc)[0],dim)

    def test_overlay_and_original(self):
        doc=ezdxf.new('R2018',units=1)
        m=doc.modelspace()
        for x in ['A-WALL','A-WALL-PATT']:doc.layers.add(x)
        hatch=m.add_hatch(dxfattribs={'layer':'A-WALL-PATT'})
        for i in range(4):
            p=[(i*4,1),(i*4,3),(i*4+2,3),(i*4+2,1)]
            hatch.paths.add_polyline_path(p,is_closed=True)
            if i<3:m.add_lwpolyline(p,close=True,dxfattribs={'layer':'A-WALL'})
        self.assertEqual(len(hints(doc)),1)
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'raw.dxf';doc.saveas(f);prior=f.read_bytes()
            result=review(f,Path(td)/'scan')
            self.assertEqual(result['applied'],0)
            self.assertEqual(result['status'],'CANDIDATES_ONLY')
            self.assertEqual(prior,f.read_bytes())
            self.assertTrue((Path(td)/'scan/wall-candidates.dxf').exists())
            with self.assertRaises(FileExistsError):review(f,Path(td)/'scan')
        doc.layers.get('A-WALL-PATT').off()
        self.assertFalse(hints(doc))

if __name__=='__main__':unittest.main()
