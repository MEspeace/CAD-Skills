"""Hand-computed controls for the process fixture. Never starts AutoCAD."""
import copy,sys,tempfile,unittest
from pathlib import Path
import contextlib,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from requirements161samples import generate
from process162samples import fixture
from process162 import compile_case,load,resolve,Hold

class Process(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        p=Path(cls.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            for i in range(3):generate(p/'pre',i)
            fixture(p/'pre',p/'ops')
        cls.ops=p/'ops'
        cls.trust=load(cls.ops/'authority.json')
        cls.data=load(cls.ops/'GUIDE/gate.json')
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def check_mutation(self,fn,err,key='GUIDE'):
        obj=load(self.ops/key/'gate.json')
        route=obj['route']
        fn(route)
        with self.assertRaisesRegex(Hold,err):resolve(obj['design'],route)
    def test_card(self):
        with self.assertRaisesRegex(Hold,'UNTRUSTED_ROUTE'):compile_case(self.ops/'GUIDE',self.trust['INSERT'])
    def test_cases(self):
        for name,expect in [('GUIDE',['0.105','0.185']),('RETAINER',['0.12','0.2025']),('INSERT',['0.09','0.1875'])]:
            d=compile_case(self.ops/name,self.trust[name])
            self.assertEqual(d['stock_mm'],expect)
            self.assertEqual(d['sequence'],['10','20','30','40','50','60'])
            self.assertEqual(len(d['assignments']),29)
            self.assertEqual(d['assignments']['RIGHT'],['60','S5','REF'])
            self.assertEqual(d['assignments']['PILOT'],['50','S4','PROC'])
            self.assertFalse(d['approved'])
    def test_unsorted(self):
        d=copy.deepcopy(self.data);r=d['route'];r['operations'].reverse()
        self.assertEqual(resolve(d['design'],r)['sequence'],d['sequence'])
    def test_missing(self):self.check_mutation(lambda r:r['operations'].pop(),'OPERATION_SET')
    def test_cycle(self):self.check_mutation(lambda r:r['operations'][-1].update(after=['60']),'CYCLE')
    def test_setup(self):self.check_mutation(lambda r:r['operations'][2].update(setup='S2'),'WRONG_SETUP')
    def test_lost_datum(self):self.check_mutation(lambda r:r['operations'][2].update(requires=['Z1']),'UNAVAILABLE_DATUM')
    def test_position(self):self.check_mutation(lambda r:r['locators'].update(S4='RAW CLAMPS'),'CLAMP_BASIS')
    def test_missing_dimension(self):self.check_mutation(lambda r:r['operations'][0]['assign'].pop('RIGHT'),'OWNER_FIELDS')
    def test_duplicate(self):self.check_mutation(lambda r:r['operations'][1]['assign'].update(BORE='FINAL'),'OWNER_FIELDS')
    def test_closure(self):self.check_mutation(lambda r:r['operations'][0]['assign'].update(RIGHT='FINAL'),'ROLE_CONFLICT')
    def test_wrong_pilot(self):self.check_mutation(lambda r:r['operations'][1]['assign'].update(PILOT='FINAL'),'ROLE_CONFLICT')
    def test_missing_acceptance(self):self.check_mutation(lambda r:r.update(transfer='RELEASE'),'TRANSFER_GATE')
    def test_basis(self):self.check_mutation(lambda r:r.update(design_sha256='different'),'WRONG_DESIGN')
    def test_rev(self):self.check_mutation(lambda r:r.update(revision='A12'),'STALE_REVISION')
    def test_material(self):self.check_mutation(lambda r:r.update(grade='OTHER'),'MATERIAL')
    def test_wrong_heat(self):self.check_mutation(lambda r:r.update(treatment='COAT'),'TREATMENT_ORDER')
    def test_small_blank(self):self.check_mutation(lambda r:r['bands'].update(raw_l=[132,133]),'BLANK_TOO_SMALL')
    def test_drift(self):self.check_mutation(lambda r:r['bands'].update(post=[31.69,31.74]),'POST_TREATMENT_LIMITS')
    def test_radius(self):self.check_mutation(lambda r:r.update(radial_unit='BOTH'),'ALLOWANCE_CONVENTION')
    def test_shortage(self):self.check_mutation(lambda r:r['bands'].update(allowance=[.11,.30]),'RADIAL_ALLOWANCE')
    def test_surplus(self):self.check_mutation(lambda r:r['bands'].update(allowance=[.02,.18]),'RADIAL_ALLOWANCE')
    def test_negative_transfer(self):self.check_mutation(lambda r:r.update(max_radial_shift=-.005),'NEGATIVE_SHIFT')
    def test_zero_error(self):self.check_mutation(lambda r:r.update(max_radial_shift=0),'RELOCATION_ERROR')
    def test_shallow_thread(self):self.check_mutation(lambda r:r['bands'].update(depth=[14.99,17.25]),'FULL_THREAD_DEPTH','RETAINER')
    def test_floor(self):self.check_mutation(lambda r:r['bands'].update(depth=[14,16]),'BLIND_FLOOR','INSERT')
    def test_wrong_through(self):self.check_mutation(lambda r:r['bands'].update(depth=[20,20.1]),'THRU_LIMITS')
    def test_units(self):self.check_mutation(lambda r:r.update(length='in'),'PROCESS_UNITS')
    def test_foreign_override(self):self.check_mutation(lambda r:r.update(unapproved='09'),'UNSUPPORTED_PROCESS_FIELD')
