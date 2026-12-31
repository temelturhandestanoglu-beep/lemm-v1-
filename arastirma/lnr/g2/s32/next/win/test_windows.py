"""Portable source-package and rollback tests. No game launch or network."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

if __package__:
    from . import model_id,package_windows
else:
    import model_id,package_windows

ROOT=Path(os.environ.get('LNR_G2',Path.cwd())).resolve()


def load(source,module):
    spec=importlib.util.spec_from_file_location(module,source)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store=tempfile.TemporaryDirectory(prefix='Ölçüm ıİ ')
        cls.addClassCleanup(store.cleanup)
        root=Path(store.name)
        model=ROOT/'s32/next/models/c7.lnr'
        cls.info=package_windows.make(ROOT,model,root/'source.zip')
        cls.repeat=package_windows.make(ROOT,model,root/'repeat.zip')
        cls.template=root/'Hazır'
        with zipfile.ZipFile(root/'source.zip') as z:
            z.extractall(cls.template)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix='İkinci kurulum ')
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'Kişisel deneme'
        shutil.copytree(self.template,self.root)
        self.win=load(self.root/'win.py','lng3_installer')
        self.pkg,self.model=self.info['package'],self.info['model']
        self.meta=self.win.package(self.root,self.pkg)
        self.pin=model_id.checked(self.root,self.meta)
        self.home=self.win.directory(self.root/'local')

    def issue(self):
        folder=self.win.directory(self.home/'active')
        for key in self.win.NATIVE|self.win.RUNTIME:
            value=(self.root/'selected.lnr').read_bytes() if key=='weights.lnr' else key.encode()
            self.win.deposit(folder/key,value)
        self.win.issue(folder,'active',self.pkg,self.model)
        return folder

    def test_deterministic(self):
        self.assertEqual(self.info,self.repeat)
        self.assertEqual(self.meta['candidate']['name'],'c7')
        self.assertEqual(self.meta['candidate']['version'],7)
        self.assertIn(self.model.encode(),self.pin)
        self.assertTrue(self.meta['pin'])
        self.assertFalse(any(f.endswith(('.exe','.dll','.map','.png','.zip','.sol','.wav','.g2'))
                             for f in self.meta['files']))
        self.assertIn(self.pkg,(self.root/'LNR.ps1').read_text('ascii'))
        self.assertIn("'Uzun'",(self.root/'LNR.ps1').read_text('ascii'))
        self.assertIn('winport::load()',(self.root/'game/bridge.cpp').read_text())
        self.assertIn('LNR session ',(self.root/'game/bridge.cpp').read_text())
        self.assertIn('_O_BINARY',(self.root/'runtime/cpu.cpp').read_text())

    def test_reject_legacy_and_alias(self):
        target=self.root/'selected.lnr'
        data=target.read_bytes()
        for alias in ('g32','s32'):
            with self.assertRaises(ValueError):
                model_id.parse(data,alias)
        for bad in ((ROOT/'s32/models/g32.g2').read_bytes(),(ROOT/'models/s32.g2').read_bytes(),
                    (ROOT/'s32/next/models/c3.lnr').read_bytes(),data[:-1],data[:8]+b'\0'*4+data[12:]):
            with self.subTest(sha=package_windows.sha(bad)):
                target.write_bytes(bad)
                with self.assertRaises(ValueError):
                    model_id.checked(self.root,self.meta)
                with self.assertRaises(ValueError):
                    self.win.package(self.root,self.pkg)

    def test_offline_cache(self):
        cache=self.home/'cache-test'
        digest=self.win.sha(b'fixed')
        def expected(b):
            return self.win.sha(b)==digest
        with self.assertRaises(FileNotFoundError):
            self.win.fetch(None,cache,expected,True)
        self.win.deposit(cache,b'fixed')
        self.win.fetch(None,cache,expected,True)
        cache.write_bytes(b'other')
        with self.assertRaises(ValueError):
            self.win.fetch(None,cache,expected,True)

    def test_interrupted(self):
        with mock.patch.object(self.win,'native_inputs',side_effect=InterruptedError), \
             mock.patch.object(sys,'path',[str(self.root),str(self.root/'game'),*sys.path]):
            with self.assertRaises(InterruptedError):
                self.win.prepare(self.pkg,self.meta,self.pin,True)
        self.assertFalse((self.home/'active').exists())
        self.assertFalse((self.home/'stock').exists())
        self.assertFalse(list(self.home.glob('build-*')))

    def test_locked_rollback_and_reinstall(self):
        for _ in range(2):
            folder=self.issue()
            with self.win.lock(self.home):
                with self.assertRaises(OSError):
                    with self.win.lock(self.home):
                        self.win.rollback(self.home,self.pkg,self.model)
                self.assertTrue((folder/'neverball.exe').exists())
            with self.win.lock(self.home):
                self.assertTrue(self.win.rollback(self.home,self.pkg,self.model)['removed'])
            self.assertFalse(folder.exists())

    def test_unowned_or_changed_files(self):
        folder=self.issue()
        extra=folder/'kişisel veri'
        self.win.deposit(extra,b'private')
        with self.assertRaises(ValueError):
            self.win.rollback(self.home,self.pkg,self.model)
        self.assertEqual(extra.read_bytes(),b'private')
        extra.rename(self.home/'preserved')
        (folder/'neverball.exe').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.win.rollback(self.home,self.pkg,self.model)
        self.assertTrue((folder/'weights.lnr').exists())

    def test_source_and_platform(self):
        with self.assertRaises(ValueError):
            self.win.package(self.root,'0'*64)
        (self.root/'record.py').write_text('# changed')
        with self.assertRaises(ValueError):
            self.win.package(self.root,self.pkg)
        if os.name!='nt':
            with mock.patch.object(sys,'argv',['win.py','kontrol','--package',self.pkg]):
                with self.assertRaisesRegex(SystemExit,'Windows x64'):
                    self.win.main()


if __name__=='__main__':
    unittest.main()
