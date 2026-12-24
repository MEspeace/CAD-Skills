"""Small slot selection tests and optional read-only replay of the local A3 sheets."""
from pathlib import Path
import unittest,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cad/cad-draw-2d/scripts'),str(ROOT/'tools')]
from slotcheck163draw import targets
from slots163 import DATA,SETS,run

def wall(index,partners,x,angle):
    return dict(face=index,scope='SLOT_END_CANDIDATE',principal='Z',slot_partners=partners,
                u_span_deg=angle,axis_point_mm=[x,-2.,0.],radius_mm=2.,axial_range_mm=[-1,6])

def book():
    return dict(faces=[wall(1,[2,3],-4,180),wall(2,[1],20,90),wall(3,[1],20,90)])

class SlotSections(unittest.TestCase):
    def test_support_selection(self):
        evidence=book();evidence['faces'].reverse()
        selection=targets(evidence)
        self.assertEqual(len(selection),1)
        self.assertEqual(selection[0]['sides'],[[1],[2,3]])
        self.assertEqual(selection[0]['level'],2.5)

    def test_incomplete(self):
        data=book();data['faces'][1]['u_span_deg']=60.
        with self.assertRaisesRegex(ValueError,'SLOT_END_GROUP'):targets(data)
        data=book();data['faces'][0]['principal']='Y'
        with self.assertRaisesRegex(ValueError,'SLOT_DIRECTION'):targets(data)

    def test_ordinary_slot_is_not_a_split_end(self):
        self.assertEqual(targets(dict(faces=[wall(8,[9],3,180),wall(9,[8],10,180)])),[])

    @unittest.skipUnless((DATA/'v4-NVU320/native/sheet.dwg').is_file() and
                         (DATA/'v3-NUM82/native/sheet.dwg').is_file(),'Local slot corpus not installed')
    def test_native_and_negatives(self):
        results=run(DATA)
        self.assertEqual(set(results),set(SETS))
        self.assertEqual(sum(d['dimensions'] for _,d in results.values()),9)
        for _,d in results.values():
            self.assertEqual(d['old_drawing'],'HOLD')
            self.assertFalse(d['approved'])
            self.assertEqual(len(d['memory_controls']),5)
            self.assertEqual(d.get('old_pdf_rejection'),'SLOT_VOID_INK')
            for q in d['ink']:
                self.assertEqual(q['void_ink'],0)
                self.assertGreater(min(q['material_ink']),.012)

if __name__=='__main__':unittest.main()
