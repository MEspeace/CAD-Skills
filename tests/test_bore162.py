"""Native drawing decisions and independent evidence checks, no AutoCAD required."""
from pathlib import Path
import unittest,sys,copy
import numpy as np
import ezdxf
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import bore162 as b,borecheck162 as test


def m():
    return dict(notes=[dict(axes='XZ')],profile='CN-M',views=[dict(exact_box=[[0,0],[140,90]])]*3)


def bore(name,axis='Z',u=20.,v=30.,role='I'):
    return dict(id=name,kind='chain',role=role,axis=axis,uv=[u,v],
                segments=[dict(start=0.,end=10.,dia=5.),dict(start=10.,end=15.,dia=9.)])


def sample():
    A=('Z','X',-6.);B=('Z','Y',11.)
    cat=dict(inherited={B:'B'},identities={'M01-1'},expected={A,B},count=1,prior=[dict(id='M01',axis='X',key=A)])
    row=dict(page='01',locations=[dict(key=A,page='01')],centres=[dict(tag='01')],stages=[dict(stage='M01-1')],
             links=[(A,'01'),(B,'B')],spans=[dict(id='a',view='FRONT',body='part',feature='row-Z',axis='X',a=-10.,b=-6.,
                mm=4.,stage='nominal',role='location',page=1)])
    return cat,row


class MultiAxis(unittest.TestCase):
    def test_projection(self):
        for xyz in ('XY','YX','YZ','ZX','ZY','XZ'):
            matrix=m();matrix['notes'][0]['axes']=xyz
            planes=b.planes(matrix)
            self.assertEqual(set(b.direction(w)[1] for a,v,w in planes),set('XYZ'))
            # Screen handedness of an existing right-view projection is preserved.
            self.assertTrue(np.allclose(planes[0][0],planes[1][0]))
            self.assertTrue(np.allclose(planes[0][1],planes[2][1]))

    def test_steps_one_origin_many_stages(self):
        data={'features':[bore('M01'),bore('M02',role='O'),bore('M03',axis='X')],'origin_mm':[-22,0,7]}
        groups=b.groups(m(),data)
        self.assertEqual([(x['axis'],len(x['rows'])) for x in groups],[('X',2),('Z',2)])
        self.assertEqual(groups[1]['xyz'],[-2,30,7])

    def test_round_for_display_only(self):
        key=lambda y:b.station_key('Y',[1,0,0],[y,0,0])
        self.assertNotEqual(key(3.0008),key(3.0011))
        self.assertEqual(key(-5),b.station_key('Y',[-1,0,0],[-5,12,0]))
        self.assertNotEqual(key(-5),b.station_key('Z',[1,0,0],[-5,12,0]))

    def test_no_false_bore(self):
        with self.assertRaisesRegex(ValueError,'NO_SUPPORTED'):
            b.groups(m(),dict(features=[bore('A',role='O')],origin_mm=[0,0,0]))

    def test_station_limit(self):
        group=[dict(axis='X',rows=[2]*11)]
        with self.assertRaisesRegex(ValueError,'STACK'):list(b.split(group))

    def test_close_neighbours_go_to_different_sheets(self):
        items=[dict(axis='Z',view=0,xyz=[x,0,0],rows=[1]) for x in (0,1,46,47,80,81)]
        sheets=list(b.spaced(m(),items))
        self.assertEqual(len(sheets),2)
        self.assertTrue(all(np.diff([r['xyz'][0] for r in page]).min()>=5 for page in sheets))

    def test_base_slot_and_exactly_one_drawing(self):
        cat,row=sample()
        result=test.coverage(cat,[row]);self.assertEqual(result['previous'][0]['owner'],'01')
        self.assertEqual(result['inherited'],1);self.assertEqual(result['new'],1)

    def test_missing_and_duplicate(self):
        cat,row=sample();r=copy.deepcopy(row)
        r['locations']=[]
        with self.assertRaisesRegex(ValueError,'MISSING_LOCATION'):test.coverage(cat,[r])
        r['locations']=2*row['locations']
        with self.assertRaisesRegex(ValueError,'DUPLICATE_LOCATION'):test.coverage(cat,[r])

    def test_floating_ref(self):
        cat,row=sample();row['links'][0]=(row['links'][0][0],'02')
        with self.assertRaisesRegex(ValueError,'WRONG_SHEET'):test.coverage(cat,[row])

    def test_dropped_diameter(self):
        cat,row=sample();row['stages']=[]
        with self.assertRaisesRegex(ValueError,'INCOMPLETE'):test.coverage(cat,[row])

    def test_crossing_other_dimension_block(self):
        d=ezdxf.new('R2010',setup=True);msp=d.modelspace()
        native=msp.add_linear_dim(base=(5,5),p1=(0,0),p2=(10,0),angle=0);native.render()
        near=[dict(kind='DIM',id='OTHER',boxes=[[1,4.99,2,5.01]],box=[1,4.99,2,5.01])]
        with self.assertRaisesRegex(ValueError,'DIMENSION_STROKE'):test.dimension_clearance(d,near)
        near[0]['id']=native.dimension.dxf.handle;test.dimension_clearance(d,near)

    def test_crossing_175_5(self):
        class P:
            s=4.
            def number(self,v):return str(round(v,1))
        q=dict(exact_box=[[0,0],[358.5,339.5]],origin=np.zeros(2))
        pts=[np.array([349,y]) for y in (175.5,75.5,275.5)]
        old=[(175.5,0,1),(264.,1,1),(275.5,2,1)]
        ans=b.lanes(P(),q,pts,1,old)
        self.assertNotEqual(ans,[(0,1,0),(1,1,1),(2,-1,0)])
        self.assertEqual(sorted(x[0] for x in ans),[0,1,2])


if __name__=='__main__':unittest.main()
