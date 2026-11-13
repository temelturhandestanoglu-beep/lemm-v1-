"""Behavior checks for the full 1.5.6 assembler and exact source export."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[1]

def module():
    path=HERE/'build.py'
    if not path.exists():return None
    spec=importlib.util.spec_from_file_location('v156build',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class FullBuilderTests(unittest.TestCase):
    def test_current_catalog_replaces_stale_helper_build_identity(self):
        b=module();self.assertIsNotNone(b,'Full 1.5.6 assembler is absent')
        spec=importlib.util.spec_from_file_location('pefixture',ROOT/'packaging/v11/tests/fixtures.py');fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
        with tempfile.TemporaryDirectory() as td:
            package=Path(td)
            for source in ('opennr/OptiScaler.dll','opennr/MochizukiNrRuntime.dll','opennr/x86/OptiScalerDx9Host.exe'):
                path=package/source;path.parent.mkdir(parents=True,exist_ok=True)
                data=bytearray(fx.pe_bytes(['kernel32.dll'],0x8664))
                if path.suffix=='.dll':data[0x96:0x98]=(0x2022).to_bytes(2,'little')
                path.write_bytes(data)
            catalog=dict(schema=1,product='Lemmylevni',series='1.1',source_revision='0'*40,components=[
                dict(id='core',version='1.5.5',files=[dict(source='opennr/OptiScaler.dll')]),
                dict(id='mochi',version='pinned-runtime',files=[dict(source='opennr/MochizukiNrRuntime.dll')]),
                dict(id='bridges',version='1.4.1',helper_host=dict(source_revision='0'*40,effective_source_identity={'obsolete':True}),files=[dict(source='opennr/x86/OptiScalerDx9Host.exe')])])
            report=dict(source_revision='a'*40,passed=True,sha256=b.sha(package/'opennr/x86/OptiScalerDx9Host.exe'))
            result=b.refresh_catalog(package,catalog,'a'*40,report)
            self.assertEqual(result['source_revision'],'a'*40)
            self.assertEqual(result['components'][0]['version'],'1.5.6')
            bridge=result['components'][2]
            self.assertEqual(bridge['version'],'1.4.1')
            self.assertEqual(bridge['helper_host']['source_revision'],'a'*40)
            self.assertEqual(bridge['helper_host']['sha256'],report['sha256'])
            self.assertNotIn('effective_source_identity',bridge['helper_host'])
            self.assertEqual(bridge['files'][0]['architecture'],'x64')
            self.assertEqual(bridge['files'][0]['sha256'],report['sha256'])

    def test_host_boundary_must_be_an_actual_named_export(self):
        b=module();self.assertIsNotNone(b)
        import struct
        spec=importlib.util.spec_from_file_location('export_fixture',ROOT/'packaging/v11/tests/fixtures.py');fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'OptiScaler.dll';data=bytearray(fx.pe_bytes([],0x8664));data[0x96:0x98]=(0x2022).to_bytes(2,'little')
            symbol=b'OptiScalerHostPresentBoundary\0';data[0x370:0x370+len(symbol)]=symbol
            path.write_bytes(data)
            with self.assertRaises(RuntimeError):b.require_export(path,'OptiScalerHostPresentBoundary')
            struct.pack_into('<II',data,0x98+112,0x1100,0x100)
            struct.pack_into('<IIHHIIIIIII',data,0x300,0,0,0,0,0x1190,1,1,1,0x1140,0x1150,0x1160)
            struct.pack_into('<I',data,0x340,0x1000);struct.pack_into('<I',data,0x350,0x1170);struct.pack_into('<H',data,0x360,0)
            path.write_bytes(data);b.require_export(path,'OptiScalerHostPresentBoundary')

    def test_source_export_uses_exact_156_identity_and_portable_root(self):
        b=module();self.assertIsNotNone(b,'Full 1.5.6 assembler is absent')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);repo=root/'repo';repo.mkdir()
            subprocess.run(['git','init','-q',str(repo)],check=True)
            (repo/'example.txt').write_text('current source\n')
            (repo/'SOURCE-IDENTITY.json').write_text('{"version":"obsolete"}')
            subprocess.run(['git','-C',str(repo),'add','.'],check=True)
            subprocess.run(['git','-C',str(repo),'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture'],check=True)
            revision=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
            archive=root/'source.zip';b.source_archive(repo,revision,archive)
            with zipfile.ZipFile(archive) as z:
                self.assertTrue(all(name.startswith('Lemmylevni-1.5.6-Kaynak/') for name in z.namelist()))
                prefix='Lemmylevni-1.5.6-Kaynak/'
                identity=json.loads(z.read(prefix+'SOURCE-IDENTITY.json'))
                self.assertEqual(identity['version'],'1.5.6');self.assertEqual(identity['source_revision'],revision)
                self.assertEqual(z.read(prefix+'SOURCE_REVISION.txt').decode().strip(),revision)
                row=next(f for f in identity['files'] if f['path']=='example.txt')
                self.assertEqual(row['sha256'],b.sha(repo/'example.txt'))
                self.assertEqual(z.read(prefix+'example.txt'),b'current source\n')

    def test_same_revision_hash_and_success_required_for_each_fresh_binary(self):
        b=module();self.assertIsNotNone(b,'Full 1.5.6 assembler is absent')
        with tempfile.TemporaryDirectory() as td:
            binary=Path(td)/'OptiScalerDx9Host.exe';binary.write_bytes(b'not PE')
            for report in ({'passed':False},{'passed':True,'fixture':True},{'passed':True,'source_revision':'b'*40,'sha256':'0'*64}):
                with self.assertRaises(RuntimeError):b.checked_binary(binary,report,'a'*40)

if __name__=='__main__':unittest.main()
