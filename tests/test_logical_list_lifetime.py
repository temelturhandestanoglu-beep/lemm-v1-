#!/usr/bin/env python3
"""Gerçek LogicalList ve proxy lifecycle gövdeleri: kontrollü CPU sınırları; Windows/GPU testi değil."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True)
a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve()
if out.exists() and any(out.iterdir()):p.error('Kanıt klasörü boş veya yeni olmalıdır.')
out.mkdir(parents=True,exist_ok=True)
def block(text,signature):
 start=text.index(signature);at=text.index('{',start);end=at+1;depth=1
 while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]
source=(repo/'OptiScaler/dlssnr/submission/LogicalList.h').read_text()
# Only access visibility changes, for the otherwise unreachable uint64 overflow boundary.
# Every production method body and its control flow is kept byte-for-byte.
visible=source.replace('class LogicalList\n{','class LogicalList\n{\n public: // CPU fixture: field visibility only',1)
assert visible!=source
(out/'LogicalList-under-test.h').write_text(visible)
(out/'d3d12.h').write_text((repo/'tests/logical_list_cpu_d3d12.h').read_text())
proxy=(repo/'OptiScaler/dlssnr/submission/CommandListProxy.h').read_text()
pieces={
 '// @PRODUCTION_NOTIFY@':block(proxy,'void NotifyRecycled()'),
 '// @PRODUCTION_RESET@':block(proxy,'HRESULT STDMETHODCALLTYPE Reset(ID3D12CommandAllocator* alloc, ID3D12PipelineState* initial) override'),
 '// @PRODUCTION_RELEASE@':block(proxy,'ULONG STDMETHODCALLTYPE Release() override'),
}
fixture=(repo/'tests/logical_list_lifetime.cpp.in').read_text()
for marker,body in pieces.items():fixture=fixture.replace(marker,body)
(out/'runtime.cpp').write_text(fixture)
records=[]
def run(name,cmd):
 cmd=[str(v) for v in cmd];r=subprocess.run(cmd,cwd=repo,capture_output=True,text=True)
 (out/(name+'.log')).write_text(r.stdout+r.stderr)
 records.append({'name':name,'command':cmd,'exit_code':r.returncode});print(name,r.returncode,flush=True)
 return r.returncode==0
for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined']),('release',['-O2'])]:
 exe=out/('logical-list-'+mode)
 if run(mode+'-compile',['c++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',*flags,
     '-I'+str(out),'-I'+str(repo/'OptiScaler'),'-I'+str(repo/'OptiScaler/dlssnr/submission'),out/'runtime.cpp','-o',exe]):run(mode+'-run',[exe])
files=['OptiScaler/dlssnr/submission/LogicalList.h','OptiScaler/dlssnr/submission/CommandListProxy.h',
 'OptiScaler/dlssnr/submission/SubmissionTls.h','tests/logical_list_cpu_d3d12.h','tests/logical_list_lifetime.cpp.in','tests/test_logical_list_lifetime.py']
(out/'results.json').write_text(json.dumps({'commands':records,'windows_executed':False,'gpu_executed':False,
 'production_bodies_sha256':hashlib.sha256((source+''.join(pieces.values())).encode()).hexdigest(),
 'source_sha256':{f:hashlib.sha256((repo/f).read_bytes()).hexdigest() for f in files}},ensure_ascii=False,indent=2)+'\n')
sys.exit(int(any(r['exit_code'] for r in records)))
