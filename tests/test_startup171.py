"""No native program or network needed. Verify the pre-geometry decisions and independent gates."""
from pathlib import Path
import copy,json,sys,tempfile,unittest
from unittest.mock import patch
import ezdxf
root=Path(__file__).resolve().parents[1]
scripts=root/'cad/cad-draw-2d/scripts'
sys.path.insert(0,str(scripts))
sys.path.insert(0,str(root/'tools'))
import startup171 as s
import jobs171,mechanical171,chain171,bom171,title171,line171

class Profiles(unittest.TestCase):
    def setUp(self):
        self.project=s.read(s.REF/'project171.json')
        self.task=jobs171.task('CN')
        self.mock=patch.object(s,'font_check',return_value={'test':'test'})
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def test_seven(self):
        for k in jobs171.NAMES:
            c=s.prepare(jobs171.task(k))
            self.assertFalse(c['approved'])
            part,assy=c['sheets']['part'],c['sheets']['assembly']
            self.assertEqual(part['paper_mm'],[420,297])
            self.assertEqual(assy['paper_mm'],[841,594])
            self.assertEqual(len(part['title']),18)
            self.assertEqual(part['title']['APPROVED'],'')
            self.assertEqual(assy['styles']['V01']['lineweight'],70)
            self.assertEqual(part['styles']['V01-HID']['pattern'],[3.,-.75])
            self.assertEqual(assy['factor'],25.4 if k=='US' else 1)
            self.assertAlmostEqual(assy['paper_factor']*(25.4 if k=='US' else 1),.5)

    def test_general_project(self):
        cfg=s.prepare(self.project);self.assertEqual(cfg['scope'],'PRE_GEOMETRY_ONLY')
        self.assertEqual(cfg['sheets']['T-01'][0]['margin'],[25,5,5,5])
        self.assertEqual(cfg['sheets']['T-00'][0]['margin'],[25,10,10,10])

    def test_all_sheet_directions(self):
        for paper,size in s.read(s.REF/'startup171.json')['sizes_mm'].items():
            for orientation in ['portrait','landscape']:
                a=copy.deepcopy(self.project);a['sheets']=a['sheets'][:1];a['binding']='none'
                a['sheets'][0].update(paper=paper,orientation=orientation)
                self.assertEqual(s.prepare(a)['sheets']['T-01'][0]['paper_mm'],size if orientation=='landscape' else size[::-1])

    def test_unresolved_edition(self):
        for key in ['unit','profile','projection','edition_basis','binding','organization','revision']:
            t=copy.deepcopy(self.task);t[key]=''
            with self.assertRaises(ValueError):s.prepare(t)

    def test_multipage(self):
        a=self.project;a['sheets'][0].update(index=1,total=2)
        with self.assertRaisesRegex(ValueError,'PAGE'):s.prepare(a)
        a['sheets'].append(dict(a['sheets'][0],index=2))
        self.assertEqual(s.prepare(a)['sheets']['T-01'][1]['title']['PAGE'],'2/2')
        a['sheets'][2]['name']='Changed'
        with self.assertRaises(ValueError):s.prepare(a)

    def test_duplicate_bodies(self):
        self.task['assembly']['bom'][1]['bodies']=[2,2]
        with self.assertRaisesRegex(ValueError,'OCCURRENCE'):s.prepare(self.task)

    def test_mismatched_name(self):
        self.task['part']['name']='Other part'
        with self.assertRaisesRegex(ValueError,'BOM_PART_MISMATCH'):s.prepare(self.task)

    def test_template_swap(self):
        self.task['part']['template']='MS171-A'
        with self.assertRaisesRegex(ValueError,'TEMPLATE_ROLE'):s.prepare(self.task)

    def test_no_forged_signoff(self):
        self.task['assembly']['approved']='someone'
        with self.assertRaisesRegex(ValueError,'SHEET_KEYS'):s.prepare(self.task)

    def test_no_markup(self):
        for h in ['%%C','Line\nBreak','%<','a{b}',' Header']:
            self.task['part']['name']=h
            with self.assertRaises(ValueError):s.prepare(self.task)

    def test_stamp_guard(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=s.freeze(self.task,p)
            self.assertEqual(s.check(self.task,p),a)
            a['sheets']['assembly']['title']['APPROVED']='QA'
            (p/'startup.lock.json').write_text(json.dumps(a),'utf8')
            with self.assertRaisesRegex(ValueError,'LOCK_CHANGED'):s.check(self.task,p)

    def test_preflight_precedes_geometry(self):
        self.task['projection']='other'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s.write(p/'t.json',self.task)
            with self.assertRaisesRegex(ValueError,'PROFILE'):mechanical171.project(p/'t.json',p/'run')
            self.assertFalse(list(p.rglob('*.step')))
            self.assertFalse(list(p.rglob('*.dxf')))

    def test_font_unavailable(self):
        self.mock.stop()
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'FONT_UNAVAILABLE'):s.prepare(self.task,d)

