#!/usr/bin/env python3
"""Exercise helper build source identity without substituting a compiler."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[3]
SCRIPT=ROOT/'tools/build-dx9-host-cross.py'
VERSION_INPUTS=('tools/build-dx9-host-cross.py','OptiScaler/resource.h',
                'tools/pe_version.py','tools/pe-version-resource.rc.in')


class HelperBuildSource(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.assertTrue(SCRIPT.is_file(),'Reusable helper build source validation is missing')
        spec=importlib.util.spec_from_file_location('helper_builder',SCRIPT);self.builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.builder)
        self.host=self.root/'tools/dx9-x86/host.cpp';self.host.parent.mkdir(parents=True)
        self.host.write_text('#include "dx9_wire.h"\nint main() { return 0; }\n')
        self.wire=self.host.with_name('dx9_wire.h');self.wire.write_text('#pragma once\n')
        self.copy_recipe_inputs()

    def copy_recipe_inputs(self):
        self.recipe_inputs=[]
        for relative in VERSION_INPUTS:
            target=self.root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/relative,target);self.recipe_inputs.append(target)

    def archive(self):
        revision='a'*40;(self.root/'SOURCE_REVISION.txt').write_text(revision+'\n')
        rows=[{'path':str(p.relative_to(self.root)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in (self.host,self.wire,*self.recipe_inputs)]
        (self.root/'SOURCE-SHA256.json').write_text(json.dumps({'schema':1,'revision':revision,'files':rows}))
        return revision

    def test_archive_requires_matching_full_marker_and_hashes(self):
        revision=self.archive();actual,hashes=self.builder.checked_sources(self.root,None)
        self.assertEqual(actual,revision);self.assertEqual(hashes['tools/dx9-x86/host.cpp'],hashlib.sha256(self.host.read_bytes()).hexdigest())
        self.wire.write_text('changed')
        with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,None)

    def test_archive_cannot_be_relabelled(self):
        self.archive()
        with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,'b'*40)

    def test_archive_requires_every_version_dependency(self):
        self.archive()
        for relative in VERSION_INPUTS:
            with self.subTest(relative=relative):
                path=self.root/relative;original=path.read_bytes()
                path.unlink()
                with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,None)
                path.write_bytes(original+b'\n# changed fixture dependency\n')
                with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,None)
                path.write_bytes(original)
        _,hashes=self.builder.checked_sources(self.root,None)
        self.assertTrue(set(VERSION_INPUTS).issubset(hashes))

    def test_missing_archive_identity_rejected(self):
        with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,None)

    def test_duplicate_manifest_source_rejected(self):
        self.archive();path=self.root/'SOURCE-SHA256.json';data=json.loads(path.read_text());data['files'].append(data['files'][0]);path.write_text(json.dumps(data))
        with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,None)

    def test_unrelated_parent_git_does_not_replace_archive_marker(self):
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        archive=self.root/'archive';archive.mkdir();self.root=archive
        self.host=archive/'tools/dx9-x86/host.cpp';self.host.parent.mkdir(parents=True);self.host.write_text('#include "dx9_wire.h"\n')
        self.wire=self.host.with_name('dx9_wire.h');self.wire.write_text('#pragma once\n');self.copy_recipe_inputs();revision=self.archive()
        self.assertEqual(self.builder.checked_sources(self.root,None)[0],revision)

    def test_git_matches_committed_sources_and_rejects_dirty_inputs(self):
        subprocess.run(['git','init','-q',str(self.root)],check=True)
        subprocess.run(['git','-C',str(self.root),'add','.'],check=True)
        subprocess.run(['git','-C',str(self.root),'-c','user.name=fixture','-c','user.email=fixture@example.invalid','commit','-q','-m','fixture'],check=True)
        revision=subprocess.check_output(['git','-C',str(self.root),'rev-parse','HEAD'],text=True).strip()
        self.assertEqual(self.builder.checked_sources(self.root,None)[0],revision)
        self.host.write_text(self.host.read_text()+'changed\n')
        with self.assertRaises(RuntimeError):self.builder.checked_sources(self.root,revision)


if __name__=='__main__':unittest.main()
