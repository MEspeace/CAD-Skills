"""Controlled text and independent observer regressions. No AutoCAD process."""
import ast,copy,hashlib,json,sys,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/'cad/cad-draw-2d/scripts'
sys.path.insert(0,str(SCRIPTS))
from intent170 import read_source,model,drawing
BASE='画一块长180、宽100、厚12的板，单位毫米，以左下角为原点。'
H='孔心(24,25)和(24,75)，各开直径10的通孔。'
S='中心在(105,50)开总长48宽12的水平腰形通槽。'
T='右上角切去宽36高20的矩形贯穿台阶。'
EN='Draw a plate with length 180 width 100 thickness 12. Units mm. Datum lower left. '
CORPUS=ROOT/'runs/1.7.0'
DATA=CORPUS/'good'
APP=CORPUS/'intent'

def parse(text):
    return read_source(text,'CN-M','first')

class TextContract(unittest.TestCase):
    def test_import_boundaries(self):
        for name in ('intent170','intent170model','intent170drawing'):
            tree=ast.parse((SCRIPTS/(name+'.py')).read_text(encoding='utf8'))
            roots=set()
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):roots.update(q.name.split('.')[0] for q in node.names)
                if isinstance(node,ast.ImportFrom):roots.add(node.module.split('.')[0])
            self.assertFalse(any(r.startswith('brief161') or r=='projection170' for r in roots))
            if name=='intent170model':self.assertFalse(roots&{'ezdxf','intent170drawing'})
            if name=='intent170drawing':self.assertFalse(roots&{'OCP','intent170model'})

    def test_bilingual(self):
        a=parse(BASE+T+H+S)
        b=parse(EN+'Cut upper right corner through step width 36 height 20. Centers (24,25) and (24,75): through holes diameter 10. Center (105,50): horizontal obround through slot overall length 48 width 12.')
        self.assertEqual(a['stock_mm'],b['stock_mm'])
        def strip(rows):
            return [{k:v for k,v in item.items() if k!='clause'} for item in rows]
        self.assertEqual(strip(a['features']),strip(b['features']))
        self.assertEqual(a['request_sha256'],hashlib.sha256((BASE+T+H+S).encode()).hexdigest())
        self.assertFalse(a['approved'])

    def test_row_is_expanded_from_the_first_position(self):
        p=parse(BASE+'从(12,35)起沿+X方向间距15开10个直径8通孔。')
        self.assertEqual([q['x'] for q in p['features']],list(range(12,148,15)))
        self.assertEqual(p['quantity'],10)
        q=parse(EN+'Starting at (122,20) along +Y pitch 25 place 3 diameter 8 through holes.')
        self.assertEqual([f['y'] for f in q['features']],[20,45,70])

    def test_units_are_per_numeric_value(self):
        q=read_source('Draw a plate with length 7 width 4 thickness 12 mm. Units in. Datum lower left. Center (152.4 mm,1): through hole diameter .375.','US-M','third')
        self.assertEqual(q['stock_mm'],[177.8,101.6,12])
        f=q['features'][0]
        self.assertEqual((f['x'],f['y'],f['a']),(152.4,25.4,9.525))
        p=parse('单位厘米。绘制板长x宽x厚=18x10x1.2。以板左下角为原点。孔心(2,5)开直径10mm通孔。')
        self.assertEqual(p['stock_mm'],[180,100,12])
        self.assertEqual(p['features'][0]['a'],10)

    def test_left_and_top_edge_depth(self):
        q=parse(BASE+'左边中心在Y=40处切去宽18深22的矩形贯穿缺口。上边中心在X=88处切去宽14深21的矩形贯穿缺口。')
        self.assertEqual([[f[k] for k in ('x','y','a','b')] for f in q['features']],[[0,31,22,18],[81,79,14,21]])

    def test_position_is_not_a_centre_without_a_noun(self):
        for bad in ('在(24,22)开直径10通孔。','中心在(30,30)开直径12深5的孔。','左下角开宽20高15的矩形贯穿台阶。',
                    '右上角切去宽36高20的台阶。','上边中心在Y=44处开宽12深10的矩形贯穿缺口。',
                    '中心(44,66)开直径9深5的平底盲孔。','中心(44,66)开直径10通孔带直径20深6的平底沉孔。',
                    '不用钻。','螺纹M6。','单位英寸。','公差±0.1。','材料为45钢。'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):parse(BASE+H+bad)

    def test_no_drop_or_unsupported_size(self):
        for key in ('长180','宽100','厚12','板','单位毫米','以左下角为原点','中心在','总长48','宽12','水平','腰形','通槽'):
            with self.subTest(key=key),self.assertRaises(ValueError):parse((BASE+S).replace(key,''))
        for extra in ('从(24,30)起沿+X方向间距6开3个直径8的通孔。','中心在(2,22)开直径10的通孔。',
                      '从正面中心(31,41)开直径10深12的平底盲孔。','从正面中心(31,41)开直径10通孔带直径8深4的柱形沉孔。',
                      '中心(42,40)开总长9宽10的水平腰形通槽。',T+'孔心(157,86)开直径8通孔。',H+H):
            with self.subTest(extra=extra),self.assertRaises(ValueError):parse(BASE+extra)

    def test_stable_origin_in_stock(self):
        valid=parse(BASE.replace('左下角','毛坯左下角')+'左下角开宽36高20的矩形贯穿台阶。')
        self.assertEqual(valid['features'][0]['tag'],'BL')
        self.assertEqual(valid['features'][0]['x'],0)

