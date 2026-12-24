"""Read-only CAD workspace tests. Synthetic artifacts and fault injection use a temporary directory."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'cad/cad-draw-2d/scripts'
sys.path.insert(0, str(SCRIPTS))
import checkpoint180 as cp

NAMES = ('sheet.dwg', 'sheet.pdf', 'readback.dxf', 'measured.json')


def files(path):
    return {f.relative_to(path).as_posix(): f.read_bytes()
            for f in path.rglob('*') if f.is_file()}


def populate(path, version):
    for n in NAMES:
        (path / n).write_bytes(version + n.encode())
    (path / '未填栏').mkdir()
    (path / '模型').mkdir()
    (path / '模型' / '本地试验.txt').write_bytes(version)
    (path / 'empty.log').touch()
    return {'count': 4}


def repair(before, stage):
    if list(stage.iterdir()):
        raise RuntimeError('unexpected object')
    return populate(stage, b'B')


def check(stage):
    evidence = dict(zip(('dwg', 'pdf', 'readback'),
                        [hashlib.sha256((stage / n).read_bytes()).hexdigest() for n in NAMES[:3]]))
    evidence['checks'] = 12
    return dict(status='REVIEW', approved=False, evidence=evidence)


def directory_alias(link, target):
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if os.name != 'nt':
            raise
        # The unprivileged Windows test account may create junctions, not symlinks.
        command = ('New-Item -ItemType Junction -Path $env:CP_TEST_LINK '
                   '-Target $env:CP_TEST_TARGET -ErrorAction Stop | Out-Null')
        subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                       env=dict(os.environ, CP_TEST_LINK=str(link), CP_TEST_TARGET=str(target)),
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True,
                       timeout=15)


class SnapshotCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Resolve the OS temp base first. Some platforms symlink /tmp.
        base = Path(temp.name).resolve()
        self.src = base / 'input'
        self.root = base / '工作区'
        self.arch = self.root / '.history180'
        self.root.mkdir()
        self.src.mkdir()
        populate(self.src, b'A')
        self.original = files(self.src)
        (self.root / 'foreign.txt').write_bytes(b'private')
        self.first = cp.init(self.root, self.src)
        self.assertEqual(self.first['status'], 'READY', self.first)
        self.start = self.first['revision']
        self.old = cp.current(self.root)

    def unchanged(self):
        self.assertEqual(files(self.src), self.original)
        self.assertEqual(files(self.old), self.original)
        self.assertEqual(cp.status(self.root)['revision'], self.start)
        self.assertEqual((self.root / 'foreign.txt').read_bytes(), b'private')

    def update(self, build=repair, verify=check):
        return cp.transact(self.root, self.start, 'replace identified mark', build, verify)

    def test_preserves_every_file_and_empty_folder(self):
        self.assertTrue((self.old / '未填栏').is_dir())
        self.assertEqual(files(self.old), self.original)
        self.assertFalse(self.first['can_rollback'])
        self.assertEqual(cp.rollback(self.root, self.start)['status'], 'HOLD')
        self.assertEqual(cp.init(self.root, self.src)['status'], 'HOLD')
        self.unchanged()

    def test_source_is_project_root(self):
        self.assertEqual(cp.init(self.src, self.src)['status'], 'READY')
        self.assertEqual(files(cp.current(self.src)), self.original)

    def test_success_rollback_and_aba_guard(self):
        result = self.update()
        self.assertEqual(result['status'], 'REVIEW', result)
        self.assertFalse(result['approved'])
        self.assertEqual(result['rollback'], self.start)
        current = cp.current(self.root)
        self.assertEqual(result['evidence']['measured'],
                         hashlib.sha256((current / 'measured.json').read_bytes()).hexdigest())
        self.assertNotEqual(files(current), self.original)
        self.assertEqual(cp.rollback(self.root, self.start)['status'], 'HOLD')
        self.assertEqual(cp.current(self.root), current)
        back = cp.rollback(self.root, result['revision'])
        self.assertEqual(back['status'], 'ROLLED_BACK')
        self.assertNotIn(back['revision'], (self.start, result['revision']))
        self.assertEqual(back['snapshot'], self.first['snapshot'])
        self.assertEqual(cp.current(self.root), self.old)
        self.assertFalse(back['can_rollback'])
        self.assertEqual(self.update()['status'], 'HOLD')
        self.assertEqual(files(current)['sheet.dwg'], b'Bsheet.dwg')
        self.assertEqual(files(self.old), self.original)
        self.assertEqual(files(self.src), self.original)

    def test_two_steps_go_back_not_forward(self):
        v2 = self.update()
        path2 = cp.current(self.root)
        v3 = cp.transact(self.root, v2['revision'], 'another',
                         lambda _, stage: populate(stage, b'C'), check)
        self.assertEqual(cp.current(self.root).joinpath('sheet.dwg').read_bytes(), b'Csheet.dwg')
        step = cp.rollback(self.root, v3['revision'])
        self.assertEqual(cp.current(self.root), path2)
        self.assertEqual(step['rollback'], self.start)
        self.assertEqual(cp.rollback(self.root, step['revision'])['status'], 'ROLLED_BACK')
        self.assertEqual(cp.current(self.root), self.old)

    def test_stale_guard_precedes_build(self):
        for bad in [None, True, '', 'bogus', self.start.upper()]:
            result = cp.transact(self.root, bad, 'why', lambda *_: self.fail(), check)
            self.assertEqual(result['reason'], 'STALE_REVISION')
        self.unchanged()

    def test_unproven_replies(self):
        for payload in [None, False, {}, {'status': 'PASS'}, {'approved': True},
                        {'status': 'REVIEW', 'approved': False}, {'evidence': {}},
                        {'approved': 0}, {'status': 'UNKNOWN'}]:
            def wrong(stage):
                if not isinstance(payload, dict) or not payload or 'status' in payload:
                    return payload
                return dict(check(stage), **payload)
            self.assertEqual(self.update(verify=wrong)['status'], 'HOLD')
        self.unchanged()

    def test_wrong_or_incomplete_evidence(self):
        for key, value in [('dwg', None), ('pdf', 'a'*64), ('readback', 'stale'),
                           ('measured', 'b'*64), ('checks', True), ('checks', 0), ('checks', '12')]:
            def wrong(stage):
                z = check(stage)
                z['evidence'][key] = value
                return z
            self.assertEqual(self.update(verify=wrong)['status'], 'HOLD')
        self.unchanged()

    def test_partial_outputs_never_pass(self):
        for name in NAMES:
            def broken(before, stage):
                repair(before, stage)
                (stage / name).unlink()
                return {}
            self.assertEqual(self.update(broken)['status'], 'HOLD')
        self.unchanged()

    def test_failure_log_no_publication(self):
        def fail(*args):
            raise TimeoutError('CAD operation incomplete')
        for build, verify in [(fail, check), (repair, fail)]:
            result = self.update(build, verify)
            self.assertEqual(result['status'], 'HOLD')
            receipt = self.arch / 'events' / (result['transaction'] + '.failed.json')
            self.assertFalse(json.loads(receipt.read_bytes())['approved'])
        self.unchanged()

    def test_modified_callback_input_is_disposable(self):
        def broken(before, stage):
            self.assertNotEqual(before, self.old)
            (before / 'sheet.dwg').write_bytes(b'wrong write')
            return repair(before, stage)
        self.assertEqual(self.update(broken)['reason'], 'INPUT_EDIT')
        self.unchanged()

    def test_changed_measurement_during_verification(self):
        def broken(stage):
            z = check(stage)
            (stage / 'measured.json').write_bytes(b'changed')
            return z
        self.assertEqual(self.update(verify=broken)['reason'], 'VERIFIER_CHANGED_OUTPUT')
        self.unchanged()

    def test_no_retry_after_callback_failure(self):
        calls = []
        def fail(before, stage):
            calls.append('once')
            repair(before, stage)
            raise OSError('busy')
        self.assertEqual(self.update(fail)['status'], 'HOLD')
        self.assertEqual(calls, ['once'])
        self.unchanged()

    def test_before_pointer_switch_interruption(self):
        with patch.object(cp, '_publish', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.update()
        self.unchanged()
        self.assertEqual(self.update()['status'], 'REVIEW')

    def test_failed_os_pointer_switch(self):
        with patch.object(cp.os, 'replace', side_effect=PermissionError):
            self.assertEqual(self.update()['status'], 'HOLD')
        self.unchanged()
        self.assertEqual(self.update()['status'], 'REVIEW')

    def test_concurrent_writers_and_readers(self):
        start, finish = threading.Event(), threading.Event()
        def block(before, stage):
            start.set()
            if not finish.wait(15):
                raise RuntimeError('test timed out')
            return repair(before, stage)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            work = pool.submit(self.update, block)
            try:
                self.assertTrue(start.wait(5))
                self.assertEqual(cp.current(self.root), self.old)
                self.assertEqual(self.update()['reason'], 'BUSY')
                code = ("import sys;sys.path.insert(0,sys.argv[1]);import checkpoint180 as c;"
                        "print(c.rollback(sys.argv[2],sys.argv[3])['reason'])")
                child = subprocess.run([sys.executable,'-B','-c',code, str(SCRIPTS),
                                        str(self.root), self.start], capture_output=True,
                                       text=True, check=True, timeout=10)
                self.assertEqual(child.stdout.strip(), 'BUSY')
            finally:
                finish.set()
            self.assertEqual(work.result()['status'], 'REVIEW')

    def test_corrupt_content_and_malformed_reference(self):
        (self.old / 'empty.log').write_bytes(b'changed')
        self.assertEqual(cp.status(self.root)['status'], 'HOLD')
        with self.assertRaises(ValueError):
            cp.current(self.root)
        (self.old / 'empty.log').write_bytes(b'')
        (self.arch / 'refs' / (self.start + '.json')).write_bytes(b'{}')
        self.assertEqual(cp.status(self.root)['reason'], 'REFERENCE_INTEGRITY')
        self.assertEqual(self.update()['status'], 'HOLD')

    def test_previous_version_checked_again(self):
        v = self.update()
        (self.old / 'extra.txt').write_bytes(b'ghost')
        self.assertEqual(cp.rollback(self.root, v['revision'])['status'], 'HOLD')
        self.assertEqual(cp.status(self.root)['revision'], v['revision'])

    def test_hard_link_rejected(self):
        def linked(before, stage):
            repair(before, stage)
            os.link(self.src / 'sheet.dwg', stage / 'alias')
            return {}
        self.assertEqual(self.update(linked)['reason'], 'UNSAFE_FILE alias')
        self.unchanged()

    def test_symlink_and_reparse_point(self):
        link = self.src / 'unsafe'
        directory_alias(link, self.root)
        self.assertEqual(cp.init(self.root.parent / 'other', self.src)['reason'], 'LINK unsafe')
        if link.is_symlink():
            link.unlink()
        else:
            self.assertTrue(link.samefile(self.root))
            link.rmdir()
        fake = self.root.parent / 'fake'
        directory_alias(fake, self.root)
        self.assertEqual(cp.rollback(fake, self.start)['reason'], 'LINK fake')
        self.unchanged()

    def test_staged_alias_rejected(self):
        def linked(before, stage):
            repair(before, stage)
            directory_alias(stage / 'linked', self.src)
            return {}
        self.assertEqual(self.update(linked)['reason'], 'LINK linked')
        self.unchanged()

    def test_inconsistent_build_or_verification(self):
        for payload in [{'success': False}, {'ok': False}, {'status': 'BUSY'},
                        {'status': 'TIMEOUT'}, {'approved': True}]:
            def broken(before, stage):
                repair(before, stage)
                return payload
            self.assertEqual(self.update(broken)['reason'], 'BUILD_FAILED')
        def conflicting(stage):
            return dict(check(stage), errors=['missing projected edge'])
        self.assertEqual(self.update(verify=conflicting)['reason'], 'VERIFICATION_FAILED')
        self.unchanged()
