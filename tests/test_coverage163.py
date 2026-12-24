"""Controlled STEP cases, no AutoCAD process. Tests write only under runs."""
import hashlib,math,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad/cad-draw-2d/scripts'))
import coverage163 as c
import coverage163cases as fixtures
import bore162,borecheck162
from size159 import register
from native14 import digest

class Census(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        area=ROOT/'runs/1.6.3/coverage';area.mkdir(exist_ok=True,parents=True)
        cls.workspace=tempfile.TemporaryDirectory(dir=area)
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.folder=Path(cls.workspace.name)/'shape'
        fixtures.write(cls.folder)
        cls.results=fixtures.replay(cls.folder)
        cls.step=cls.folder/'mixed.step'
        cls.sha=digest(cls.step)

    def inspect(self,key):
        return c.inventory(self.folder/(key+'.step'))

    def test_mixed_axial_oblique(self):
        mixed=self.inspect('mixed')
        self.assertEqual((mixed['bodies'],mixed['total'],mixed['kinds']['Cylinder']),(1,8,2))
        walls=[q for q in mixed['faces'] if q['kind']=='Cylinder']
        self.assertEqual({q['principal'] for q in walls},{None,'Z'})
        self.assertTrue(all(q['sampled_ring'] and q['material']=='INNER' and len(q['probes'])==2 for q in walls))
        tilted=next(q for q in walls if not q['principal'])
        self.assertAlmostEqual(tilted['tilt_deg'],30,places=6)
        self.assertAlmostEqual(tilted['area_mm2'],math.pi*8*20/math.cos(math.pi/6),delta=.003)

    def test_preflight_and_post_check_cannot_skip(self):
        old=register(self.step)
        seen={i for q in old['features'] if q['kind']=='chain' for i in q['faces']}
        self.assertEqual(len(seen),1)
        with self.assertRaisesRegex(ValueError,'OBLIQUE_UNRESOLVED'):
            bore162.plan({},old,'TEST',step=self.step)
        import json
        p=self.folder/'register.json';p.write_text(json.dumps(old),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'OBLIQUE_UNRESOLVED'):
            bore162.build(self.step,self.folder,p,self.folder/'no-output',None)
        self.assertFalse((self.folder/'no-output').exists())
        with self.assertRaisesRegex(ValueError,'OBLIQUE_UNRESOLVED'):
            borecheck162.check(self.step,self.folder,p,self.folder)
        with self.assertRaisesRegex(ValueError,'STEP_REQUIRED'):bore162.plan({},old,'TEST')

    def test_no_silent_downgrade(self):
        for key in ['mixed','slight','flat_blind','thin','groove','crossed','slot','open_trim']:
            self.assertEqual(self.results[key]['scope']['status'],'HOLD',key)
        self.assertIn('AXIS_VOID_UNRESOLVED',[x['reason'] for x in self.results['groove']['scope']['problems']])

    def test_thin_has_no_complete_cross_section(self):
        wall=next(q for q in self.inspect('thin')['faces'] if q['kind']=='Cylinder' and not q['principal'])
        self.assertFalse(wall['sampled_ring'])
        self.assertTrue(wall['material']=='INNER')

    def test_legacy_positive_and_negative_slots(self):
        self.assertEqual(self.results['clean_slot']['slots'],2)
        self.assertEqual(self.results['slot']['slots'],3)
        self.assertEqual([q['reason'] for q in self.results['slot']['scope']['problems']],['SLOT_NOT_REGISTERED']*3)
        self.assertEqual(self.results['clean_slot']['scope']['status'],'SCOPED_REVIEW')
        self.assertEqual(len(self.results['clean_slot']['scope']['active_faces']),3)

    def test_no_invented_bore(self):
        for k in ('single','boss','recess','pocket','cone','counterbore'):
            self.assertEqual(self.results[k]['scope']['status'],'SCOPED_REVIEW',k)
        self.assertEqual(len(self.results['counterbore']['scope']['active_faces']),2)
        self.assertEqual(len(self.results['pocket']['scope']['active_faces']),1)
        self.assertEqual(len(self.results['pocket']['scope']['unassigned_patches']),4)
        self.assertEqual(self.results['boss']['ring_samples'],1)
        self.assertEqual(self.results['recess']['ring_samples'],1)

    def test_multi_body_face_numbers(self):
        for key in ['assembly','stack']:
            d=self.inspect(key)
            self.assertEqual(d['body_faces'],[7,7])
            self.assertEqual([(q['body'],q['face']) for q in d['faces']],[(b,f) for b in (1,2) for f in range(1,8)])
            rows=[dict(body=b,face=1,status='IDENTIFIED',evidence='wall') for b in (1,2)]
            a=c.assess(self.folder/(key+'.step'),rows,d['sha256'])
            self.assertEqual(a['counts'],{'DRAWN':0,'IDENTIFIED':2,'UNSUPPORTED':12})
            self.assertEqual(a['missing'],12)
        with self.assertRaisesRegex(ValueError,'SINGLE_BODY'):
            c.legacy_scope(self.folder/'assembly.step',{})

    def test_missing_rows_are_not_coverage(self):
        report=c.assess(self.step,[],self.sha)
        self.assertEqual(report['status'],'PARTIAL')
        self.assertEqual(report['counts']['UNSUPPORTED'],8)
        self.assertEqual(report['missing'],8)
        self.assertAlmostEqual(report['areas_mm2']['UNSUPPORTED'],report['area_mm2'])
        self.assertFalse(report['approved'] or report['complete_design'])

    def test_readback_hash_and_link(self):
        # Deliberate byte-only fixture tests provenance, not DXF geometry.
        synthetic=self.folder/'proof.bin';synthetic.write_bytes(b'Synthetic readback identity test')
        proof=digest(synthetic)
        rows=[dict(body=1,face=i,status='DRAWN',page=1,readback_sha256=proof,
                   evidence='SYNTHETIC TAG '+str(i)) for i in range(1,9)]
        verified=c.assess(self.step,rows,self.sha,{1:synthetic})
        self.assertEqual(verified['status'],'REVIEW')
        self.assertTrue(verified['readback_files_verified'])
        self.assertFalse(verified['approved'] or verified['complete_design'])
        synthetic.write_bytes(b'New revision')
        with self.assertRaisesRegex(ValueError,'PAGE_DIGEST'):c.assess(self.step,rows,self.sha,{1:synthetic})
        rows[-1]['readback_sha256']=digest(synthetic)
        with self.assertRaisesRegex(ValueError,'PAGE_CONFLICT'):c.assess(self.step,rows,self.sha)

    def test_reject_bad_evidence(self):
        row=dict(body=1,face=2,status='IDENTIFIED',evidence='support')
        for changes in [dict(body=2),dict(face=True),dict(face=0),dict(face=9),dict(status='PASS'),
                        dict(evidence=' '),dict(kind='Wrong'),dict(status='DRAWN'),
                        dict(status='DRAWN',page=True,readback_sha256=self.sha),
                        dict(status='DRAWN',page=1,readback_sha256='bad'),
                        dict(sha256='1'*64),dict(page=2)]:
            with self.assertRaises(ValueError):c.assess(self.step,[dict(row,**changes)],self.sha)
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):c.assess(self.step,[row,row],self.sha)
        with self.assertRaisesRegex(ValueError,'REVISION'):c.assess(self.step,[row],'2'*64)
        self.assertEqual(digest(self.step),self.sha)

if __name__=='__main__':unittest.main()
