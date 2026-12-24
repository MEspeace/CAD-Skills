"""Installer tests use disposable client trees only. No network or commercial apps."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'setup183'))
from registry import Registry,SKILLS,ExistingSkill,atomic,linked
from environment import discover
from types import SimpleNamespace

class Setup183(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)/"O'Brien 测试"
        self.home.mkdir()
        self.reg=Registry(self.home)
        self.hosts=['codex','claude']
        self.version='a'*16
        self.build(self.version)
    def build(self,vid):
        root=self.reg.version(vid)
        for name,key in SKILLS.items():
            path=root/'suite'/key/name/'SKILL.md'
            path.parent.mkdir(parents=True)
            path.write_bytes((ROOT/key/name/'SKILL.md').read_bytes())
        atomic(root/'config.json',dict(version=vid,python=str(self.reg.data/'environments'/vid/'python.exe')))
    def commit(self,hosts=None,migrate=False,vid=None):
        hosts=hosts or self.hosts
        return self.reg.commit(hosts,self.reg.plan(hosts,migrate),vid or self.version)
    def test_both_and_undo(self):
        self.commit()
        for client in self.hosts:
            for name in SKILLS:
                path=self.reg.slot(client,name)
                self.assertTrue((path/'review.py').exists())
                self.assertIn('name: '+name,(path/'SKILL.md').read_text('utf8'))
        self.reg.rollback()
        self.assertEqual(self.reg.state()['hosts'],{})
        self.assertFalse(self.reg.slot('claude','cad-designer').exists())
    def test_update_keeps_other_client(self):
        self.commit();vid='b'*16;self.build(vid)
        self.commit(['claude'],vid=vid)
        self.assertEqual(self.reg.state()['hosts'],{'codex':self.version,'claude':vid})
        self.reg.rollback()
        self.assertEqual(set(self.reg.state()['hosts'].values()),{self.version})
    def test_unmanaged_and_legacy(self):
        for client in ['codex','legacy','claude']:
            orig=self.reg.slot(client,'cad-draw-2d')
            orig.mkdir(parents=True)
            (orig/'custom.txt').write_bytes(client.encode())
        with self.assertRaises(ExistingSkill):self.commit()
        self.commit(migrate=True)
        self.assertFalse(self.reg.slot('legacy','cad-draw-2d').exists())
        self.reg.rollback()
        for client in ['codex','legacy','claude']:
            self.assertEqual((self.reg.slot(client,'cad-draw-2d')/'custom.txt').read_text(),client)
    def test_user_edit_blocks_update_and_rollback(self):
        self.commit()
        self.reg.slot('claude','sw-designer').joinpath('notes').write_text('mine')
        with self.assertRaises(ExistingSkill):self.reg.plan(self.hosts,False)
        with self.assertRaises(ValueError):self.reg.rollback()
        self.assertTrue(self.reg.slot('codex','cad-plan-2d').is_dir())
    def test_failed_activation_recovers_old_data(self):
        self.commit()
        old=self.reg.state()
        vid='c'*16;self.build(vid)
        actual=Path.rename
        def fail(p,q):
            if 'after' in p.parts and p.name=='cad-designer' and 'before' not in q.parts:
                raise PermissionError('simulated locked folder')
            return actual(p,q)
        with patch.object(Path,'rename',fail),self.assertRaises(PermissionError):
            self.commit(vid=vid)
        self.assertEqual(old,self.reg.state())
        self.assertFalse(self.reg.journal.exists())
        self.reg.plan(self.hosts,False)
    def test_interruption_and_recovery(self):
        self.commit()
        before=self.reg.state()
        vid='d'*16;self.build(vid)
        actual=Path.rename
        def stop(p,q):
            if 'after' in p.parts and p.name=='cad-designer':
                raise InterruptedError()
            return actual(p,q)
        with patch.object(Path,'rename',stop),patch.object(self.reg,'recover'),self.assertRaises(InterruptedError):
            self.commit(vid=vid)
        self.assertTrue(self.reg.journal.is_file())
        reg=Registry(self.home)
        reg.recover();reg.recover()
        self.assertEqual(reg.state(),before)
        reg.plan(self.hosts,False)
    def test_interruption_after_commit(self):
        tid=self.commit()
        atomic(self.reg.journal,dict(operation='apply',id=tid))
        self.reg.recover()
        self.assertEqual(self.reg.state()['head'],tid)
        self.reg.plan(self.hosts,False)
    def test_invalid_paths(self):
        for key in ('..','../other','zzzzzzzzzzzzzzzz'):
            with self.assertRaises(ValueError):self.reg.version(key)
        with self.assertRaises(ValueError):self.reg.slot('codex','../other')
        with patch('registry.linked',side_effect=lambda path: path.name=='.agents' or linked(path)):
            with self.assertRaisesRegex(ValueError,'junction'):self.commit(migrate=True)
    def test_no_native_is_explicit(self):
        a=discover(SimpleNamespace(no_native=True))
        self.assertIsNone(a['autocad'])
        self.assertIsNone(a['solidworks'])
    def test_source_manifest(self):
        paths=(ROOT/'setup183/files.txt').read_text('utf8').splitlines()
        for collection in ['shared/engtokens/template.json','setup183/launch.py','cad/cad-draw-2d/scripts/review190/workflow.py',
                           'native/build.ps1','sw/solidworks-automation/scripts/tree190/build.ps1']:
            self.assertIn(collection,paths)
        self.assertEqual(len(paths),len(set(paths)))
        for key in paths:
            path=ROOT/key
            self.assertTrue(path.resolve().is_relative_to(ROOT) and path.is_file(),key)
            self.assertNotIn(path.suffix.lower(),('.dll','.exe','.dwg','.step','.pdf','.key','.env','.sldprt','.sldasm'))

if __name__=='__main__':unittest.main()
