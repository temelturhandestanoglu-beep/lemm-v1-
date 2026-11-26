#!/usr/bin/env python3
"""Actual IFG copy and DLSSG tagging methods at deterministic native boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def method(source,signature):
    start=source.index(signature)
    return source[start:source.index('\n}',start)+2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    paths=['OptiScaler/framegen/IFGFeature_Dx12.cpp','OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',
           'OptiScaler/framegen/IFGFeature_Dx12.h','OptiScaler/misc/GpuCopyRetirement103.h',
           'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp','OptiScaler/framegen/reprojection/Reprojection_Dx12.cpp',
           'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h','OptiScaler/framegen/lifecycle/GpuUseTracker103.inc',
           'OptiScaler/framegen/dlssg/DLSSGInputUses103.h','OptiScaler/framegen/dlssg/DLSSG_Common.cpp',
           'OptiScaler/framegen/dlssg/DLSSG_Common.h','OptiScaler/framegen/dlssg/PresentedRate.h',
           'OptiScaler/framegen/dlssg/DLSSGStateQuery103.h',
           'OptiScaler/framegen/lifecycle/ProviderInput103.h',
           'OptiScaler/dlssnr/amd/GraphicsTracker.h','OptiScaler/dlssnr/amd/GraphicsRestore.h']
    before={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in paths}
    fake=(ROOT/'tests/frame_lifecycle_dx12_fake.h').read_text()
    fake=fake.replace('void Attach(T* v){assert(!p);p=v;}', 'void Attach(T* v){assert(!p);p=v;} T* Detach(){auto* result=p;p=nullptr;return result;}')
    fake=fake.replace('using HRESULT=int;','using HRESULT=long;')
    fake=fake.replace('D3D12_RESOURCE_STATE_COMMON=0,',
                      'D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_COPY_SOURCE=1,D3D12_RESOURCE_STATE_COPY_DEST=2,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=4,')
    fake=fake.replace('struct ID3D12Resource:IUnknown{};',r'''
struct ID3D12Device;
struct D3D12_RESOURCE_DESC {UINT64 Width=16;UINT Height=16;int Format=7,Flags=0;};
struct D3D12_HEAP_PROPERTIES{};using D3D12_HEAP_FLAGS=int;
constexpr int D3D12_HEAP_FLAG_NONE=0,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=1,DXGI_FORMAT_R32_FLOAT=5;
struct ID3D12Resource:IUnknown {
    ID3D12Device* device=nullptr;D3D12_RESOURCE_DESC desc;int image=0;
    auto GetDesc(){return desc;}
    HRESULT GetDevice(void*,void**);
    HRESULT GetHeapProperties(D3D12_HEAP_PROPERTIES*,D3D12_HEAP_FLAGS*){return S_OK;}
    void SetName(const wchar_t*){}
};
struct D3D12_RESOURCE_BARRIER {
    int Type=0;
    struct {ID3D12Resource* pResource=nullptr;D3D12_RESOURCE_STATES StateBefore{},StateAfter{};unsigned Subresource=0;} Transition;
};
constexpr int D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=0;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0;
struct ID3D12GraphicsCommandList:IUnknown {
    ID3D12Device* device=nullptr;std::uint64_t pipeline=7;
    int GetType(){return D3D12_COMMAND_LIST_TYPE_DIRECT;}
    HRESULT GetDevice(void*,void**);
    std::vector<std::function<void()>> commands;
    void ResourceBarrier(unsigned,const D3D12_RESOURCE_BARRIER*){}
    void CopyResource(ID3D12Resource* to,ID3D12Resource* from){commands.push_back([=]{to->image=from->image;});}
    void Execute(){for(auto& command:commands)command();}
};
''')
    fake=fake.replace('std::vector<std::unique_ptr<ID3D12Fence>> fences;',r'''
    std::vector<std::unique_ptr<ID3D12Fence>> fences;
    std::vector<std::unique_ptr<ID3D12Resource>> resources;
    bool removed=false;unsigned allocations=0;
    HRESULT GetDeviceRemovedReason(){return removed?E_FAIL:S_OK;}
    struct Allocation{UINT64 SizeInBytes;};
    Allocation GetResourceAllocationInfo(int,int,const D3D12_RESOURCE_DESC* desc){return {desc->Width*desc->Height*4};}
    HRESULT CreateCommittedResource(D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC* desc,int,void*,void*,void** output){
        auto resource=std::make_unique<ID3D12Resource>();resource->device=this;resource->desc=*desc;
        *output=resource.get();resources.push_back(std::move(resource));++allocations;return S_OK;
    }
''')
    fake+='\nHRESULT ID3D12Resource::GetDevice(void*,void** out){if(!device)return E_FAIL;device->AddRef();*out=device;return S_OK;}\n'
    fake+='\nHRESULT ID3D12GraphicsCommandList::GetDevice(void*,void** out){if(!device)return E_FAIL;device->AddRef();*out=device;return S_OK;}\n'
    (out/'fake.h').write_text(fake)
    lifecycle=(ROOT/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h').read_text()
    code=(ROOT/'tests/ifg_copy_consumers103.cpp.in').read_text()
    code=code.replace('GPU_USE_REGISTRY',lifecycle[lifecycle.index('namespace FrameLifecycle::Dx12'):])
    input_book=(ROOT/'OptiScaler/framegen/dlssg/DLSSGInputUses103.h').read_text()
    code=code.replace('INPUT_USE_BOOK',input_book[input_book.index('class DLSSGInputUses103'):])
    mutex=(ROOT/'OptiScaler/OwnedMutex.h').read_text()
    code=code.replace('OWNED_MUTEX',mutex[mutex.index('class OwnedMutex'):])
    quarantine=(ROOT/'OptiScaler/misc/GpuCopyRetirement103.h').read_text()
    code=code.replace('COPY_QUARANTINE',quarantine[quarantine.index('namespace GpuCopyRetirement103'):])
    header=(ROOT/'OptiScaler/framegen/IFGFeature_Dx12.h').read_text()
    common_header=(ROOT/'OptiScaler/framegen/dlssg/DLSSG_Common.h').read_text()
    begin=common_header.index('    PresentedRate::PresentScope BeginPresentObservation()')
    end=common_header.index('\n    }',begin)+6
    code=code.replace('BEGIN_PRESENT_METHOD',common_header[begin:end])
    code=code.replace('DX12_RESOURCE',header[header.index('struct Dx12Resource'):header.index('struct LockedDx12Resource')])
    ifg=(ROOT/paths[0]).read_text();dlssg=(ROOT/paths[1]).read_text()
    flip_type='bool' if 'bool IFGFeature_Dx12::FlipResource(' in ifg else 'void'
    code=code.replace('FLIP_DECL',flip_type+' FlipResource(Dx12Resource*);')
    methods=[method(ifg,'bool IFGFeature_Dx12::CreateBufferResource('),
             method(ifg,flip_type+' IFGFeature_Dx12::FlipResource('),
             method(ifg,'void IFGFeature_Dx12::ResourceBarrier('),
             method(ifg,'bool IFGFeature_Dx12::CopyResource('),
             method(dlssg,'bool DLSSG_Dx12::SetResource(')]
    methods += [method(dlssg, signature) for signature in [
        'bool DLSSG_Dx12::Dispatch(', 'DLSSGInputUses103::Key DLSSG_Dx12::InputOwner103(',
        'void DLSSG_Dx12::BeginInputPresent103(', 'bool DLSSG_Dx12::NeedsInputPresent103(',
        'void DLSSG_Dx12::CaptureInputPresent103(', 'void DLSSG_Dx12::EndInputPresent103(']]
    common=(ROOT/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
    methods += [method(common,signature) for signature in ['void DLSSG_Common::ObservePresent(', 'void DLSSG_Common::QueryState(']]
    fsr=(ROOT/paths[4]).read_text();reprojection=(ROOT/paths[5]).read_text()
    code=code.replace('FSR_CONVERSION_SCOPE',method(fsr,'class ScopedFsrConversion103')+';')
    queue_helper=(ROOT/'OptiScaler/framegen/lifecycle/ProviderInput103.h').read_text()
    code=code.replace('PROVIDER_QUEUE_READY',method(queue_helper,'inline bool ProducerReadyForQueue103('))
    methods += [method(fsr,'bool FSRFG_Dx12::HudlessFormatTransfer('),
                method(fsr,'bool FSRFG_Dx12::UIFormatTransfer('),
                method(fsr,'bool FSRFG_Dx12::Present('),
                method(reprojection,'bool Reprojection_Dx12::Present(')]
    code=code.replace('PRODUCTION_BODIES','\n\n'.join(methods))
    source=out/'probe.cpp';binary=out/'probe';source.write_text(code)
    command=['g++','-std=c++20','-O1','-g','-pthread','-fsanitize=address,undefined',
             '-fno-sanitize-recover=all','-no-pie','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             '-I'+str(ROOT),'-I'+str(ROOT/'OptiScaler'),'-I'+str(out),str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',LSAN_OPTIONS='detect_leaks=0')
    cases=[]
    if compiled.returncode:
        print(compiled.stdout+compiled.stderr)
    else:
        scenarios=('copy-worker-release','copy-receipt','failed-flip','active-copy','pending-vendor','fence-completion','replay-completion',
                   'query-reentry','reentrant-copy-collection','failed-present','failed-query','changed-generation','changed-owner','overlap-query',
                   'overlap-present','failed-dispatch','tag-failure','retired-progress','retired-pressure',
                   'failed-ui-transfer','failed-hudless-transfer','failed-hudless-producer-transfer',
                   'failed-fsr-required-ui','failed-reprojection-required-ui')
        for case in scenarios:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,env=env,timeout=20)
            (out/(case+'.log')).write_text(run.stdout+run.stderr)
            cases.append(dict(case=case,exit=run.returncode,output=run.stdout+run.stderr))
            print(run.stdout+run.stderr)
    after={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in paths}
    passed=compiled.returncode==0 and len(cases)==24 and all(case['exit']==0 for case in cases)
    report=dict(passed=passed,compiled=compiled.returncode==0,compile_exit=compiled.returncode,cases=cases,
                source_unchanged=before==after,source_sha256=before,physical_gpu_executed=False,
                production_methods=[part.splitlines()[0] for part in methods],command=command)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
