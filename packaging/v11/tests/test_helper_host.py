#!/usr/bin/env python3
"""Explicit rebuilt helper identity; synthetic PE parser fixtures never execute."""
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest

import fixtures

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('helper_finalizer',ROOT/'packaging/v11/finalize.py')
finalizer=importlib.util.module_from_spec(spec);spec.loader.exec_module(finalizer)
NAME='OptiScalerDx9Host.exe';SOURCE='opennr/x86/'+NAME;REVISION='1234567890abcdef1234567890abcdef12345678'


class HelperHostContract(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.root=Path(self.directory.name)

    def image(self,name=NAME,machine=0x8664,dll=False):
        data=bytearray(fixtures.pe_bytes([],machine))
        if dll:struct.pack_into('<H',data,0x80+22,struct.unpack_from('<H',data,0x80+22)[0]|0x2000)
        path=self.root/name;path.write_bytes(data);return path

    def payload(self,path=None,digest=None,revision=None):
        self.assertTrue(hasattr(finalizer,'helper_host_payload'),'Explicit helper-host identity is not implemented')
        return finalizer.helper_host_payload(path,digest,revision)

    def test_omission_keeps_separate_legacy_pin_path(self):
        self.assertIsNone(self.payload())

    def test_valid_candidate_retains_full_identity_and_fixed_paths(self):
        path=self.image();record=self.payload(path,finalizer.sha(path),REVISION)
        self.assertEqual(record,dict(path=NAME,source=SOURCE,architecture='x64',sha256=finalizer.sha(path),
            bytes=path.stat().st_size,source_revision=REVISION,inherited_pinned_binary=False,rebuilt=True))

    def test_partial_claims_and_invalid_hash_or_revision_are_rejected(self):
        path=self.image();digest=finalizer.sha(path)
        for candidate,sha,revision in [(None,digest,REVISION),(path,None,REVISION),(path,digest,None),
            (path,'f'*64,REVISION),(path,digest,'short'),(path,digest,'g'*40),(path,digest,'a'*41)]:
            with self.subTest(candidate=candidate,sha=sha,revision=revision),self.assertRaises(RuntimeError):
                self.payload(candidate,sha,revision)

    def test_correct_name_is_required(self):
        path=self.image('other.exe')
        with self.assertRaises(RuntimeError):self.payload(path,finalizer.sha(path),REVISION)

    def test_linked_input_is_rejected(self):
        real=self.image('real.exe');alias=self.root/NAME;alias.symlink_to(real)
        with self.assertRaises(RuntimeError):self.payload(alias,finalizer.sha(real),REVISION)

    def test_x86_or_dll_roles_are_rejected(self):
        for machine,dll in [(0x14c,False),(0x8664,True)]:
            path=self.image(machine=machine,dll=dll)
            with self.subTest(machine=machine,dll=dll),self.assertRaises(RuntimeError):self.payload(path,finalizer.sha(path),REVISION)

    def test_malformed_pe_and_section_bounds_are_rejected(self):
        path=self.root/NAME
        bad=bytearray(fixtures.pe_bytes([],0x8664));struct.pack_into('<I',bad,0x188+20,0xfffffff0)
        for data in [b'',b'not PE',b'MZ'+b'\0'*100,fixtures.pe_bytes([],0x8664)[:0xa0],bytes(bad)]:
            path.write_bytes(data)
            with self.subTest(length=len(data)),self.assertRaises(RuntimeError):self.payload(path,finalizer.sha(path),REVISION)

    def test_changed_file_is_not_relabelled_as_supplied_identity(self):
        path=self.image();digest=finalizer.sha(path);path.write_bytes(path.read_bytes()+b'changed')
        with self.assertRaises(RuntimeError):self.payload(path,digest,REVISION)

    def test_component_record_retains_helper_revision_but_not_user_path(self):
        stage=self.root/'stage';(stage/'installer').mkdir(parents=True)
        (stage/'installer/tr-TR.json').write_bytes((ROOT/'packaging/h024/overlay/installer/tr-TR.json').read_bytes())
        data=bytearray(fixtures.pe_bytes([],0x8664));struct.pack_into('<H',data,0x80+22,0x2022)
        for name in ['OptiScaler.dll','x86/d3d9.dll','x86/dxgi.dll','x86/opengl32.dll']:
            path=stage/'opennr'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        host=stage/SOURCE;host.write_bytes(fixtures.pe_bytes([],0x8664))
        helper=self.payload(host,finalizer.sha(host),REVISION)
        catalog=finalizer.component_catalog(stage,[],dict(source_revision='a'*40,helper_host=helper))
        bridge=next(x for x in catalog['components'] if x['id']=='bridges')
        self.assertEqual(bridge['helper_host'],helper)
        self.assertEqual(bridge['version'],'1.1-helper')
        record=next(x for x in bridge['files'] if x['path']==NAME)
        self.assertEqual((record['source'],record['selector'],record['scope'],record['architecture']),
                         (SOURCE,'x86','runtime','x64'))
        self.assertNotIn(str(self.root),json.dumps(catalog))


if __name__=='__main__':unittest.main()