class IndependentChecks(unittest.TestCase):
    def setUp(self):
        self.task=jobs171.task('CN')
        self.chain=self.task['spans']
        self.measured=[dict(x,value=x['hi']-x['lo']) for x in self.chain]

    def test_true_chain(self):
        self.assertEqual(chain171.verify(160,self.chain,self.measured)['controls'],3)

    def test_loop(self):
        self.chain[2]['role']=self.measured[2]['role']='control'
        with self.assertRaisesRegex(ValueError,'loop'):chain171.verify(160,self.chain,self.measured)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError,'missing'):chain171.verify(160,self.chain,self.measured[:-1])

    def test_reference_not_driving(self):
        self.chain[1]['role']=self.measured[1]['role']='reference'
        with self.assertRaises(ValueError):chain171.verify(160,self.chain,self.measured)

    def test_reversed_tiers(self):
        for x,y in zip(self.chain,self.measured):x['tier']=y['tier']=1-x['tier']
        with self.assertRaises(ValueError):chain171.verify(160,self.chain,self.measured)

    def test_hidden_attribute(self):
        tag={'tag':'N','value':'P','box':[21,13,33,19],'visible':True,'cell':[20,11,38,20]}
        self.assertEqual(title171.check({'N':'P'},[tag],420,297,[10]*4)['filled'],1)
        for change in [dict(visible=False),dict(value='Q'),dict(box=[31,14,39,19])]:
            with self.assertRaises(ValueError):title171.check({'N':'P'},[dict(tag,**change)],420,297,[10]*4)

    def test_table_and_rays(self):
        parts=self.task['assembly']['bom']
        rows=[[str(p['item']),p['number'],p['name'],str(len(p['bodies'])),p['material']] for p in parts]
        tips=[(str(p['item']),i) for p in parts for i in p['bodies']]
        self.assertEqual(bom171.verify(parts,rows,tips,5)['occurrences'],5)
        with self.assertRaises(ValueError):bom171.verify(parts,rows,tips[:-1],5)
        with self.assertRaises(ValueError):bom171.verify(parts,rows,list(reversed(tips[1:]))+[('3',1)],5)
        rows[1][3]='02'
        with self.assertRaises(ValueError):bom171.verify(parts,rows,tips,5)

    def test_real_hidden_styles(self):
        d=ezdxf.new('R2013');d.header['$LTSCALE']=.5
        d.linetypes.add('M',pattern=[3.75,3,-.75])
        d.layers.add('V',linetype='M',lineweight=25,color=7)
        e=d.modelspace().add_line((1,1),(1,12),dxfattribs=dict(layer='V'))
        expected={'V':dict(linetype='M',lineweight=25,color=7,pattern=[3,-.75])}
        self.assertEqual(line171.verify(d,expected,.5)['entities'],1)
        for field,value in [('lineweight',50),('linetype','Continuous'),('invisible',1),('ltscale',2),('color',2)]:
            old=getattr(e.dxf,field);setattr(e.dxf,field,value)
            with self.assertRaises(ValueError):line171.verify(d,expected,.5)
            setattr(e.dxf,field,old)
        d.layers.get('V').off()
        with self.assertRaises(ValueError):line171.verify(d,expected,.5)
