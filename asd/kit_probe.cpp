// Synthetic-only client. No registration, game files, adapter fallback or global cache operations.
// Build as lab.exe, x64, /std:c++20 /MT, using the 1.621.0 Agility SDK headers.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <string_view>
#include <system_error>
#include "states.h"

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
static_assert(sizeof(void*) == 8 && D3D12_SDK_VERSION == 621);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

namespace {
using Microsoft::WRL::ComPtr;
namespace fs = std::filesystem;
using Stats = D3D12_STATE_OBJECT_STATISTICS;
using View = std::string_view;
constexpr unsigned N = 128;
constexpr GUID appId = {0x10ee162c,0x3c8b,0x477e,{0x9a,0x53,0x54,0x8b,0x48,0x76,0xba,0xd5}};
constexpr wchar_t expectedFamily[] = L"AMD_NAVI48:gfx1201";

enum Status : int {
    measured = 0, mismatch = 10, unsupported = 11, refused = 12,
    inconclusive = 13, failed = 14, unexpectedWarp = 15
};

struct Options {
    bool info = false, warp = false;
    unsigned coverage = 0, order = 0;
    std::uint64_t abi = 0;
};

bool parse(int argc, char** argv, Options& o) {
    if (argc != 2 && argc != 5) return false;
    const View cmd(argv[1]);
    o.warp = cmd == "warp-info" || cmd == "warp-measure";
    o.info = cmd == "info" || cmd == "warp-info";
    if (o.info) return argc == 2;
    if (argc != 5 || (cmd != "measure" && cmd != "warp-measure")) return false;
    const View n(argv[2]), abi(argv[3]), order(argv[4]);
    if (n != "0" && n != "8" && n != "128") return false;
    o.coverage = n == "0" ? 0u : n == "8" ? 8u : N;
    if (order.size() != 1 || order.front() < '0' || order.front() > '2') return false;
    o.order = static_cast<unsigned>(order.front() - '0');
    if (abi.empty() || abi.size() > 20) return false;
    const char* last = abi.data() + abi.size();
    const auto result = std::from_chars(abi.data(),last,o.abi,10);
    return result.ec == std::errc{} && result.ptr == last && (o.abi || !o.coverage || o.warp);
}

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

// Release this device's temporary default even when an intermediate check fails.
struct LocalSession {
    ComPtr<ID3D12Device17> modern;
    ComPtr<ID3D12ShaderCacheSession1> session;
    bool active = false;
    bool clear() noexcept {
        if (!active) return true;
        active = false;
        return ok("ClearDefault",modern->SetDefaultPrecompiledShaderCacheSession(
            nullptr,D3D12_SHADER_CACHE_SESSION_SUBOBJECT_FLAG_NONE));
    }
    ~LocalSession() { clear(); }

