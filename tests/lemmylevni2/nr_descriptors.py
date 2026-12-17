"""Run original and current Present guide clears + flow descriptor writes against instrumented heaps.

2.1.14 clears the synthetic depth once per texture and motion in RecordMotion: the current trace must be the
original one with exactly those clears removed (tests/lemmylevni2/guides214.py checks the motion side), and every
clear it still records, depth here and motion through ClearGuide, uses the right resource's bound-once views."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
path = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
baseline = 'ed962934148018c21f9771b69a51f67b641fc7a6'
old = ((Path(sys.argv[1]) / path).read_text() if len(sys.argv) > 1 else
       subprocess.check_output(['git', 'show', baseline + ':' + path], cwd=root).decode())
new = (root / path).read_text()


def between(text, a, b):
    start = text.index(a)
    return text[start:text.index(b, start)]


def method(text, sig):
    return between(text, '    void ' + sig + '(', '\n    }') + '\n    }\n'


# Inspect the call sites too. A rebuilt resource must never retain its old slot.
alloc = between(new, '        if (!input)', '        if (desc.Width != width')
ready = between(new, '    bool FlowReady()', '    void FlowView(')
assert alloc.index('depth = Texture') < alloc.index('CreateGuideViews();')
assert ready.index('if (flowCreated)') < ready.index('CreateDescriptorHeap') < ready.index('CreateFlowViews();')
assert new.count('CreateGuideViews();') == new.count('CreateFlowViews();') == 1
reset = between(new, '    void ResetSize()', '    void InvalidateNrHistory()')
assert 'flowCreated = false;' in reset and 'input.Reset();' in reset
assert 'FlowView(' not in between(new, '    bool RecordFlow(', '        cmd->SetDescriptorHeaps(1, heaps);')

source = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
using UINT = unsigned;
using UINT64 = unsigned long long;
using SIZE_T = size_t;
using DXGI_FORMAT = unsigned;
using D3D12_RESOURCE_STATES = unsigned;
enum : unsigned {
    D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, D3D12_UAV_DIMENSION_TEXTURE2D, D3D12_SRV_DIMENSION_TEXTURE2D,
    D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING, DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_R16G16_SINT,
    DXGI_FORMAT_R32_FLOAT, DXGI_FORMAT_R16G16_FLOAT, DXGI_FORMAT_R32_UINT,
    D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE,
    D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_UNORDERED_ACCESS
};
struct Desc {
    unsigned Format, ViewDimension, Shader4ComponentMapping;
    struct { unsigned MipLevels; } Texture2D;
};
using D3D12_UNORDERED_ACCESS_VIEW_DESC = Desc;
using D3D12_SHADER_RESOURCE_VIEW_DESC = Desc;
struct ID3D12Resource {
    unsigned id, Format;
    ID3D12Resource* Get() {return this;}
    ID3D12Resource GetDesc() {return *this;}
};
struct Handle { SIZE_T ptr; };
struct Heap {
    SIZE_T offset;
    Heap* operator->() {return this;}
    Handle GetCPUDescriptorHandleForHeapStart() {return {offset};}
    Handle GetGPUDescriptorHandleForHeapStart() {return {offset + 4096};}
};
struct Device {
    unsigned stride=32, writes=0;
    std::array<unsigned,4096> views{};
    std::vector<unsigned> trace;
    Device* operator->() {return this;}
    Device* Get() {return this;}
    unsigned GetDescriptorHandleIncrementSize(int) {return stride;}
    void write(ID3D12Resource* r, Desc* d, Handle h, bool uav) {
        assert(d->Format == r->Format);
        assert(d->ViewDimension == (uav? D3D12_UAV_DIMENSION_TEXTURE2D : D3D12_SRV_DIMENSION_TEXTURE2D));
        if(!uav) assert(d->Shader4ComponentMapping==D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING && d->Texture2D.MipLevels==1);
        views.at(h.ptr) = 2*r->id+uav;
        ++writes;
    }
    void CreateUnorderedAccessView(ID3D12Resource* r, void*, Desc* d, Handle h){write(r,d,h,true);}
    void CreateShaderResourceView(ID3D12Resource* r, Desc* d, Handle h){write(r,d,h,false);}
    void CopyResource(ID3D12Resource* a, ID3D12Resource* b){trace.insert(trace.end(),{1,a->id,b->id});}
    void ClearUnorderedAccessViewFloat(Handle gpu, Handle cpu, ID3D12Resource* r, const float* values, int, void*) {
        assert(views.at(gpu.ptr-4096)==2*r->id+1 && views.at(cpu.ptr)==2*r->id+1);
        trace.insert(trace.end(),{2,r->id,unsigned(gpu.ptr),unsigned(cpu.ptr),unsigned(values[0]*2)});
    }
};
struct Context {
    Device device;
    Device& cmd = device;
    Heap heap{0},clearCpu{512},flowHeap{1024},flowScdClear{2048};
    ID3D12Resource motion{},depth{},input{},flowInput{},flowSparse{},flowHeld{},flowScd{},external{};
    unsigned format=0;
    bool depthHalf=false;
    void allocate(unsigned n) {
        motion={n+1,DXGI_FORMAT_R16G16_FLOAT}; depth={n+2,DXGI_FORMAT_R32_FLOAT}; external={n+3,depth.Format};
        format=100+n%3; input={n+4,format}; flowInput={n+5,DXGI_FORMAT_R8G8B8A8_UNORM};
        flowSparse={n+6,DXGI_FORMAT_R16G16_SINT}; flowScd={n+7,DXGI_FORMAT_R32_UINT};
        flowHeld={n+8,DXGI_FORMAT_R32_UINT};
    }
    void Transition(Device*,ID3D12Resource* r,unsigned from,unsigned to) {
        device.trace.insert(device.trace.end(),{3,r->id,from,to});
    }
};
"""
for name, text in [('Before', old), ('After', new)]:
    source += 'struct ' + name + ' : Context {\n' + method(text, 'FlowView')
    if name == 'After':
        source += method(text, 'CreateGuideViews') + method(text, 'CreateFlowViews') + method(text, 'ClearGuide')
    else:
        source += '    void CreateFlowViews() {\n' + between(text, '        FlowView(0, input.Get()',
                                                           '        ID3D12DescriptorHeap* heaps[]') + '    }\n'
    source += '    void record(ID3D12Resource* realDepth) {\n'
    if name == 'Before':
        source += between(text, '        cmd->SetDescriptorHeaps(1, heaps);\n        auto cpu = heap->',
                          '        bool flowValid = false, sceneCut').split('\n', 1)[1]
    else:
        # The 2.1.14 guide block, and the flag it sets once the list is submitted (Frame, after ExecuteCommandLists).
        source += between(text, '        cmd->SetDescriptorHeaps(1, heaps);\n        // 2.1.14: the synthetic depth',
                          '        bool flowValid = false, sceneCut').split('\n', 1)[1]
        submit = between(text, '        // The depth clear, recorded before the producer list was closed',
                         '        Check(queue->Signal(fence.Get(), ++serial));')
        assert submit.count('depthHalf = true;') == 1
        source += submit
    source += '    }\n};\n'
