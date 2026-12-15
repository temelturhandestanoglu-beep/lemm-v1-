// Kit 3 (128 graphics PSOs), paired Kit 4 (256) or three-bank Kit 5 (384).
// No knowledge of the manager, selected bank, or registration state at startup.
// Build as lab.exe, x64, /std:c++20 /MT with Agility SDK 1.621.0.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cstdio>
#include <memory>
#include <string_view>
#include "states.h"
#if defined(LAB_PAIR) || defined(LAB_TRIO)
#include "pair_state.h"
#endif

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
static_assert(sizeof(void*) == 8 && D3D12_SDK_VERSION == 621);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

namespace {
using Microsoft::WRL::ComPtr;
using Stats = D3D12_STATE_OBJECT_STATISTICS;
using View = std::string_view;
constexpr unsigned N = 128;
constexpr wchar_t expectedFamily[] = L"AMD_NAVI48:gfx1201";
enum Status : int { measured=0, mismatch=10, unsupported=11, inconclusive=13, failed=14 };

bool ok(const char* api, HRESULT hr) {
    std::printf("KIT HR api=%s hr=0x%08lX\n",api,static_cast<unsigned long>(hr));
    return hr == S_OK;
}

int selectAdapter(bool warp, ComPtr<IDXGIAdapter1>& selected) {
    ComPtr<IDXGIFactory4> f;
    if (!ok("CreateDXGIFactory2",CreateDXGIFactory2(0,IID_PPV_ARGS(&f)))) return failed;
    DXGI_ADAPTER_DESC1 info{};
    if (warp) {
        if (!ok("EnumWarpAdapter",f->EnumWarpAdapter(IID_PPV_ARGS(&selected))) ||
            !ok("GetDesc1",selected->GetDesc1(&info))) return failed;
        if (!(info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)) return mismatch;
    } else {
        for (UINT i = 0;; ++i) {
            ComPtr<IDXGIAdapter1> adapter;
            HRESULT hr = f->EnumAdapters1(i,&adapter);
            if (hr == DXGI_ERROR_NOT_FOUND) break;
            DXGI_ADAPTER_DESC1 d{};
            if (!ok("EnumAdapters1",hr) || !ok("GetDesc1",adapter->GetDesc1(&d))) return failed;
            if ((d.Flags & (DXGI_ADAPTER_FLAG_SOFTWARE | DXGI_ADAPTER_FLAG_REMOTE)) ||
                d.VendorId != 0x1002 || d.DeviceId != 0x7550 ||
                std::wstring_view(d.Description).find(L"9070 XT") == std::wstring_view::npos) continue;
            if (selected) {
                std::puts("KIT SKIP ambiguous RX 9070 XT selection");
                return mismatch;
            }
            info = d;
            selected = adapter;
        }
        if (!selected) {
            std::puts("KIT SKIP no local 1002:7550 RX 9070 XT");
            return mismatch;
        }
    }
    std::printf("KIT ADAPTER warp=%d pci=%04X:%04X revision=%02X name=%s\n",int(warp),
        info.VendorId,info.DeviceId,info.Revision,warp ? "Microsoft WARP" : "AMD Radeon RX 9070 XT");
    return measured;
}

void showStats(const char* point, const Stats& s) {
    const auto& p = s.PipelineStateObjectStatistics;
    std::printf("KIT STATS point=%s registered=%d created=%u psdb_miss=%u total_miss=%u unknown=%u\n",
        point,int(s.DefaultPSDBRegistered != FALSE),p.NumCreated,p.NumPSDBCacheMissed,
        p.NumTotalCacheMissed,p.NumCacheUnknown);
}

struct Snapshot {
    UINT created, miss, total, unknown;
    bool registered;
    constexpr bool operator==(const Snapshot&) const = default;
    constexpr bool validStep(const Snapshot& next) const {
        if (registered != next.registered || next.created <= created ||
            next.created-created != 1 || next.miss < miss || next.total < total ||
            next.unknown < unknown) return false;
        const UINT m=next.miss-miss, t=next.total-total, u=next.unknown-unknown;
        // One measured call. A miss in all caches must also miss in the precompiled one.
        // Without a registered default the only valid outcomes here are missed or unknown.
        return m<=1 && u<=1 && m+u<=1 && t<=m && (registered || m+u==1);
    }
};
Snapshot snapshot(const Stats& s) {
    const auto& p=s.PipelineStateObjectStatistics;
    return {p.NumCreated,p.NumPSDBCacheMissed,p.NumTotalCacheMissed,
            p.NumCacheUnknown,s.DefaultPSDBRegistered!=FALSE};
}
static_assert(Snapshot{0,0,0,0,true}.validStep({1,0,0,0,true}));
static_assert(Snapshot{7,2,1,3,false}.validStep({8,3,1,3,false}));
static_assert(Snapshot{0,0,0,0,false}.validStep({1,0,0,1,false}));
static_assert(!Snapshot{0,0,0,0,true}.validStep({1,0,1,0,true}));
static_assert(!Snapshot{0,0,0,0,false}.validStep({1,0,0,0,false}));
static_assert(!Snapshot{0,0,0,0,true}.validStep({1,1,0,1,true}));
static_assert(!Snapshot{0,0,0,0,true}.validStep({1,1,0,0,false}));

#ifdef LAB_TRIO
#include "trio_reader.h"
#elif defined(LAB_PAIR)
#include "pair_reader.h"
#else
int measure(ID3D12Device* device, ID3D12DeviceStatistics* stats, const Snapshot first) {
    auto states=std::make_unique<Case[]>(N);
    for (unsigned i=0; i<N; ++i) make_state(states[i],int(i/16),i%16,device);
    std::array<ComPtr<ID3D12PipelineState>,N> objects;
    std::array<double,N> times{};
    LARGE_INTEGER freq{};
    if (!QueryPerformanceFrequency(&freq) || freq.QuadPart<=0) return failed;
    // No PSO creation is expected from preparing the shader bytes or root signatures.
    Stats ready{};
    const bool gotReady=ok("ReadyStatistics",stats->GetStateObjectStatistics(&ready));
    auto previous=gotReady ? snapshot(ready) : first;
    const bool preChanged=!gotReady || previous!=first;
    unsigned flagChanges=unsigned(previous.registered!=first.registered);
    unsigned conflicts=0, missing=0, unchecked=0;
    bool havePrevious=gotReady;
    double sum=0;
    for (unsigned i=0; i<N; ++i) {
        LARGE_INTEGER a{},b{};
        if (!QueryPerformanceCounter(&a)) return failed;
        const HRESULT hr=device->CreateGraphicsPipelineState(&states[i].g,IID_PPV_ARGS(&objects[i]));
        if (!QueryPerformanceCounter(&b) || b.QuadPart<a.QuadPart) return failed;
        if (hr!=S_OK || !objects[i]) {
            std::printf("KIT PSO index=%u hr=0x%08lX\n",i,static_cast<unsigned long>(hr));
            return failed;
        }
        times[i]=1000.0*double(b.QuadPart-a.QuadPart)/double(freq.QuadPart);
        sum+=times[i];
        // Timing is independent of counter quality. Do not pair nonadjacent snapshots.
        Stats raw{};
        const HRESULT read=stats->GetStateObjectStatistics(&raw);
        if (read!=S_OK) {
            if (missing==0) ok("PerObjectStatistics",read);
            ++missing;
            ++unchecked;
            havePrevious=false;
            continue;
        }
        const auto current=snapshot(raw);
        if (current.registered!=previous.registered) ++flagChanges;
        if (!havePrevious) ++unchecked;
        else if (!previous.validStep(current)) ++conflicts;
        previous=current;
        havePrevious=true;
    }
    Stats after{},later{};
    const bool gotAfter=ok("FinalStatistics",stats->GetStateObjectStatistics(&after));
    if (gotAfter) showStats("after",after);
    Sleep(15);
    const bool gotLater=ok("DelayedStatistics",stats->GetStateObjectStatistics(&later));
    if (gotLater) showStats("delayed",later);
    auto sorted=times;
    std::sort(sorted.begin(),sorted.end());
    std::printf("KIT TIME median_ms=%.6f p95_ms=%.6f max_ms=%.6f total_ms=%.6f\n",
        (sorted[63]+sorted[64])*0.5,sorted[121],sorted.back(),sum);
    std::printf("KIT INDEX_US");
    for (double ms:times) std::printf(" %.3f",ms*1000.0);
    std::puts("");
    if (!gotAfter || !gotLater) return inconclusive;
    const auto finish=snapshot(after), delay=snapshot(later);
    if (finish.registered!=previous.registered) ++flagChanges;
    if (delay.registered!=finish.registered) ++flagChanges;
    const bool postChanged=!havePrevious || finish!=previous;
    const bool stable=!flagChanges && !preChanged && !postChanged && delay==finish && !missing;
    const bool perObject=!conflicts && !unchecked && !preChanged && !postChanged &&
                         !flagChanges && finish==delay;
    std::printf("KIT CHECK intervals=%u conflicts=%u missing=%u unchecked=%u flag_changes=%u"
                " setup_changed=%d final_changed=%d delayed_changed=%d\n",N,conflicts,missing,unchecked,
                flagChanges,int(preChanged),int(postChanged),int(delay!=finish));
    std::printf("KIT QUALITY stable=%d per_object=%d\n",int(stable),int(perObject));
    return measured;
}
#endif

int run(bool warp,bool info) {
    ComPtr<IDXGIAdapter1> adapter;
    if (int rc=selectAdapter(warp,adapter)) return rc;
    ComPtr<ID3D12Device> dev;
    if (!ok("D3D12CreateDevice",D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,
             IID_PPV_ARGS(&dev)))) return failed;
    D3D12_FEATURE_DATA_SHADERCACHE_ABI_SUPPORT abi{};
    const bool abiOK=ok("ShaderCacheABI",dev->CheckFeatureSupport(
        D3D12_FEATURE_SHADER_CACHE_ABI_SUPPORT,&abi,sizeof(abi)));
    abi.szAdapterFamily[127]=0;
    const bool matches=std::wstring_view(abi.szAdapterFamily)==expectedFamily;
    if (abiOK) std::printf("KIT ABI family=%ls min=%llu max=%llu\n",
        matches ? expectedFamily : L"other",abi.MinimumABISupportVersion,abi.MaximumABISupportVersion);
    if (!warp) {
        if (!abiOK || !abi.MaximumABISupportVersion ||
            abi.MinimumABISupportVersion>abi.MaximumABISupportVersion) return unsupported;
        if (!matches) return mismatch;
    }
    ComPtr<ID3D12DeviceStatistics> stats;
    if (!ok("DeviceStatistics",dev.As(&stats))) return inconclusive;
    Stats before{};
    if (!ok("InitialStatistics",stats->GetStateObjectStatistics(&before))) return inconclusive;
    showStats("before",before);
    const auto first=snapshot(before);
    std::printf("KIT BASELINE nonzero=%d\n",int(first.created || first.miss || first.total || first.unknown));
    return info ? measured : measure(dev.Get(),stats.Get(),first);
}
} // namespace

int main(int argc,char** argv) try {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    const View cmd=argc==2 ? View(argv[1]) : View{};
    const bool warp=cmd=="warp-info" || cmd=="warp-measure";
    const bool info=cmd=="info" || cmd=="warp-info";
    if (!info && cmd!="measure" && cmd!="warp-measure") {
        std::puts("KIT ERROR invalid arguments");
        return failed;
    }
    return run(warp,info);
} catch (...) {
    std::puts("KIT ERROR synthetic workload");
    return failed;
}
