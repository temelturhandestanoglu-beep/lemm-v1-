#pragma once
// Standalone synthetic probe only. The caller sets the PSDB's application identity
// before creating a device and supplies kit_submit(ID3D12Device2*) for 128 PSOs.
// References: DirectX-Specs/d3d/{ExplicitPSDBs,DeviceDefaultPSDB,D3D12DeviceCacheStatistics}.
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <string>
#include <string_view>
#include <system_error>

namespace kit_probe {
using Microsoft::WRL::ComPtr;
enum Status : int {
    measured = 0, mismatch = 10, unsupported = 11, refused = 12,
    inconclusive = 13, failed = 14, unexpected_warp = 15
};

inline bool ok(const char* api, HRESULT hr) {
    std::printf("KIT HR api=%s hr=0x%08lX\n", api, static_cast<unsigned long>(hr));
    return hr == S_OK;
}

// WARP is only selectable explicitly. Never pass nullptr as the adapter.
// Several products share 1002:7550, so also require the model string.
inline int select_adapter(bool warp, ComPtr<IDXGIAdapter1>& selected) {
    ComPtr<IDXGIFactory4> factory;
    if (!ok("CreateDXGIFactory2", CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)))) return failed;
    DXGI_ADAPTER_DESC1 info{};
    if (warp) {
        if (!ok("EnumWarpAdapter", factory->EnumWarpAdapter(IID_PPV_ARGS(&selected))) ||
            !ok("GetDesc1", selected->GetDesc1(&info))) return failed;
        if (!(info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)) return mismatch;
    } else {
        for (UINT i = 0;; ++i) {
            ComPtr<IDXGIAdapter1> candidate;
            HRESULT hr = factory->EnumAdapters1(i, &candidate);
            if (hr == DXGI_ERROR_NOT_FOUND) break;
            DXGI_ADAPTER_DESC1 d{};
            if (!ok("EnumAdapters1", hr) || !ok("GetDesc1", candidate->GetDesc1(&d))) return failed;
            if ((d.Flags & (DXGI_ADAPTER_FLAG_SOFTWARE | DXGI_ADAPTER_FLAG_REMOTE)) ||
                d.VendorId != 0x1002 || d.DeviceId != 0x7550 ||
                std::wstring_view(d.Description).find(L"9070 XT") == std::wstring_view::npos) continue;
            if (selected.Get()) {
                std::puts("KIT SKIP ambiguous RX 9070 XT selection");
                return mismatch;
            }
            info = d;
            selected = candidate;
        }
        if (!selected.Get()) {
            std::puts("KIT SKIP no local 1002:7550 RX 9070 XT");
            return mismatch;
        }
    }
    std::printf("KIT ADAPTER warp=%d pci=%04X:%04X revision=%02X name=%ls\n",
                int(warp), info.VendorId, info.DeviceId, info.Revision, info.Description);
    return 0;
}

struct LocalDefault {
    ID3D12Device17* dev;
    bool active = false;
    bool clear() noexcept {
        if (!active) return true;
        active = false;
        return ok("ClearDefault", dev->SetDefaultPrecompiledShaderCacheSession(
            nullptr, D3D12_SHADER_CACHE_SESSION_SUBOBJECT_FLAG_NONE));
    }
    ~LocalDefault() { clear(); }
};

inline bool snapshot(ID3D12DeviceStatistics* stats, const char* point, D3D12_STATE_OBJECT_STATISTICS& s) {
    if (!ok("GetStateObjectStatistics", stats->GetStateObjectStatistics(&s))) return false;
    const auto& p = s.PipelineStateObjectStatistics;
    std::printf("KIT STATS point=%s registered=%d created=%u psdb_miss=%u total_miss=%u unknown=%u\n",
                point, int(s.DefaultPSDBRegistered != FALSE), p.NumCreated, p.NumPSDBCacheMissed,
                p.NumTotalCacheMissed, p.NumCacheUnknown);
    return true;
}

inline int report(bool file, bool warp, const D3D12_STATE_OBJECT_STATISTICS& before,
                  const D3D12_STATE_OBJECT_STATISTICS& after) {
    const auto& a = before.PipelineStateObjectStatistics;
    const auto& b = after.PipelineStateObjectStatistics;
    if (b.NumCreated < a.NumCreated || b.NumPSDBCacheMissed < a.NumPSDBCacheMissed ||
        b.NumTotalCacheMissed < a.NumTotalCacheMissed || b.NumCacheUnknown < a.NumCacheUnknown)
        return inconclusive;
    const UINT created = b.NumCreated - a.NumCreated;
    const UINT miss = b.NumPSDBCacheMissed - a.NumPSDBCacheMissed;
    const UINT total = b.NumTotalCacheMissed - a.NumTotalCacheMissed;
    const UINT unknown = b.NumCacheUnknown - a.NumCacheUnknown;
    // Partial hits count as misses. A driver can decline lookups altogether.
    if (created != 128 || miss > created || unknown > created - miss || total > miss)
        return inconclusive;
    const UINT hits = created - miss - unknown;
    if (!file && (hits || before.DefaultPSDBRegistered || after.DefaultPSDBRegistered)) {
        std::puts("KIT SKIP implicit default or unexpected PSDB hits in control");
        return inconclusive;
    }
    std::printf("KIT RESULT mode=%s warp=%d created=%u psdb_miss=%u total_miss=%u unknown=%u psdb_hits=%u\n",
                file ? "file" : "control", int(warp), created, miss, total, unknown, hits);
    return measured;
}
} // namespace kit_probe