    int attach(const Options& o, const ComPtr<ID3D12Device2>& device, bool explicitOK) {
        if (!o.coverage) return measured;
        if (!o.warp && !explicitOK) return unsupported;
        if (!ok("Device17",device.As(&modern))) return unsupported;
        std::error_code ec;
        const auto path = fs::absolute(o.coverage == 8 ? L"8.psdb" : L"128.psdb",ec);
        if (ec || !fs::is_regular_file(path,ec) || ec || fs::file_size(path,ec) == 0 || ec) {
            std::puts("KIT SKIP missing or empty PSDB");
            return failed;
        }
        D3D12_CACHE_FILE_DESC file{};
        file.Types = D3D12_CACHE_VALUE_TYPE_FLAGS_OBJECT_CODE | D3D12_CACHE_VALUE_TYPE_FLAGS_METADATA;
        file.pPath = path.c_str();
        D3D12_SHADER_CACHE_SESSION_DESC1 desc{};
        desc.Mode = D3D12_SHADER_CACHE_MODE_FILE;
        desc.File.pDescs = &file;
        desc.File.NumDescs = 1;
        desc.File.Flags = D3D12_SHADER_CACHE_SESSION_FILE_FLAG_READ_ONLY |
                          D3D12_SHADER_CACHE_SESSION_FILE_FLAG_OPEN_EXISTING_ONLY;
        HRESULT hr = modern->CreateShaderCacheSession1(&desc,IID_PPV_ARGS(&session));
        if (!ok("CreateShaderCacheSession1",hr)) {
            if (hr == DXGI_ERROR_CACHE_CORRUPT)
                std::puts("KIT FILE incompatible identity, ABI, adapter or contents");
            return !explicitOK && hr == E_INVALIDARG ? unsupported : refused;
        }
        if (!session) return failed;
        if (o.warp) {
            std::puts("KIT UNEXPECTED WARP opened AMD file; not attached");
            return unexpectedWarp;
        }
        if (!ok("SetDefault",modern->SetDefaultPrecompiledShaderCacheSession(
                session.Get(),D3D12_SHADER_CACHE_SESSION_SUBOBJECT_FLAG_CREATE_ONLY))) return refused;
        active = true;
        return measured;
    }
};

struct Counts {
    UINT made = 0, miss = 0, total = 0, unknown = 0;
    // Preserve all four raw deltas. Never report hits on contradictory fields.
    // The total-miss counter is not a substitute for the PSDB miss counter.
    constexpr bool valid(UINT capacity) const {
        return made>0 && miss<=made && unknown<=made-miss && total<=miss &&
               made-miss-unknown<=capacity;
    }
    constexpr bool same(const Counts& other) const {
        return made==other.made && miss==other.miss && total==other.total && unknown==other.unknown;
    }
    bool add(const Stats& first,const Stats& last,UINT expected) {
        const auto& a = first.PipelineStateObjectStatistics;
        const auto& b = last.PipelineStateObjectStatistics;
        if (b.NumCreated < a.NumCreated || b.NumPSDBCacheMissed < a.NumPSDBCacheMissed ||
            b.NumTotalCacheMissed < a.NumTotalCacheMissed || b.NumCacheUnknown < a.NumCacheUnknown)
            return false;
        const UINT n = b.NumCreated-a.NumCreated, m = b.NumPSDBCacheMissed-a.NumPSDBCacheMissed,
                   t = b.NumTotalCacheMissed-a.NumTotalCacheMissed, u = b.NumCacheUnknown-a.NumCacheUnknown;
        if (n != expected) return false;
        made += n;
        miss += m;
        total += t;
        unknown += u;
        return true;
    }
    void summary(UINT capacity, bool stable, bool coherent=true) const {
        std::printf("created=%u psdb_miss=%u total_miss=%u unknown=%u ",made,miss,total,unknown);
        if (!stable || !valid(capacity) || !coherent) {
            std::printf("psdb_hits=NA state=%s\n", stable ? "conflict" : "unstable");
        } else if (unknown==made) {
            std::puts("psdb_hits=NA state=unknown");
        } else {
            std::printf("psdb_hits=%u state=%s\n",made-miss-unknown,unknown ? "partial" : "consistent");
        }
    }
};
static_assert(Counts{128,0,0,0}.valid(128));
static_assert(!Counts{128,0,120,0}.valid(8));
static_assert(!Counts{128,0,0,0}.valid(0));
static_assert(Counts{128,120,120,0}.valid(8));
static_assert(Counts{128,128,120,0}.valid(0));
static_assert(Counts{128,0,0,128}.valid(0));
static_assert(!Counts{128,128,0,1}.valid(128));

void showStats(const char* point, const Stats& s) {
    const auto& p = s.PipelineStateObjectStatistics;
    std::printf("KIT STATS point=%s registered=%d created=%u psdb_miss=%u total_miss=%u unknown=%u\n",
        point,int(s.DefaultPSDBRegistered != FALSE),p.NumCreated,p.NumPSDBCacheMissed,
        p.NumTotalCacheMissed,p.NumCacheUnknown);
}

int measure(const Options& o, const ComPtr<ID3D12Device2>& device, bool explicitOK) {
    // All descriptors and owned bytecode stay alive at fixed addresses until the last snapshot.
    auto states = std::make_unique<Case[]>(N);
    for (unsigned i=0; i<N; ++i) make_state(states[i],int(i/16),i%16,device.Get());
    std::array<ComPtr<ID3D12PipelineState>,N> objects;
    std::array<double,N> times{}, byIndex{};
    LARGE_INTEGER freq{};
    if (!QueryPerformanceFrequency(&freq) || freq.QuadPart<=0) return failed;
    ComPtr<ID3D12DeviceStatistics> stats;
    if (!ok("DeviceStatistics",device.As(&stats))) return inconclusive;
    Stats first{}, prev{};
    if (!ok("InitialStatistics",stats->GetStateObjectStatistics(&first))) return inconclusive;
    if (first.DefaultPSDBRegistered) {
        std::puts("KIT SKIP implicit default already present");
        return inconclusive;
    }
    LocalSession local;
    if (int rc = local.attach(o,device,explicitOK)) return rc;
    if (!ok("BeginStatistics",stats->GetStateObjectStatistics(&first))) return inconclusive;
    showStats("before",first);
    prev = first;
    Counts members{}, others{}, aggregate{};
    bool subsets = true, perObject = true;
    double sum = 0, memberMs = 0;
    for (unsigned j=0; j<N; ++j) {
        // Reverse and odd-stride permutations preserve all 128 indices.
        const unsigned i = o.order==0 ? j : o.order==1 ? N-1-j : (j*53u+19u)%N;
        LARGE_INTEGER a{}, b{};
        if (!QueryPerformanceCounter(&a)) return failed;
        HRESULT hr = device->CreateGraphicsPipelineState(&states[i].g,IID_PPV_ARGS(&objects[i]));
        if (!QueryPerformanceCounter(&b) || b.QuadPart < a.QuadPart) return failed;
        if (hr != S_OK || !objects[i]) {
            std::printf("KIT PSO index=%u hr=0x%08lX\n",i,static_cast<unsigned long>(hr));
            return failed;
        }
        // No file IO, root signature creation, stats query or destruction in the timed interval.
        times[j] = 1000.0*double(b.QuadPart-a.QuadPart)/double(freq.QuadPart);
        sum += times[j];
        byIndex[i] = times[j];
        const bool inEight = (i%16)==0;
        if (inEight) memberMs += times[j];
        Stats now{};
        hr = stats->GetStateObjectStatistics(&now);
        if (hr != S_OK) {
            ok("PerObjectStatistics",hr);
            return inconclusive;
        }
        Counts delta{};
        if (!delta.add(prev,now,1)) subsets=false;
        if (!delta.valid(o.coverage==N || (o.coverage==8 && inEight) ? 1u : 0u)) perObject=false;
        if (!(inEight ? members : others).add(prev,now,1)) subsets = false;
        prev = now;
    }
    showStats("after",prev);
    // One additional observation, off the timing path, before unbinding.
    // Equal snapshots are evidence of stability, not evidence of attribution.
    Sleep(15);
    Stats later{};
    bool sampled=ok("DelayedStatistics",stats->GetStateObjectStatistics(&later));
    if (sampled) showStats("delayed",later);
    const bool cleared=local.clear();
    std::sort(times.begin(),times.end());
    std::printf("KIT TIME median_ms=%.6f p95_ms=%.6f max_ms=%.6f total_ms=%.6f\n",
        (times[63]+times[64])*0.5,times[121],times.back(),sum);
    // Keep times in canonical PSO index order even for reversed/shuffled submissions.
    std::printf("KIT INDEX_US");
    for (double ms:byIndex) std::printf(" %.3f",ms*1000.0);
    std::puts("");
    if (!cleared) return failed;
    Counts delayed{};
    const bool stable=aggregate.add(first,prev,N) && sampled && delayed.add(first,later,N)
                      && delayed.same(aggregate) && prev.DefaultPSDBRegistered==later.DefaultPSDBRegistered;
    const bool hasGroups=subsets && members.made==8 && others.made==120;
    const UINT memberCap=o.coverage ? 8u : 0u;
    const UINT otherCap=o.coverage==N ? 120u : 0u;
    if (hasGroups) {
        std::printf("KIT SUBSET in8=1 total_ms=%.6f ",memberMs);
        members.summary(memberCap,stable);
        std::printf("KIT SUBSET in8=0 total_ms=%.6f ",sum-memberMs);
        others.summary(otherCap,stable);
    } else std::puts("KIT NOTE per-object counters unavailable");
    const bool coherent=stable && hasGroups && perObject && members.valid(memberCap) &&
        others.valid(otherCap) && (o.coverage || (!first.DefaultPSDBRegistered && !prev.DefaultPSDBRegistered));
    std::printf("KIT QUALITY stable=%d subsets=%d per_object=%d\n",int(stable),int(hasGroups),int(perObject));
    std::printf("KIT RESULT mode=%s warp=%d ",o.coverage ? "file" : "control",int(o.warp));
    aggregate.summary(o.coverage,stable,coherent);
    return measured;
}

int run(const Options& o) {
    std::printf("KIT RUN warp=%d coverage=%u order=%u expected_abi=%llu\n",
        int(o.warp),o.coverage,o.order,o.abi);
    // Exactly the identity in phase3.h for c-full.sodb and c-single.sodb.
    ComPtr<ID3D12ApplicationIdentity> identity;
    D3D12_APPLICATION_DESC app{};
    app.pExeFilename = L"lab.exe";
    app.pName = L"LemmylevniASD";
    app.pEngineName = L"Lab";
    app.Version.Version = app.EngineVersion.Version = 0x0001000000000000ULL;
    if (!ok("ApplicationIdentity",D3D12GetInterface(CLSID_D3D12ApplicationIdentity,IID_PPV_ARGS(&identity))) ||
        !ok("SetApplicationIdentity",identity->SetApplicationIdentity(&app,appId))) return failed;
    ComPtr<IDXGIAdapter1> adapter;
    if (int rc=selectAdapter(o.warp,adapter)) return rc;
    ComPtr<ID3D12Device2> device;
    if (!ok("D3D12CreateDevice",D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,
        IID_PPV_ARGS(&device)))) return failed;
    D3D12_FEATURE_DATA_SHADERCACHE_ABI_SUPPORT abi{};
    const bool abiOK = ok("ShaderCacheABI",device->CheckFeatureSupport(
        D3D12_FEATURE_SHADER_CACHE_ABI_SUPPORT,&abi,sizeof(abi)));
    abi.szAdapterFamily[127]=0;
    if (abiOK) std::printf("KIT ABI family=%ls min=%llu max=%llu\n",abi.szAdapterFamily,
        abi.MinimumABISupportVersion,abi.MaximumABISupportVersion);
    D3D12_FEATURE_DATA_EXPLICIT_PSDBS caps{};
    const bool explicitOK = ok("ExplicitPSDBs",device->CheckFeatureSupport(
        D3D12_FEATURE_EXPLICIT_PSDBS,&caps,sizeof(caps))) && caps.ExplicitPsdbsSupported;
    std::printf("KIT CAP explicit=%d abi=%d\n",int(explicitOK),int(abiOK));
    if (!o.warp) {
        if (!abiOK) {
            if (o.info || o.coverage || o.abi) return unsupported;
        } else if (std::wstring_view(abi.szAdapterFamily) != expectedFamily ||
                   abi.MinimumABISupportVersion > abi.MaximumABISupportVersion ||
                   abi.MaximumABISupportVersion == 0 ||
                   (o.abi && (o.abi < abi.MinimumABISupportVersion || o.abi > abi.MaximumABISupportVersion))) {
            std::puts("KIT SKIP adapter family or ABI mismatch");
            return mismatch;
        }
        if (o.coverage && !explicitOK) return unsupported;
    }
    return o.info ? measured : measure(o,device,explicitOK);
}
} // namespace

int main(int argc,char** argv) try {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    Options o;
    if (!parse(argc,argv,o)) {
        std::puts("KIT ERROR invalid arguments");
        return failed;
    }
    return run(o);
} catch (const std::exception& e) {
    std::printf("KIT ERROR %s\n",e.what());
    return failed;
} catch (...) {
    std::puts("KIT ERROR unclassified exception");
    return failed;
}
