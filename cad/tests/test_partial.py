"""Conservative decisions when the drawing has lost design information."""
from pathlib import Path
import sys, unittest
import ezdxf, shapely as sh
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'cad-draw-2d/scripts'))
from partial_recovery import intersect_changes
from extent_match import anchored_transforms
from intent_marks import Hold
from related_evidence import stable_subdivision

def op(path, **kw):
    return dict(dict(view='parent', op='add', path=path), **kw)

class Consensus(unittest.TestCase):
    line = [(1,2),(3,5)]

    def test_reversed_and_multiplicity(self):
        a, b = op(self.line), op(self.line[::-1])
        self.assertEqual(intersect_changes([[a,a],[b],[a,a,a]]), ([a],[[a],[],[a,a]]))

    def test_must_be_unanimous(self):
        a = op(self.line)
        self.assertEqual(intersect_changes([[a],[a],[]])[0], [])
        with self.assertRaises(Hold):
            intersect_changes([[a]])

    def test_no_near_match_or_partial_path(self):
        a = op(self.line)
        for b in [op([(1,2),(3,5.000001)]),op([(1,2),(2,3.5),(3,5)]),
                  op(self.line, view='section'), op(self.line, op='remove', handle='AB')]:
            self.assertFalse(intersect_changes([[a],[b]])[0])

    def test_delete_handle(self):
        a,b = (op(self.line, op='remove', handle=h) for h in ['1','2'])
        self.assertEqual(intersect_changes([[a,b],[b]])[0], [b])

class Geometry(unittest.TestCase):
    def test_native_extreme_points(self):
        v = dict(paths=[[(0.,0.),(6.,0.),(4.,3.)]], tol=.01)
        def poses(b):
            return list(anchored_transforms(v,dict(axis=0,a=[4.,2.],b=[b,2.])))
        self.assertTrue(any(abs(rot-1)<1e-9 and not mirror for rot,_,mirror in poses(10.)))
        self.assertTrue(any(mirror for _,_,mirror in poses(10.)))
        self.assertFalse(poses(10.1))

    def test_continuity_and_overlap(self):
        e = ezdxf.new().modelspace().add_lwpolyline([(0,0),(1,1),(2,0)])
        path = sh.LineString([(0,0),(1,1),(2,0)])
        def resolve(a, b):
            return stable_subdivision([path],[sh.LineString(a),sh.LineString(b)],
                dict(used={0},hits={0:0}),dict(used=set()),[(e,path)],.01)
        self.assertEqual(resolve([(0,0),(1,1)],[(1,1),(2,0)])['vertices'], 3)
        self.assertIsNone(resolve([(0,0),(1,1),(1.5,.5)],[(1,1),(2,0)]))
        self.assertIsNone(resolve([(0,0),(.8,.8)],[(1,1),(2,0)]))

if __name__=='__main__':
    unittest.main()
