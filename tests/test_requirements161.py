"""Local synthetic agreements. No AutoCAD process or network access."""
import copy,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from requirements161 import resolve,compile_file,load,clearance,stack,Hold,hash_file
from requirements161samples import generate

class TechnicalAgreement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.home=Path(cls.tmp.name)/'GUIDE'
        generate(cls.tmp.name,0)
        cls.card=load(cls.home/'card.json');cls.model=load(cls.home/'ledger.json')
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def reject(self,why,n,**changes):
        c=copy.deepcopy(self.card);c['clauses'][n].update(changes)
        with self.assertRaisesRegex(Hold,why):resolve(c,self.model)
    def test_review_is_not_production(self):
        r=resolve(self.card,self.model)
        self.assertFalse(r['approved'])
        self.assertEqual(r['fit'],'CLEARANCE')
        self.assertEqual(r['gap'],['0.01','0.05'])
    def test_no_document(self):
        with self.assertRaisesRegex(Hold,'NO_DESIGN_CARD'):compile_file(self.home/'missing.json',self.model,'')
    def test_document_digest(self):
        with self.assertRaisesRegex(Hold,'UNTRUSTED_SOURCE'):compile_file(self.home/'card.json',self.model,'0'*64)
    def test_wrong_revision(self):self.reject('STALE_CLAUSE',0,rev='A01')
    def test_conflict(self):
        c=copy.deepcopy(self.card)
        c['clauses'].append(dict(c['clauses'][0],id='C09',nominal=30))
        with self.assertRaisesRegex(Hold,'SCOPE_CONFLICT'):resolve(c,self.model)
    def test_unit(self):
        c=dict(self.card,length='in')
        with self.assertRaisesRegex(Hold,'SOURCE_UNITS'):resolve(c,self.model)
    def test_omitted_basis(self):
        c=dict(self.card,clauses=self.card['clauses'][1:])
        with self.assertRaisesRegex(Hold,'UNRESOLVED fit'):resolve(c,self.model)
    def test_swapped_limits(self):self.reject('LIMIT_ORDER',0,bore_limits=[32.05,32])
    def test_wrong_fits(self):self.reject('FIT_INTENT',0,intent='INTERFERENCE')
    def test_allowance(self):self.reject('FIT_ENVELOPE',0,allowed_gap=[0,.03])
    def test_data_type(self):self.reject('FIT_ENVELOPE',0,allowed_gap=[.02,.04])
    def test_mate(self):
        m=copy.deepcopy(self.model);m['geometry']['pin']=31
        with self.assertRaisesRegex(Hold,'MATE_NOMINAL'):resolve(self.card,m)
    def test_datum(self):self.reject('DATUM_OR_ZONE',1,datum='C')
    def test_modifier(self):self.reject('DATUM_OR_ZONE',1,modifier='M')
    def test_texture(self):self.reject('TEXTURE',2,value=0)
    def test_chamfer_edge(self):self.reject('EDGE_COUNT',3,count=2)
    def test_chamfer_size(self):self.reject('CHAMFER_LENGTH',3,leg=2)
    def test_thread_major_role(self):self.reject('THREAD_DIAMETERS',4,major=6.8)
    def test_pilot(self):self.reject('PILOT_DIAMETER',4,pilot=7.9)
    def test_depth(self):self.reject('THREAD_DEPTH',4,effective=19)
    def test_pilot_depth(self):self.reject('PILOT_DEPTH',4,drill_depth=22)
    def test_location(self):self.reject('PILOT_POSITION',4,x=[19,114])
    def test_through(self):self.reject('END_CONDITION',4,through=False)
    def test_closed_chain(self):self.reject('CHAIN_CLOSURE',5,right_role='DRIVING')
    def test_stack(self):self.reject('CHAIN_ENVELOPE',5,right_allowed=[17.95,18.1])
    def test_factor(self):
        with self.assertRaisesRegex(Hold,'STACK_FACTOR'):stack([('RADIAL_DIAMETER',[1,2],1)])
    def test_material_route(self):self.reject('PROCESS_CONFLICT',7,for_material='OTHER')
    def test_process_override(self):self.reject('UNSTRUCTURED_PROCESS',7,instruction='SET RA 3')
    def test_unrecognized_fields(self):self.reject('CLAUSE_SCHEMA',7,extra='D32.1')
