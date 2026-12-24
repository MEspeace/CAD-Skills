"""Positive and deliberately incomplete natural-language briefs, independent constraints."""
from pathlib import Path
import sys,unittest,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cad/cad-draw-2d/scripts'))
from brief161parse import parse
from brief161 import execute

base='画一块长180、宽100、厚12的板，单位毫米，以左下角为原点。'
hole='孔心(24,25)和(24,75)，各开直径10的通孔。'
slot='中心在(105,50)开总长48宽12的水平腰形通槽。'
step='右上角切去宽36高20的矩形贯穿台阶。'
en='Draw a plate with length 180 width 100 thickness 12. Units mm. Datum lower left. '
eng='Cut upper right corner through step width 36 height 20. Centers (24,25) and (24,75): through holes diameter 10. Center (105,50): horizontal obround through slot overall length 48 width 12.'


def interpret(s):
    return parse(s,'CN-M','first')


class NaturalBrief(unittest.TestCase):
    def test_bilingual(self):
        a=interpret(base+step+hole+slot);b=interpret(en+eng)
        self.assertEqual(a['stock_mm'],b['stock_mm'])
        wo_rule=lambda q:[{k:v for k,v in f.items() if k!='clause'} for f in q['features']]
        self.assertEqual(wo_rule(a),wo_rule(b))
    def test_corner_coordinates(self):
        a=interpret(base+step)['features'][0]
        self.assertEqual([a[k] for k in ['x','y','a','b','depth']],[144,80,36,20,12])
    def test_positive_row(self):
        a=interpret(base+'从(22,35)起沿+X方向间距50开3个直径12的通孔。')
        self.assertEqual([f['x'] for f in a['features']],[22,72,122])
    def test_english_edge(self):
        a=interpret(en+'Top edge centered at X=58: rectangular through notch width 20 depth 8.')
        self.assertEqual((a['features'][0]['x'],a['features'][0]['y']),(48,92))
    def test_inch(self):
        a=parse('Draw a plate with length 7 width 4 thickness 0.5. Units in. Datum lower left. Center (152.4 mm,1): through hole diameter 0.375.','US-M','third')
        self.assertEqual(a['stock_mm'],[177.8,101.6,12.7])
        self.assertEqual(a['features'][0]['x'],152.4)
        self.assertEqual(a['features'][0]['a'],9.525)
    def test_counterbore(self):
        a=interpret(base+'从正面孔心(42,53)开直径8的通孔带直径16深5的平底沉孔。')
        self.assertEqual(a['features'][0]['depth'],5)
    def test_omit_one_constraint(self):
        for word in ['长180','宽100','厚12','单位毫米','以左下角为原点','中心在','总长48','宽12','水平','腰形','通槽']:
            with self.subTest(word=word),self.assertRaises(ValueError):
                interpret((base+slot).replace(word,''))
    def test_ambiguous(self):
        invalid=['在(105,50)开总长48宽12的水平通槽。','在(105,50)开总长48宽12的水平腰形通槽。',
                 '右上角切去宽36高20的台阶。','中心在(50,30)开直径12深5的孔。','孔心(16,28)开M6通孔。',
                 '中心在(50,40)开直径18深8的平底盲孔。','左下角切去宽20高15的矩形贯穿台阶。',
                 '孔心(10,20)和(90,60)各开3个直径10的通孔。','不要开槽。','单位英寸。',
                 '上边中心在X=38处开宽20深10的贯穿缺口。','倒角C2。','公差±0.1。','按第三角法绘制。']
        for phrase in invalid:
            with self.subTest(phrase=phrase),self.assertRaises(ValueError):interpret(base+hole+phrase)
    def test_geometric_reject(self):
        cases=['孔心(191,50)开直径10通孔。','孔心(2,3)开直径10通孔。','从正面孔心(42,53)开直径8深12的平底盲孔。',
               '从正面孔心(42,53)开直径8的通孔带直径5深5的平底沉孔。','中心在(70,50)开总长10宽20的水平圆端通槽。',
               '从(24,26)起沿+X方向间距4开3个直径8通孔。',hole+hole,step+'孔心(160,90)开直径6通孔。']
        for q in cases:
            with self.subTest(q=q),self.assertRaises(ValueError):interpret(base+q)
    def test_rejected_input_generates_no_cad(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'brief.txt';path.write_text(base+hole+'后面还有一个孔。','utf8')
            dest=Path(tmp)/'case';self.assertEqual(execute(path,dest,'CN-M','first')['status'],'HOLD')
            self.assertFalse((dest/'plate.step').exists())
            self.assertFalse((dest/'page').exists())
