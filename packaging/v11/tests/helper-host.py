#!/usr/bin/env python3
"""Actual helper/proxy bytes and production PowerShell manifest/PE decisions.
No image is executed and no hash/PE/filesystem guard is replaced.
"""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

p=argparse.ArgumentParser(description=__doc__)
for key in ['package','helper-host','pwsh','output']:p.add_argument('--'+key,type=Path,required=True)
p.add_argument('--helper-revision',required=True);p.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[3])
p.add_argument('--cases',nargs='+');args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('helper_packager',args.source/'packaging/v11/finalize.py')
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
helper=f.helper_host_payload(args.helper_host,f.sha(args.helper_host),args.helper_revision)
results=[];source='opennr/x86/OptiScalerDx9Host.exe'

def write(path,data):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def check(name,expected,mutate=None,legacy=False):
    if args.cases and name not in args.cases:return
    stage=args.output/name;stage.mkdir()
    for rel in ['opennr/OptiScaler.dll','opennr/x86/d3d9.dll','opennr/x86/dxgi.dll','opennr/x86/opengl32.dll',source]:
        dest=stage/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(args.package/rel,dest)
    (stage/'installer').mkdir();shutil.copyfile(args.source/'packaging/h024/overlay/installer/tr-TR.json',stage/'installer/tr-TR.json')
    if not legacy:shutil.copyfile(args.helper_host,stage/source)
    meta={'schema':1,'source_revision':args.helper_revision,'x86_transport':f.validate_x86_transport(stage,None if legacy else helper)}
    if not legacy:meta['helper_host']=copy.deepcopy(helper)
    elif name=='declared-legacy-helper':
        meta['helper_host']=dict(path='OptiScalerDx9Host.exe',source=source,architecture='x64',
            sha256=f.HELPER_HOST_LEGACY_SHA256,bytes=f.HELPER_HOST_LEGACY_BYTES,
            source_revision=None,inherited_pinned_binary=True,rebuilt=False)
    catalog=f.component_catalog(stage,[],meta);build=copy.deepcopy(meta)
    if mutate:mutate(stage,meta,catalog,build)
    write(stage/'installer/h024/payload.json',meta);write(stage/'installer/components.json',catalog);write(stage/'BUILD-INFO.json',build)
    f.manifest(stage)
    if name=='missing-critical-helper':
        path=stage/'installer/critical-files.txt';path.write_text(''.join(s for s in path.read_text().splitlines(True) if not s.endswith('\t'+source+'\n')))
    if name=='missing-critical-payload':
        path=stage/'installer/critical-files.txt';path.write_text(''.join(s for s in path.read_text().splitlines(True) if not s.endswith('\tinstaller/h024/payload.json\n')))
    if name=='changed-payload-after-manifest':
        path=stage/'installer/h024/payload.json';path.write_text(path.read_text()+' ')
    if name=='duplicate-critical-path':
        path=stage/'installer/critical-files.txt';path.write_text(path.read_text()+f.sha(stage/source)+'\t'+source+'\n')
    command=[str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(Path(__file__).with_suffix('.Tests.ps1')),
             '-Source',str(args.source.resolve()),'-Package',str(stage.resolve()),'-Expected',expected]
    run=subprocess.run(command,capture_output=True,text=True,env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off'))
    (args.output/(name+'.log')).write_text(run.stdout+run.stderr)
    results.append({'name':name,'expected':expected,'exit_code':run.returncode,'command':command})
    print(name,'PASS' if run.returncode==0 else 'FAIL',flush=True)

def bridge(catalog):return next(c for c in catalog['components'] if c['id']=='bridges')
def file(catalog):return next(c for c in bridge(catalog)['files'] if c['path']=='OptiScalerDx9Host.exe')
def bad_role(stage,meta,catalog,build):
    path=stage/source;data=bytearray(path.read_bytes());offset=struct.unpack_from('<I',data,60)[0]
    struct.pack_into('<H',data,offset+22,struct.unpack_from('<H',data,offset+22)[0]|0x2000);path.write_bytes(data)
    digest=f.sha(path);meta['helper_host']['sha256']=digest;build['helper_host']['sha256']=digest
    bridge(catalog)['helper_host']['sha256']=digest;file(catalog)['sha256']=digest
    next(t for t in meta['x86_transport'] if t['path']==source)['sha256']=digest
    next(t for t in build['x86_transport'] if t['path']==source)['sha256']=digest

check('legacy-pinned-fallback','pass',legacy=True)
check('declared-legacy-helper','pass',legacy=True)
check('explicit-new-helper','pass')
check('missing-helper-identity','fail',lambda s,m,c,b:m.pop('helper_host'))
check('short-source-revision','fail',lambda s,m,c,b:m['helper_host'].__setitem__('source_revision','short'))
check('wrong-helper-hash','fail',lambda s,m,c,b:m['helper_host'].__setitem__('sha256','0'*64))
check('wrong-helper-bytes','fail',lambda s,m,c,b:m['helper_host'].__setitem__('bytes',1))
check('unsafe-helper-source','fail',lambda s,m,c,b:m['helper_host'].__setitem__('source','../other.exe'))
check('wrong-helper-name','fail',lambda s,m,c,b:m['helper_host'].__setitem__('path','other.exe'))
check('wrong-helper-architecture','fail',lambda s,m,c,b:m['helper_host'].__setitem__('architecture','x86'))
check('contradictory-inherited-flag','fail',lambda s,m,c,b:m['helper_host'].__setitem__('inherited_pinned_binary',True))
check('transport-hash-mismatch','fail',lambda s,m,c,b:next(t for t in m['x86_transport'] if t['path']==source).__setitem__('sha256','0'*64))
check('transport-duplicate-helper','fail',lambda s,m,c,b:m['x86_transport'].append(copy.deepcopy(next(t for t in m['x86_transport'] if t['path']==source))))
check('component-hash-mismatch','fail',lambda s,m,c,b:file(c).__setitem__('sha256','0'*64))
check('component-scope-mismatch','fail',lambda s,m,c,b:file(c).__setitem__('scope','game'))
check('component-unsafe-source','fail',lambda s,m,c,b:file(c).__setitem__('source','../host.exe'))
check('component-revision-mismatch','fail',lambda s,m,c,b:c.__setitem__('source_revision','b'*40))
check('build-identity-mismatch','fail',lambda s,m,c,b:b['helper_host'].__setitem__('source_revision','b'*40))
check('missing-critical-helper','fail')
check('missing-critical-payload','fail')
check('changed-payload-after-manifest','fail')
check('duplicate-critical-path','fail')
check('modified-proxy-still-rejected','fail',lambda s,m,c,b:(s/'opennr/x86/d3d9.dll').write_bytes((s/'opennr/x86/d3d9.dll').read_bytes()+b'changed'))
check('dll-renamed-exe-rejected','fail',bad_role)
report={'cases':results,'passed':all(x['exit_code']==0 for x in results),'windows_executed':False,'gpu_executed':False,
        'production_powershell_executed':True,'substituted_hash_or_pe_api':False,
        'candidate_sha256':helper['sha256'],'candidate_source_revision':helper['source_revision']}
(args.output/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
raise SystemExit(not report['passed'])
