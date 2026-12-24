"""Regression tests for rotated, split diameter callouts in review190.drawing.

In memory only: one diametric DIMENSION for six 12 mm holes plus hand-placed PDF words.
"""
import sys
import unittest
from pathlib import Path

import ezdxf
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'cad/cad-draw-2d/scripts'),str(ROOT/'shared')]
from review190.drawing import diameter_text,diameter_words,dim

PDF_DIA,CAD_DIA,ISO_DIA='\u00d8','\u2205','\u2300'  # PDF text layer, AutoCAD display, ISO sign
PRINTED=f'6×{PDF_DIA}12'
NATIVE=f'6×{CAD_DIA}12'
CENTRE=np.array([50.,40.])
BOX=(44.,35.,56.,45.)  # native text extents; drawing units equal paper mm at 1:1


def at(along,across=0.,angle=30.):
    """Paper point measured along and across the rotated callout text."""
    t=np.radians(angle)
    u=np.array([np.cos(t),np.sin(t)])
    return tuple(CENTRE+along*u+across*np.array([-u[1],u[0]]))


def lay(texts,order=None,angle=30.):
    """Words 2 mm apart in reading order, with baseline jitter, emitted in `order`."""
    words=[(*at(2*k-len(texts)+1,.4*(-1)**k,angle),t) for k,t in enumerate(texts)]
    return [words[k] for k in order] if order else words


def join(words,box=BOX,angle=30.,sign=1):
    axis=sign*np.subtract(at(6,0.,angle),at(-6,0.,angle))
    return diameter_words([(0.,i,w[2]) for i,w in enumerate(words)],words,box,axis)


def review(words,override='6×<>',shown=NATIVE,size=12.,angle=30.,**design):
    """Run dim() on an in-memory diametric DIMENSION: data, issues, unknown, used."""
    entity=ezdxf.new('R2010').modelspace().new_entity('DIMENSION',dict(
        dimtype=3|32,text=override,defpoint=at(size/2,0.,angle),defpoint4=at(-size/2,0.,angle)))
    native=dict(values=[shown],precision=0,linearFactor=1.,measure=size,boxes=[BOX])
    spec={'id':'HOLES','mm':size,'diameter':True,'count':6,**design}
    used=set()
    return (*dim(entity,native,spec,4,words,{'paper':'A3','scale':1},used),used)