inline int kit_device(const std::filesystem::path& psdb, std::string_view family,
                      bool warp_control, std::uint64_t expected_abi) try {
    using namespace kit_probe;
    const bool file = !psdb.empty();
    std::filesystem::path path;
    if (file) {
        std::error_code ec;
        path = std::filesystem::absolute(psdb, ec);
        if (ec || !std::filesystem::is_regular_file(path, ec) || ec ||
            std::filesystem::file_size(path, ec) == 0 || ec) {
            std::puts("KIT SKIP missing or empty PSDB");
            return failed;
        }
    }
    if (!warp_control && family != "AMD_NAVI48:gfx1201") return mismatch;
    ComPtr<IDXGIAdapter1> adapter;
    if (int rc = select_adapter(warp_control, adapter)) return rc;
    ComPtr<ID3D12Device2> device;
    if (!ok("D3D12CreateDevice", D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0,
                                                  IID_PPV_ARGS(&device)))) return failed;
    D3D12_FEATURE_DATA_SHADERCACHE_ABI_SUPPORT abi{};
    const bool abi_ok = ok("ShaderCacheABI", device->CheckFeatureSupport(
        D3D12_FEATURE_SHADER_CACHE_ABI_SUPPORT, &abi, sizeof(abi)));
    abi.szAdapterFamily[127] = L'\0';
    if (abi_ok) {
        std::printf("KIT ABI family=%ls min=%llu max=%llu expected=%llu\n", abi.szAdapterFamily,
                    abi.MinimumABISupportVersion, abi.MaximumABISupportVersion, expected_abi);
    }
    D3D12_FEATURE_DATA_EXPLICIT_PSDBS explicit_caps{};
    const bool explicit_ok = ok("ExplicitPSDBs", device->CheckFeatureSupport(
        D3D12_FEATURE_EXPLICIT_PSDBS, &explicit_caps, sizeof(explicit_caps))) &&
        explicit_caps.ExplicitPsdbsSupported;
    std::printf("KIT CAP explicit=%d abi=%d\n", int(explicit_ok), int(abi_ok));

    if (!warp_control) {
        if (!abi_ok) return unsupported;
        const std::wstring expected_family(family.begin(), family.end());
        if (expected_family != abi.szAdapterFamily || abi.MinimumABISupportVersion > abi.MaximumABISupportVersion ||
            (expected_abi && (expected_abi < abi.MinimumABISupportVersion ||
                              expected_abi > abi.MaximumABISupportVersion))) return mismatch;
        if (file && !explicit_ok) return unsupported;
    }
    ComPtr<ID3D12Device17> modern;
    ComPtr<ID3D12ShaderCacheSession1> session;
    LocalDefault binding{};
    if (file) {
        if (!ok("Device17", device.As(&modern))) return unsupported;
        D3D12_CACHE_FILE_DESC input{};
        input.Types = D3D12_CACHE_VALUE_TYPE_FLAGS_OBJECT_CODE | D3D12_CACHE_VALUE_TYPE_FLAGS_METADATA;
        input.pPath = path.c_str();
        D3D12_SHADER_CACHE_SESSION_DESC1 desc{};
        desc.Mode = D3D12_SHADER_CACHE_MODE_FILE;
        desc.File.pDescs = &input;
        desc.File.NumDescs = 1;
        desc.File.Flags = D3D12_SHADER_CACHE_SESSION_FILE_FLAG_READ_ONLY |
                          D3D12_SHADER_CACHE_SESSION_FILE_FLAG_OPEN_EXISTING_ONLY;
        // The WARP arm is a negative open test only. E_INVALIDARG is documented
        // for FILE mode without explicit support. Never attach an AMD file to WARP.
        const HRESULT hr = modern->CreateShaderCacheSession1(&desc, IID_PPV_ARGS(&session));
        if (!ok("CreateShaderCacheSession1", hr)) {
            if (hr == DXGI_ERROR_CACHE_CORRUPT)
                std::puts("KIT FILE incompatible identity, ABI, adapter or contents");
            return !explicit_ok && hr == E_INVALIDARG ? unsupported : refused;
        }
        if (!session.Get()) return failed;
        if (warp_control) {
            std::puts("KIT UNEXPECTED WARP opened AMD FILE session, no attachment or PSOs attempted");
            return unexpected_warp;
        }
        binding.dev = modern.Get();
        if (!ok("SetDefault", modern->SetDefaultPrecompiledShaderCacheSession(
                session.Get(), D3D12_SHADER_CACHE_SESSION_SUBOBJECT_FLAG_CREATE_ONLY))) return refused;
        binding.active = true;
    }

    ComPtr<ID3D12DeviceStatistics> stats;
    D3D12_STATE_OBJECT_STATISTICS before{}, after{};
    if (!ok("DeviceStatistics", device.As(&stats)) || !snapshot(stats.Get(), "before", before))
        return inconclusive;
    if (!file && before.DefaultPSDBRegistered) {
        std::puts("KIT SKIP control already has an implicit PSDB");
        return inconclusive;
    }
    kit_submit(device.Get());
    const bool observed = snapshot(stats.Get(), "after", after);
    if (!binding.clear()) return failed;
    return observed ? report(file, warp_control, before, after) : inconclusive;
} catch (const std::exception& e) {
    std::printf("KIT ERROR %s\n", e.what());
    return kit_probe::failed;
} catch (...) {
    std::puts("KIT ERROR unclassified exception");
    return kit_probe::failed;
}
