"""Bilingual card parity and portable drawing tests for seven regions in two disciplines."""
import json,re,sys,tempfile,unittest,copy
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P,D=ROOT/'cad-plan-2d',ROOT/'cad-draw-2d'
sys.path[:0]=[str(D/'scripts'),str(ROOT/'examples')]
from regional import REGIONS,create,run
import cad,ezdxf
from display import matches,block_texts
from project import inspect
R=D/'references'
CARDS=json.loads((R/'profiles.json').read_text('utf8'))

def numbers(text):
    clean=re.sub(r'https://[^\s)]+','',text).replace('2D','二维')
    return Counter(re.findall(r'\d+(?:\.\d+)*',clean))
def urls(text):
    return re.findall(r'https://[^\s)]+',text)

class Regional(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(set(CARDS),{r+'-'+disc for r in REGIONS for disc in 'MA'})
        for k,v in CARDS.items():
            for path in ['reference','reference_en']:
                f=R/v[path]
                self.assertEqual(f.stem,k)
                self.assertEqual(f.read_bytes(),(P/'references'/v[path]).read_bytes())
                self.assertIn(k,f.read_text('utf8').splitlines()[0])
            self.assertNotEqual(v['reference'],v['reference_en'])
    def test_bilingual_evidence(self):
        for k,v in CARDS.items():
            a,b=[(R/v[field]).read_text('utf8') for field in ('reference','reference_en')]
            with self.subTest(code=k):
                self.assertEqual(urls(a),urls(b))
                self.assertEqual(numbers(a),numbers(b))
                self.assertEqual(len(re.findall(r'^## ',a,re.M)),len(re.findall(r'^## ',b,re.M)))
                self.assertIn('../'+v['reference'],b)
                self.assertIn('../'+v['reference_en'],a)
                if k!='CN-M':
                    for std in v['standards']:self.assertIn(std,b)
                    for field in v['fields']:self.assertIn(field,b)
    def test_chinese_mechanical_annexes(self):
        for name in ['cn-views','cn-input','cn-features']:
            a,b=[(R/(name+ext)).read_text('utf8') for ext in ('.md','.en.md')]
            self.assertEqual(numbers(a),numbers(b))
            self.assertEqual(Counter(re.findall(r'CN_[A-Z_]+',a)),Counter(re.findall(r'CN_[A-Z_]+',b)))
            self.assertEqual(sum(s.startswith('|') for s in a.splitlines()),sum(s.startswith('|') for s in b.splitlines()))
    def test_release_holds(self):
        for code,spec in CARDS.items():
            hold=code in ['DE-A','EN-A','UK-A']
            self.assertEqual(bool(spec['hold']),hold)
            self.assertEqual(bool(spec['hold_en']),hold)
            self.assertEqual('**Hold for formal issue.**' in (R/spec['reference_en']).read_text('utf8'),hold)
            for lang in ('zh','en'):
                job=create(CARDS,code,lang)
                pre=inspect(job['project'],job)
                self.assertEqual(pre['errors'],[])
                self.assertEqual(pre['status'],'REVIEW' if hold else 'PRECHECK_ONLY')
                self.assertFalse(pre['certified'])
    def test_bilingual_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for k in CARDS:
                pages=[]
                for lang in ['zh','en']:
                    out=Path(tmp)/k/lang
                    result=run(D,k,lang,out)
                    self.assertEqual(result['dxf']['issues'],[])
                    self.assertTrue(all(t['passed'] for t in result['dxf']['checks']))
                    self.assertEqual(result['output'],'in' if k.startswith('US-') else 'mm')
                    job=json.loads((out/'job.json').read_text('utf8'))
                    pages.append([e for e in job['entities'] if e['type']!='text'])
                self.assertEqual(*pages)
    def test_active_style_only(self):
        for mark in ('.',','):
            self.assertTrue(matches([mark+'75'],.75,4,mark,suppress_leading=True))
            self.assertFalse(matches([mark+'75'],.75,4,mark))
            self.assertFalse(matches([mark+'75'],.075,4,mark,suppress_leading=True))
            self.assertFalse(matches([mark],0,4,mark,suppress_leading=True))
            self.assertFalse(matches(['75'],.75,4,mark,suppress_leading=True))
    def test_missing_diameter_and_inch_shift(self):
        job=create(CARDS,'US-M','en')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'original.dxf';cad.render(job,f)
            doc=ezdxf.readfile(f)
            dims={o.get_xdata('CAD2D')[0].value:o for o in doc.modelspace().query('DIMENSION')}
            self.assertAlmostEqual(dims['flange'].get_measurement()*25.4,19.05)
            self.assertAlmostEqual(dims['outside'].get_measurement(),6)
            for name,bad in [('flange','19.05'),('outside','6')]:
                dims[name].get_geometry_block().query('MTEXT')[0].dxf.text=bad
            changed=f.with_name('bad.dxf');doc.saveas(changed)
            issues=cad.audit(job,changed)['issues']
            self.assertIn('DIM_TEXT:flange',issues)
            self.assertIn('DIM_TEXT:outside',issues)
    def test_visible_edges_against_half_solid(self):
        from section_check import check
        from regional import PARTS
        with tempfile.TemporaryDirectory() as folder:
            for i,region in enumerate(REGIONS):
                out=Path(folder)/region
                run(D,region+'-M','zh',out)
                centre=[125 if region in ('US','JP') else 306,155]
                self.assertTrue(check(out/'drawing.dxf',PARTS[i],centre)['passed'])
                doc=ezdxf.readfile(out/'drawing.dxf');space=doc.modelspace()
                rims=[o for o in space.query('LINE') if 'Rim_' in o.get_xdata('CAD2D')[0].value]
                self.assertEqual(len(rims),6)
                for e in rims:space.delete_entity(e)
                doc.saveas(out/'missing.dxf')
                result=check(out/'missing.dxf',PARTS[i],centre)
                self.assertFalse(result['passed'])
                self.assertEqual(result['missing_groups'],6)
                self.assertAlmostEqual(result['reference_mm']-result['drawn_mm'],2*PARTS[i][2]+4*PARTS[i][5],places=5)
    def test_individual_rims_and_unwanted_line(self):
        from section_check import check
        from regional import PARTS
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'bush'
            run(D,'CN-M','en',out)
            for name in ['boreRim_in','boreRim_out','upperRim_in','upperRim_out','lowerRim_in','lowerRim_out','extra']:
                doc=ezdxf.readfile(out/'drawing.dxf');space=doc.modelspace()
                if name=='extra':
                    space.add_line((300,140),(300,170),dxfattribs={'layer':'outline'})
                else:
                    edge=next(o for o in space.query('LINE') if o.get_xdata('CAD2D')[0].value==name)
                    space.delete_entity(edge)
                file=out/(name+'.dxf')
                doc.saveas(file)
                result=check(file,PARTS[0],[306,155])
                self.assertFalse(result['passed'])
                self.assertGreater(result['extra_mm' if name=='extra' else 'missing_mm'],10.)
    def test_self_consistent_missing_rims_still_block(self):
        # Delete the same edges from the job AND the plan checks. A round trip alone cannot detect this.
        job=create(CARDS,'CN-M','zh')
        job['entities']=[e for e in job['entities'] if 'Rim_' not in e['id']]
        job['checks']=[c for c in job['checks'] if not any('Rim_' in k for k in c.get('ids',[]))]
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'bad'
            r=cad.process(job,out,dwg=True)
            self.assertEqual(r['release'],'HOLD')
            self.assertEqual(r['dxf']['issues'],['OUTLINE_MISSING:0'])
            self.assertEqual(r['dxf']['geometry']['checks'][0]['missing_groups'],6)
            self.assertFalse((out/'drawing.dwg').exists())
            del job['outline_checks']
            r=cad.audit(job,out/'drawing.dxf')
            self.assertEqual(r['geometry']['status'],'UNVERIFIED')
    def test_window_reference(self):
        job=create(CARDS,'US-A','en')
        grade=next(e for e in job['entities'] if e['id']=='grade')
        x,y=grade['p'];X,Y=grade['q']
        job['outline_checks']=[dict(kind='reference_paths',source='test grid',window_mm=[x-5,y-5,X+5,y+5],paths_mm=[[[x,y],[X,Y]]],layers=['outline'])]
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'input.dxf';cad.render(job,path)
            self.assertEqual(cad.audit(job,path)['geometry']['status'],'MATCHED_SCOPE')
            grade['q'][0]-=10
            job['checks']=[c for c in job['checks'] if 'grade' not in c.get('ids',[])]
            cad.render(job,path)
            audit=cad.audit(job,path)
            self.assertIn('OUTLINE_MISSING:0',audit['issues'])
            gap=audit['geometry']['checks'][0]['missing'][0]
            self.assertAlmostEqual(gap['length_mm'],9.99,places=5)
    def test_projection_and_grid(self):
        for code in CARDS:
            job=create(CARDS,code,'zh');p=job['project']
            if code.endswith('-M'):
                p['left_view']='left' if p['projection']=='first' else 'right'
                error='PROJECTION'
            else:
                p['grid']='A,B,A'
                error='GRID'
            self.assertIn(error,inspect(p,job)['errors'])
if __name__=='__main__':unittest.main(verbosity=2)
