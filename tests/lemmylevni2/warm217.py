"""Run the actual 2.1.17 preparation, handoff and DXBC selection against counted Windows/D3D calls."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import CXX, cut  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
amd = parser.parse_args().root.resolve() / 'OptiScaler/dlssnr/amd'
src = (amd / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
old = 'void PrepareSurface()' not in src
if not old:
    present = (amd / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    bridge = (amd / 'AmdBridge.cpp').read_text(encoding='utf-8-sig')
    assert present.index('koruma->PreparePresent(') < present.index('koruma->Record(')
    assert bridge.index('edgeGuard->PrepareSurface();') < bridge.index('edgeGuard->RecordSurface(')
    assert '#include "WarmWork217.h"' in src

cpp = r'''
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#define CALLBACK
#define LEMMY_GUARD_DXBC 1
using BOOL=bool; using UINT=unsigned; using ULONGLONG=unsigned long long;
using HMODULE=void*; using LPCWSTR=const wchar_t*; using PTP_CALLBACK_INSTANCE=void*;
using TP_CALLBACK_ENVIRON=int;
constexpr int TP_CALLBACK_PRIORITY_LOW=1, GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4;
void (*queued)(void*,void*)=nullptr;
void *arg=nullptr, *deferred=nullptr;
bool pin=true, submit=true, immediate=false;
// -1 missing, -2 empty, -3 read failure, 0/1 explicit, 2 invalid, 11 oversized.
int refs=0, value=-1;
using DWORD=unsigned;
constexpr DWORD ERROR_SUCCESS=0, ERROR_ENVVAR_NOT_FOUND=203;
thread_local DWORD lastError=ERROR_ENVVAR_NOT_FOUND;
DWORD GetLastError(){return lastError;}
void SetLastError(DWORD code){lastError=code;}
std::atomic<ULONGLONG> ticks{0};
ULONGLONG GetTickCount64() {return ticks.load();}
UINT GetEnvironmentVariableW(LPCWSTR name,wchar_t* buf,UINT len) {
    assert(std::wstring(name)==L"LEMMY_GUARD_WARMUP" && len==2);
    if(value==-1){SetLastError(ERROR_ENVVAR_NOT_FOUND);return 0;}
    if(value==-2){*buf=0;return 0;}
    if(value==-3){SetLastError(87);return 0;}
    *buf=value==0 ? L'0' : value==2 ? L'x' : L'1';
    return value==11 ? 3u : 1u;
}
bool GetModuleHandleExW(UINT flags,LPCWSTR address,HMODULE* mod) {
    assert(flags==4 && address);
    if(!pin) return false;
    ++refs; *mod=&refs; return true;
}
void FreeLibrary(HMODULE owner){assert(owner==&refs && refs==1); --refs;}
void FreeLibraryWhenCallbackReturns(void*,HMODULE owner){assert(!deferred); deferred=owner;}
void InitializeThreadpoolEnvironment(int* env){*env=0;}
void SetThreadpoolCallbackPriority(int* env,int priority){*env=priority;}
void DestroyThreadpoolEnvironment(int*){}
thread_local bool worker=false;
void drain() {
    assert(queued && refs==1 && !deferred);
    worker=true; std::exchange(queued,nullptr)(nullptr,arg); worker=false;
    FreeLibrary(std::exchange(deferred,nullptr));
}
bool TrySubmitThreadpoolCallback(void (*fn)(void*,void*),void* data,int* env) {
    assert(*env==TP_CALLBACK_PRIORITY_LOW && refs==1 && !queued);
    if(!submit) return false;
    queued=fn; arg=data;
    if(immediate) drain();
    return true;
}
@SUPPORT@
#define IID_PPV_ARGS(x) x
#define FAILED(x) ((x)<0)
using HRESULT=int; using DXGI_FORMAT=int; using D3D12_CPU_DESCRIPTOR_HANDLE=int;
constexpr int DXGI_FORMAT_R8G8B8A8_UNORM=1,DXGI_FORMAT_B8G8R8A8_UNORM=2;
namespace Microsoft::WRL {
template<class T> struct ComPtr:std::shared_ptr<T> {
    ComPtr()=default;
    explicit ComPtr(T* p):std::shared_ptr<T>(p->shared_from_this()) {}
    T* Get()const{return this->get();}
};
}
using Microsoft::WRL::ComPtr;
namespace LemmyGuardDxbc {
inline constexpr int Surface[]={1},Blocks[]={2},Share[]={3},Apply[]={4},Changes[]={5},
                     Scene[]={6},MatchApply[]={7},Grid[]={8},Cells[]={9};
}
constexpr int D3D12_DESCRIPTOR_RANGE_TYPE_SRV=1,D3D12_DESCRIPTOR_RANGE_TYPE_UAV=2,
              D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE=3,D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS=4,
              D3D_ROOT_SIGNATURE_VERSION_1=5,D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV=6,
              D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE=7;
struct D3D12_DESCRIPTOR_RANGE {UINT type,n,start,space,offset;};
struct D3D12_ROOT_PARAMETER {
    UINT ParameterType;
    struct {UINT count;D3D12_DESCRIPTOR_RANGE* r;} DescriptorTable;
    struct {UINT reg,space,n;} Constants;
};
struct D3D12_ROOT_SIGNATURE_DESC {UINT NumParameters;D3D12_ROOT_PARAMETER* pParameters;};
struct D3D12_DESCRIPTOR_HEAP_DESC {UINT Type,NumDescriptors,Flags;};
struct ID3DBlob {
    bool sr;
    void* GetBufferPointer(){return &sr;}
    UINT GetBufferSize(){return sizeof(sr);}
};
int D3D12SerializeRootSignature(D3D12_ROOT_SIGNATURE_DESC* desc,int,ComPtr<ID3DBlob>* b,ComPtr<ID3DBlob>*) {
    const auto p=desc->pParameters;
    const auto r=p[0].DescriptorTable.r;
    assert(desc->NumParameters==2 && p[0].DescriptorTable.count==2 && p[1].Constants.n==12);
    const bool sr=r[0].n==2;
    assert((sr || r[0].n==8) && r[1].n==(sr?1u:8u) && r[1].start==(sr?3u:0u));
    b->reset(new ID3DBlob{sr});return 0;
}
struct ID3D12RootSignature {bool sr;void* owner;};
struct ID3D12PipelineState {int id;ID3D12RootSignature* root;};
struct D3D12_COMPUTE_PIPELINE_STATE_DESC {
    ID3D12RootSignature* pRootSignature;
    struct {const int* code;size_t length;} CS;
};
struct ID3D12Device:std::enable_shared_from_this<ID3D12Device> {
    int fg=0,bg=0,heaps=0,fail=-1,expire=-1,hold=-1;
    std::atomic<int> gate{0};
    int step() {
        if(!worker) {++fg; return 0;}
        const int n=++bg;
        if(n==expire)ticks+=64;
        if(n==hold){gate=1;while(gate.load()!=2) std::this_thread::yield();}
        if(n==fail)return -1;
        if(n== -fail-1)throw 1;
        return 0;
    }
    int CreateRootSignature(int,void* b,UINT,ComPtr<ID3D12RootSignature>* r) {
        if(step()<0)return -1;
        r->reset(new ID3D12RootSignature{*static_cast<bool*>(b),this});return 0;
    }
    int CreateComputePipelineState(D3D12_COMPUTE_PIPELINE_STATE_DESC* p,ComPtr<ID3D12PipelineState>* out) {
        auto* root=p->pRootSignature;const int id=*p->CS.code;
        assert(root && root->owner==this && root->sr==(id==1) && p->CS.length==sizeof(id));
        if(step()<0)return -1;
        out->reset(new ID3D12PipelineState{id,root});return 0;
    }
    int CreateDescriptorHeap(D3D12_DESCRIPTOR_HEAP_DESC* hd,ComPtr<int>* h) {
        assert(!worker && hd->NumDescriptors==128);++heaps;h->reset(new int(1));return 0;
    }
};
struct Option {unsigned v=0;unsigned value_or_default()const{return v;}};
struct Options {
    bool LemmyMatchMigrated=false;
    Option MochizukiRenoSourceEncoding,LemmyToneFidelity,LemmyColourFidelity,LemmyAdaptiveBlack,LemmyLightColour,
           LemmyHudGuard,LemmyGuardTemporal,LemmyDither,LemmyGuardHalo,LemmyLevelMatch;
};
namespace AmdPreSr {
struct GoruntuKoruma {
    static constexpr UINT kSets=8,kViews=16;
    UINT viewGeneration=1;
    ComPtr<int> heap;
@MEMBERS@
@CHECK@
@BUILD@
@PUBLIC@
    void verify(bool sr=false) {
        assert(root && root->sr==sr && device->heaps==1 && viewGeneration==2);
        auto test=[&](auto& p,int id){assert(p && p->id==id && p->root==root.Get());};
        if(sr){test(surface,1);return;}
        test(blocks,2); test(shares,3); test(apply,4);
        if(changes)test(changes,5);
        if(sceneApply)test(sceneApply,6);
        if(matchApply)test(matchApply,7);
        if(matchSums)test(matchSums,8);
        if(matchCells)test(matchCells,9);
    }
};
}
using namespace AmdPreSr;
int main() {
    using G=GoruntuKoruma;
    auto device=[] {return std::make_shared<ID3D12Device>();};
    Options match;match.LemmyLevelMatch.v=1;
    for(int path=0;path<5;++path) {
        auto d=device();G g(d.get());Options cfg;
        if(path==0)g.PrepareSurface();
        if(path==1)cfg.LemmyGuardHalo.v=1;
        if(path==2)cfg.LemmyHudGuard.v=1;
        if(path==3){cfg.LemmyMatchMigrated=true;cfg.LemmyGuardTemporal.v=cfg.LemmyLightColour.v=1;}
        if(path==4)cfg=match;
        if(path)g.PreparePresent(cfg,1);
        if(queued)drain();
        g.Build(path==0);g.verify(path==0);
        if(d->fg) {
            std::printf("RED first SR use still creates %d root/PSO objects on the caller\n",d->fg);
            return 1;
        }
        assert(d->bg==(path==0 ? 2 : path+3));
        assert(bool(g.changes)==(path==2 || path==3));
        assert(bool(g.sceneApply)==(path==3));
        assert(bool(g.matchApply)==(path==4) && bool(g.matchSums)==(path==4) && bool(g.matchCells)==(path==4));
    }
    for(int setting:{-1,1,0,-2,-3,2,11}) {
        value=setting;
        for(bool sr:{true,false}) {
            const bool enabled=(setting==-1 || setting==1);
            SetLastError(setting==-2 ? ERROR_ENVVAR_NOT_FOUND : 42);
            const DWORD before=GetLastError();
            auto d=device();G g(d.get());
            if(sr)g.PrepareSurface();else g.PreparePresent(match,1);
            assert(GetLastError()==before && bool(queued)==enabled);
            if(queued)drain();
            assert(!refs && !queued && !Warm217::busy);
            g.Build(sr);g.verify(sr);
            assert(d->fg==(enabled ? 0 : (sr ? 2 : 4)));
            assert(d->bg==(enabled ? (sr ? 2 : 7) : 0));
        }
    }
    value=-1;
    for(int i=0;i<3;++i) {
        pin=i!=1;submit=i!=2;
        auto d=device();G g(d.get());
        if(i==0)g.PreparePresent(Options{},1);else g.PrepareSurface();
        assert(!refs && !queued && !Warm217::busy);
        g.Build(true);g.verify(true);assert(d->fg==2 && !d->bg);
    }
    submit=true;
    {
        auto d=device();G g(d.get());g.PrepareSurface();
        auto other=device();G skipped(other.get());skipped.PreparePresent(match,1);
        assert(queued && refs==1);
        g.Build(true);g.verify(true);skipped.Build();skipped.verify();
        drain();assert(d->bg==0 && d->fg==2 && other->fg==4 && other->bg==0);
    }
    {
        auto d=device();G g(d.get());g.PreparePresent(match,1);ticks+=64;drain();
        g.Build();g.verify();assert(d->bg==0 && d->fg==4);
    }
    for(int i=1;i<=7;++i) {
        for(int mode=0;mode<3;++mode) {
            auto d=device();G g(d.get());
            if(mode==0)d->fail=i;
            if(mode==1)d->fail=-i-1;
            if(mode==2)d->expire=i;
            g.PreparePresent(match,1);drain();g.Build();g.verify();
            const int ready=mode==2 ? i : i-1;
            assert(d->bg==i && d->fg==std::max(0,4-ready));
            assert(bool(g.matchApply)==(ready>=5) && bool(g.matchSums)==(ready>=6) && bool(g.matchCells)==(ready==7));
        }
    }
    {
        auto d=device();G g(d.get());d->expire=1;g.PrepareSurface();drain();
        g.Build();g.verify();assert(d->fg==4 && !g.surface);
    }
    {
        auto d=device();G g(d.get());immediate=true;g.PrepareSurface();immediate=false;
        g.Build(true);g.verify(true);assert(!d->fg && !refs && !queued);
    }
    for(int i=1;i<=7;++i) {
        auto d=device();auto g=std::make_unique<G>(d.get());
        d->hold=i;g->PreparePresent(match,1);
        std::thread background(drain);
        while(d->gate.load()!=1)std::this_thread::yield();
        // The foreground must finish before the mock driver is allowed to return.
        g->Build();g->verify();assert(d->fg==std::max(0,5-i));
        g.reset();d->gate=2;background.join();
        assert(d->bg==i && !refs && !Warm217::busy);
    }
    {
        auto d=device();std::weak_ptr<ID3D12Device> lifetime=d;
        auto g=std::make_unique<G>(d.get());g->PreparePresent(match,1);g.reset();d.reset();
        assert(!lifetime.expired());drain();assert(lifetime.expired() && !refs);
    }
    {
        // Owner destruction during the first PSO. Only the in-flight call may finish.
        auto d=device();auto g=std::make_unique<G>(d.get());d->hold=2;
        g->PreparePresent(match,1);std::thread background(drain);
        while(d->gate.load()!=1)std::this_thread::yield();
        g.reset();d->gate=2;background.join();
        assert(d->bg==2 && !d->fg && d.use_count()==1 && !refs && !Warm217::busy);
    }
    {
        // With another guard first, the match runs on a separate instance on demand.
        auto d=device();G g(d.get());Options mixed=match;mixed.LemmyGuardHalo.v=1;
        g.PreparePresent(mixed,1);drain();g.Build();g.verify();
        assert(d->bg==4 && !d->fg && !g.matchApply && !g.matchSums && !g.matchCells);
    }
    for(int i=0;i<256;++i) {
        auto d=device();G g(d.get());g.PreparePresent(match,1);std::thread background(drain);
        if(i%2)std::this_thread::yield();
        g.Build();g.verify();background.join();
        assert(!refs && !Warm217::busy && d->bg+d->fg<=7);
    }
    std::puts("PASS warm217: automatic + opt-out, 14 policy checks, 5 plans (1/3/4/5/6 PSOs), 21 failure/budget cases, 7 blocked stages, 256 races");
}
'''
support = '#include "WarmWork217.h"' if not old else 'namespace AmdPreSr::Warm217 {bool busy=false;}'
public = cut(src, '    explicit GoruntuKoruma(', '    // Separate instance from Present.')
if old:
    public += '    void PrepareSurface(){} void PreparePresent(const Options&,DXGI_FORMAT){}\n'
cpp = (cpp.replace('@SUPPORT@', support)
       .replace('@MEMBERS@', cut(src, '    Microsoft::WRL::ComPtr<ID3D12Device> device;', '    Resource matchGrid;'))
       .replace('@CHECK@', cut(src, '    static void Check(HRESULT hr)', '    static void Barrier('))
       .replace('@BUILD@', cut(src, '    Microsoft::WRL::ComPtr<ID3D12PipelineState> Compile(', '    // Context::Frame has already waited'))
       .replace('@PUBLIC@', public))
with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'windows.h').touch()
    (folder / 'warm.cpp').write_text(cpp, encoding='utf-8')
    subprocess.run([*CXX, '-no-pie', '-pthread', '-I.', '-I' + str(amd), 'warm.cpp', '-o', 'warm'], cwd=folder, check=True)
    raise SystemExit(subprocess.run([str(folder / 'warm')], cwd=folder, timeout=30).returncode)
