#!/usr/bin/env python3
"""Run actual provider tag/Present bodies with the actual use ledger and CPU API doubles."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def function(source, signature):
    first = source.index(signature)
    end = source.index('{', first) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[first:end]


p = argparse.ArgumentParser()
p.add_argument('--out', required=True, type=Path)
a = p.parse_args()
root = Path(__file__).resolve().parents[1]
a.out.mkdir(parents=True, exist_ok=True)
source = root / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'
text = source.read_text()
life = root / 'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
life_text = life.read_text()
shim = a.out / 'shims/framegen/lifecycle/FrameLifecycleDx12.h'
shim.parent.mkdir(parents=True, exist_ok=True)
fake = (root / 'tests/frame_lifecycle_dx12_fake.h').read_text()
fake = fake.replace('void Attach(T* v){assert(!p);p=v;}', 'void Attach(T* v){assert(!p);p=v;} T* Detach(){auto* out=p;p=nullptr;return out;}')
fake = fake.replace('struct ID3D12Resource:IUnknown{};', '''
struct ID3D12Device;
struct D3D12_RESOURCE_DESC {UINT64 Width=16;UINT Height=16;int Format=7,Flags=0;};
struct D3D12_HEAP_PROPERTIES{};using D3D12_HEAP_FLAGS=int;
constexpr int D3D12_HEAP_FLAG_NONE=0,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=1,DXGI_FORMAT_R32_FLOAT=5;
struct ID3D12Resource:IUnknown {
    ID3D12Device* device=nullptr;D3D12_RESOURCE_DESC desc;int image=0;
    auto GetDesc(){return desc;}HRESULT GetDevice(void*,void**);
    HRESULT GetHeapProperties(D3D12_HEAP_PROPERTIES*,D3D12_HEAP_FLAGS*){return S_OK;}
};
struct D3D12_RESOURCE_BARRIER {int Type=0;struct {ID3D12Resource* pResource=nullptr;
    D3D12_RESOURCE_STATES StateBefore{},StateAfter{};unsigned Subresource=0;} Transition;};
constexpr int D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=0;
''')
fake = fake.replace('std::vector<std::unique_ptr<ID3D12Fence>> fences;', '''
    std::vector<std::unique_ptr<ID3D12Fence>> fences;
    std::vector<std::unique_ptr<ID3D12Resource>> resources;unsigned allocations=0;
    HRESULT GetDeviceRemovedReason(){return S_OK;}
    struct Allocation{UINT64 SizeInBytes;};
    Allocation GetResourceAllocationInfo(int,int,const D3D12_RESOURCE_DESC* desc){return {desc->Width*desc->Height*4};}
    HRESULT CreateCommittedResource(D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC* desc,int,void*,void*,void** output){
        auto resource=std::make_unique<ID3D12Resource>();resource->device=this;resource->desc=*desc;
        *output=resource.get();resources.push_back(std::move(resource));++allocations;return S_OK;
    }
''')
fake += '\ninline HRESULT ID3D12Resource::GetDevice(void*,void** out){if(!device)return E_FAIL;device->AddRef();*out=device;return S_OK;}\n'
(a.out / 'fake.h').write_text(fake)
shim.write_text('#pragma once\n#include "' + str(a.out.resolve() / 'fake.h') + '"\n' +
                life_text[life_text.index('namespace FrameLifecycle::Dx12'):])
helper = root / 'OptiScaler/framegen/xefg/XeFGInputUses103.h'
bodies = function(text, 'bool XeFG_Dx12::TagStoredResource(') + '\n'
bodies += function(text, 'bool XeFG_Dx12::PublishPresentStatus(') + '\n'
if 'void XeFG_Dx12::ObserveInputPresent103(' in text:
    bodies += function(text, 'void XeFG_Dx12::ObserveInputPresent103(') + '\n'
dispatch = function(text, 'bool XeFG_Dx12::Dispatch(const xefg::FrameKey& key,')
bodies += dispatch[:dispatch.index('    for (const auto type : { FG_ResourceType::HudlessColor, FG_ResourceType::UIColor })')] + '    return true;\n}\n'
if 'bool XeFG_Dx12::InputProducersReady103(' in text:
    bodies += function(text, 'bool XeFG_Dx12::InputProducersReady103(') + '\n'
    bodies = '#include "framegen/lifecycle/ProviderInput103.h"\n' + bodies
fixture = (root / 'tests/provider_consumers103.cpp.in').read_text()
fixture = fixture.replace('// @helper@', '#include "framegen/xefg/XeFGInputUses103.h"\n#define HAS_INPUT_USES103 1' if helper.exists() else '')
fixture = fixture.replace('// @bodies@', bodies)
ifg = (root / 'OptiScaler/framegen/IFGFeature_Dx12.cpp').read_text()
copy_book = (root / 'OptiScaler/misc/GpuCopyRetirement103.h').read_text()
fixture = fixture.replace('// @copy-book@', copy_book[copy_book.index('namespace GpuCopyRetirement103'):])
fixture = fixture.replace('// @copy-methods@', '\n'.join(function(ifg, signature) for signature in [
    'bool IFGFeature_Dx12::CreateBufferResource(', 'bool IFGFeature_Dx12::CopyResource(',
    'void IFGFeature_Dx12::ResourceBarrier(']))
cpp = a.out / 'consumers.cpp'
cpp.write_text(fixture)
exe = a.out / 'consumers'
cases = ['only-now', 'until-present', 'wrong-frame', 'wrong-owner', 'failed-present', 'failed-signal',
         'sdk-failure', 'unobserved-list', 'replay', 'application-queue', 'capacity', 'removed-device', 'copy-cycles',
         'producer-unsubmitted', 'producer-same-queue', 'producer-other-pending', 'producer-other-complete',
         'producer-replay', 'producer-removed']
commands = [('compile', ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                         '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread',
                         '-I' + str(a.out / 'shims'), '-I' + str(root), '-I' + str(root / 'OptiScaler'),
                         str(cpp), '-o', str(exe)])]
commands += [(case, [str(exe), case]) for case in cases]
results = []
for name, command in commands:
    run = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=30)
    (a.out / (name + '.log')).write_text(run.stdout + run.stderr)
    print(name, run.returncode, run.stdout + run.stderr, end='\n')
    results.append({'name': name, 'command': command, 'exit_code': run.returncode})
    if name == 'compile' and run.returncode:
        break
paths = [source, life, root / 'OptiScaler/framegen/lifecycle/GpuUseTracker103.inc',
         root / 'OptiScaler/framegen/IFGFeature_Dx12.cpp', root / 'OptiScaler/misc/GpuCopyRetirement103.h']
if helper.exists():
    paths.append(helper)
report = {'passed': len(results) == len(commands) and all(item['exit_code'] == 0 for item in results),
          'cases': len(cases),
          'scope': 'Actual XeFG tag/Present/consumer ledger and use tracker; CPU COM/fence/SDK boundaries. No physical GPU evidence.',
          'source_sha256': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
          'results': results}
(a.out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
raise SystemExit(not report['passed'])
