"""Read-only preflight and draft observations. No native CAD or live workspace required."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import ezdxf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'cad/cad-draw-2d/scripts'))
import draftguard180 as guard


def codes(result):
    return {r['code'] for r in result['risks']}


class DraftChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / 'start.dxf'
        self.next = self.root / 'next.dxf'
        self.doc = ezdxf.new('R2013', units=4)
        # A new ezdxf document can reference an absent ISO-25 until a style is configured.
        self.doc.header['$DIMSTYLE'] = 'Standard'
        self.layer = self.doc.layers.add('CUT')
        self.layout = self.doc.modelspace()
        self.edge = self.layout.add_line((3, 1), (100, 4), dxfattribs={'layer': 'CUT'})
        self.doc.saveas(self.base)

    def changed(self, limit=20):
        self.doc.saveas(self.next)
        return guard.observe(self.next, phase='draft', baseline=self.base, limit=limit)

    def test_small_file_and_identical_baseline(self):
        contents = self.base.read_bytes()
        result = guard.observe(self.base, phase='final', baseline=self.base)
        self.assertEqual(result['status'], 'REVIEW', result)
        self.assertFalse(result['approved'])
        self.assertEqual(result['sha256'], hashlib.sha256(contents).hexdigest())
        self.assertFalse(result['delta']['bytes_changed'])
        self.assertEqual(result['delta']['unchanged'], 1)
        self.assertEqual(result['summary']['unit'], 'mm')
        self.assertEqual(self.base.read_bytes(), contents)
        self.assertEqual(list(self.root.iterdir()), [self.base])

    def test_equal_count_edit_not_silently_accepted(self):
        self.edge.dxf.end = (100.0001, 4)
        delta = self.changed()['delta']
        self.assertEqual(delta['removed_or_edited'], 1)
        self.assertEqual(delta['added_or_edited'], 1)

    def test_multiplicity_preserved(self):
        self.layout.add_line((3, 1), (100, 4), dxfattribs={'layer': 'CUT'})
        result = self.changed()
        self.assertEqual(result['delta']['added_or_edited'], 1)
        self.assertEqual(result['delta']['unchanged'], 1)
        self.assertEqual(guard.observe(self.base, baseline=self.next)['delta']['removed_or_edited'], 1)

    def test_locked_off_frozen_non_plot(self):
        for mutate, code in [(self.layer.lock, 'LOCKED'), (self.layer.off, 'OFF'),
                             (self.layer.freeze, 'FROZEN'),
                             (lambda: setattr(self.layer.dxf, 'plot', 0), 'NO_PLOT')]:
            mutate()
            result = self.changed()
            self.assertIn('LAYER_' + code, codes(result))
            self.assertEqual(result['status'], 'HOLD')
            self.layer.unlock()
            self.layer.on()
            self.layer.thaw()
        self.assertEqual(result['bounds_native_estimate']['MODEL']['visible'], [3, 1, 100, 4])
        self.assertEqual(result['bounds_native_estimate']['MODEL']['plottable'], [])

    def test_limits_never_change_classification(self):
        self.layer.lock()
        self.layer.off()
        x, y = self.changed(1), self.changed(50)
        self.assertEqual(x['status'], y['status'])
        self.assertEqual(x['risk_counts'], y['risk_counts'])
        self.assertEqual(len(x['risks']), 1)
        self.assertGreater(x['risk_groups'], 1)

    def test_invisible_entity(self):
        self.edge.dxf.invisible = 1
        self.assertIn('INVISIBLE_ENTITY', codes(self.changed()))

    def test_undefined_layer_and_linetype(self):
        self.edge.dxf.layer = 'NotDefined'
        self.edge.dxf.linetype = 'NotDefined'
        result = self.changed()
        self.assertIn('UNDEFINED_LAYER', codes(result))
        self.assertIn('UNDEFINED_LINETYPE', codes(result))

    def test_preflight_detects_missing_active_style(self):
        self.doc.header['$DIMSTYLE'] = 'Missing'
        self.doc.saveas(self.next)
        result = guard.observe(self.next)
        self.assertEqual(result['status'], 'HOLD')
        self.assertIn('CURRENT_DIMSTYLE_UNDEFINED', codes(result))

    def test_unit_change_no_inference(self):
        self.doc.units = 1
        result = self.changed()
        self.assertIn('UNIT_CHANGED', codes(result))
        self.assertEqual(result['summary']['mm_per_unit'], 25.4)
        self.doc.units = 0
        self.assertIn('UNIT_UNRESOLVED', codes(self.changed()))

    def test_block_attribute_and_no_raw_text(self):
        block = self.doc.blocks.new('TITLE')
        block.add_line((0, 0), (2, 300))
        block.add_attdef('PART', (1, 2), height=2)
        ref = self.layout.add_blockref('TITLE', (30, 50), dxfattribs={'layer': 'CUT'})
        ref.add_auto_attribs({'PART': 'UNTRUSTED DRAWING TEXT'})
        result = self.changed()
        self.assertEqual(result['summary']['texts'], 1)
        self.assertEqual(result['summary']['observed'], 4)
        self.assertEqual(result['bounds_native_estimate']['MODEL']['visible'][3], 350)
        self.assertNotIn('UNTRUSTED', json.dumps(result))
        self.doc.saveas(self.base)
        ref.attribs[0].dxf.text = 'other'
        changes = self.changed()['delta']['changes']
        self.assertEqual({r['kind'] for r in changes}, {'ATTRIB'})

    def test_unsupported_external_reference(self):
        self.layout.add_blockref('UNAVAILABLE', (1, 1))
        result = self.changed()
        self.assertIn('EXTERNAL_OR_MISSING_BLOCK', codes(result))
        self.assertEqual(result['status'], 'HOLD')

    def test_unresolved_objects_not_certified(self):
        self.layout.add_ray((4, 5), (0, 1))
        result = self.changed()
        self.assertIn('UNRESOLVED_RAY', codes(result))
        self.assertFalse(result['approved'])

    def test_empty_template_vs_blank_output(self):
        self.layout.delete_entity(self.edge)
        self.doc.saveas(self.next)
        x = guard.observe(self.next)
        self.assertIn('EMPTY_DRAWING', codes(x))
        self.assertEqual(x['status'], 'REVIEW')
        y = guard.observe(self.next, phase='final')
        self.assertIn('NO_BASELINE', codes(y))
        self.assertEqual(y['status'], 'HOLD')

    def test_dimension_literal_or_missing_graphics(self):
        dim = self.layout.add_linear_dim(base=(5, 8), p1=(3, 1), p2=(9, 1), text='888')
        dim.render()
        result = self.changed()
        self.assertEqual(result['summary']['dimensions'], 1)
        self.assertIn('DIMENSION_TEXT_OVERRIDE', codes(result))
        dim.dimension.dxf.geometry = '*D8888'
        self.assertIn('DIMENSION_GRAPHICS_MISSING', codes(self.changed()))

    def test_spline_polyline_and_hatch(self):
        self.layout.add_lwpolyline([(1, 1), (3, 5), (2, 8)], close=True)
        self.layout.add_spline([(1, 4), (9, 2), (10, 8)])
        self.layout.add_hatch().paths.add_polyline_path([(0, 0), (1, 0), (2, 3)])
        result = self.changed()
        self.assertEqual(result['delta']['added_or_edited'], 3)

    def test_binary_dxf(self):
        self.doc.saveas(self.next, fmt='bin')
        result = guard.observe(self.next, phase='draft', baseline=self.base)
        self.assertEqual(result['delta']['unchanged'], 1)

    def test_partial_or_bad_input(self):
        self.next.write_bytes(b'not a DXF')
        for path in [self.next, self.root / 'absent.dxf', self.root / 'untrusted.dwg']:
            x = guard.observe(path)
            self.assertEqual(x['status'], 'HOLD')
            self.assertNotIn(str(self.root), json.dumps(x))
        for kwargs in [{'phase': 'go'}, {'limit': True}, {'limit': 0}, {'limit': 101}]:
            self.assertEqual(guard.observe(self.base, **kwargs)['status'], 'HOLD')

    def test_read_race(self):
        raw = self.base.read_bytes()
        with patch.object(guard, '_read', side_effect=[raw, b'changed']):
            self.assertIn('INPUT_CHANGED', codes(guard.observe(self.base)))


# Local regression corpus is deliberately outside version control. Opt in with
# python -B tests/test_draftguard180.py --old-artifacts OldDrawings -v
if __name__ == '__main__' and '--old-artifacts' in sys.argv:
    sys.argv.remove('--old-artifacts')

    class OldDrawings(unittest.TestCase):
        def test_v171_single_fault_controls(self):
            candidate = ROOT / 'runs/1.7.1/candidate'
            samples = [candidate / cfg / role / 'draft.dxf'
                       for cfg in ('CN', 'ISO', 'EN', 'DE', 'UK', 'US', 'JP')
                       for role in ('part', 'assembly')]
            with tempfile.TemporaryDirectory() as tmp:
                next_dxf = Path(tmp).resolve() / 'fault.dxf'
                for sample in samples:
                    original = hashlib.sha256(sample.read_bytes()).hexdigest()
                    readback = sample.parent / 'native/readback.dxf'
                    with self.subTest(source=sample, fault='unaltered'):
                        result = guard.observe(readback, phase='final', baseline=sample)
                        self.assertEqual(result['status'], 'REVIEW')
                        self.assertEqual(result['delta']['removed_or_edited'], 0)
                        self.assertEqual(result['delta']['added_or_edited'], 1)
                        self.assertIn('UNRESOLVED_ACAD_TABLE', codes(result))
                    for fault in ('delete', 'insert', 'rename', 'dimension', 'off'):
                        with self.subTest(source=sample, fault=fault):
                            doc = ezdxf.readfile(sample)
                            space = doc.modelspace()
                            if fault == 'delete':
                                edge = next(e for e in space if e.dxftype() == 'LINE'
                                            and e.dxf.layer != 'BORDER')
                                space.delete_entity(edge)
                            elif fault == 'insert':
                                space.add_line((1, 2), (3, 4), dxfattribs={'layer': 'AXIS'})
                            elif fault == 'rename':
                                space.query('INSERT').first.attribs[0].dxf.text = 'wrong part'
                            elif fault == 'dimension':
                                space.query('DIMENSION').first.dxf.text = '123.999'
                            else:
                                doc.layers.get('AXIS').off()
                            doc.saveas(next_dxf)
                            r = guard.observe(next_dxf, phase='final', baseline=sample)
                            self.assertFalse(r['approved'])
                            pairs = {(v['kind'], v['change']) for v in r['delta']['changes']}
                            if fault == 'delete':
                                self.assertIn(('LINE', 'removed_or_edited'), pairs)
                                self.assertEqual(r['delta']['removed_or_edited'], 1)
                            elif fault == 'insert':
                                self.assertIn(('LINE', 'added_or_edited'), pairs)
                                self.assertEqual(r['delta']['added_or_edited'], 1)
                            elif fault == 'rename':
                                self.assertIn(('ATTRIB', 'removed_or_edited'), pairs)
                            elif fault == 'dimension':
                                self.assertIn('DIMENSION_TEXT_OVERRIDE', codes(r))
                            else:
                                self.assertIn('LAYER_OFF', codes(r))
                                self.assertEqual(r['status'], 'HOLD')
                    self.assertEqual(hashlib.sha256(sample.read_bytes()).hexdigest(), original)


if __name__ == '__main__':
    unittest.main()
