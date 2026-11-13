#!/usr/bin/env python3
"""Assemble the complete 1.5.6 release from the exact delivered 1.5.5 baseline."""
from __future__ import annotations
import argparse
import copy
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('patch155_support',ROOT/'packaging/v155patch/build.py')
support=importlib.util.module_from_spec(spec);spec.loader.exec_module(support)
v155=support.v155
require,sha,read,write=v155.require,v155.sha,v155.read,v155.write
checked_binary=support.checked_binary
BASE_SHA256=support.BASE_SHA256
VERSION='1.5.6'
SR_PATH='OptiScaler/streamline/nvngx_dlss.dll'


def require_export(path, symbol):
    """Require an actual named PE export, not an unrelated matching string."""
    data=path.read_bytes();offset=struct.unpack_from('<I',data,60)[0];opt=offset+24
    count=struct.unpack_from('<H',data,offset+6)[0];optional_size=struct.unpack_from('<H',data,offset+20)[0]
    directories=opt+(112 if struct.unpack_from('<H',data,opt)[0]==0x20b else 96)
    sections=[]
    for index in range(count):
        section=opt+optional_size+index*40
        virtual_size,virtual,raw_size,raw=struct.unpack_from('<4I',data,section+8)
        sections.append((virtual,max(virtual_size,raw_size),raw,raw_size))
    def at(rva,length):
        for virtual,span,raw,size in sections:
            if virtual<=rva<virtual+span and rva-virtual+length<=size and raw+rva-virtual+length<=len(data):
                return raw+rva-virtual
        raise RuntimeError('PE export address outside file')
    export_rva,export_size=struct.unpack_from('<II',data,directories)
    require(export_rva and export_size>=40,'required core export missing: '+symbol)
    directory=at(export_rva,40);names=struct.unpack_from('<I',data,directory+24)[0];table=struct.unpack_from('<I',data,directory+32)[0]
    require(names<=65536,'invalid export count')
    for index in range(names):
        rva=struct.unpack_from('<I',data,at(table+index*4,4))[0];start=at(rva,1)
        end=data.find(b'\0',start,min(start+4096,len(data)))
        require(end>=0,'unterminated export name')
        if data[start:end].decode('ascii')==symbol:return
    raise RuntimeError('required core export missing: '+symbol)


def extract_base(archive, output):
    support.verify_base(archive)
    with zipfile.ZipFile(archive) as z:
        seen=set()
        for info in z.infolist():
            relative=info.filename.rstrip('/');v155.safe_relative(relative)
            require(relative.split('/')[0]=='Lemmylevni-1.5.5','unexpected baseline root')
            require(relative.casefold() not in seen,'baseline path collision');seen.add(relative.casefold())
            require((info.external_attr>>16)&0o170000!=0o120000,'linked baseline entry')
        z.extractall(output)
    return output/'Lemmylevni-1.5.5'


def refresh_catalog(package, catalog, revision, host_report):
    catalog=copy.deepcopy(catalog);catalog['source_revision']=revision
    require(len({c['id'] for c in catalog['components']})==len(catalog['components']),'duplicate component id')
    for component in catalog['components']:
        if component['id']=='core':component['version']=VERSION
        for file in component['files']:file.update(v155.file_identity(package/file['source']))
        if component['id']=='bridges':
            path=package/'opennr/x86/OptiScalerDx9Host.exe';identity=v155.file_identity(path)
            require(host_report.get('source_revision')==revision and host_report.get('sha256')==identity['sha256'] and host_report.get('passed') is True,'fresh helper evidence mismatch')
            component['helper_host']=dict(path='OptiScalerDx9Host.exe',source='opennr/x86/OptiScalerDx9Host.exe',
                source_revision=revision,inherited_pinned_binary=False,rebuilt=True,build=host_report,**identity)
    return catalog


def install_metadata_adapter(package):
    """Add staged receipt metadata without changing transaction or update policy."""
    shutil.copy2(HERE/'metadata.ps1',package/'installer/h024/v156-metadata.ps1')
    path=package/'installer/h024/transaction.ps1';text=path.read_text(encoding='utf-8-sig')
    anchor=". (Join-Path $PSScriptRoot 'prerequisites.ps1')"
    require(text.count(anchor)==1,'transaction import anchor changed')
    text=text.replace(anchor,anchor+"\n. (Join-Path $PSScriptRoot 'v156-metadata.ps1')")
    anchor='    L11-RecordComponents $Package $stage $layout $assets'
    require(text.count(anchor)==1,'staged registry anchor changed')
    text=text.replace(anchor,anchor+'\n    H156-DescribeAssets $stage $layout')
    text=text.replace("product_version='1.1'","product_version='1.5.6'")
    path.write_text(text,encoding='utf-8-sig')
    path=package/'installer/h024/components.ps1';text=path.read_text(encoding='utf-8-sig')
    anchor=" H024-WriteJson (Join-Path (H024-RuntimeRoot $Stage $Layout) 'OptiScaler/h024-assets.json') $receipt"
    require(text.count(anchor)==1,'component receipt anchor changed')
    text=text.replace(anchor,anchor+'\n H156-DescribeAssets $Stage $Layout')
    text=text.replace("-NotePropertyName product_version -NotePropertyValue '1.1'","-NotePropertyName product_version -NotePropertyValue '1.5.6'")
    path.write_text(text,encoding='utf-8-sig')


