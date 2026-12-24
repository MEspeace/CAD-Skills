"""Offline tests use locally constructed geometry. No AutoCAD or external files needed."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import ezdxf
import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder,BRepPrimAPI_MakeSphere
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs,STEPControl_Writer
from OCP.gp import gp_Ax2,gp_Dir,gp_Pnt

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
import size157 as layout
import sizecheck157 as accept
import surface157 as surface
from draft_check import check_page

def export(path,body):
    w=STEPControl_Writer()
    if w.Transfer(body,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(path))!=IFSelect_RetDone:
        raise ValueError('Could not write the local STEP fixture')
    return path

def fixture(partial=False):
    body=BRepPrimAPI_MakeBox(gp_Pnt(10,20,30),100,80,50).Shape()
    for pt,n,d,h in [((40,40,28),(0,0,1),8,56),((40,40,28),(0,0,1),14,8),
                     ((80,40,28),(0,0,1),8,56),((80,40,28),(0,0,1),14,8),
                     ((9,75,65),(1,0,0),10,106),((95,19,49),(0,1,0),8,83)]:
        hole=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*pt),gp_Dir(*n)),d/2,h).Shape()
        body=BRepAlgoAPI_Cut(body,hole).Shape()
    if partial:
        notch=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(10,32,29),gp_Dir(0,0,1)),4,53).Shape()
        body=BRepAlgoAPI_Cut(body,notch).Shape()
    return body

class Dimensions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work=tempfile.TemporaryDirectory();cls.addClassCleanup(work.cleanup)
        cls.base=Path(work.name)
        cls.path=export(cls.base/'three.step',fixture())
        cls.misc=export(cls.base/'trim.step',fixture(True))
        cls.ball=export(cls.base/'ball.step',BRepPrimAPI_MakeSphere(gp_Pnt(8,25,33),6.).Shape())
        cls.info=layout._extract(cls.path)

    def test_datum_and_planes(self):
        self.assertTrue(np.allclose(self.info['origin_mm'],[10,20,30]))
        self.assertTrue(np.allclose(self.info['overall_mm'],[100,80,50]))
        self.assertEqual([r['offset_mm'] for r in self.info['planes'][2]],[0.,6.,50.])
        self.assertEqual([r['delta_mm'] for r in self.info['planes'][2]],[0.,6.,44.])

    def test_multi_axis(self):
        groups=self.info['groups']
        self.assertEqual({g['axis'] for g in groups},{'X','Y','Z'})
        self.assertEqual(sum(g['qty'] for g in groups),6)
        recess=next(g for g in groups if g['dia_mm']==14.)
        self.assertEqual([v['uv_mm'] for v in recess['locations']],[[30.,20.],[70.,20.]])
        self.assertEqual((recess['from_mm'],recess['to_mm'],recess['span_mm']),(0.,6.,6.))

    def test_independent_area_inventory(self):
        spans,planes,cylinders,pending=accept._source(self.path)
        self.assertEqual(len(cylinders),6)
        self.assertTrue(np.allclose(spans,[100.,80.,50.]))
        self.assertEqual(pending,0)
        self.assertIn(('XI',(55.,35.,10.,0.,100.,100.)),[(a,tuple(np.round(b,4))) for a,b in cylinders])

    def test_partial_wall(self):
        ia=layout._extract(self.misc);_,_,cylinders,pending=accept._source(self.misc)
        self.assertTrue(ia['review_faces'])
        self.assertEqual(pending,len(ia['review_faces']))
        self.assertEqual(len(cylinders),6)

    def test_datum_chain_continuation(self):
        info=dict(self.info)
        info['planes']=[[dict(id='X'+str(i).zfill(2),offset_mm=i*5.,delta_mm=5. if i else 0.,faces=[1])
                         for i in range(21)],*info['planes'][1:]]
        plans=layout._levels(info,'CN-M','STATIONS',5)
        self.assertEqual([len(p.native['rows'])-2 for p in plans],[18,3])
        self.assertEqual(plans[1].native['rows'][2][0],'X18')

    def test_repeat_coverage(self):
        group=dict(id='YI01',locations=[{'uv_mm':[i,5.]} for i in range(41)])
        batches=list(layout._sets([group]))
        self.assertEqual([len(x) for x in batches],[18,18,5])
        self.assertEqual([int(p['uv_mm'][0]) for cells in batches for r,p in cells],list(range(41)))

    def test_inch_and_diameter(self):
        drawings,info=layout.pages(self.path,'US-M','SAMPLE',4)
        folder=self.base/'inch'
        p=drawings[1];proof=p.build(folder)
        checked=check_page(folder,proof,False)
        self.assertEqual(checked['dimensions'],8)
        self.assertEqual(sum(r['diameter'] for r in p.expected_dims),4)
        self.assertEqual(ezdxf.readfile(folder/'draft.dxf').units,1)
        values=p.native['rows'][2:]
        self.assertIn('0.55118',[r[4] for r in values])

    def test_table_separators(self):
        self.assertAlmostEqual(accept._numeric('0,127',1.,'DE-M'),.127)
        self.assertAlmostEqual(accept._numeric('0.125',25.4,'US-M'),3.175)
        for txt in ('1,25','1e1','nan','0.234567'):
            with self.assertRaises(ValueError):accept._numeric(txt,25.4,'US-M')

    def test_no_false_curvature(self):
        pages,info=surface.pages(self.path,'EN-M','PLATE')
        self.assertFalse(pages)
        self.assertEqual(info['faces'],0)
        self.assertEqual(surface.check(self.path,'EN-M',[])['shown'],0)
        with self.assertRaisesRegex(ValueError,'PAGE_COUNT'):surface.check(self.ball,'EN-M',[])

    def test_true_sphere(self):
        pages,data=surface.pages(self.ball,'DE-M','BALL',3)
        self.assertEqual(data['types'],{'Sphere':1})
        q=data['samples'][0]
        vec=np.asarray(q['point_mm'])-[8.,25.,33.]
        self.assertAlmostEqual(np.linalg.norm(vec),6.)
        self.assertTrue(np.allclose(vec/6,q['normal']))
        self.assertAlmostEqual(q['area_mm2'],4*math.pi*36.,places=5)
        out=self.base/'sph'
        p=pages[0].build(out)
        self.assertEqual(json.loads((out/'surface-points.json').read_text('utf8')),data)
        self.assertEqual(check_page(out,p,False)['dimensions'],0)

    def test_point_verification_precedes_display(self):
        _,data=surface.pages(self.ball,'EN-M','CHECK',2)
        data['samples'][0]['normal']=[0.,0.,1.]
        d=self.base/'bad-normal';d.mkdir()
        (d/'surface-points.json').write_text(json.dumps(data),'utf8')
        with self.assertRaisesRegex(ValueError,'POINT_OR_NORMAL'):surface.check(self.ball,'EN-M',[d])

    def test_surface_selection_spreads_types(self):
        candidates=[dict(global_face=i+1,solid=1+i%4,type=('Cone' if i<25 else 'Torus'),area_mm2=100.-i)
                    for i in range(27)]
        sample=surface._select(candidates)
        self.assertEqual(len(sample),17)
        self.assertEqual({p['type'] for p in sample},{'Cone','Torus'})
        self.assertEqual({p['solid'] for p in sample},{1,2,3,4})

if __name__=='__main__':unittest.main()