class DiameterCalloutTests(unittest.TestCase):
    def test_diameter_text_unifies_glyphs_only(self):
        for glyph in (PDF_DIA,CAD_DIA,ISO_DIA):
            self.assertEqual(diameter_text(f' 6×{glyph}12\n'),PRINTED)
        self.assertEqual(diameter_text(f'6×{CAD_DIA}{CAD_DIA}12'),f'6×{PDF_DIA}{PDF_DIA}12')
        self.assertNotEqual(diameter_text(f'6×{CAD_DIA}13'),PRINTED)

    def test_rotated_splits_are_read_by_position(self):
        splits=((('6×',PDF_DIA+'12'),(1,0)),
                (('6×',PDF_DIA,'12'),(2,0,1)),
                (('6','×',PDF_DIA,'1','2'),(3,1,4,0,2)))
        # 90 is exactly vertical on purpose: a chord with dx=+1e-15 and dy<0 is read downwards.
        for angle in (-60.,0.,30.,90.):
            for texts,order in splits:
                for sign in (1,-1):
                    with self.subTest(angle=angle,texts=texts,sign=sign):
                        self.assertEqual(join(lay(texts,order,angle),angle=angle,sign=sign),
                                         (PRINTED,set(range(len(texts)))))

    def test_split_print_matches_native_display(self):
        for glyph in (PDF_DIA,CAD_DIA,ISO_DIA):
            for angle in (-60.,30.,90.):
                with self.subTest(glyph=glyph,angle=angle):
                    data,issues,unknown,used=review(lay(('6×',glyph,'12'),(2,0,1),angle),angle=angle)
                    self.assertEqual((issues,unknown,used),([],[],{0,1,2}))
                    self.assertEqual(data['paper_text'],f'6×{glyph}12')  # raw evidence is kept

    def test_wrong_count_and_corrupt_digits_are_flagged(self):
        for texts in (('5×',PDF_DIA,'12'),('6×',PDF_DIA,'13'),('6×',PDF_DIA,'1'),
                      ('6×',PDF_DIA,'1.2'),(PDF_DIA,'12'),('6×','12')):
            with self.subTest(texts=texts):
                data,issues,unknown,_=review(lay(texts))
                self.assertEqual((data['paper_text'],issues,unknown),
                                 (''.join(texts),['PDF_DISPLAY_MISMATCH'],[]))
        # Emitted as 6× Ø 1 2 but printed as 6×Ø21: stream order must not hide the swap.
        data,issues,_,_=review(lay(('6×',PDF_DIA,'2','1'),(0,1,3,2)))
        self.assertEqual((data['paper_text'],issues),(f'6×{PDF_DIA}21',['PDF_DISPLAY_MISMATCH']))
        # CAD and PDF agree on six holes while the design asks for eight.
        _,issues,_,_=review(lay(('6×',PDF_DIA,'12')),count=8)
        self.assertEqual(issues,['DIAMETER_OVERRIDE','DIAMETER_PREFIX'])

    def test_double_diameter_glyph_is_flagged(self):
        twice=lay(('6×',PDF_DIA,PDF_DIA,'12'))
        # A diametric <> brings its own symbol, so %%c doubles it in both CAD and print.
        _,issues,unknown,_=review(twice,'6×%%c<>',f'6×{CAD_DIA}{CAD_DIA}12')
        self.assertEqual((issues,unknown),(['DIAMETER_OVERRIDE'],['COMPOUND_DISPLAY']))
        # Clean CAD text, doubled only in print.
        _,issues,unknown,_=review(twice)
        self.assertEqual((issues,unknown),(['PDF_DISPLAY_MISMATCH'],[]))

    def test_stale_literal_override_is_flagged(self):
        for override,shown,size,design,expected in (
                ('6×%%c12',NATIVE,12.,{},['DIAMETER_OVERRIDE']),  # right only by coincidence
                ('6×%%c12',NATIVE,14.,{},['DIAMETER_OVERRIDE','DISPLAY_ROUNDING']),  # hole grew
                ('12','12',12.,{},['DIAMETER_OVERRIDE','DIAMETER_PREFIX']),
                ('12','12',12.,{'diameter':False},['LITERAL_OVERRIDE'])):
            with self.subTest(override=override,size=size,design=design):
                _,issues,unknown,_=review(lay((diameter_text(shown),)),override,shown,size,**design)
                self.assertEqual((issues,unknown),(expected,[]))

    def test_unrelated_labels_are_not_assembled(self):
        lost=[(*at(0),PDF_DIA),(*at(2),'12')]  # callout whose own count is missing
        self.assertEqual(join(lost+[(*at(-2),'6×')]),(PRINTED,{0,1,2}))  # control: on the text axis
        sheet=(0.,0.,100.,80.)
        for reason,label,box in (('off axis',(*at(-2,3),'6×'),BOX),
                                 ('outside text box',(*at(-7.5),'6×'),BOX),
                                 ('detached',(*at(-9),'6×'),sheet),
                                 ('overstruck',(*at(.1),'6×'),BOX),
                                 ('foreign text',(*at(-2),'M6×'),BOX)):
            with self.subTest(reason):
                self.assertIsNone(join(lost+[label],box))
        full=lay(('6×',PDF_DIA,'12'))
        for words,nearest in ((lost+[(*at(-2,3),'6×')],0),(full+[(*at(3,3),'8')],1)):
            with self.subTest(words=[w[2] for w in words]):
                data,issues,unknown,used=review(words)
                self.assertEqual((issues,unknown),
                                 (['PDF_DISPLAY_MISMATCH'],['AMBIGUOUS_DIAMETER_TEXT']))
                # One raw word only: nothing completed, no fitting subset, the rest unclaimed.
                self.assertEqual((data['paper_text'],used),(PDF_DIA,{nearest}))


if __name__=='__main__':
    unittest.main()
