"""CN-M input regression, portable; no CAD or third-party libraries needed."""
from pathlib import Path
import unittest,sys,copy,json,subprocess,os
ROOT=Path(__file__).resolve().parent.parent
P,D=ROOT/'cad-plan-2d',ROOT/'cad-draw-2d'
sys.path.insert(0,str(P/'scripts'))
from project import inspect,load
from cn_mechanical import series,patterns,EXTRA
def case(name):return load(D/'assets'/(name+'.json'))
def project():return load(P/'assets/cn-plan.json')
def inspect_job(j):return inspect(j['project'],j)
class Checks(unittest.TestCase):
    def expect(self,d,code,field='errors'):
        r=inspect_job(d) if 'entities' in d else inspect(d)
        self.assertTrue(any(msg.startswith(code) for msg in r[field]),(r['status'],r['errors'],r['review']))
    def test_packs_identical_logic(self):
        for x in ['scripts/project.py','scripts/cn_mechanical.py','references/cn-catalog.json','references/profiles/CN-M.md']:
            self.assertEqual((P/x).read_bytes(),(D/x).read_bytes())
    def test_assets(self):
        for x in ['cn-section','cn-gear','cn-flange','part']:
            result=inspect_job(case(x));self.assertEqual(result['status'],'PRECHECK_ONLY',result)
    def test_plan(self):
        self.assertEqual(inspect(project())['review'],['CN_CONFIRM_TITLE_IN_TEMPLATE'])
    def test_projection(self):
        p=project();p['cn']['positions']['top']='above'
        self.expect(p,'CN_VIEW_POSITION')
        p.update(projection='third',left_view='left')
        p['cn']['positions']['left']='left'
        self.expect(p,'CN_VERIFY_THIRD_ANGLE','review')
        p['cn']['confirmed_projection']=True
        self.assertFalse(inspect(p)['errors'])
    def test_scale(self):
        self.assertEqual([series(x) for x in ['1:1','1:20','2.5:1','1:1.5','1:7','0:1']],['full','preferred','alternative','alternative','special','invalid'])
        p=project();p['scale']='1:7';self.expect(p,'CN_SCALE_BASIS','review')
        self.expect(dict(p,scale='1:0'),'SCALE')
    def test_frame(self):
        for f,edge,none,lat in [('A0',10,20,5),('A1',10,20,5),('A2',10,10,3.5),('A3',5,10,3.5),('A4',5,10,3.5)]:
            for side,margins in [('left',[25,edge,edge,edge]),('none',[none]*4)]:
                p=dict(project(),sheet=f,binding=side,margins_mm=margins)
                self.assertFalse(inspect(p)['errors']);self.assertEqual(inspect(p)['cn']['layout']['latin_mm'],lat)
                self.expect(dict(p,margins_mm=[0]*4),'FRAME')
    def test_lines(self):
        self.expect(dict(project(),weights_mm=[.5,.18]),'CN_LINE_GROUP')
        self.assertAlmostEqual(patterns(.25)['CN_CENTER'][0],7.625)
        j=case('part');j['layers']['hidden']=[2,.25,'Continuous'];self.expect(j,'CN_LINE_STYLE')
    def test_short_axis(self):
        x=case('cn-flange');r=inspect_job(x)['cn']['short_axis_ids']
        self.assertEqual(len(r),12);self.assertNotIn('axisX',r)
        self.assertNotIn('pcd',r)
    def test_unit(self):
        j=case('part');j['project']['output_unit']='in';self.expect(j,'CN_UNIT_NOTE','review')
    def test_role(self):
        j=case('part');j['entities'][-1]['layer']='outline';self.expect(j,'CN_ENTITY_ROLE')
    def test_version(self):
        hist=[k for k,v in EXTRA.items() if v.get('registry_status')=='废止']
        self.assertEqual(len(hist),6)
        for k in hist:
            p=project();p['standards'].append(k);self.expect(p,'CN_WITHDRAWN')
            p['cn']['basis_date']='2000-01-01';self.expect(p,'CN_WITHDRAWN','review')
    def test_sheet_no(self):
        p=project();p['cn']['sheet_index']=2;self.expect(p,'CN_SHEET_INDEX')
    def test_offset(self):
        p=project();s=p['cn']['sections'][0]
        s['path'][-1]=[60,30];self.expect(p,'CN_OFFSET_PATH')
        s['show_transition']=True;self.expect(p,'CN_FALSE_FOLD')
        s['path']=[];self.expect(p,'CN_CUT_PATH','review')
    def test_aligned(self):
        p=project();s=p['cn']['sections'][0]
        s.update(kind='aligned',method='rotate',path=[[0,0],[30,0],[42,26]])
        self.assertFalse(inspect(p)['errors'])
        s['path'][-1]=[45,0];self.expect(p,'CN_ALIGNED_PATH')
    def test_breaks(self):
        p=project();p['cn']['breaks']=[dict(id='cut',parent='main',full_mm=2560,dimension_mm=1240)]
        self.expect(p,'CN_BREAK_DIMENSION')
        del p['cn']['breaks'][0]['full_mm'];self.expect(p,'CN_BREAK_TRUE_LENGTH','review')
    def test_detail(self):
        p=project();p['cn']['details']=[dict(id='D',parent='x',scale='1:0')]
        self.expect(p,'CN_DETAIL_SCALE');self.expect(p,'CN_DETAIL_CROP','review')
    def test_island(self):
        j=case('cn-section');e=next(e for e in j['entities'] if e['type']=='hatch')
        e['islands'][0][0][0]=236;self.expect(j,'CN_ISLAND')
    def test_adjacency(self):
        j=case('cn-section');a=copy.deepcopy(next(e for e in j['entities'] if e['type']=='hatch'))
        a['id']='other';j['entities'].append(a);c=j['project']['cn']
        c.update(parts={'section':'a','other':'b'},adjacent=[['section','other']])
        self.expect(j,'CN_HATCH_ADJACENT')
        a['angle']=135;self.assertFalse(inspect_job(j)['errors'])
        c.update(parts={'section':'a','other':'a'},adjacent=[])
        self.expect(j,'CN_HATCH_PART')
    def test_holes(self):
        j=case('cn-flange');ring=j['project']['cn']['patterns'][0]
        for name,value,code in [('count',7,'CN_HOLE_COUNT'),('diameter_mm',15,'CN_HOLE_SIZE'),('pcd_mm',175,'CN_HOLE_PCD')]:
            old=ring[name];ring[name]=value;self.expect(j,code);ring[name]=old
        a=next(e for e in j['entities'] if e['id']=='h0');a['center']=[313,338]
        self.expect(j,'CN_HOLE_SPACING')
    def test_dimlink(self):
        j=case('cn-flange');j['project']['cn']['dimension_refs']['boreDim']='outer';self.expect(j,'CN_DIAMETER_LINK')
    def test_chain(self):
        j=case('part');j['project']['cn']['chain']=[dict(segments=['length','height'],total='pitch')]
        self.expect(j,'CN_CHAIN_SUM')
    def test_fit(self):
        p=project();p['cn']['fits'][0].update(hole='h7',lower_mm=.02,upper_mm=-.02)
        self.expect(p,'CN_HOLE_CODE');self.expect(p,'CN_LIMIT_ORDER')
    def test_gdt(self):
        p=project();a=p['cn']['gdt'][0];a.update(kind='flatness');self.expect(p,'CN_FORM_DATUM')
        a.update(kind='parallelism',datums=[]);self.expect(p,'CN_DATUM_REQUIRED','review')
        a.update(datums=['X']);self.expect(p,'CN_DATUM_REF')
    def test_bom(self):
        p=project();p['cn']['balloons'].append('7');self.expect(p,'CN_ORPHAN_BALLOON')
        p['cn']['bom'][1]['item']='1';self.expect(p,'CN_BOM_DUP')
    def test_thread(self):
        p=project();p['cn']['threads'][0]['drill_mm']=6;self.expect(p,'CN_THREAD_DEPTH')
    def test_gear(self):
        j=case('cn-gear');g=j['project']['cn']['gears'][0];g['teeth']=25;self.expect(j,'CN_SPUR_PITCH')
        g['type']='helical';self.expect(j,'CN_GEAR_SYSTEM','review')
        g['pitch_entity']='tip';self.expect(j,'CN_GEAR_PITCH_LINE')
    def test_scope(self):
        p=case('part')['project'];p['profile']='CUSTOM';p['basis']='independent'
        p['cn']={'unknown':True};self.assertNotIn('cn',inspect(p))
if __name__=='__main__':unittest.main(verbosity=2)
