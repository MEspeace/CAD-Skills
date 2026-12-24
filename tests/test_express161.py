"""Decision boundaries and hard stops. Native replay is separate."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from express161 import choose_view,pack,demand,paper,select
from plane161 import category
from draft_sheet import ratio
from numpy import array


def model(projection='first',profile='CN-M'):
    def rectangle(w,h):
        return dict(exact_box=[[0,0],[w,h]],hidden=[],
                    paths=[[[0,0],[w,0],[w,h],[0,h],[0,0]]])
    return dict(notes=[dict(projection=projection,axes='XZ')],source='synthetic',profile=profile,
                views=[rectangle(120,40),rectangle(120,15),rectangle(15,40)])


def register():
    return dict(origin_mm=[0,0,0],features=[dict(kind='chain',role='I',state='CLEAR',
        axis='Z',uv=[x,14],id='P'+str(i)) for i,x in enumerate([30,60,90])])


class Choice(unittest.TestCase):
    def test_simple_plate_needs_no_detail(self):
        out=select(model(),None)
        self.assertEqual((out['section'],out['zones']),(False,[]))

    def test_reader(self):
        self.assertEqual(choose_view(readable=False,explicit_note=True),'ORDINARY')
        self.assertEqual(choose_view(readable=False),'ENLARGED')
        self.assertEqual(choose_view(interior='local',supported=True,readable=False),'LOCAL_CUT_ENLARGED')
        self.assertEqual(choose_view(visible=False,explicit_note=True),'SECTION_REQUIRED')
        self.assertEqual(choose_view(interior='distributed'),'OFFSET_SECTION')

    def test_directions_are_not_zoom(self):
        self.assertEqual(choose_view(oblique=True),'AUXILIARY_REQUIRED')
        self.assertEqual(choose_view(missing_direction=True),'PARTIAL_REQUIRED')
        self.assertEqual(category(array([1.,0.,0.])),'PARTIAL FACE')
        self.assertEqual(category(array([.6,.8,0.])),'AUXILIARY FACE')
        for k in ('oblique','missing_direction'):
            with self.assertRaises(ValueError):select(model(),None,{k:True})

    def test_hidden_scope(self):
        m=model();v=m['views'][1]
        v['hidden']=[[[x,0],[x,15]] for x in (3,7,11,16,19,26)]
        self.assertEqual(demand(m,1)['interior'],'local')
        v['hidden']=[[[x,0],[x,15]] for x in range(1,120,6)]
        self.assertEqual(demand(m,1)['interior'],'distributed')
        before=demand(m,1)
        v['hidden']=[[[x,0],[x,.5],[x,9],[x,15]] for x in range(1,120,6)]
        self.assertEqual(demand(m,1),before)

    def test_first_third_and_scale(self):
        for method in ('first','third'):
            a=paper(model(method),True)['anchors']
            self.assertEqual(a[0][0],a[1][0]);self.assertEqual(a[0][1],a[2][1])
            self.assertEqual(a[1][1]<a[0][1],method=='first')
            self.assertEqual(a[2][0]<a[0][0],method=='first')
        self.assertEqual(ratio(round(1.4999999999999993,9)),'2:3')

    def test_explicit_pitch(self):
        p=pack(model(),register(),0,1,dict(at_mm=[0,30,60,90,120],policy={'mode':'chain'}))
        self.assertEqual(len(p['proposal']['edges']),4)
        self.assertTrue(all(e['mm']==30 for e in p['proposal']['edges']))

    def test_functional_not_overall_loop(self):
        p=pack(model(),register(),0,1,dict(at_mm=[0,30,90,120],
            policy=dict(datum=0,functional=[[1,2]],evidence='simulated')))
        self.assertEqual(len(p['proposal']['edges']),3)
        self.assertEqual([e['mm'] for e in p['proposal']['edges'] if e['role']=='functional'],[60])
        self.assertEqual(p['deferred_stations'],['P1'])

    def test_unknown_or_crowded_must_not_be_dropped(self):
        for loc in ([0,31,120],[0,30,60],[0,90,30,120]):
            with self.assertRaises(ValueError):
                pack(model(),register(),0,1,dict(at_mm=loc,policy={}))
        with self.assertRaisesRegex(ValueError,'MANDATORY'):
            pack(model(),register(),0,8,dict(at_mm=[0,30,120],policy={}))
        with self.assertRaisesRegex(ValueError,'LANES'):
            pack(model(),register(),0,1,dict(at_mm=[0,30,60,90,120],policy={'mode':'baseline'}))

    def test_no_unrequested_dimensions(self):
        g=register();g['features'][1]['axis']='Y'
        p=pack(model(),g,0,1)
        self.assertNotIn('P1',p['ids'])
        self.assertEqual(p['proposal']['datum_basis'],'candidate')

    def test_silent_options(self):
        for q in ([],False,{'x':None},{'pitch':2},{'detail_pitch_mm':True},{'detail_pitch_mm':0},{'section':'false'}):
            with self.assertRaises(ValueError):select(model(),None,q)


if __name__=='__main__':unittest.main()
