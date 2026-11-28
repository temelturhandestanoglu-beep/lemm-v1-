#!/usr/bin/env python3
"""Actual Session build/admission/abandon methods; modeled OS, allocator and Vulkan boundary.

Copies the complete method bodies without textual changes. Only StartBuild's
std::thread type is routed through a native-thread wrapper to inject a creation
failure. Real CPU threads, mutexes and condition variables execute. This is not
a Windows/GPU test or reproduction of the uploaded Space Marine session.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE='OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
CASES=['two-sessions','serve-old','cancel-deferred','thread-start-failure','module-acquire-failure',
       'normal-join','detached-owner','timeout-build','device-lost-build',
       'scaled-working-extent','renodx-working-extent','layers-model-key',
       'float-preprocess-format','float-multipass-format']


def body(src, signature):
    begin=src.index(signature)
    at=src.index('{',begin)
    depth=1
    # These methods have no braces inside comments/string literals that alter
    # balance. Exact extraction spans are saved and independently hashable.
    end=at+1
    while depth:
        if src[end]=='{': depth+=1
        elif src[end]=='}': depth-=1
        end+=1
    return src[begin:end]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--source-ref')
    p.add_argument('--cases',nargs='*',choices=CASES)
    a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    src=(subprocess.check_output(['git','show',f'{a.source_ref}:{SOURCE}'],cwd=repo,text=True)
         if a.source_ref else (repo/SOURCE).read_text())
    signatures={'CORE':'std::timed_mutex& CoreBuildMutex()', 'SERVES':'    bool Serves(',
                'ENSURE':'    bool EnsureNetwork(', 'START':'    void StartBuild(',
                'BUILD':'    void Build(', 'ABANDON':'    bool Abandon()',
                'END':'    static void EndAbandoned(', 'JOIN':'    void JoinBuilder()'}
    pieces={key:body(src,sig) for key,sig in signatures.items()}
    pieces['CAPACITY_METHODS']='\n'.join(body(src, sig) for sig in
        ('    bool HasInterleavedCapacity(', '    bool Covers(') if sig in src)
    pieces['MODULE']=body(src,'    void ReleaseBuilderModule()') if '    void ReleaseBuilderModule()' in src else ''
    begin=src.index('struct NrError : std::runtime_error')
    pieces['ERRORS']=src[begin:src.index('void Check(HRESULT',begin)]
    wilsjo=repo/'third_party/mochizuki/windows/src/core/nr_wilsjo2.cpp'
    pieces['WORK_EXTENT']=body(wilsjo.read_text(),'void work_extent(float scale, uint32_t width, uint32_t height,')
    fixture=Path(__file__).with_name('mochizuki_async_owner104.cpp.in')
    code=fixture.read_text()
    for key,value in pieces.items():
        assert code.count('@'+key+'@')==1,key
        code=code.replace('@'+key+'@',value)
        (out/(key+'.body')).write_text(value)
    (out/'owner.cpp').write_text(code)
    # Full same-tree header, not a reimplementation of one_shot/upload_with.
    h=repo/'third_party/mochizuki/windows/src/core/nrvk.hpp'
    (out/'nrvk_under_test.hpp').write_bytes(h.read_bytes())
    binary=out/'owner-test'
    command=['g++','-std=c++20','-O1','-g','-DNR_INT4=1','-Wall','-Werror',
             '-Wno-missing-field-initializers','-Wno-unused-parameter','-Wno-misleading-indentation',
             '-Wno-class-memaccess', # upstream Wilsjo2 packs its trivially copyable constants using memcpy
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer',
             '-fno-pie','-no-pie','-pthread','-I'+str(out),'-I'+str(fixture.parent),
             '-I'+str(h.parent),'-I'+str(repo/'external/vulkan/include'),'-I'+str(repo),
             str(out/'owner.cpp'),'-o',str(binary)]
    b=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(b.stdout+b.stderr)
    rows=[]
    if b.returncode:print(b.stderr)
    else:
        for case in a.cases or CASES:
            r=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                             env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            text=r.stdout+r.stderr;(out/(case+'.log')).write_text(text)
            rows.append(dict(case=case,exit_code=r.returncode,output=text))
            print(('PASS' if r.returncode==0 else 'FAIL'),case,text.strip())
    tracked=[repo/SOURCE,h,fixture,Path(__file__),fixture.with_name('mochizuki_pending_upload104.cpp'),
             wilsjo,h.with_name('nr_wilsjo2.hpp'),h.with_name('nr_build_cancel.hpp')]
    owned=h.with_name('nr_owned_build104.hpp')
    if owned.exists():tracked.append(owned)
    receipt=dict(scope=__doc__,source_ref=a.source_ref,
                 source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                 source_sha256=hashlib.sha256(src.encode()).hexdigest(),
                 exact_method_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in pieces.items()},
                 file_sha256={str(x.relative_to(repo)):hashlib.sha256(x.read_bytes()).hexdigest() for x in tracked},
                 compile_command=command,compile_exit=b.returncode,cases=rows,physical_gpu=False,
                 windows=False,uploaded_game_reproduced=False,asan_ubsan=True,leak_sanitizer=False,
                 modeled_boundaries=['Vulkan calls','Win32 module references','thread constructor failure',
                                     'ProductRuntime setup work','Session teardown GPU/frame work'])
    (out/'results.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return int(b.returncode!=0 or any(r['exit_code'] for r in rows))


if __name__=='__main__':raise SystemExit(main())
