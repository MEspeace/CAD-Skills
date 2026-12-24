"""No CAD dependencies. All numerical policies are artificial boundary tests."""
import copy,itertools,random,sys,unittest
from pathlib import Path
from fractions import Fraction

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from chain161 import propose
from chain161check import check,check_plan

S='controlled synthetic fixture'
def t(i,j,minus,plus):return dict(i=i,j=j,minus=minus,plus=plus)
def edge(i,j,mm,**kwargs):return dict(i=i,j=j,mm=mm,**kwargs)
def stack(negative=.12,positive=.05):
    return dict(mode='baseline',datum=0,evidence=S,
                tolerances=[t(0,1,0,.1),t(0,2,.02,.05)],
                limits=[t(1,2,negative,positive)],references=[[1,2]])

class Chains(unittest.TestCase):
    def accepted(self,x,p=None):
        plan=propose(x,p)
        self.assertEqual(plan['status'],'REVIEW',plan)
        self.assertIs(plan['approved'],False)
        self.assertEqual(len(plan['edges']),len(x)-1)
        audit=check_plan(x,plan,p)
        self.assertTrue(audit['independent'])
        self.assertFalse(audit['approved'])
        return plan

    def hold(self,x,p,reason):
        q=propose(x,p)
        self.assertEqual((q['status'],q['reason']),('HOLD',reason))
        self.assertEqual(q['edges'],[])
        self.assertEqual(q['references'],[])
        self.assertIs(q['approved'],False)
        return q

    def test_uniform_pitch(self):
        a=self.accepted([0.,10.,20.,30.,40.])
        self.assertEqual(a['mode'],'chain')
        self.assertIn('NO_APPROVED_DATUM',a['advisories'])
        self.assertTrue(all(r['j']==r['i']+1 for r in a['edges']))
        self.assertEqual(a['reason'],'LAYOUT_ONLY')

    def test_geometric_baseline(self):
        a=self.accepted([-10,0,20])
        self.assertEqual((a['mode'],a['datum_basis']),('baseline','candidate'))
        self.assertTrue(all(v['i']==0 for v in a['edges']))
        self.assertEqual(a['missing_tolerances'],2)
        self.assertEqual(a['tolerance_stacks'],[])

    def test_geometry_hybrid(self):
        q=self.accepted([10,40,43,70,100])
        self.assertEqual(q['mode'],'hybrid')
        self.assertIn(edge(1,2,3,role='chain'),q['edges'])

    def test_interior_datum(self):
        q=self.accepted([-10,0,40,70],dict(evidence=S,datum_mm=0))
        self.assertEqual(q['datum'],1)
        self.assertTrue(all(1 in (e['i'],e['j']) for e in q['edges']))

    def test_station_absent(self):
        self.hold([20,50,90],dict(evidence=S,datum_mm=0),'MISSING_DATUM_STATION')
        self.hold([20,50,90],dict(evidence=S,datum=0,datum_mm=50),'DATUM_CONFLICT')
        with self.assertRaisesRegex(ValueError,'DATUM'):
            check([20,50,90],[edge(0,1,30),edge(0,2,70)],dict(evidence=S,datum_mm=0))

    def test_direct_priority(self):
        q=self.accepted([0,10,20,30],dict(mode='baseline',datum=0,functional=[[1,3]],evidence=S))
        self.assertIn(edge(1,3,20,role='functional'),q['edges'])
        self.assertEqual(q['mode'],'hybrid')
        self.assertIn('LAYOUT_ADAPTED',q['advisories'])

    def test_translation_and_readback_reordering(self):
        p=dict(datum=2,mode='baseline',evidence=S)
        a=self.accepted([-140,-110,-20,0],p)
        b=self.accepted([0,30,120,140],p)
        self.assertEqual(a['edges'],b['edges'])
        check([0,30,120,140],list(reversed(b['edges'])),p)

    def test_missing_evidence(self):
        for p in [dict(datum=0),dict(functional=[[0,2]]),dict(evidence=' ',references=[[0,2]]),
                  dict(tolerances=[t(0,1,.1,0)])]:
            self.hold([0,10,20],p,'MISSING_EVIDENCE')

    def test_conflicting_cycle(self):
        self.hold([0,10,30],dict(evidence=S,functional=[[0,1],[1,2],[0,2]]),'FUNCTIONAL_LOOP')
        p=dict(evidence=S,tolerances=[t(0,1,.05,.05),t(1,2,.05,.05),t(0,2,.05,.05)])
        self.hold([0,10,30],p,'FUNCTIONAL_LOOP')

    def test_references_do_not_connect(self):
        self.hold([0,15,25],dict(evidence=S,references=[[0,2],[1,2]]),'UNCONNECTED_STATIONS')
        with self.assertRaisesRegex(ValueError,'UNREACHABLE'):
            check([0,15,25],[edge(0,1,15)],dict(evidence=S,references=[[1,2]]),[edge(1,2,10,role='reference')])

    def test_reference_is_extra_only(self):
        q=self.accepted([0,10,40],dict(evidence=S,mode='chain',references=[[0,2]]))
        self.assertEqual(q['references'],[edge(0,2,40,role='reference')])
        self.assertEqual(q['tolerance_stacks'][0]['status'],'UNSPECIFIED')
        self.assertIsNone(q['tolerance_stacks'][0]['minus'])

    def test_reference_conflicts(self):
        self.hold([0,10,30],dict(evidence=S,functional=[[0,2]],references=[[0,2]]),'DRIVING_REFERENCE_CONFLICT')
        self.hold([0,10,30],dict(evidence=S,tolerances=[t(0,2,.05,.05)],references=[[0,2]]),'DRIVING_REFERENCE_CONFLICT')

    def test_reserved_reference_bridge(self):
        p=dict(evidence=S,datum=0,references=[[0,3],[2,3]])
        q=self.accepted([0,10,20,35],p)
        self.assertIn(edge(1,3,25,role='bridge'),q['edges'])

    def test_reverse_asymmetry(self):
        q=self.hold([0,20,50],stack(.05,.15),'LIMIT_EXCEEDED')
        r=q['tolerance_stacks'][0]
        self.assertEqual((r['mm'],r['minus'],r['plus']),(30,.12,.05))
        self.assertEqual(r['path'],[[0,1,-1],[0,2,1]])
        good=self.accepted([0,20,50],stack())
        with self.assertRaisesRegex(ValueError,'LIMIT_EXCEEDED'):
            check([0,20,50],good['edges'],stack(.05,.15),good['references'])

    def test_exact_boundary(self):
        good=self.accepted([0,20,50],stack())
        self.assertEqual(good['tolerance_stacks'][0]['status'],'WITHIN_LIMIT')
        self.hold([0,20,50],stack(.119,.05),'LIMIT_EXCEEDED')
        self.hold([0,20,50],stack(.12,.049),'LIMIT_EXCEEDED')

    def test_mirror(self):
        q=self.accepted([0,20,50],stack())
        mirror=dict(datum_mm=50,evidence=S,tolerances=[t(1,2,0,.1),t(0,2,.02,.05)],
                    references=[[0,1]],limits=[t(0,1,.12,.05)])
        m=self.accepted([0,30,50],mirror)
        self.assertEqual(m['datum'],2)
        for field in ['minus','plus','mm']:
            self.assertEqual(q['tolerance_stacks'][0][field],m['tolerance_stacks'][0][field])

    def test_zero_tolerance_is_explicit(self):
        q=self.accepted([0,20,50],dict(evidence=S,tolerances=[t(0,1,0,0),t(1,2,0,.1)],
                                      limits=[t(0,2,0,.1)]))
        self.assertEqual(q['missing_tolerances'],0)
        self.assertIn('ZERO_BAND_REQUIRES_REVIEW',q['advisories'])
        self.assertEqual(q['tolerance_stacks'][0]['minus'],0)

    def test_partial_limits(self):
        p=stack();p['tolerances'].pop()
        q=self.hold([0,20,50],p,'MISSING_TOLERANCE')
        self.assertEqual(q['tolerance_stacks'][0]['missing'],[[0,2]])

    def test_signed_path_zero_or_negative(self):
        self.hold([0,1,2],dict(evidence=S,tolerances=[t(0,1,1,0)]),'NONPOSITIVE_DRIVING_SPAN')
        q=propose([0,10,11],dict(evidence=S,tolerances=[t(0,1,0,1.5),t(0,2,.01,0)],
                                 limits=[t(1,2,2,2)]))
        self.assertEqual(q['status'],'HOLD')

    def test_unreachable_and_closed(self):
        forged=[edge(0,1,10),edge(1,2,10),edge(0,2,20)]
        with self.assertRaisesRegex(ValueError,'UNREACHABLE_STATION_AND_CLOSED_CHAIN'):
            check([0,10,20,35],forged)
        with self.assertRaisesRegex(ValueError,'CLOSED_CHAIN'):
            check([0,10,20],forged)

    def test_same_length_wrong_datum(self):
        with self.assertRaisesRegex(ValueError,'WRONG_DATUM'):
            check([0,10,20],[edge(0,1,10),edge(1,2,10)],dict(datum=0,evidence=S))
        with self.assertRaisesRegex(ValueError,'DIRECT_SPAN_MISSING'):
            check([0,10,20],[edge(0,1,10),edge(1,2,10)],dict(functional=[[0,2]],evidence=S))

    def test_overrides_duplicates_and_missing_readback(self):
        for bad in [edge(0,2,21),edge(0,2,20,hidden=True),edge(0,2,20,override=True),
                    edge(0,1,10),edge(0,2,20,minus=0,plus=.05),edge(2,0,20)]:
            with self.assertRaises(ValueError):check([0,10,20],[edge(0,1,10),bad])

    def test_stack_forgery(self):
        p=stack();q=self.accepted([0,20,50],p)
        bad=copy.deepcopy(q);bad['tolerance_stacks'][0].update(minus=.02,plus=.15)
        with self.assertRaisesRegex(ValueError,'STACK_REPORT'):check_plan([0,20,50],bad,p)
        bad=copy.deepcopy(q);bad['edges'][0]['plus']=.01
        with self.assertRaisesRegex(ValueError,'TOLERANCE_CHANGED'):check_plan([0,20,50],bad,p)

    def test_near_zero_transformed_station(self):
        v=[-1.,-7.105427357601002e-15,5,6,8.5]
        q=self.accepted(v)
        self.assertEqual(len(q['edges']),4)

    def test_provenance_and_derived_limit_forgery(self):
        x=[0,20,50];p=stack()
        good=self.accepted(x,p)
        for key,value in [('evidence','other rev'),('station_count',5),('datum_basis','candidate')]:
            with self.assertRaises(ValueError):check_plan(x,dict(good,**{key:value}),p)
        good['tolerance_stacks'][0]['limit_minus']=.2
        with self.assertRaisesRegex(ValueError,'LIMIT_CHANGED'):check_plan(x,good,p)

    def test_invalid_inputs(self):
        for x in [[],[5],[0,0],[2,1],[False,2],['5',20],[0,float('inf')],[0,float('nan')]]:
            self.assertEqual(propose(x)['status'],'HOLD')
        for p in [dict(evidence=S,functional=[[2,1]]),dict(unknown=7),dict(mode='free'),
                  dict(evidence=S,tolerances=[t(0,1,-.03,0)]),dict(datum=True),
                  dict(evidence=S,functional=[[0,2],[0,2]]),dict(datum=4,evidence=S)]:
            self.assertEqual(propose([0,20,50],p)['status'],'HOLD')

    def test_brute_force_tolerance_corners(self):
        rng=random.Random(161)
        for n in range(3,8):
            for _ in range(10):
                x=list(range(0,n*10,10));links=[(rng.randrange(j),j) for j in range(1,n)]
                tolerances=[t(i,j,rng.randrange(100)/1000,rng.randrange(100)/1000) for i,j in links]
                spans=[p for p in itertools.combinations(range(n),2) if p not in links]
                extrema={p:[] for p in spans}
                # Exhaust every assigned interval corner. Tree built in increasing child order.
                for choices in itertools.product((0,1),repeat=len(links)):
                    data=[0]
                    for item,plus in zip(tolerances,choices):
                        adjustment=round(1000*(item['plus'] if plus else -item['minus']))
                        data.append(data[item['i']]+adjustment)
                    for i,j in spans:extrema[i,j].append(data[j]-data[i])
                expected={k:(-min(row)/1000,max(row)/1000) for k,row in extrema.items()}
                p=dict(evidence=S,tolerances=tolerances,limits=[t(i,j,*v) for (i,j),v in expected.items()])
                a=self.accepted(x,p)
                self.assertEqual({(r['i'],r['j']):(r['minus'],r['plus']) for r in a['tolerance_stacks']},expected)

if __name__=='__main__':unittest.main()
