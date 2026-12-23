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
src, tone = ((amd / name).read_text(encoding='utf-8-sig') for name in ('GoruntuKoruma.h', 'ToneMatch.h'))
old = 'void PrepareSurface()' not in src
if not old:
    present = (amd / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    bridge = (amd / 'AmdBridge.cpp').read_text(encoding='utf-8-sig')
    assert present.index('koruma->PreparePresent(') < present.index('koruma->Record(')
    assert bridge.index('edgeGuard->PrepareSurface();') < bridge.index('edgeGuard->RecordSurface(')
    assert '#include "WarmWork217.h"' in src
    assert 'dlssnr/amd' in str(amd).replace('\\', '/') and '#include "ToneMatch.h"' in src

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
inline constexpr int Surface[]={1},Blocks[]={2},Share[]={3},Apply[]={4},Changes[]={5},Scene[]={6},
                     ToneMeasure[]={10},ToneAcross[]={11},ToneDown[]={12},ToneGather[]={13},ToneWhole[]={14},
                     ToneFit[]={15},ToneMatch[]={16};
}
constexpr int D3D12_DESCRIPTOR_RANGE_TYPE_SRV=1,D3D12_DESCRIPTOR_RANGE_TYPE_UAV=2,
              D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE=3,D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS=4,
              D3D_ROOT_SIGNATURE_VERSION_1=5,D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV=6,
              D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE=7,D3D12_FILTER_MIN_MAG_MIP_LINEAR=8,
              D3D12_TEXTURE_ADDRESS_MODE_CLAMP=9,D3D12_COMPARISON_FUNC_NEVER=10;
