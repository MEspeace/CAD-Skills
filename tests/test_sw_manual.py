"""Offline SW manual routing. No CAD process or assistant session required."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SW = ROOT / 'sw'
spec = importlib.util.spec_from_file_location('sw_manual', SW / 'manual.py')
guide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


def run(*args):
    out = StringIO()
    with redirect_stdout(out):
        result = guide.main(list(args))
    if result:
        raise AssertionError(result)
    return out.getvalue()


class GuideTests(unittest.TestCase):
    def test_catalog_matches_all_six_books_and_manifest(self):
        entries = guide.index()
        books = {p for p, _, _ in entries.values()}
        self.assertEqual({p.name for p in books}, {
            'automation-manual.md', 'design-manual.md', 'drawing-to-3d-lessons.md',
            'assembly-debugging-lessons.md', 'materials-forming-mold-lessons.md',
            'com-dualinterface-quirks.md'})
        expected = {k: p for k, (p, _, _) in entries.items()}
        found = {}
        files = (ROOT / 'setup183/files.txt').read_text('utf8').splitlines()
        for path in [*books, SW/'manuals.md', SW/'manual.py']:
            self.assertIn(path.relative_to(ROOT).as_posix(), files)
        for path in books:
            text = path.read_text('utf8')
            for key in re.findall(r'<a id="([^"]+)"></a>', text):
                self.assertNotIn(key, found)
                found[key] = path
            self.assertNotIn('<example-workspace>', text)
            self.assertNotIn('\nname: ', text)
            self.assertIn('../LICENSE', text)
            for target in re.findall(r'\]\(([^)]+)\)', text):
                if target.startswith('https://'):
                    continue
                file, _, anchor = target.partition('#')
                ref = (path.parent / file).resolve()
                self.assertTrue(ref.is_relative_to(ROOT) and ref.is_file(), target)
                if anchor:
                    self.assertIn(f'id="{anchor}"', ref.read_text('utf8'))
        self.assertEqual(expected, found)

    def test_index_search_opens_no_guide_and_loads_only_one_when_selected(self):
        opened = []
        real = Path.open
        def trace(path, *args, **kwargs):
            opened.append(path)
            return real(path, *args, **kwargs)
        with patch.object(Path, 'open', trace):
            self.assertIn('instances', run('--find', '错位'))
            self.assertIn('sketch', run('--find', 'COM'))
            self.assertEqual(opened, [SW/'manuals.md'] * 2)
            opened.clear()
            self.assertIn('Pair', run('instances'))
            self.assertEqual(opened, [SW/'manuals.md',
                SW/'solidworks-automation/references/assembly-debugging-lessons.md'])

    def test_every_answer_is_a_single_named_section(self):
        self.assertEqual(len(run().splitlines()), len(guide.index()))
        for key, (path, _, _) in guide.index().items():
            with self.subTest(key=key):
                result = run(key.upper())
                self.assertTrue(result.startswith(f'sw/{path.relative_to(SW).as_posix()}#{key}\n\n## '))
                self.assertEqual(result.count('\n## '), 1)
                self.assertNotIn('<a id=', result)
                self.assertEqual(result.count('```') % 2, 0)

    def test_failure_modes_are_not_conflated(self):
        for key, phrase in [
                ('edit','抵消'), ('units','0.0127'), ('sketch','SpanY'), ('refine','CN-M'),
                ('handoff','PARTIAL'), ('section','后缘'), ('instances','错位'),
                ('casting','倒推'), ('stamping','零间隙'), ('warnings','32'),
                ('selection','GetCorrespondingEntity'), ('readback','旧字')]:
            with self.subTest(key=key):
                self.assertIn(phrase, run(key))
        self.assertNotIn('52.63',run('mold'))

    def test_no_guess_or_path_fallback(self):
        for args in [('unknown-id',), ('../README.md',), ('--find', '   '),
                     ('--find', 'missingXYZ'), ('tree', 'session')]:
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                run(*args)
            self.assertEqual(err.exception.code, 2)

    def test_missing_or_ambiguous_section_stops(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            book = root/'x.md'
            for text in ('missing', '<a id="a"></a>\n## Empty\n',
                         '<a id="a"></a>\n## Title\nText\n## Unmarked\nExtra\n'):
                book.write_text(text,encoding='utf8')
                with self.assertRaises(ValueError):
                    guide.section(book,'a',root)
            with self.assertRaises(ValueError):
                guide.section(SW/'manuals.md','a',root)
            entry = '| [a](sw-designer/references/example.md#a) | Help | help |\n'
            for data in (entry*2,entry.replace('example.md','../example.md'),
                         entry.replace('#a','#b'),'# Empty'):
                (root/'manuals.md').write_text(data,encoding='utf8')
                with self.assertRaises(ValueError):
                    guide.index(root)

    def test_lazy_unicode_cli_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as wd:
            output = subprocess.check_output(
                [sys.executable,'-I','-B',str(SW/'manual.py'),'--find','欠约束'],
                encoding='utf8',cwd=wd)
            self.assertIn('sketch',output)
            self.assertNotIn('SpanY',output)


if __name__ == '__main__':
    unittest.main()
