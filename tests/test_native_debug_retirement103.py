#!/usr/bin/env python3
"""Execute native Render/BeforeResize and their narrow production resize entries.

D3D12 object creation and drawing are CPU boundary doubles. The actual renderer
submission, retained references, slot fences and maintenance methods are used.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from swapchain_lifetime_140 import function

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--out', required=True, type=Path)
a = p.parse_args()
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=False)

base = (ROOT / 'tests/frame_lifecycle_dx12_fake.h').read_text()
base = base.replace('using UINT64=', 'using LONG=long;using BOOL=int;constexpr BOOL FALSE=0;\nusing UINT64=')
base = base.replace('enum D3D12_RESOURCE_STATES{', 'using D3D12_RESOURCE_STATES=unsigned;enum {')
base = base.replace('D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64',
    'D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=128,\n'
    'D3D12_RESOURCE_STATE_COPY_SOURCE=2048,D3D12_RESOURCE_STATE_COPY_DEST=1024,\n'
    'D3D12_RESOURCE_STATE_PRESENT=0,D3D12_RESOURCE_STATE_RENDER_TARGET=4')
base = base.replace('struct ID3D12Resource:IUnknown{};', (ROOT / 'tests/native_debug_retirement103_types.h').read_text())
base = base.replace('std::vector<std::unique_ptr<ID3D12Fence>> fences;',
    'std::vector<std::unique_ptr<ID3D12Fence>> fences;bool failInit=false;\n'
    'HRESULT CreateCommittedResource(const D3D12_HEAP_PROPERTIES*,int,const D3D12_RESOURCE_DESC*,int,void*,void*,void**);\n'
    'template<class... T> void CreateShaderResourceView(T...){}\n'
    'template<class... T> void CreateRenderTargetView(T...){}\n')
base = base.replace('explicit ID3D12CommandQueue(ID3D12Device* d):device(d){}',
    'unsigned executions=0;struct Desc{int Type=0;};Desc GetDesc(){return {};}\n'
    'void ExecuteCommandLists(unsigned,ID3D12CommandList* const*){++executions;}\n'
    'explicit ID3D12CommandQueue(ID3D12Device* d):device(d){}')
base = base.replace('T* Get()const{return p;}', 'void Reset(){if(p)p->Release();p=nullptr;}T* Get()const{return p;}')
(out / 'fake.h').write_text(base)
for name in ('d3d12.h', 'wrl/client.h', 'misc/GpuFence.h', 'misc/DeferredRelease.h'):
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#pragma once\n#include "fake.h"\n')

renderer_path = ROOT / 'OptiScaler/legacy_motion/native/diagnostics/NativeDebugRenderer103.h'
renderer = renderer_path.read_text()
init_start = renderer.index('        bool Init(ID3D12Device*')
brace = renderer.index('{', init_start)
depth, end = 1, brace + 1
while depth:
    depth += (renderer[end] == '{') - (renderer[end] == '}')
    end += 1
renderer = renderer[:brace] + '''{
            if(d->failInit)return false;
            device=d;queue=q;format=f;pass.RetireInputs();
            if(!allocator)allocator=MakeNative103<ID3D12CommandAllocator>();
            if(!list)list=MakeNative103<ID3D12GraphicsCommandList>();
            if(!srv)srv=MakeNative103<ID3D12DescriptorHeap>();
            if(!rtv)rtv=MakeNative103<ID3D12DescriptorHeap>();
            if(!root)root=MakeNative103<ID3D12RootSignature>();
            if(!pipeline)pipeline=MakeNative103<ID3D12PipelineState>();
            return true;
        }''' + renderer[end:]
renderer = renderer[renderer.index('namespace native::motion_debug {'):]
inputs = (ROOT / 'OptiScaler/legacy_motion/native/diagnostics/MotionViewPass.h').read_text()
inputs = inputs[inputs.index('namespace native::motion_debug {'):inputs.index('// One instance per in-flight owner slot.')]

source = (ROOT / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
signature = 'bool native::motion_debug::BeforeNativeResize103('
maintenance = function('OptiScaler/inputs/FG/Streamline_Inputs.cpp', signature) if signature in source else \
    'bool native::motion_debug::BeforeNativeResize103(IUnknown*){return true;}'
code = '#include "fake.h"\n' + (ROOT / 'tests/native_debug_retirement103_boundary.h').read_text()
code += '\n#include "OptiScaler/legacy_motion/native/diagnostics/NativeDebugCapture103.h"\n'
code += '''
struct ProviderResizeBoundary103 {bool PrepareForResize103(){return true;}};
struct State {
 ProviderResizeBoundary103* currentFG=nullptr;IUnknown* currentFGSwapchain=nullptr;
 struct {bool modernBeforeResize(IUnknown*){return true;}} slFGInputs;
 static State& Instance(){static State state;return state;}
};
'''
code += '#include "OptiScaler/legacy_motion/native/FlowDebugViews.h"\n' + inputs
code += '''
class Pass {
    Microsoft::WRL::ComPtr<ID3D12Resource> output;
public:
    void RetireInputs(){}
    ID3D12Resource* Record(ID3D12Device* device,ID3D12GraphicsCommandList*,const Inputs&) {
        if(!output){output=MakeNative103<ID3D12Resource>();output->device=device;}return output.Get();
    }
};
bool BeforeNativeResize103(IUnknown*);
}
''' + renderer + '\n' + maintenance

# Keep the real admission statements immediately after queue idle. The unrelated
# menu/provider configuration in the surrounding resize method is a boundary.
wrapped = (ROOT / 'OptiScaler/wrapped/wrapped_swapchain.cpp').read_text()
for suffix, signature in [('0', 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers('),
                          ('1', 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(')]:
    body = function('OptiScaler/wrapped/wrapped_swapchain.cpp', signature)
    begin = body.index('    const auto idleResult = WaitForGPUIdle();')
    stop = body.index('    const HRESULT menuPrepared', begin)
    code += '\nHRESULT WrapperResize' + suffix + '(IDXGISwapChain* _real){\n' + body[begin:stop] + '\nreturn NativeResize103(_real);}\n'

for suffix, signature in [('0', 'HRESULT FGHooks::hkResizeBuffers('),
                          ('1', 'HRESULT FGHooks::hkResizeBuffers1(')]:
    body = function('OptiScaler/hooks/FG_Hooks.cpp', signature)
    begin = body.index('    const auto forwardResize = [&]() {')
    stop = body.index('\n    };', begin) + len('\n    };')
    code += '''
HRESULT HookResize''' + suffix + '''(IDXGISwapChain* This){
    UINT BufferCount=2,Width=1920,Height=1080,SwapChainFlags=0;
    DXGI_FORMAT NewFormat=DXGI_FORMAT_R8G8B8A8_UNORM,Format=NewFormat;
    const UINT* pCreationNodeMask=nullptr;IUnknown* const* ppPresentQueue=nullptr;
    (void)Format;(void)pCreationNodeMask;(void)ppPresentQueue;
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleResize;
''' + body[begin:stop] + '\nreturn forwardResize();}\n'
code += (ROOT / 'tests/native_debug_retirement103.cpp.in').read_text()
cpp, exe = out / 'native-debug-retirement.cpp', out / 'native-debug-retirement'
cpp.write_text(code)
command = ['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-dangling-pointer',
           '-fsanitize=undefined', '-fno-sanitize-recover=all', '-pthread', '-I'+str(out), '-I'+str(ROOT),'-I'+str(ROOT/'OptiScaler'),
           str(cpp), '-o', str(exe)]
build = subprocess.run(command, capture_output=True, text=True)
(out / 'build.log').write_text(build.stdout + build.stderr)
print(build.stdout + build.stderr, end='')
results = []
if build.returncode == 0:
    for name in ('completed-wrapper-resize', 'completed-wrapper-resize1', 'completed-hook-resize',
                 'completed-hook-resize1', 'pending-blocks-native-resize', 'failed-signal-retains',
                 'alias-retires-native-owner', 'foreign-chain-unaffected', 'debug-off-unaffected',
                 'release-outside-renderer-lock', 'pre-submit-failure-releases', 'completed-render-reuse',
                 'sdk-transaction-owner-draws'):
        result = subprocess.run([str(exe), name], capture_output=True, text=True, timeout=15)
        (out / (name + '.log')).write_text(result.stdout + result.stderr)
        print(name, result.returncode, result.stdout + result.stderr, flush=True)
        results.append(dict(case=name, exit_code=result.returncode))
passed = build.returncode == 0 and len(results) == 13 and all(not r['exit_code'] for r in results)
(out / 'results.json').write_text(json.dumps(dict(passed=passed, build_exit=build.returncode, command=command,
    production_renderer_sha256=hashlib.sha256(renderer_path.read_bytes()).hexdigest(), cases=results,
    actual_render_and_maintenance=True, native_factory_and_draw_doubles=True,
    native_windows_execution=False, physical_gpu=False), indent=2) + '\n')
raise SystemExit(0 if passed else 1)
