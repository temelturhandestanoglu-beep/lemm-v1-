#!/usr/bin/env python3
"""Full 1.5.7: rebuilt core/runtime, corrected installer and pinned 1.5.6 assets."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('release156',ROOT/'packaging/v156/build.py')
previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
v155=previous.v155
require,sha,read,write=v155.require,v155.sha,v155.read,v155.write
VERSION='1.5.7'
BASE_REVISION='d534b7083ad0b2836b5a7cc6d2436064376d9678'
BASE_SHA256='19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499'
BASE_CORE='2113a026ec02ae0d1427885895c28932dc0c856c973fa247eeb0a77bd1b575ce'
RUNTIME_SOURCE='opennr/MochizukiNrRuntime.dll'
RUNTIME_EXPORTS=('LmxxfNrGetApi','MochizukiNrGetControlDefaults','MochizukiNrGetFeatures',
                 'MochizukiNrGetInfo','MochizukiNrSetControls','MochizukiNrSetExposure')


def validate_evidence(binary,report,tests,revision):
    require(tests.get('passed') is True and tests.get('version')==VERSION and
            tests.get('source_revision')==revision and tests.get('fixture_payload') is not True,
            'successful same-revision nonfixture test report required')
    identity=previous.checked_binary(binary,report,revision)
    require(identity['sha256']!=BASE_CORE,'core is unchanged baseline')
    previous.require_export(binary,'OptiScalerHostPresentBoundary')
    return identity


def validate_runtime_evidence(binary,report,revision):
    identity=previous.checked_binary(binary,report,revision)
    for symbol in RUNTIME_EXPORTS:previous.require_export(binary,symbol)
    return identity


def validate_inherited_sources(revision):
    # Rebuild the Mochi DLL, but keep the host, proxies, replay and model/shader payload pinned.
    sources=['tools/dx9-host','tools/dx9-x86','tools/nr-replay',':(glob)tools/nr-replay*',
             'OptiScaler/dlssnr/backend','third_party/mochizuki',
             ':(exclude)OptiScaler/dlssnr/backend/mochizuki_runtime']
    require(subprocess.run(['git','-C',str(ROOT),'diff','--quiet',BASE_REVISION,revision,'--',
                            *sources]).returncode==0,'inherited binary source changed; rebuild required')


def extract_base(archive,output):
    require(sha(archive)==BASE_SHA256,'baseline ZIP identity mismatch')
    with zipfile.ZipFile(archive) as z:
        seen=set()
        for info in z.infolist():
            relative=info.filename.rstrip('/');v155.safe_relative(relative)
            require(relative.split('/')[0]=='Lemmylevni-1.5.6','unexpected baseline root')
            require(relative.casefold() not in seen,'baseline collision');seen.add(relative.casefold())
            require((info.external_attr>>16)&0o170000!=0o120000,'linked baseline entry')
        z.extractall(output)
    return output/'Lemmylevni-1.5.6'


def refresh_catalog(package,catalog,revision,runtime_report):
    result=copy.deepcopy(catalog);result['source_revision']=revision
    require(len({c['id'] for c in result['components']})==len(result['components']),'duplicate component id')
    require(sum(row['source']==RUNTIME_SOURCE and component['id']=='mochi'
                for component in result['components'] for row in component['files'])==1,
            'exactly one Mochi runtime catalog entry required')
    runtime=validate_runtime_evidence(package/RUNTIME_SOURCE,runtime_report,revision)
    for component in result['components']:
        if component['id']=='core':component['version']=VERSION
        for row in component['files']:
            actual=v155.file_identity(package/row['source'])
            rebuilt_runtime=component['id']=='mochi' and row['source']==RUNTIME_SOURCE
            rebuilt_core=component['id']=='core' and row['source']=='opennr/OptiScaler.dll'
            if rebuilt_runtime or rebuilt_core:
                require(actual['exports_sha256']==row['exports_sha256'],'rebuilt export identity mismatch')
            else:require(actual['sha256']==row['sha256'],'inherited component changed')
            if rebuilt_runtime:
                require(actual['sha256']!=row['sha256'],'Mochi runtime is unchanged baseline')
                require(actual==runtime,'Mochi runtime changed during catalog refresh')
                component['runtime_build']=dict(source=RUNTIME_SOURCE,source_revision=revision,
                                                rebuilt=True,build=copy.deepcopy(runtime_report),**actual)
            row.update(actual)
        if component['id']=='bridges':
            helper=component['helper_host']
            require(helper['source_revision']==BASE_REVISION and
                    helper['sha256']==sha(package/helper['source']),'inherited helper identity mismatch')
            helper.update(rebuilt=False,inherited_pinned_binary=True,inherited_from_package_sha256=BASE_SHA256)
    return result


def refresh_installer(package):
    # Start with unadapted scripts: the delivered baseline already has metadata hooks.
    overlay=ROOT/'packaging/h024/overlay/installer/h024'
    for name in ('layout.ps1','transaction.ps1','components.ps1'):
        shutil.copy2(overlay/name,package/'installer/h024'/name)
    previous.install_metadata_adapter(package)
    # layout.ps1 deliberately retains the exact inherited 1.5.6 helper pin.
    for name in ('installer/h024/v156-metadata.ps1','installer/h024/transaction.ps1',
                 'installer/h024/components.ps1','installer/h024/diagnostics.ps1',
                 'installer/tr-TR.json','EK-DOSYALAR/OKU.txt'):
        path=package/name
        path.write_text(path.read_text(encoding='utf-8-sig').replace('1.5.6',VERSION),encoding='utf-8-sig')
    for path in package.glob('*.bat'):
        text=path.read_text(encoding='utf-8-sig')
        path.write_text(text.replace('1.5.6',VERSION),encoding='utf-8',newline='\r\n')


def refresh_build_info(old,catalog,revision,identities,reports,tests,test_report_sha256):
    info=copy.deepcopy(old)
    info.update(product='Lemmylevni 1.5.7',product_version=VERSION,source_revision=revision,
                binary_source_revision=revision,base_package_sha256=BASE_SHA256,
                host_sha256=identities['core']['sha256'],optiscaler_build=reports['core'],
                mochi_runtime_sha256=identities['runtime']['sha256'],mochi_runtime_source_revision=revision,
                mochi_build=reports['runtime'],
                helper_host=next(c for c in catalog['components'] if c['id']=='bridges')['helper_host'],
                test_report_sha256=test_report_sha256,release_validation=tests,
                historical_provenance='Tarihsel/1.5.6',windows_gpu_verified=False,fps_gain_verified=False,
                ghosting_elimination_verified=False,phantom_blade_game_verified=False,
                rebuilt_components=['core','runtime'],inherited_binary_base_revision=BASE_REVISION)
    for row in info['x86_transport']:
        row.update(rebuilt=False,inherited_pinned_binary=True,inherited_from_package_sha256=BASE_SHA256)
    return info


def copy_warp_evidence(package):
    target=package/'evidence/1.5.7';target.mkdir(parents=True,exist_ok=True)
    for name in ('windows-warp-results.json','windows-warp-source.json','windows-warp-equivalence.json'):
        shutil.copy2(ROOT/'docs/validation157'/name,target/name)


def build(args):
    v155.assert_new_output(args.out);previous.support.require_source(args.revision)
    tests=read(args.test_report);binary=args.core_dir/'OptiScaler.dll';report=read(args.core_dir/'build-result.json')
    identity=validate_evidence(binary,report,tests,args.revision)
    runtime_binary=args.runtime_dir/'MochizukiNrRuntime.dll';runtime_report=read(args.runtime_dir/'build-result.json')
    runtime_identity=validate_runtime_evidence(runtime_binary,runtime_report,args.revision)
    validate_inherited_sources(args.revision)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release157-',dir=args.out.parent) as temporary:
        package=extract_base(args.base_zip,Path(temporary));old=read(package/'BUILD-INFO.json')
        require(old['source_revision']==BASE_REVISION and sha(package/'opennr/OptiScaler.dll')==BASE_CORE,'baseline source/core mismatch')
        history=package/'Tarihsel/1.5.6';history.mkdir(parents=True)
        for name in ('BUILD-INFO.json','TEST-SONUCLARI.json','installer/components.json',
                     'installer/release-manifest.json','installer/h024/payload.json','installer/critical-files.txt',
                     'installer/runtime-files.txt','1.5.6-OKU.md','OKU-BENI.md','KULLANIM.md'):
            source=package/name;dest=history/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
        (package/'1.5.6-OKU.md').unlink()
        shutil.copy2(binary,package/'opennr/OptiScaler.dll')
        shutil.copy2(runtime_binary,package/RUNTIME_SOURCE)
        identity=validate_evidence(package/'opennr/OptiScaler.dll',report,tests,args.revision)
        catalog=refresh_catalog(package,read(package/'installer/components.json'),args.revision,runtime_report)
        write(package/'installer/components.json',catalog)
        refresh_installer(package)
        runtime=[]
        for line in (package/'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
            if line and not line.startswith('#'):
                dest,_,source=line.split('\t');runtime.append([dest,sha(package/source),source])
        (package/'installer/runtime-files.txt').write_text('# Lemmylevni 1.5.7\n'+''.join('\t'.join(row)+'\n' for row in runtime))
        notes=(HERE/'OKU.md').read_text()
        for name in ('1.5.7-OKU.md','OKU-BENI.md','KULLANIM.md'):(package/name).write_text(notes)
        for name in ('DEVIR-1.5.7.md','FG-1.5.7-Arastirma.md'):shutil.copy2(ROOT/'docs'/name,package/name)
        info=refresh_build_info(old,catalog,args.revision,dict(core=identity,runtime=runtime_identity),
                                dict(core=report,runtime=runtime_report),tests,sha(args.test_report))
        for name in ('BUILD-INFO.json','installer/h024/payload.json'):write(package/name,info)
        write(package/'TEST-SONUCLARI.json',tests)
        write(package/'evidence/1.5.7/core-build.json',report)
        write(package/'evidence/1.5.7/runtime-build.json',runtime_report)
        copy_warp_evidence(package)
        (package/'SOURCE_REVISION.txt').write_text(args.revision+'\n')
        files=[dict(path=p.relative_to(package).as_posix(),**v155.file_identity(p)) for p in sorted(package.rglob('*'))
               if p.is_file() and p.relative_to(package).as_posix() not in ('installer/critical-files.txt','installer/release-manifest.json')]
        write(package/'installer/release-manifest.json',dict(schema=1,product='Lemmylevni',version=VERSION,
              source_revision=args.revision,base_package_sha256=BASE_SHA256,package_kind='full_release',
              vendor_artifacts=old['vendor_lock']['artifacts'],files=files,
              runtime=[dict(destination=t,sha256=h,source=s) for t,h,s in runtime]))
        (package/'installer/critical-files.txt').write_text(''.join(sha(p)+'\t'+p.relative_to(package).as_posix()+'\n'
            for p in sorted(package.rglob('*')) if p.is_file() and p!=package/'installer/critical-files.txt'))
        previous.support.require_source(args.revision);package.rename(args.out)
    return dict(package=str(args.out),version=VERSION,source_revision=args.revision,
                manifest_sha256=sha(args.out/'installer/release-manifest.json'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('base-zip','core-dir','runtime-dir','test-report','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--revision',required=True);print(json.dumps(build(p.parse_args()),indent=2))


if __name__=='__main__':main()
