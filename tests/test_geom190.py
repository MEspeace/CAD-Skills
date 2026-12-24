"""Synthetic independent projections, including a symmetric registration trap."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import ezdxf
import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from geom190 import review, register

class Projection190(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.step=self.root/'fixture.step'
        self.dxf=self.root/'anonymous.dxf'
        self.angle=.4181
        self.holes=[(10.,10.,3.),(31.,6.,1.5),(25.,19.,2.)]

    def model(self):
        b=BRepPrimAPI_MakeBox(40.,30.,10.).Shape()
        for x,y,r in self.holes:
            tool=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,-1.),gp_Dir(0.,0.,1.)),r,12.).Shape()
            b=BRepAlgoAPI_Cut(b,tool).Shape()
        writer=STEPControl_Writer()
        self.assertEqual(writer.Transfer(b,STEPControl_AsIs),IFSelect_RetDone)
        self.assertEqual(writer.Write(str(self.step)),IFSelect_RetDone)

    def sheet(self,*,gap=0.,extra=False,off=False,dx=0.,inch=False,duplicate=False,clipped=False):
        d=ezdxf.new('R2013')
        d.units=1 if inch else 4
        f=25.4 if inch else 1.
        layer='export-A9837'
        d.layers.add(layer)
        if off:d.layers.get(layer).off()
        space=d.modelspace()
        theta=self.angle
        c,s=np.cos(theta),np.sin(theta)
        rot=np.array([[c,-s],[s,c]])
        origin=np.array([91.,-125.])
        scale=1.735
        def pt(xy):return (rot@np.asarray(xy)*scale+origin)/f
        def stroke(a,b):
            space.add_line(pt(a),pt(b),dxfattribs={'layer':layer})
        stroke([20,0],[0,0])
        stroke([20+gap,0],[40,0])
        stroke([40,0],[40,30])
        stroke([40,30],[0,30])
        if not clipped:stroke([0,30],[0,0])
        if extra:stroke([7,9],[30,12])
        if duplicate:stroke([17,0],[13,0])
        for x,y,r in self.holes:
            space.add_circle(pt([x+dx,y]),r*scale/f,dxfattribs={'layer':layer})
        d.saveas(self.dxf)
        return [dict(id='rotation',layer=layer,origin_mm=origin.tolist(),scale=scale,mm_per_unit=f,
                     frame=[[c,-s,0],[s,c,0],[0,0,1]])]

    def test_model_counts_and_bounds(self):
        self.model()
        t=review(self.step)
        self.assertEqual(t['scope'],'MODEL')
        self.assertFalse(t['approved'])
        self.assertEqual(t['counts']['faces'],9)
        self.assertEqual(len([x for x in t['rows'] if x['kind']=='edge']),t['counts']['edges'])
        self.assertEqual(sum(x['evidence'].get('role')=='internal_cylindrical_group' for x in t['rows']),3)
        json.dumps(t,allow_nan=False)

    def test_split_reverse_arcs_and_inches(self):
        self.model()
        for inch in [True,False]:
            t=review(self.step,self.dxf,self.sheet(inch=inch))
            self.assertEqual(t['status'],'REVIEW',[(i['reason'],i['id']) for i in t['rows'] if i['status']!='OK'])

    def test_faults(self):
        self.model()
        for options, expected in [({'gap':.147},'MISSING_VISIBLE'),({'extra':True},'EXTRA_VISIBLE'),
                ({'dx':.2},'MISSING_VISIBLE'),({'duplicate':True},'DUPLICATE'),
                ({'clipped':True},'MISSING_VISIBLE'),({'off':True},'NOT_PRINTABLE')]:
            report=review(self.step,self.dxf,self.sheet(**options))
            self.assertEqual(report['status'],'HOLD')
            self.assertIn(expected,{i['reason'] for i in report['rows']})
            if options.get('gap'):
                hits=[r for r in report['rows'] if r['reason']==expected]
                self.assertTrue(all(len(r['evidence']['bbox_native'])==4 for r in hits))

    def test_auto_unnamed_rotated_and_scaled(self):
        self.model()
        spec=self.sheet(inch=True)[0]
        result=register(self.step,self.dxf)
        self.assertEqual(result['status'],'REVIEW',result)
        view=result['views'][0]
        self.assertAlmostEqual(view['scale'],spec['scale'],places=4)
        np.testing.assert_allclose(view['origin_mm'],spec['origin_mm'],atol=.0001)
        np.testing.assert_allclose(view['frame'],spec['frame'],atol=.00001)
        self.assertTrue(view['fit']['unique'])
        self.assertFalse(result['approved'])

    def test_ambiguous_and_misaligned(self):
        self.holes=[]
        self.model()
        spec=self.sheet()
        self.assertEqual(review(self.step,self.dxf)['status'],'HOLD')
        for prop,value in [('mm_per_unit',25.4),('frame',np.diag([1,1,-1]).tolist()),('scale',0)]:
            bad=copy.deepcopy(spec);bad[0][prop]=value
            self.assertEqual(review(self.step,self.dxf,bad)['status'],'HOLD')
        self.assertEqual(review(self.step,self.dxf,spec+spec)['status'],'HOLD')

if __name__=='__main__':
    unittest.main()