@unittest.skipUnless((DATA/'CN/page/native/readback.dxf').is_file(),'Local plate controls not installed')
class Observers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text=(CORPUS/'requests/CN.txt').read_text(encoding='utf-8-sig').strip()
        cls.folder=DATA/'CN/page';cls.step=DATA/'CN/plate.step'
        APP.mkdir(exist_ok=True,parents=True)

    def test_original_text_changes_not_silent(self):
        for a,b in [('开 6 个','开 5 个'),('间距 28','间距 27'),('深 9','深 7'),('深 6','深 5'),
                    ('直径 8 的通孔','直径 9 的通孔'),('总长 56','总长 50'),('123,64','122,64'),
                    ('180 宽','178 宽'),('单位毫米','单位厘米')]:
            changed=self.text.replace(a,b)
            parse(changed)
            for fn,p in ((model,self.step),(drawing,self.folder)):
                with self.subTest(change=a,lane=fn.__name__),self.assertRaises(ValueError):fn(changed,p,'CN-M','first')

    def test_equivalent_inch_text(self):
        text=(CORPUS/'requests/US.txt').read_text(encoding='utf-8-sig').strip()
        other=text.replace('152.4 mm','6 in').replace('0.625. Units','15.875 mm. Units')
        for fn,p in ((model,DATA/'US/plate.step'),(drawing,DATA/'US/page')):
            result=fn(other,p,'US-M','third')
            self.assertEqual(result['status'],'REVIEW');json.dumps(result,allow_nan=False)
            self.assertEqual(result['stock_mm'],[177.8,101.6,15.875])

    def test_reversed_front_and_back(self):
        from OCP.STEPControl import STEPControl_Reader,STEPControl_Writer,STEPControl_AsIs
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Ax2,gp_Pnt,gp_Dir,gp_Trsf
        from OCP.IFSelect import IFSelect_RetDone
        source=STEPControl_Reader()
        self.assertEqual(source.ReadFile(str(self.step)),IFSelect_RetDone)
        source.TransferRoots()
        plane=gp_Trsf();plane.SetMirror(gp_Ax2(gp_Pnt(0,0,8),gp_Dir(0,0,1)))
        altered=BRepBuilderAPI_Transform(source.OneShape(),plane,True).Shape()
        with tempfile.TemporaryDirectory(dir=APP) as temp:
            candidate=Path(temp)/'reverse.step'
            writer=STEPControl_Writer();writer.Transfer(altered,STEPControl_AsIs)
            self.assertEqual(writer.Write(str(candidate)),IFSelect_RetDone)
            with self.assertRaisesRegex(ValueError,'INTENT170_3D_AXIS_DIAMETER_DEPTH'):model(self.text,candidate,'CN-M','first')

    def test_missing_duplicate_hidden_and_wrong_units(self):
        import intent170drawing as observer
        native=self.folder/'native/readback.dxf'
        doc=observer.ezdxf.readfile(native)
        for fault in ('duplicate','round','axis','mirror','wrong_radius','hidden','side','stale','units','dimension','arc','extra','layer'):
            case=copy.deepcopy(doc)
            m=case.modelspace();hole=m.query('CIRCLE')[0];axis=m.query('LINE[layer=="center"]')[0]
            if fault=='duplicate':m.add_entity(hole.copy())
            elif fault=='round':m.delete_entity(hole)
            elif fault=='axis':m.delete_entity(axis)
            elif fault=='mirror':hole.dxf.extrusion=(0,0,-1)
            elif fault=='wrong_radius':hole.dxf.radius+=.1
            elif fault=='hidden':case.layers.get('V03-HID').off()
            elif fault=='side':m.delete_entity(next(e for e in m if e.dxf.layer=='V02-HID'))
            elif fault=='stale':m.query('DIMENSION')[0].dxf.text='180'
            elif fault=='units':case.units=1
            elif fault=='dimension':m.query('DIMENSION')[0].dxf.defpoint3=(259,125,0)
            elif fault=='arc':m.query('ARC')[0].dxf.end_angle+=2
            elif fault=='extra':m.add_line((90,90),(101,103),dxfattribs={'layer':'fine'})
            elif fault=='layer':case.layers.get('V02-HID').dxf.linetype='Continuous'
            with self.subTest(fault=fault),patch.object(observer.ezdxf,'readfile',return_value=case),self.assertRaisesRegex(ValueError,'INTENT170_2D'):
                drawing(self.text,self.folder,'CN-M','first')

    def test_table_real_native_measurement(self):
        data=json.loads((self.folder/'native/measured.json').read_text(encoding='utf-8-sig'))
        with tempfile.TemporaryDirectory(dir=APP) as temp:
            native=Path(temp)/'native';native.mkdir()
            (native/'readback.dxf').write_bytes((self.folder/'native/readback.dxf').read_bytes())
            for kind in ('TABLE','DIM','TEXT'):
                work=copy.deepcopy(data);q=next(t for t in work if t['kind']==kind)
                if kind=='TABLE':q['rows'][-1][-1]='9.5'
                if kind=='DIM':q['measure']+=.2
                if kind=='TEXT':q['text']='stale'
                (native/'measured.json').write_text(json.dumps(work),encoding='utf8')
                with self.assertRaisesRegex(ValueError,'INTENT170_2D'):drawing(self.text,Path(temp),'CN-M','first')

if __name__=='__main__':unittest.main()
