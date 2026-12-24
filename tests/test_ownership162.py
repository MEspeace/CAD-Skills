"""Cross-view ownership regression. No drawing backend required."""
from pathlib import Path
import copy,itertools,math,random,sys,unittest
from decimal import Decimal

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from ownership162 import plan,check

def dim(**parts):
    row=dict(id='main',page=1,view='TOP',body='occ-1',feature='slot-1',role='linear',
             axis='X',a=10,b=50,mm=40,stage='finish',revision='R4')
    row.update(parts)
    return row

def extra(**parts):
    return dict(dim(id='other',page=2,view='SIDE'),**parts)

class Ownership(unittest.TestCase):
    def hold(self,rows,tag):
        p=plan(rows)
        self.assertEqual((p['status'],p['reason']),('HOLD',tag),p)
        self.assertFalse(p['keep'] or p['suppress'] or p['references'] or p['approved'])
        with self.assertRaises(ValueError):check(rows)

    def verified(self,rows):
        original=copy.deepcopy(rows);p=plan(rows)
        self.assertEqual(p['status'],'REVIEW',p)
        self.assertFalse(p['approved'])
        printed=[r for r in rows if r['id'] in p['keep']+p['references']]
        audit=check(printed,rows)
        self.assertEqual(audit['dimensions'],len(printed))
        self.assertTrue(audit['compared_to_expected'])
        self.assertEqual(rows,original)
        return p

    def test_independent_identity(self):
        options=[dict(feature='slot-2'),dict(body='occ-2'),dict(a=-50,b=-10),dict(stage='rough'),
                 dict(axis='Y'),dict(role='inspection')]
        for change in options:
            p=self.verified([dim(),extra(**change)])
            self.assertFalse(p['suppress'])

    def test_sheet_view_and_raw_duplicates(self):
        for change in [dict(view='TOP'),dict(page=1),dict(page=1,view='TOP'),{}]:
            rows=[dim(),extra(priority=1,**change)]
            self.assertEqual(self.verified(rows)['owners'],{'other':'main'})
            with self.assertRaisesRegex(ValueError,'DUPLICATE_DRIVING'):check(rows)

    def test_ranking_is_deterministic(self):
        r=[dim(page=10),extra(),extra(id='special',page='AA',priority=-1)]
        for order in itertools.permutations(r):
            self.assertEqual(self.verified(order)['keep'],['special'])
        self.assertEqual(self.verified(r[:2])['keep'],['other'])

    def test_signed_axis_and_feature_order(self):
        p=dim(faces=['f1','f2'],anchors=[[10,0,7],[50,0,7]])
        q=extra(axis=[-1,0,0],a=-50,b=-10,faces=['f2','f1'],anchors=[[50,0,7],[10,0,7]])
        self.assertEqual(self.verified([p,q])['owners'],{'other':'main'})
        self.hold([p,dict(q,faces=['f1','f2'])],'FACE_CONFLICT')
        self.hold([p,dict(q,anchors=[[50,2,7],[10,2,7]])],'ANCHOR_CONFLICT')
        self.hold([p,dict(q,anchors=[[50.1,0,7],[10,0,7]])],'ANCHOR_PROJECTION')

    def test_mirror_with_stable_faces(self):
        p=dim(faces=['a','b'])
        self.hold([p,extra(axis='-X',faces=['a','b'])],'AMBIGUOUS_COINCIDENCE')

    def test_close_to_coordinate_plane(self):
        p=dim(axis=[1e-12,1,0]);q=extra(axis=[-1e-12,1,0])
        self.assertEqual(self.verified([p,q])['keep'],['main'])

    def test_nontransitive_close_pairs_all_orders(self):
        rows=[dim(),extra(b=50.0000008,mm=40.0000008),extra(id='t',b=50.0000016,mm=40.0000016)]
        for order in itertools.permutations(rows):self.hold(order,'AMBIGUOUS_COINCIDENCE')

    def test_independent_length_check(self):
        self.hold([dim(),extra(a=9.9999992,b=50.0000008,mm=40.0000016)],'VALUE_CONFLICT')

    def test_asymmetric_deviations(self):
        a=dim(minus=.3,plus=.1);b=extra(axis='-X',a=-50,b=-10,minus=.3,plus=.1)
        self.assertEqual(self.verified([a,b])['keep'],['main'])
        self.hold([a,dict(b,minus=.1,plus=.3)],'TOLERANCE_CONFLICT')

    def test_signed_interval(self):
        a=dim(lower=.025,upper=.050);b=extra(minus=.025,plus=.05)
        self.hold([a,b],'TOLERANCE_CONFLICT')
        self.assertEqual(self.verified([dict(a,lower=-.025),b])['suppress'],['other'])
        self.hold([dim(lower=Decimal('0.02500000000000001'),upper=.05),
                   extra(lower=.025,upper=.05)],'TOLERANCE_CONFLICT')

    def test_equal_limits_changed_nominal(self):
        self.hold([dim(faces=['a','b'],minus=0,plus=.1),
                   extra(faces=['a','b'],minus=.05,plus=.05,b=50.05,mm=40.05)],'AMBIGUOUS_COINCIDENCE')

    def test_unknown_is_not_zero(self):
        self.hold([dim(),extra(minus=0,plus=0)],'TOLERANCE_CONFLICT')
        self.hold([dim(minus=.1)],'PARTIAL_TOLERANCE')
        self.hold([dim(lower=.1,upper=.01)],'TOLERANCE')
        self.hold([dim(lower=-.1,upper=.1,minus=.1,plus=.1)],'MIXED_TOLERANCE')

    def test_protect_attachments(self):
        self.hold([dim(qualifier='4xH7'),extra(qualifier='H7')],'QUALIFIER_CONFLICT')
        self.hold([dim(),extra(qualifier='4x')],'QUALIFIER_CONFLICT')

    def test_reference_separate(self):
        rows=[dim(),extra(reference=True)]
        p=self.verified(rows)
        self.assertEqual((p['keep'],p['references']),(['main'],['other']))
        with self.assertRaisesRegex(ValueError,'COUNT'):check(rows[1:],rows)
        with self.assertRaisesRegex(ValueError,'COUNT'):check(rows[:1],rows)
        self.assertEqual(self.verified(rows[1:])['reference_only'],['other'])

    def test_reference_conflict(self):
        self.hold([dim(),extra(reference=True,view='TOP',page=1)],'SAME_VIEW_REFERENCE')
        self.hold([extra(reference=True),extra(reference=True,id='another')],'DUPLICATE_REFERENCE')
        self.hold([extra(reference=True,minus=.1,plus=.2)],'REFERENCE_TOLERANCE')

    def test_input_validity(self):
        self.hold([],'EMPTY_REGISTER')
        for row,tag in [(dim(axis=[0,2,0]),'UNIT_AXIS'),(dim(override=True),'HIDDEN_OR_OVERRIDDEN'),
                        (dim(hidden=True),'HIDDEN_OR_OVERRIDDEN'),(dim(detached=True),'DETACHED'),
                        (dim(references=True),'UNKNOWN_FIELD'),(dim(mm=True),'VALUE'),
                        (dim(a=math.inf),'ENDPOINT'),(dim(b=50.2),'LENGTH_MISMATCH'),
                        (dim(mm=40/25.4),'LENGTH_MISMATCH'),(dim(stage=''),'STAGE')]:
            self.hold([row],tag)

    def test_mixed_revisions_and_duplicate_ids(self):
        self.hold([dim(),extra(revision='R3')],'MIXED_REVISIONS')
        self.hold([dim(),extra(id='main')],'REPEATED_ID')
        p=dim();p.pop('revision')
        self.hold([p,extra()],'MIXED_REVISIONS')
        self.assertTrue(check([p])['independent'])

    def test_missing_owner_and_misplaced_label(self):
        rows=[dim(),extra()]
        check([dim(id='reassigned')],rows)
        with self.assertRaisesRegex(ValueError,'OWNER_MISSING'):check([extra()],rows)
        for key,value in [('view','SIDE'),('feature','slot-2'),('revision','R5'),('stage','rough')]:
            with self.assertRaisesRegex(ValueError,'OWNER_MISSING'):check([dim(**{key:value})],rows)

    def test_seeded_owner_challenges(self):
        rng=random.Random(162)
        for trial in range(72):
            a=rng.randint(-100,100);b=a+rng.randint(1,70)
            rows=[]
            for i in range(1,7):
                reverse=rng.choice([True,False]);u,v=(a,b) if not reverse else (-b,-a)
                if rng.choice([True,False]):u,v=v,u
                rows.append(dim(id=str(i),page=i,a=u,b=v,mm=b-a,axis='-Z' if reverse else 'Z',priority=rng.randrange(3)))
            winner=min(rows,key=lambda t:(t['priority'],t['page']))['id']
            rng.shuffle(rows)
            self.assertEqual(self.verified(rows)['keep'],[winner])

if __name__=='__main__':unittest.main()
