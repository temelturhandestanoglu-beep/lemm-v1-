"""Release identity and unchanged dependency provenance; no release binaries synthesized."""
import copy
import importlib.util
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('builder157',HERE/'build.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
spec=importlib.util.spec_from_file_location('pefixture157',b.ROOT/'packaging/v11/tests/fixtures.py')
fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
REVISION='a'*40
RUNTIME='opennr/MochizukiNrRuntime.dll'
EXPORTS=('LmxxfNrGetApi','MochizukiNrGetControlDefaults','MochizukiNrGetFeatures',
         'MochizukiNrGetInfo','MochizukiNrSetControls','MochizukiNrSetExposure')


def dll_bytes(exports=EXPORTS,*,marker=0,ordinal_base=1):
    """Parser-only PE with real named exports; never executed or packaged."""
    data=bytearray(fx.pe_bytes([],0x8664));data[0x96:0x98]=(0x2022).to_bytes(2,'little')
    struct.pack_into('<II',data,0x98+112,0x1100,0x500)
    struct.pack_into('<IIHH7I',data,0x300,0,0,0,0,0,ordinal_base,len(exports),len(exports),0x1140,0x1180,0x11c0)
    pos=0x400
    for i,symbol in enumerate(exports):
        struct.pack_into('<I',data,0x340+4*i,0x1000)
        struct.pack_into('<I',data,0x380+4*i,pos+0xe00)
        struct.pack_into('<H',data,0x3c0+2*i,i)
        name=symbol.encode()+b'\0';data[pos:pos+len(name)]=name;pos+=len(name)
    data[-1]=marker
    return bytes(data)


def evidence(path):
    return dict(passed=True,source_revision=REVISION,source_commit=REVISION,
                source_unchanged=True,sha256=b.sha(path),bytes=path.stat().st_size)


def fixture_catalog(package):
    def put(source,data):
        path=package/source;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        return dict(source=source,**b.v155.file_identity(path))
    core=put('opennr/OptiScaler.dll',dll_bytes(('OptiScalerHostPresentBoundary',)))
    runtime=put(RUNTIME,dll_bytes())
    asset=put('opennr/NR/programs/pack.nrx',b'pinned model program')
    host=put('opennr/x86/OptiScalerDx9Host.exe',fx.pe_bytes([],0x8664))
    return dict(source_revision=b.BASE_REVISION,components=[
        dict(id='core',version='1.5.6',files=[core]),
        dict(id='mochi',version='pinned-runtime',files=[runtime,asset]),
        dict(id='bridges',files=[host],helper_host=dict(source=host['source'],
            source_revision=b.BASE_REVISION,sha256=host['sha256'],rebuilt=True,
            build=dict(source_revision=b.BASE_REVISION)))])


class BuilderTests(unittest.TestCase):
    def test_rejects_wrong_base_before_extraction(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'base.zip';path.write_bytes(b'wrong zip')
            with self.assertRaisesRegex(RuntimeError,'baseline ZIP'):
                b.extract_base(path,Path(td)/'output')
            self.assertFalse((Path(td)/'output').exists())

    def test_failed_stale_or_fixture_tests_rejected_before_binary(self):
        good=dict(passed=True,version='1.5.7',source_revision='a'*40)
        for delta in (dict(passed=False),dict(version='1.5.6'),dict(source_revision='b'*40),dict(fixture_payload=True)):
            report={**good,**delta}
            with self.assertRaisesRegex(RuntimeError,'test report'):
                b.validate_evidence(Path('does-not-exist'),{},report,'a'*40)

    def test_cli_requires_runtime_build_directory(self):
        result=subprocess.run([sys.executable,str(HERE/'build.py'),'--base-zip','unused',
            '--core-dir','unused','--test-report','unused','--out','unused','--revision',REVISION],
            capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
        self.assertIn('--runtime-dir',result.stderr)

    def runtime_validator(self):
        validate=getattr(b,'validate_runtime_evidence',None)
        self.assertTrue(callable(validate),'runtime build evidence is not validated')
        return validate

    def test_runtime_requires_actual_named_exports(self):
        validate=self.runtime_validator()
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'MochizukiNrRuntime.dll';path.write_bytes(dll_bytes())
            self.assertEqual(validate(path,evidence(path),REVISION),b.v155.file_identity(path))
            for missing in EXPORTS:
                with self.subTest(missing=missing):
                    data=bytearray(dll_bytes(tuple(s for s in EXPORTS if s!=missing)))
                    # A loose string in the binary is not an exported API.
                    raw=missing.encode()+b'\0';data[0xa00:0xa00+len(raw)]=raw;path.write_bytes(data)
                    with self.assertRaisesRegex(RuntimeError,'export'):
                        validate(path,evidence(path),REVISION)

    def test_runtime_rejects_failed_fixture_stale_or_mismatched_build(self):
        validate=self.runtime_validator()
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'MochizukiNrRuntime.dll';path.write_bytes(dll_bytes())
            good=evidence(path)
            for delta in (dict(passed=False),dict(fixture=True),dict(source_revision='b'*40),
                          dict(source_commit='b'*40),dict(source_unchanged=False),
                          dict(sha256='0'*64),dict(bytes=1)):
                with self.subTest(delta=delta),self.assertRaises(RuntimeError):
                    validate(path,{**good,**delta},REVISION)
            no_pass=good.copy();no_pass.pop('passed')
            with self.assertRaises(RuntimeError):validate(path,no_pass,REVISION)

    def test_catalog_updates_only_runtime_and_preserves_helper_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            package=Path(td);catalog=fixture_catalog(package);old=copy.deepcopy(catalog)
            runtime=package/RUNTIME;runtime.write_bytes(dll_bytes(marker=1));report=evidence(runtime)
            # A rebuilt runtime with the same API must replace its baseline record.
            try:result=b.refresh_catalog(package,catalog,REVISION,report)
            except TypeError:self.fail('catalog cannot accept fresh runtime evidence')
            self.assertEqual(catalog,old)
            self.assertEqual(result['source_revision'],REVISION)
            self.assertEqual(result['components'][0]['version'],'1.5.7')
            mochi=result['components'][1]
            self.assertEqual(mochi['files'][0]['sha256'],b.sha(runtime))
            self.assertEqual(mochi['files'][0]['exports_sha256'],old['components'][1]['files'][0]['exports_sha256'])
            self.assertEqual(mochi['runtime_build']['source_revision'],REVISION)
            self.assertEqual(mochi['runtime_build']['build'],report)
            self.assertTrue(mochi['runtime_build']['rebuilt'])
            self.assertEqual(mochi['files'][1],old['components'][1]['files'][1])
            helper=result['components'][2]['helper_host']
            self.assertEqual(helper['source_revision'],b.BASE_REVISION)
            self.assertFalse(helper['rebuilt']);self.assertTrue(helper['inherited_pinned_binary'])
            self.assertEqual(helper['inherited_from_package_sha256'],b.BASE_SHA256)

    def test_catalog_rejects_other_nr_assets_wrong_evidence_and_changed_api(self):
        self.runtime_validator()
        with tempfile.TemporaryDirectory() as td:
            package=Path(td);catalog=fixture_catalog(package);runtime=package/RUNTIME
            runtime.write_bytes(dll_bytes(marker=1));report=evidence(runtime)
            for component,index in ((1,1),(2,0)):
                row=catalog['components'][component]['files'][index];path=package/row['source'];old=path.read_bytes()
                path.write_bytes(old+b'changed')
                with self.assertRaisesRegex(RuntimeError,'inherited component changed'):
                    b.refresh_catalog(package,catalog,REVISION,report)
                path.write_bytes(old)
            bad=copy.deepcopy(catalog);bad['components'][2]['helper_host']['source_revision']=REVISION
            with self.assertRaisesRegex(RuntimeError,'inherited helper identity'):
                b.refresh_catalog(package,bad,REVISION,report)
            with self.assertRaises(RuntimeError):b.refresh_catalog(package,catalog,REVISION,{**report,'source_revision':'b'*40})
            for data in (dll_bytes(EXPORTS+('UnexpectedApi',),marker=1),dll_bytes(marker=1,ordinal_base=2)):
                runtime.write_bytes(data)
                with self.assertRaisesRegex(RuntimeError,'export.*identity'):
                    b.refresh_catalog(package,catalog,REVISION,evidence(runtime))
            runtime.write_bytes(dll_bytes())
            with self.assertRaisesRegex(RuntimeError,'unchanged baseline'):
                b.refresh_catalog(package,catalog,REVISION,evidence(runtime))

    def test_catalog_requires_one_exact_mochi_runtime_and_retains_core_api(self):
        self.runtime_validator()
        with tempfile.TemporaryDirectory() as td:
            package=Path(td);catalog=fixture_catalog(package);runtime=package/RUNTIME
            runtime.write_bytes(dll_bytes(marker=1));report=evidence(runtime)
            for count in (0,2):
                bad=copy.deepcopy(catalog);rows=bad['components'][1]['files'];runtime_row=rows.pop(0)
                rows.extend([runtime_row]*count)
                with self.assertRaisesRegex(RuntimeError,'one Mochi runtime'):
                    b.refresh_catalog(package,bad,REVISION,report)
            bad=copy.deepcopy(catalog);bad['components'][1]['id']='other'
            with self.assertRaisesRegex(RuntimeError,'one Mochi runtime'):
                b.refresh_catalog(package,bad,REVISION,report)
            (package/'opennr/OptiScaler.dll').write_bytes(dll_bytes(('OptiScalerHostPresentBoundary','UnexpectedApi')))
            with self.assertRaisesRegex(RuntimeError,'export.*identity'):
                b.refresh_catalog(package,catalog,REVISION,report)

    def test_build_info_replaces_old_runtime_evidence_but_retains_inherited_identity(self):
        refresh=getattr(b,'refresh_build_info',None)
        self.assertTrue(callable(refresh),'runtime provenance is not refreshed as one release record')
        old=dict(mochi_runtime_sha256='old-runtime',mochi_runtime_source_revision=b.BASE_REVISION,
                 mochi_build=dict(source_revision=b.BASE_REVISION),
                 x86_transport=[dict(sha256='proxy-pin',source_revision=b.BASE_REVISION,rebuilt=True)])
        original=copy.deepcopy(old)
        helper=dict(sha256='helper-pin',source_revision=b.BASE_REVISION,rebuilt=False)
        catalog=dict(components=[dict(id='bridges',helper_host=helper)])
        identities=dict(core=dict(sha256='new-core'),runtime=dict(sha256='new-runtime'))
        reports={name:dict(source_revision=REVISION,sha256=row['sha256'],passed=True)
                 for name,row in identities.items()}
        tests=dict(source_revision=REVISION,passed=True)
        info=refresh(old,catalog,REVISION,identities,reports,tests,'tests-pin')
        self.assertEqual(old,original)
        self.assertEqual(info['mochi_runtime_sha256'],'new-runtime')
        self.assertEqual(info['mochi_runtime_source_revision'],REVISION)
        self.assertEqual(info['mochi_build'],reports['runtime'])
        self.assertEqual(info['optiscaler_build'],reports['core'])
        self.assertEqual(info['rebuilt_components'],['core','runtime'])
        self.assertEqual(info['helper_host'],helper)
        proxy=info['x86_transport'][0]
        self.assertEqual(proxy['source_revision'],b.BASE_REVISION)
        self.assertEqual(proxy['sha256'],'proxy-pin');self.assertFalse(proxy['rebuilt'])
        self.assertEqual(proxy['inherited_from_package_sha256'],b.BASE_SHA256)
        self.assertFalse(info['windows_gpu_verified']);self.assertFalse(info['phantom_blade_game_verified'])

    def test_warp_evidence_is_copied_verbatim_with_narrow_scope(self):
        install=getattr(b,'copy_warp_evidence',None)
        self.assertTrue(callable(install),'the executed Windows shader evidence is not included')
        with tempfile.TemporaryDirectory() as td:
            package=Path(td);install(package)
            dest=package/'evidence/1.5.7'
            names={'windows-warp-results.json','windows-warp-source.json','windows-warp-equivalence.json'}
            self.assertEqual({p.name for p in dest.iterdir()},names)
            for name in names:
                self.assertEqual((dest/name).read_bytes(),(b.ROOT/'docs/validation157'/name).read_bytes())

    def test_installer_refresh_uses_raw_fixes_and_inserts_adapter_once(self):
        refresh=getattr(b,'refresh_installer',None)
        self.assertTrue(callable(refresh),'updated transaction scripts are not included')
        with tempfile.TemporaryDirectory() as td:
            package=Path(td);h024=package/'installer/h024';h024.mkdir(parents=True)
            for name in ('layout.ps1','transaction.ps1','components.ps1','v156-metadata.ps1'):
                (h024/name).write_text('stale baseline script')
            (h024/'diagnostics.ps1').write_text('1.5.6')
            (package/'installer/tr-TR.json').write_text('1.5.6')
            (package/'EK-DOSYALAR').mkdir();(package/'EK-DOSYALAR/OKU.txt').write_text('Lemmylevni 1.5.6\n1.5.6-OKU.md')
            for _ in range(2):
                refresh(package)
                layout=h024/'layout.ps1'
                self.assertEqual(layout.read_bytes(),(b.ROOT/'packaging/h024/overlay/installer/h024/layout.ps1').read_bytes())
                transaction=(h024/'transaction.ps1').read_text(encoding='utf-8-sig')
                components=(h024/'components.ps1').read_text(encoding='utf-8-sig')
                self.assertEqual(transaction.count(". (Join-Path $PSScriptRoot 'v156-metadata.ps1')"),1)
                self.assertEqual(transaction.count('    H156-DescribeAssets $stage $layout'),1)
                self.assertEqual(components.count(' H156-DescribeAssets $Stage $Layout'),1)
                self.assertIn("product_version='1.5.7'",transaction)
                self.assertIn("-NotePropertyValue '1.5.7'",components)
                self.assertIn('1.5.7-OKU.md',(package/'EK-DOSYALAR/OKU.txt').read_text())
                self.assertNotIn('1.5.6',(package/'EK-DOSYALAR/OKU.txt').read_text())

    def test_only_rebuilt_runtime_source_may_change_in_inherited_trees(self):
        validate=getattr(b,'validate_inherited_sources',None)
        self.assertTrue(callable(validate),'source pins do not distinguish rebuilt runtime')
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)
            def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
            git('init','-q');(repo/'initial').write_text('initial')
            git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','baseline')
            base=git('rev-parse','HEAD')
            for relative,allowed in (
                ('OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',True),
                ('tools/dx9-host/host.cpp',False),('tools/dx9-x86/proxy.cpp',False),
                ('tools/nr-replay.cpp',False),('tools/nr-replay/runner.ps1',False),
                ('third_party/mochizuki/model.comp',False),
                ('OptiScaler/dlssnr/backend/other_runtime/runtime.cpp',False)):
                git('reset','--hard',base);path=repo/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('changed')
                git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','case')
                with patch.object(b,'ROOT',repo),patch.object(b,'BASE_REVISION',base):
                    if allowed:validate(git('rev-parse','HEAD'))
                    else:
                        with self.subTest(path=relative),self.assertRaisesRegex(RuntimeError,'inherited binary source'):
                            validate(git('rev-parse','HEAD'))


if __name__=='__main__':unittest.main()
