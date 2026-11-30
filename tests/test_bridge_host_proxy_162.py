#!/usr/bin/env python3
"""Execute production host admission/completion and proxy Present API boundaries."""
from pathlib import Path
import argparse,subprocess,os
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);p.add_argument('--compile-only',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
def extract(path,marker):
 s=(a.repo/path).read_text();start=s.index(marker);end=s.index('{',start)+1;d=1
 while d:d+=(s[end]=='{')-(s[end]=='}');end+=1
 return s[start:end]
parts={
 'COPY_STATE':extract('tools/dx9-x86/host.cpp','    struct PendingCopy\n')+';\n    std::optional<PendingCopy> pendingCopy;',
 'COMPLETE_FRAME':extract('tools/dx9-x86/host.cpp','    bool CompleteFrame('),
 'RESUME_FRAME':extract('tools/dx9-x86/host.cpp','    bool ResumeFrame('),
 'HOST':extract('tools/dx9-x86/host.cpp','    bool Frame(const dx9wire::Frame& frame)'),
 'D9':extract('tools/dx9-x86/proxy.cpp','HRESULT STDMETHODCALLTYPE HookPresent('),
 'DXGI':extract('tools/dx9-x86/proxy_dxgi.cpp','HRESULT STDMETHODCALLTYPE HookPresent('),
 'GL':extract('tools/dx9-x86/proxy_gl.cpp','extern "C" BOOL WINAPI _wglSwapBuffers('),
}
unit=Path(__file__).with_name('bridge_host_proxy_162.cpp.in').read_text()
for k,v in parts.items():unit=unit.replace('// '+k,v)
cpp=a.out/'host-proxy.cpp';cpp.write_text(unit);exe=a.out/'host-proxy'
subprocess.run(['c++','-std=c++20','-I'+str(a.repo/'OptiScaler'),'-Wall','-Wextra','-Werror','-fno-pie','-no-pie','-Wno-unused-parameter','-fsanitize=address,undefined',str(cpp),'-o',str(exe)],check=True)
if a.compile_only: raise SystemExit(0)
raise SystemExit(subprocess.run([str(exe)],env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'}).returncode)