source += r"""
int main() {
    Before a;
    After b;
    bool ready=false;
    unsigned sets=0, flows=0, skipped=0, cleared=0;
    for(unsigned i=0; i<100000; ++i) {
        bool resize=i%211==0;
        bool real=i>=1000 && i%3!=0;
        bool flow=i<1000 || (i/71)%5!=0;
        unsigned last=b.device.writes;
        if (resize) {
            a.device.stride=b.device.stride=16u<<(sets%3);
            a.allocate(10*i); b.allocate(10*i);
            b.CreateGuideViews(); ready=false; ++sets;
            b.depthHalf=false; // the creation site in Frame
        }
        a.device.trace.clear(); b.device.trace.clear();
        const bool half=b.depthHalf;
        a.record(real ? a.external.Get() : nullptr);
        b.record(real ? b.external.Get() : nullptr);
        // The original trace without its motion clear, and with the depth clear replaced by the plain transition
        // when the depth already held 0.5. Everything else, real depth copies included, is unchanged.
        std::vector<unsigned> expected;
        for(size_t k=0;k<a.device.trace.size();) {
            const unsigned op=a.device.trace[k], n=op==1?3:op==2?5:4, id=a.device.trace[k+1];
            const bool depthOp=id==a.depth.id && op!=1;
            if(id==a.motion.id) {}
            else if(depthOp && !real && half) {
                if(op==3 && a.device.trace[k+2]==D3D12_RESOURCE_STATE_COMMON)
                    expected.insert(expected.end(),{3,id,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE});
            }
            else expected.insert(expected.end(),a.device.trace.begin()+k,a.device.trace.begin()+k+n);
            k+=n;
        }
        assert(b.device.trace==expected);
        assert(b.depthHalf==!real);
        if(!real) ++(half ? skipped : cleared);
        // Motion's clear moved to RecordMotion: it must still write motion's own views, as the original did.
        if(i%7==0) {
            std::vector<unsigned> motion;
            for(size_t k=0;k<a.device.trace.size();) {
                const unsigned op=a.device.trace[k], n=op==1?3:op==2?5:4;
                if(a.device.trace[k+1]==a.motion.id) motion.insert(motion.end(),a.device.trace.begin()+k,a.device.trace.begin()+k+n);
                k+=n;
            }
            b.device.trace.clear();
            b.ClearGuide(0, D3D12_RESOURCE_STATE_COMMON);
            assert(b.device.trace==motion);
        }
        bool first=flow && !ready;
        if (flow) {
            a.CreateFlowViews();
            if(first) {b.CreateFlowViews();ready=true;++flows;}
            for(unsigned s=0;s<8;++s) {
                unsigned slot=1024+s*b.device.stride;
                assert(a.device.views[slot]==b.device.views[slot]);
            }
            assert(a.device.views[2048]==b.device.views[2048]);
        }
        assert(b.device.writes-last==4u*resize+9u*first);
        if(i==210) assert(a.device.writes==211*13 && b.device.writes==13);
    }
    printf("PASS frames=100000 sets=%u flows=%u before=%u after=%u steady_rewrites=0, same views; synthetic depth "
           "clears %u, skipped %u (2.1.14); every other clear and transition unchanged\n",
           sets,flows,a.device.writes,b.device.writes,cleared,skipped);
    assert(skipped>0 && cleared>=sets);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'descriptors'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', exe],
                   input=source, text=True, check=True)
    subprocess.run([exe], check=True)