constexpr float D3D12_FLOAT32_MAX=3.4e38f;
struct D3D12_DESCRIPTOR_RANGE {UINT type,n,start,space,offset;};
struct D3D12_ROOT_PARAMETER {
    UINT ParameterType;
    struct {UINT count;const D3D12_DESCRIPTOR_RANGE* r;} DescriptorTable;
    struct {UINT reg,space,n;} Constants;
};
struct D3D12_STATIC_SAMPLER_DESC {
    int Filter=0,AddressU=0,AddressV=0,AddressW=0,ComparisonFunc=0;float MaxLOD=0;UINT ShaderRegister=0;
};
struct D3D12_ROOT_SIGNATURE_DESC {
    UINT NumParameters;D3D12_ROOT_PARAMETER* pParameters;UINT NumStaticSamplers;D3D12_STATIC_SAMPLER_DESC* pStaticSamplers;
};
struct D3D12_DESCRIPTOR_HEAP_DESC {UINT Type,NumDescriptors,Flags;};
using ID3D12DescriptorHeap=int;
enum class Kind {Present,Sr,Tone}; // which root signature a program belongs to
struct ID3DBlob {
    Kind kind;
    void* GetBufferPointer(){return &kind;}
    UINT GetBufferSize(){return sizeof(kind);}
};
int D3D12SerializeRootSignature(D3D12_ROOT_SIGNATURE_DESC* desc,int,ComPtr<ID3DBlob>* b,ComPtr<ID3DBlob>*) {
    const auto p=desc->pParameters;
    const auto r=p[0].DescriptorTable.r;
    assert(desc->NumParameters==2 && p[0].DescriptorTable.count==2);
    if(desc->NumStaticSamplers) {
        const auto& s=*desc->pStaticSamplers;
        assert(desc->NumStaticSamplers==1 && s.Filter==D3D12_FILTER_MIN_MAG_MIP_LINEAR && s.MaxLOD>1e6f);
        assert(s.AddressU==D3D12_TEXTURE_ADDRESS_MODE_CLAMP && s.AddressV==s.AddressU && s.AddressW==s.AddressU);
        assert(p[1].Constants.n==8 && r[0].n==7 && r[1].n==5 && r[1].offset==7 && !r[0].start && !r[1].start);
        b->reset(new ID3DBlob{Kind::Tone});return 0;
    }
    assert(p[1].Constants.n==12);
    const bool sr=r[0].n==2;
    assert((sr || r[0].n==8) && r[1].n==(sr?1u:8u) && r[1].start==(sr?3u:0u));
    b->reset(new ID3DBlob{sr ? Kind::Sr : Kind::Present});return 0;
}
struct ID3D12RootSignature {Kind kind;void* owner;};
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
        r->reset(new ID3D12RootSignature{*static_cast<Kind*>(b),this});return 0;
    }
    int CreateComputePipelineState(D3D12_COMPUTE_PIPELINE_STATE_DESC* p,ComPtr<ID3D12PipelineState>* out) {
        auto* root=p->pRootSignature;const int id=*p->CS.code;
        assert(root && root->owner==this && p->CS.length==sizeof(id));
        assert(root->kind==(id>=10 ? Kind::Tone : id==1 ? Kind::Sr : Kind::Present));
        if(step()<0)return -1;
        out->reset(new ID3D12PipelineState{id,root});return 0;
    }
    int CreateDescriptorHeap(D3D12_DESCRIPTOR_HEAP_DESC* hd,ComPtr<int>* h) {
        assert(!worker && (hd->NumDescriptors==128 || hd->NumDescriptors==8*7*12));
        ++heaps;h->reset(new int(1));return 0;
    }
};
struct Option {unsigned v=0;unsigned value_or_default()const{return v;}};
struct Options {
    bool LemmyMatchMigrated=false;
    Option MochizukiRenoSourceEncoding,LemmyToneFidelity,LemmyColourFidelity,LemmyAdaptiveBlack,LemmyLightColour,
           LemmyHudGuard,LemmyGuardTemporal,LemmyDither,LemmyGuardHalo,LemmyLevelMatch;
};
using UINT64=unsigned long long;
struct Texture; using Resource=ComPtr<Texture>;
namespace AmdPreSr {
struct ToneMatch {
    bool failed=false; std::string error; UINT64 generation=1;
@TONE@
    void verify() {
        assert(heap && generation==2 && programs.root && programs.root->kind==Kind::Tone);
        for(int i=0;i<int(kPasses);++i)
            assert(programs.pass[i] && programs.pass[i]->id==10+i && programs.pass[i]->root==programs.root.Get());
    }
};
struct GoruntuKoruma {
    static constexpr UINT kSets=8,kViews=16;
    UINT viewGeneration=1;
    ComPtr<int> heap;
@MEMBERS@
@CHECK@
@BUILD@
@PUBLIC@
    void verify(bool sr=false) {
        assert(root && root->kind==(sr ? Kind::Sr : Kind::Present) && heap && viewGeneration==2);
        auto test=[&](auto& p,int id){assert(p && p->id==id && p->root==root.Get());};
        if(sr){test(surface,1);return;}
        test(blocks,2); test(shares,3); test(apply,4);
        if(changes)test(changes,5);
        if(sceneApply)test(sceneApply,6);
    }
};
}
using namespace AmdPreSr;
using G=GoruntuKoruma;
// The guard with every program of its own (root + 5), and the match alone (root + 7).
struct Full {
    static constexpr int steps=6, needed=4;
    G g;
    explicit Full(ID3D12Device* d):g(d) {}
    void prepare() {
        Options cfg;
        cfg.LemmyMatchMigrated=true;cfg.LemmyGuardTemporal.v=cfg.LemmyLightColour.v=1;
        g.PreparePresent(cfg,1);
    }
    void build() {g.Build();g.verify();}
    void made(int ready) {
        assert(!g.toneMatch && bool(g.changes)==(ready>=5) && bool(g.sceneApply)==(ready>=6));
    }
};
struct Match {
    static constexpr int steps=8, needed=8;
    G g;
    explicit Match(ID3D12Device* d):g(d) {}
    void prepare() {
        Options cfg;cfg.LemmyLevelMatch.v=1;
        g.PreparePresent(cfg,1);
        assert(g.toneMatch && !g.pending && !g.root);
    }
    void build() {g.toneMatch->Build();g.toneMatch->verify();}
    void made(int) {assert(!g.root && !g.blocks);}
};
std::shared_ptr<ID3D12Device> device() {return std::make_shared<ID3D12Device>();}
template<class T> void Cases() {
    {
        auto d=device();T t(d.get());t.prepare();drain();t.build();
        assert(d->bg==T::steps && !d->fg && d->heaps==1);t.made(T::steps);
    }
    {
        auto d=device();T t(d.get());t.prepare();ticks+=64;drain();t.build();
        assert(d->bg==0 && d->fg==T::needed);
    }
    for(int i=1;i<=T::steps;++i) {
        for(int mode=0;mode<3;++mode) {
            auto d=device();T t(d.get());
            if(mode==0)d->fail=i;
            if(mode==1)d->fail=-i-1;
            if(mode==2)d->expire=i;
            t.prepare();drain();t.build();
            const int ready=mode==2 ? i : i-1;
            assert(d->bg==i && d->fg==std::max(0,T::needed-ready));
            t.made(ready);
        }
    }
    for(int i=1;i<=T::steps;++i) {
        auto d=device();auto t=std::make_unique<T>(d.get());
        d->hold=i;t->prepare();
        std::thread background(drain);
        while(d->gate.load()!=1)std::this_thread::yield();
        // The foreground must finish before the mock driver is allowed to return.
        t->build();assert(d->fg==std::max(0,T::needed+1-i));
        t.reset();d->gate=2;background.join();
        assert(d->bg==i && !refs && !Warm217::busy);
    }
    {
        auto d=device();std::weak_ptr<ID3D12Device> lifetime=d;
        auto t=std::make_unique<T>(d.get());t->prepare();t.reset();d.reset();
        assert(!lifetime.expired());drain();assert(lifetime.expired() && !refs);
    }
    {
        // Owner destruction during the first PSO. Only the in-flight call may finish.
        auto d=device();auto t=std::make_unique<T>(d.get());d->hold=2;
        t->prepare();std::thread background(drain);
        while(d->gate.load()!=1)std::this_thread::yield();
        t.reset();d->gate=2;background.join();
        assert(d->bg==2 && !d->fg && d.use_count()==1 && !refs && !Warm217::busy);
    }
    for(int i=0;i<256;++i) {
        auto d=device();T t(d.get());t.prepare();std::thread background(drain);
        if(i%2)std::this_thread::yield();
        t.build();background.join();
        assert(!refs && !Warm217::busy && d->bg+d->fg<=T::steps+1);
    }
}
int main() {
    Options match;match.LemmyLevelMatch.v=1;
    for(int path=0;path<4;++path) {
        auto d=device();G g(d.get());Options cfg;
        if(path==0)g.PrepareSurface();
        if(path==1)cfg.LemmyGuardHalo.v=1;
        if(path==2)cfg.LemmyHudGuard.v=1;
        if(path==3){cfg.LemmyMatchMigrated=true;cfg.LemmyGuardTemporal.v=cfg.LemmyLightColour.v=1;}
        if(path)g.PreparePresent(cfg,1);
        if(queued)drain();
        g.Build(path==0);g.verify(path==0);
        if(d->fg) {
            std::printf("RED first SR use still creates %d root/PSO objects on the caller\n",d->fg);
            return 1;
        }
        assert(d->bg==(path==0 ? 2 : path+3) && !g.toneMatch);
        assert(bool(g.changes)==(path==2 || path==3));
        assert(bool(g.sceneApply)==(path==3));
    }
    for(int setting:{-1,1,0,-2,-3,2,11}) {
        value=setting;
        for(int kind=0;kind<3;++kind) {
            const bool sr=kind==0, enabled=(setting==-1 || setting==1);
            SetLastError(setting==-2 ? ERROR_ENVVAR_NOT_FOUND : 42);
            const DWORD before=GetLastError();
            auto d=device();G g(d.get());Options halo;halo.LemmyGuardHalo.v=1;
            if(sr)g.PrepareSurface();else g.PreparePresent(kind==1 ? halo : match,1);
            assert(GetLastError()==before && bool(queued)==enabled);
            if(queued)drain();
            assert(!refs && !queued && !Warm217::busy);
            if(kind==2) {
                assert(g.EnsureToneMatch());
                g.toneMatch->Build();g.toneMatch->verify();
                assert(d->fg==(enabled ? 0 : 8) && d->bg==(enabled ? 8 : 0));
                continue;
            }
            g.Build(sr);g.verify(sr);
            assert(d->fg==(enabled ? 0 : (sr ? 2 : 4)));
            assert(d->bg==(enabled ? (sr ? 2 : 4) : 0));
        }
    }
    value=-1;
    for(int i=0;i<3;++i) {
        pin=i!=1;submit=i!=2;
        auto d=device();G g(d.get());
        if(i==0)g.PreparePresent(Options{},1);else g.PrepareSurface();
        assert(!refs && !queued && !Warm217::busy);
        g.Build(true);g.verify(true);assert(d->fg==2 && !d->bg);
        if(!i)continue;
        // A task that never starts leaves the match's reservation empty: it is made on first use.
        auto e=device();G m(e.get());m.PreparePresent(match,1);
        assert(!refs && !queued && !Warm217::busy);
        m.toneMatch->Build();m.toneMatch->verify();assert(e->fg==8 && !e->bg);
    }
    pin=submit=true;
    {
        auto d=device();G g(d.get());g.PrepareSurface();
        auto other=device();G skipped(other.get());skipped.PreparePresent(match,1);
        assert(queued && refs==1);
        g.Build(true);g.verify(true);skipped.Build();skipped.verify();
        skipped.toneMatch->Build();skipped.toneMatch->verify();
        drain();assert(d->bg==0 && d->fg==2 && other->fg==12 && other->bg==0);
    }
    Cases<Full>();
    Cases<Match>();
    {
        auto d=device();G g(d.get());d->expire=1;g.PrepareSurface();drain();
        g.Build();g.verify();assert(d->fg==4 && !g.surface);
    }
    {
        auto d=device();G g(d.get());immediate=true;g.PrepareSurface();immediate=false;
        g.Build(true);g.verify(true);assert(!d->fg && !refs && !queued);
    }
    {
        // Other guards on as well: one task makes both, the guard's own programs first.
        auto d=device();G g(d.get());Options mixed=match;mixed.LemmyGuardHalo.v=1;
        g.PreparePresent(mixed,1);assert(g.pending && g.toneMatch);drain();
        g.Build();g.verify();g.toneMatch->Build();g.toneMatch->verify();
        assert(d->bg==12 && !d->fg && d->heaps==2);
        auto e=device();G h(e.get());e->expire=4;h.PreparePresent(mixed,1);drain();
        h.Build();h.verify();assert(e->bg==4 && !e->fg);
        h.toneMatch->Build();h.toneMatch->verify();assert(e->fg==8);
    }
    std::puts("PASS warm217: automatic + opt-out, 21 policy checks, guard (4-6 programs) and match (8), 42 failure/budget cases, 14 blocked stages, 512 races");
}
'''
support = '#include "WarmWork217.h"' if not old else 'namespace AmdPreSr::Warm217 {bool busy=false;}'
public = cut(src, '    explicit GoruntuKoruma(', '    // Separate instance from Present.')
# Everything of the match but its textures and commands.
match = ''.join(cut(tone, a, b) for a, b in (
    ('    static constexpr UINT kSets = 8, kPasses', '    static constexpr D3D12_RESOURCE_STATES kRead'),
    ('    enum Pass : UINT', '    // Quarter size:'), ('    static void Check(HRESULT hr)', '    Resource Texture(UINT w'),
    ('    explicit ToneMatch(', '    // Records the match over')))
match = match.replace('  private:\n', '')
if old:
    public += '    void PrepareSurface(){} void PreparePresent(const Options&,DXGI_FORMAT){}\n'
public = public.replace('  private:\n', '')
cpp = (cpp.replace('@SUPPORT@', support)
       .replace('@TONE@', match)
       .replace('@MEMBERS@', cut(src, '    Microsoft::WRL::ComPtr<ID3D12Device> device;', '    Resource retired[kSets];'))
       .replace('@CHECK@', cut(src, '    static void Check(HRESULT hr)', '    static void Barrier('))
       .replace('@BUILD@', cut(src, '    Microsoft::WRL::ComPtr<ID3D12PipelineState> Compile(', '    // Context::Frame has already waited'))
       .replace('@PUBLIC@', public))
with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'windows.h').touch()
    (folder / 'warm.cpp').write_text(cpp, encoding='utf-8')
    subprocess.run([*CXX, '-no-pie', '-pthread', '-I.', '-I' + str(amd), 'warm.cpp', '-o', 'warm'], cwd=folder, check=True)
    raise SystemExit(subprocess.run([str(folder / 'warm')], cwd=folder, timeout=30).returncode)
