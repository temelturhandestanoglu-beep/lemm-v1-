"""Portable negative controls. These tests never simulate Windows gameplay."""
from pathlib import Path
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile

import pack
import win

ROOT=Path(os.environ.get('LNR_G2',Path.cwd())).resolve()
sys.path.insert(0,str(ROOT/'s32'))
import identity


class Portable(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="İz ve gölge ıŞ ")
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.target=self.base/'Ölçüm Türkçe'
        self.zip=self.base/'Özgün S32.zip'
        self.packed=pack.make(ROOT,'s32',self.zip)
        with zipfile.ZipFile(self.zip) as f:
            f.extractall(self.target)
        self.meta=win.package(self.target,self.packed['package'])
        self.selected=self.target/'selected.g2'
        self.raw=self.selected.read_bytes()
        self.private=win.directory(self.target/'local')

    def issue(self):
        folder=self.private/'active'
        folder.mkdir()
        for name in win.NATIVE|win.RUNTIME:
            win.deposit(folder/name,self.raw if name=='weights.g2' else name.encode())
        win.issue(folder,'active',self.packed['package'],self.packed['model'])
        return folder

    def remove(self):
        return win.rollback(self.private,self.packed['package'],self.packed['model'])

    def test_pack_replay(self):
        self.assertEqual(self.packed,pack.make(ROOT,'s32',self.base/'repeat.zip'))
        self.assertIn(identity.ORIGINAL.encode(),win.candidate(self.target,self.meta,identity))
        self.assertFalse(any(p.lower().endswith(('.dll','.exe','.rgba','.sol','.pt','.map','.png'))
                             for p in self.meta['files']))
        self.assertNotEqual(self.packed['model'],self.packed['package'])
        for _ in range(2):
            folder=self.issue()
            self.assertTrue(self.remove()['removed'])
            self.assertFalse(folder.exists())

    def test_invalid_weights(self):
        altered=bytearray(self.raw)
        altered[25]^=1
        fnv=2166136261
        for b in altered[20:]:fnv=((fnv^b)*16777619)&0xffffffff
        altered[16:20]=struct.pack('<I',fnv)
        self.assertNotEqual(identity.parse(altered)['sha256'],identity.ORIGINAL)
        cases=[b'', self.raw[:39], self.raw[:-1]+bytes([self.raw[-1]^1]),
               self.raw[:4]+struct.pack('<I',3)+self.raw[8:],
               self.raw[:8]+struct.pack('<I',16)+self.raw[12:],
               (ROOT/'models/fast.g2').read_bytes(),altered]
        for data in cases:
            with self.subTest(length=len(data)):
                self.selected.write_bytes(data)
                with self.assertRaises(ValueError):
                    win.package(self.target,self.packed['package'])
                with self.assertRaises(ValueError):
                    win.candidate(self.target,self.meta,identity)
        self.selected.unlink()
        with self.assertRaises(FileNotFoundError):
            win.package(self.target,self.packed['package'])

    def test_wrong_package(self):
        with self.assertRaises(ValueError):
            win.package(self.target,'0'*64)
        (self.target/'port.h').write_bytes(b'')
        with self.assertRaises(ValueError):
            win.package(self.target,self.packed['package'])

    def test_unknown_file(self):
        folder=self.issue()
        outsider=folder/'not-owned.dat'
        outsider.write_bytes(b'untouched')
        with self.assertRaises(ValueError):
            self.remove()
        self.assertEqual(outsider.read_bytes(),b'untouched')
        self.assertEqual((folder/'weights.g2').read_bytes(),self.raw)

    def test_foreign_link(self):
        folder=self.issue()
        outside=self.base/'foreign'
        outside.write_bytes(b'owner')
        p=folder/'neverball.exe'
        p.unlink()
        try:
            os.link(outside,p)
        except OSError:
            self.skipTest('Filesystem lacks hardlinks')
        with self.assertRaises(ValueError):
            self.remove()
        self.assertEqual(outside.read_bytes(),b'owner')

    def test_damaged_receipt(self):
        folder=self.issue()
        (folder/'owner.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            self.remove()
        self.assertTrue((folder/'neverball.exe').exists())

    def test_wrong_valid_model(self):
        folder=self.issue()
        (folder/'weights.g2').write_bytes((ROOT/'models/fast.g2').read_bytes())
        with self.assertRaises(ValueError):
            self.remove()
        self.assertTrue((folder/'neverball.exe').exists())

    def test_lock(self):
        folder=self.issue()
        with win.lock(self.private):
            with self.assertRaises(OSError):
                with win.lock(self.private):
                    self.remove()
        self.assertTrue(folder.exists())
        with win.lock(self.private):
            self.assertTrue(self.remove()['removed'])

    def test_manifest_and_files(self):
        folder=self.issue()
        (folder/'g2cpu.exe').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.remove()
        self.assertEqual((folder/'weights.g2').read_bytes(),self.raw)


if __name__=='__main__':
    unittest.main()