def source_archive(repository, revision, output):
    v155.assert_new_output(output);require(re.fullmatch('[0-9a-f]{40}',revision),'full source revision required')
    archive=subprocess.check_output(['git','-C',str(repository),'archive','--format=tar',revision])
    prefix='Lemmylevni-1.5.6-Kaynak/';excluded={'SOURCE_REVISION.txt','SOURCE-IDENTITY.json','SOURCE-SHA256.json'}
    output.parent.mkdir(parents=True,exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive)) as source,zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
        files=[]
        for member in source.getmembers():
            v155.safe_relative(member.name.rstrip('/'));require(not(member.issym() or member.islnk()),'linked source entry')
            if not member.isfile() or member.name in excluded:continue
            data=source.extractfile(member).read();info=zipfile.ZipInfo(prefix+member.name,(2026,11,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=member.mode<<16
            target.writestr(info,data);files.append(dict(path=member.name,sha256=v155.sha_bytes(data),bytes=len(data)))
        marker=(revision+'\n').encode('ascii');files.append(dict(path='SOURCE_REVISION.txt',sha256=v155.sha_bytes(marker),bytes=len(marker)))
        identity=dict(schema=1,product='Lemmylevni',version=VERSION,source_revision=revision,files=sorted(files,key=lambda r:r['path']),manifest_self_excluded=True,scope='Complete tracked source at the exact Git revision')
        target.writestr(prefix+'SOURCE_REVISION.txt',marker)
        target.writestr(prefix+'SOURCE-IDENTITY.json',json.dumps(identity,ensure_ascii=False,indent=2)+'\n')
        target.writestr(prefix+'SOURCE-SHA256.json',json.dumps(dict(schema=1,version=VERSION,revision=revision,files=identity['files']),indent=2)+'\n')
    return sha(output)


def build(args):
    v155.assert_new_output(args.out);support.verify_base(args.base_zip);support.require_source(args.revision)
    tests=read(args.test_report)
    require(tests.get('passed') is True and tests.get('version')==VERSION and tests.get('source_revision')==args.revision and tests.get('fixture_payload') is not True,'same-revision successful nonfixture tests required')
    inputs={
        'core':(args.core_dir/'OptiScaler.dll',args.core_dir/'build-result.json','opennr/OptiScaler.dll'),
        'runtime':(args.runtime_dir/'MochizukiNrRuntime.dll',args.runtime_dir/'build-result.json','opennr/MochizukiNrRuntime.dll'),
        'host':(args.host_dir/'OptiScalerDx9Host.exe',args.host_dir/'build-result.json','opennr/x86/OptiScalerDx9Host.exe'),
        'replay':(args.replay_dir/'NR-TEKRAR.exe',args.replay_dir/'build-result.json','Olcum-Araclari/NR-TEKRAR.exe')}
    reports={};identities={}
    for role,(binary,report_path,_) in inputs.items():
        report=read(report_path);identities[role]=checked_binary(binary,report,args.revision);reports[role]=report
        if role in ('core','runtime','host'):
            baseline=next(r for r in support.BINARY_ROWS if r['id']==role)
            require(sha(binary)!=baseline['expected_sha256'],'unchanged baseline '+role+' cannot be claimed as a fresh build')
    require_export(inputs['core'][0],'OptiScalerHostPresentBoundary')
    lock=read(ROOT/'packaging/v155/vendor-lock.json')
    carriers=[r for r in lock['files'] if r['destination']==SR_PATH]
    require(len(carriers)==1 and carriers[0]['artifact']=='streamline','official SR carrier lock missing')
    carrier=v155.verify_payload_file(args.vendor_root,carriers[0]);require(carrier.stat().st_size==58956912,'official SR carrier size mismatch')
    require(v155.file_identity(carrier)['architecture']=='x64','SR carrier must be x64')
    notices=support.checked_notices(args.vendor_root,lock)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release156-',dir=args.out.parent) as temporary:
        package=extract_base(args.base_zip,Path(temporary));old=read(package/'BUILD-INFO.json')
        history=package/'Tarihsel/1.5.5';history.mkdir(parents=True)
        for name in ('BUILD-INFO.json','TEST-SONUCLARI.json','installer/components.json','installer/release-manifest.json','installer/h024/payload.json','installer/critical-files.txt','installer/runtime-files.txt','1.5.5-OKU.md','OKU-BENI.md','KULLANIM.md'):
            source=package/name
            if source.is_file():
                dest=history/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
        (package/'1.5.5-OKU.md').unlink(missing_ok=True)
        for role,(binary,_,source) in inputs.items():
            dest=package/source;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(binary,dest)
        for target in list(package.rglob('NR-TEKRAR.exe')):
            if 'Tarihsel' not in target.relative_to(package).parts:shutil.copy2(inputs['replay'][0],target)
        for folder in ('Olcum-Araclari','Teshis/NR-Tekrar'):
            target=package/folder;target.mkdir(parents=True,exist_ok=True)
            for name in ('nr-compare-136.py','nr-benchmark-155.py'):
                source=ROOT/'tools'/name;require(source.is_file(),'measurement source missing: '+name);shutil.copy2(source,target/name)
        dest=package/'bundled'/SR_PATH;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(carrier,dest)
        for path,record in notices:
            dest=package/'bundled'/record['destination'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
            dest=package/'Lisanslar/Streamline'/path.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
        for record in lock['files']+lock.get('licenses',[]):
            destination=package/'bundled'/record['destination']
            require(destination.is_file() and sha(destination)==record['sha256'],'inherited vendor payload differs from tracked lock: '+record['destination'])
        for record in lock.get('prerequisites',[]):
            destination=package/record['destination']
            require(destination.is_file() and sha(destination)==record['sha256'],'prerequisite differs from tracked lock')
        catalog=read(package/'installer/components.json')
        streamline=next(c for c in catalog['components'] if c['id']=='streamline')
        require(not any(f['path']==SR_PATH for f in streamline['files']),'baseline unexpectedly already contains SR')
        streamline['files'].append(dict(scope='runtime',path=SR_PATH,source='bundled/'+SR_PATH,selector=''))
        catalog=refresh_catalog(package,catalog,args.revision,reports['host']);write(package/'installer/components.json',catalog)
        runtime=[]
        for line in (package/'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
            if line and not line.startswith('#'):
                destination,_,source=line.split('\t');runtime.append([destination,sha(package/source),source])
        runtime.append([SR_PATH,sha(carrier),'bundled/'+SR_PATH])
        require(len({r[0].casefold() for r in runtime})==len(runtime),'duplicate runtime destination')
        (package/'installer/runtime-files.txt').write_text('# Lemmylevni 1.5.6: destination / SHA-256 / source\n'+''.join('\t'.join(row)+'\n' for row in sorted(runtime)),encoding='utf-8')
        install_metadata_adapter(package)
        language=read(package/'installer/tr-TR.json')
        for key,value in language.items():
            if isinstance(value,str):language[key]=re.sub(r'Lemmylevni 1\.[0-9.]+','Lemmylevni 1.5.6',value)
        write(package/'installer/tr-TR.json',language)
        diagnosis=package/'installer/h024/diagnostics.ps1'
        diagnosis.write_text(re.sub(r"version='1\.[0-9.]+'","version='1.5.6'",diagnosis.read_text(encoding='utf-8-sig')),encoding='utf-8-sig')
        for path in package.glob('*.bat'):
            original=path.read_text(encoding='utf-8-sig');text=re.sub(r'Lemmylevni 1\.[0-9.]+','Lemmylevni 1.5.6',original)
            if text!=original:path.write_text(text,encoding='utf-8',newline='\r\n')
        handover=ROOT/'docs/DEVIR-1.5.6.md';require(handover.is_file(),'current 1.5.6 handover document missing');shutil.copy2(handover,package/handover.name)
        notes=(HERE/'OKU.md').read_text(encoding='utf-8')
        for name in ('1.5.6-OKU.md','OKU-BENI.md','KULLANIM.md'):(package/name).write_text(notes,encoding='utf-8')
        for path in (package/'Olcum-Araclari').glob('*.md'):
            path.write_text(path.read_text(encoding='utf-8-sig').replace('Lemmylevni 1.5.5','Lemmylevni 1.5.6'),encoding='utf-8')
        extras=package/'EK-DOSYALAR/OKU.txt'
        if extras.exists():extras.write_text('Lemmylevni 1.5.6\nANR ve gerekli Streamline/SR dosyaları ana pakettedir. KUR.bat ile kurulur. Güncel kullanım: 1.5.6-OKU.md.\n',encoding='utf-8')
        history_note=package/'Gecmis-Surum-Notlari.md'
        if history_note.exists():history_note.write_text(history_note.read_text(encoding='utf-8-sig').replace('1.5.5-OKU.md','Tarihsel/1.5.5/1.5.5-OKU.md'),encoding='utf-8')
        helper=next(c for c in catalog['components'] if c['id']=='bridges')['helper_host']
        transport=copy.deepcopy(old['x86_transport'])
        for row in transport:
            identity=v155.file_identity(package/row['path']);row.update(sha256=identity['sha256'],bytes=identity['bytes'])
            if row['path']=='opennr/x86/OptiScalerDx9Host.exe':
                row.update(source_revision=args.revision,inherited_pinned_binary=False,rebuilt=True)
            else:
                row.update(inherited_pinned_binary=True,rebuilt=False,inherited_from_package_sha256=BASE_SHA256)

        info=dict(schema=1,product='Lemmylevni 1.5.6',product_version=VERSION,source_revision=args.revision,binary_source_revision=args.revision,
            base_package_sha256=BASE_SHA256,host_sha256=identities['core']['sha256'],optiscaler_build=reports['core'],
            mochi_runtime_sha256=identities['runtime']['sha256'],mochi_runtime_source_revision=args.revision,mochi_build=reports['runtime'],
            helper_host=helper,x86_transport=transport,nr_replay_build=reports['replay'],fixture_build=False,
            vendor_lock=lock,runtime_rows=len(runtime),release_manifest='installer/release-manifest.json',
            test_report_sha256=sha(args.test_report),release_validation=tests,historical_provenance='Tarihsel/1.5.5',
            windows_gpu_verified=False,fps_gain_verified=False,model_weights_included=False,anr_installed_by_default=True,x86_anr_host_architecture='x64')
        write(package/'BUILD-INFO.json',info);write(package/'installer/h024/payload.json',info);write(package/'TEST-SONUCLARI.json',tests)
        for role,report in reports.items():write(package/('evidence/1.5.6/'+role+'-build.json'),report)
        measurement_files=[dict(path=path.relative_to(package).as_posix(),source_revision=args.revision,**v155.file_identity(path))
                           for folder in ('Olcum-Araclari','Teshis/NR-Tekrar') for path in sorted((package/folder).iterdir()) if path.is_file() and path.name in ('NR-TEKRAR.exe','nr-compare-136.py','nr-benchmark-155.py')]
        write(package/'evidence/1.5.6/measurement-source.json',dict(source_revision=args.revision,files=measurement_files))
        (package/'SOURCE_REVISION.txt').write_text(args.revision+'\n',encoding='ascii')
        files=[dict(path=p.relative_to(package).as_posix(),**v155.file_identity(p)) for p in sorted(package.rglob('*'))
               if p.is_file() and p.relative_to(package).as_posix() not in ('installer/critical-files.txt','installer/release-manifest.json')]
        write(package/'installer/release-manifest.json',dict(schema=1,product='Lemmylevni',version=VERSION,source_revision=args.revision,
            base_package_sha256=BASE_SHA256,package_kind='full_release',vendor_artifacts=lock['artifacts'],files=files,
            runtime=[dict(destination=t,sha256=h,source=s) for t,h,s in sorted(runtime)]))
        (package/'installer/critical-files.txt').write_text(''.join(sha(p)+'\t'+p.relative_to(package).as_posix()+'\n'
            for p in sorted(package.rglob('*')) if p.is_file() and p!=package/'installer/critical-files.txt'),encoding='utf-8')
        support.require_source(args.revision);v155.assert_new_output(args.out);package.rename(args.out)
    return dict(package=str(args.out),source_revision=args.revision,version=VERSION,manifest_sha256=sha(args.out/'installer/release-manifest.json'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    if len(__import__('sys').argv)>1 and __import__('sys').argv[1]=='source':
        parser.add_argument('source');parser.add_argument('--repo',type=Path,required=True);parser.add_argument('--revision',required=True);parser.add_argument('--out',type=Path,required=True)
        args=parser.parse_args();print(json.dumps(dict(source_zip=str(args.out),sha256=source_archive(args.repo,args.revision,args.out))));return
    for name in ('base-zip','core-dir','runtime-dir','host-dir','replay-dir','vendor-root','test-report','out'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--revision',required=True);print(json.dumps(build(parser.parse_args()),indent=2))

if __name__=='__main__':main()
