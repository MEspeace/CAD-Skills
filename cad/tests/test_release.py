"""1.4.1 regressions. No licensed files, CAD process, or network required."""
import os,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DRAW=ROOT/'cad-draw-2d'
sys.path[:0]=[str(DRAW/'scripts'),str(ROOT/'tools')]
import ezdxf,cad
from display import matches,native_dimensions
from layout14 import table
from review14_cli import pages
from inspect14 import sheet_entities
from native14 import read
from install_skills import install

class Display(unittest.TestCase):
    def test_rounding(self):
        self.assertTrue(matches(['190'],189.99800491,2))
        self.assertTrue(matches(['12.35'],12.345,2))
        self.assertFalse(matches(['12.34'],12.345,2))
        self.assertFalse(matches(['190.000'],190,2))
    def test_separators(self):
        self.assertTrue(matches(['1,25'],1.25,2,','))
        self.assertFalse(matches(['1,25'],1.25,2,'.'))
    def test_diameter_and_quantity(self):
        for t in ['6×%%c16','6×Ø16','6×⌀16']:
            self.assertTrue(matches([t],16,2,'.','6×',True))
        for t in ['6×16','5×%%c16','%%c16']:
            self.assertFalse(matches([t],16,2,'.','6×',True))
    def test_hidden_stacked_and_extra(self):
        for values in [[],[''],[' '],['90','0'],[r'\S90^99;'],['nan'],['9e1'],['90 mm'],['<90>'],['-90'],['90.01']]:
            self.assertFalse(matches(values,90,2))
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name)
    def sample(self):
        job=read(DRAW/'assets/part.json')
        job['entities']=[dict(id='size'+str(i),type='linear',p=[0.,i*30.],q=[v,i*30.],base=[0.,i*30.-9.],angle=0) for i,v in enumerate((150.25,90))]
        job['checks']=[];job['project']['decimals']=2;job['project']['cn']={'kind':'study'}
        file=self.dir/'test.dxf'
        cad.render(job,file);entities=sheet_entities(file,[])
        rows=[dict(id=entities['size'+str(i)].dxf.handle,measure=v,values=[str(v)],boxes=[[1,1,2,2]]) for i,v in enumerate([150.25,90])]
        return job,file,dict(dimensions=[150.25,90]),entities,rows
    def test_stale_display(self):
        _,_,ex,e,rows=self.sample()
        self.assertEqual(native_dimensions(ex,e,e,rows[::-1]),[])
        rows[0]['values']=['999.99']
        self.assertIn('DIM_TEXT:size0',native_dimensions(ex,e,e,rows))
    def test_swapped_measure_and_duplicated_handle(self):
        _,_,ex,e,rows=self.sample()
        rows[0]['measure'],rows[1]['measure']=rows[1]['measure'],rows[0]['measure']
        errors=native_dimensions(ex,e,e,rows)
        self.assertIn('DIM_VALUE:size0',errors);self.assertIn('DIM_VALUE:size1',errors)
        rows[1]['id']=rows[0]['id']
        self.assertIn('DIM_BINDING:size1',native_dimensions(ex,e,e,rows))
    def test_dxf_block(self):
        job,path,ex,e,rows=self.sample()
        self.assertFalse(cad.audit(job,path)['issues'])
        doc=ezdxf.readfile(path)
        first=doc.modelspace().query('DIMENSION')[0]
        first.get_geometry_block().query('MTEXT')[0].dxf.text='999.99'
        changed=self.dir/'bad.dxf';doc.saveas(changed)
        self.assertIn('DIM_TEXT:size0',cad.audit(job,changed)['issues'])
    def test_override_scale(self):
        job,path,ex,e,rows=self.sample()
        style=e['size1'].override();style['dimlfac']=2.;style.commit()
        self.assertIn('DISPLAY_STYLE:size1',native_dimensions(ex,e,e,rows))

class Bill(unittest.TestCase):
    def make(self,n=2):
        return dict(bom_basis='test',bom=[dict(item=str(i),part='Bearing',qty=1,level=min(i,2),description='') for i in range(1,n+1)])
    def test_separate_configs(self):
        s=self.make();s['bom'][0]['configuration']='Default';s['bom'][1]['configuration']='Rev-B'
        rows,widths=table(s,[])
        self.assertEqual([r[3] for r in rows[2:]],['Default','Rev-B'])
        self.assertEqual(rows[1][3],'CONFIG')
        self.assertEqual(sum(widths),253)
    def test_late_config(self):
        s=self.make(38);s['bom'][-1]['configuration']='Rev-B'
        a,b=pages(s);t1,t2=[table(t,[])[0] for t in (a,b)]
        self.assertEqual(t1[1],t2[1]);self.assertEqual(t2[-1][3],'Rev-B')
        self.assertEqual(t1[-1][0],'19');self.assertEqual(t2[2][0],'20')
    def test_bad_hierarchy(self):
        for i,v in [(0,2),(1,3),(1,0)]:
            s=self.make();s['bom'][i]['level']=v
            with self.assertRaises(ValueError):pages(s)
    def test_duplicate_across_pages(self):
        s=self.make(20);s['bom'][-1]['item']='1'
        with self.assertRaises(ValueError):pages(s)
    def test_config_width_and_literal(self):
        for v in ['A'*170,r'\P','%<X>']:
            s=self.make();s['bom'][1]['configuration']=v
            with self.assertRaises(ValueError):table(s,[])
    def test_flat_config(self):
        r=dict(item='1',part='P / Q',configuration='Rev-B',qty=1)
        rows,_=table(dict(bom_basis='test',bom=[r]),[])
        self.assertEqual(rows[-1],['1','P / Q','Rev-B','1'])

class Portability(unittest.TestCase):
    def test_temp_unicode(self):
        with tempfile.TemporaryDirectory() as root:
            run=Path(root)/'绘图 review'
            log=subprocess.run([sys.executable,'-B',str(DRAW/'scripts/cad.py'),str(DRAW/'assets/part.json'),'--out',str(run)],capture_output=True,env={**os.environ,'PYTHONUTF8':'1'})
            self.assertEqual(log.returncode,0,log.stderr)
            self.assertEqual(read(run/'audit.json')['status'],'ROUNDTRIP_OK')
    def test_install_preserves_existing(self):
        with tempfile.TemporaryDirectory() as root:
            for host,name in [('claude','.claude'),('codex','.agents')]:
                install(host,Path(root),'both')
                dest=Path(root)/name/'skills/cad-draw-2d'
                self.assertTrue((dest/'SKILL.md').is_file())
                self.assertFalse(list(dest.rglob('*.dll')))
                with self.assertRaises(FileExistsError):install(host,Path(root),'both')
if __name__=='__main__':unittest.main(verbosity=2)
