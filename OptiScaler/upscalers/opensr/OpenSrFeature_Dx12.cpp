#include "pch.h"
#include "OpenSrFeature_Dx12.h"

#include <Config.h>
#include <Util.h>
#include <NVNGX_Parameter.h>
#include <misc/IdentifyGpu.h>
#include <misc/DeferredRelease.h>
#include <upscalers/Dx12Retirement.h>
#include <imgui/ImGuiNotify.hpp>
#include <dlssnr/amd/AmdBridge.h>

#include <cmath>
#include <cstring>
#include <filesystem>
#include <format>
#include <fstream>
#include <memory>
#include <mutex>
#include <utility>
#include <string_view>
#include <vector>

namespace
{
std::mutex s_mutex;
HMODULE s_module = nullptr;
OsrApi s_api {};
OsrApi2 s_api2 {};
bool s_loadTried = false;
bool s_checked = false;
bool s_usable = false;
LUID s_luid {};
std::string s_reason;
std::string s_blocked;
std::wstring s_dlssPath;
std::string s_dlssShown;
void* s_infoContext = nullptr;

std::string RuntimeError()
{
    char text[256] {};
    if (s_api.GetLastError)
        s_api.GetLastError(text, sizeof text);
    text[sizeof text - 1] = 0;
    return text;
}

// Caller holds s_mutex.
bool Load()
{
    if (s_loadTried)
        return s_module != nullptr;

    s_loadTried = true;
    char driverPath[8] {};
    if (GetEnvironmentVariableA("OPENNR_DRIVER_PATH", driverPath, sizeof driverPath) == 5 &&
        std::strcmp(driverPath, "trust") == 0)
    {
        s_reason = "Sürücü biçimi denetimi zorla kapatılamaz. OPENNR_DRIVER_PATH=trust ayarını kaldırın.";
        LOG_WARN("OpenSR: {}", s_reason);
        return false;
    }


    const auto path = Util::DllPath().parent_path() / L"OpenSrRuntime.dll";
    std::error_code ec;

    if (!std::filesystem::exists(path, ec))
    {
        s_reason = "OpenSrRuntime.dll is not in OptiScaler's folder";
        LOG_INFO("OpenSR: {} ({})", s_reason, wstring_to_string(path.wstring()));
        return false;
    }

    HMODULE module = LoadLibraryExW(path.c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);

    if (module == nullptr)
    {
        s_reason = std::format("OpenSrRuntime.dll did not load (error {})", GetLastError());
        LOG_ERROR("OpenSR: {} ({})", s_reason, wstring_to_string(path.wstring()));
        return false;
    }

    auto getApi = reinterpret_cast<PFN_OsrGetApi>(GetProcAddress(module, "OsrGetApi"));
    OsrApi api {};
    const int32_t rc = getApi != nullptr ? getApi(OSR_ABI_VERSION, &api) : OSR_FAILED;

    if (rc != OSR_OK || api.abi_version != OSR_ABI_VERSION || !api.Check || !api.Create || !api.Destroy ||
        !api.Evaluate || !api.GetInfo || !api.GetLastError)
    {
        s_reason = std::format("OpenSrRuntime.dll does not offer ABI {} (rc {}, abi {})", OSR_ABI_VERSION, rc,
                               api.abi_version);
        LOG_ERROR("OpenSR: {}", s_reason);
        FreeLibrary(module);
        return false;
    }

    // ABI 2 is a separate table. Never call a partial Vulkan table.
    if (OsrApi2 vk {}; getApi(OSR_ABI_VERSION_VK, &vk.v1) == OSR_OK && vk.v1.abi_version == OSR_ABI_VERSION_VK &&
        vk.v1.Check && vk.v1.Create && vk.v1.Destroy && vk.v1.Evaluate && vk.v1.GetInfo && vk.v1.GetLastError &&
        vk.PrepareVkDevice && vk.FinishVkDevice)
        s_api2 = vk;
    s_module = module;
    s_api = api;
    LOG_INFO("OpenSR: runtime loaded from {} (ABI {})", wstring_to_string(path.wstring()), api.abi_version);
    return true;
}

// Where an nvngx_dlss.dll to build the weights from may be, in order: copies kept for them alone in the opensr folder
// (any nvngx_dlss*.dll, so OptiScaler's own lookup for nvngx_dlss.dll never lands on one), OptiScaler's lookup, the one
// the game loaded, the one beside the game's exe. Any version: the runtime looks for the weights by content and Usable
// takes the first file it accepts (310.5 and newer carry K, L and M; 310.2 and 310.3 K alone).
std::vector<std::pair<const char*, std::wstring>> DlssCandidates()
{
    std::vector<std::pair<const char*, std::wstring>> found;
    const auto add = [&found](const char* source, const std::wstring& path)
    {
        for (const auto& [_, seen] : found)
            if (_wcsicmp(seen.c_str(), path.c_str()) == 0)
                return;
        found.emplace_back(source, path);
    };

    std::error_code ec;
    for (const auto& entry :
         std::filesystem::directory_iterator(Util::DllPath().parent_path() / L"opensr", ec))
    {
        const auto name = entry.path().filename().wstring();
        if (entry.is_regular_file(ec) && _wcsnicmp(name.c_str(), L"nvngx_dlss", 10) == 0 &&
            _wcsicmp(entry.path().extension().c_str(), L".dll") == 0 && _wcsnicmp(name.c_str(), L"nvngx_dlssd", 11) != 0 &&
            _wcsnicmp(name.c_str(), L"nvngx_dlssg", 11) != 0)
            add("opensr folder", entry.path().wstring());
    }

    if (const auto& known = State::Instance().NVNGX_DLSS_Path; known.has_value())
    {
        std::filesystem::path p(known.value());
        if (std::filesystem::is_directory(p, ec))
            p /= L"nvngx_dlss.dll";
        if (std::filesystem::exists(p, ec))
            add("OptiScaler's nvngx_dlss.dll path", p.wstring());
    }

    if (HMODULE loaded = GetModuleHandleW(L"nvngx_dlss.dll"); loaded != nullptr)
    {
        wchar_t path[MAX_PATH] {};
        if (GetModuleFileNameW(loaded, path, MAX_PATH) != 0)
            add("loaded by the game", path);
    }

    if (const auto beside = Util::ExePath().remove_filename() / L"nvngx_dlss.dll"; std::filesystem::exists(beside, ec))
        add("beside the game's exe", beside.wstring());

    return found;
}

// The same bytes: a copy of a file already tried gets the same answer from the runtime
bool SameFile(const std::wstring& a, const std::wstring& b)
{
    std::error_code ec;
    const auto size = std::filesystem::file_size(a, ec);
    if (ec || size != std::filesystem::file_size(b, ec) || ec)
        return false;
    std::ifstream fa(a, std::ios::binary), fb(b, std::ios::binary);
    std::vector<char> ba(1 << 20), bb(1 << 20);
    while (fa && fb)
    {
        fa.read(ba.data(), ba.size());
        fb.read(bb.data(), bb.size());
        if (fa.gcount() != fb.gcount() || memcmp(ba.data(), bb.data(), (size_t) fa.gcount()) != 0)
            return false;
    }
    return fa.eof() && fb.eof();
}

D3D12_RESOURCE_STATES Barrier(const CustomOptional<int32_t, NoDefault>& value, D3D12_RESOURCE_STATES fallback)
{
    return value.has_value() ? (D3D12_RESOURCE_STATES) value.value() : fallback;
}
} // namespace

namespace OpenSr
{
bool Usable(LUID adapter, bool refresh)
{
    std::lock_guard lock(s_mutex);

    if (!s_blocked.empty())
        return false;

    if (!refresh && s_checked && IsEqualLUID(adapter, s_luid))
        return s_usable;

    if (refresh && !s_module)
        s_loadTried = false;
    s_checked = true;
    s_luid = adapter;
    s_usable = false;

    if (IdentifyGpu::getPrimaryGpu().vendorId != VendorId::AMD)
    {
        s_reason = "needs an AMD RX 9000 or RX 7000 GPU";
        return false;
    }

    if (!Load())
        return false;

    const auto candidates = DlssCandidates();
    int32_t rc = OSR_OK;
    std::string firstReason, version;
    std::vector<std::wstring> tried;
    s_dlssPath.clear();
    s_dlssShown.clear();
    // none found still asks the runtime, for the answer about the GPU
    for (size_t i = 0; i < (std::max) (candidates.size(), size_t(1)); ++i)
    {
        const wchar_t* path = candidates.empty() ? nullptr : candidates[i].second.c_str();
        if (path != nullptr)
        {
            const auto same =
                std::find_if(tried.begin(), tried.end(), [&](const std::wstring& t) { return SameFile(t, path); });
            if (same != tried.end())
            {
                LOG_INFO("OpenSR: nvngx_dlss.dll {} ({}): the same file as {}, skipped", candidates[i].first,
                         wstring_to_string(path), wstring_to_string(*same));
                continue;
            }
            tried.push_back(path);
            version = Util::GetFileVersionString(path);
            LOG_INFO("OpenSR: nvngx_dlss.dll {} ({}), version {}", candidates[i].first, wstring_to_string(path),
                     version.empty() ? "unknown" : version);
        }
        {
            ScopedSkipVulkanHooks skipVulkanHooks {};
            ScopedNoReShadeLayer noReShadeLayer {};
            ScopedCreatingD3DDevice creatingDevice {};
            ScopedSkipSpoofingGlobal skipSpoofing {};
            rc = s_api.Check(&adapter, path);
        }
        if (rc == OSR_OK)
        {
            if (path != nullptr)
            {
                s_dlssPath = path;
                s_dlssShown = std::format("{} ({}, {})", wstring_to_string(path),
                                          version.empty() ? "no version" : version, candidates[i].first);
            }
            break;
        }
        auto why = RuntimeError();
        if (why.empty())
            why = std::format("not supported here (rc {})", rc);
        LOG_INFO("OpenSR: Check rc={}: {}", rc, why);
        if (firstReason.empty())
            firstReason = path != nullptr && !version.empty() && why.find("nvngx_dlss") != std::string::npos
                              ? std::format("{} (version {})", why, version)
                              : why;
        // the GPU itself is refused: no DLL changes that
        if (path == nullptr || why.find("nvngx_dlss") == std::string::npos)
            break;
    }

    if (rc != OSR_OK)
    {
        s_reason = firstReason.find("nvngx_dlss") != std::string::npos
                       ? "nvngx_dlss.dll içinde doğrulanmış K modeli bulunamadı. " + firstReason
                       : firstReason;
        return false;
    }

    if (s_dlssPath.empty())
    {
        s_reason = "nvngx_dlss.dll bulunamadı. Oyununuzdaki geçerli bir kopyayı opensr klasörüne ekleyip yeniden denetleyin.";
        LOG_INFO("OpenSR: {}", s_reason);
        return false;
    }

    s_reason.clear();
    s_usable = true;
    LOG_INFO("OpenSR: Check passed on adapter {:08X}:{:08X}, weights from {}", (uint32_t) adapter.HighPart,
             adapter.LowPart, s_dlssShown);
    return true;
}

bool Checked()
{
    std::lock_guard lock(s_mutex);
    return s_checked || !s_blocked.empty();
}

std::string Reason()
{
    std::lock_guard lock(s_mutex);
    return s_blocked.empty() ? s_reason : s_blocked;
}

void Block(const std::string& why)
{
    std::lock_guard lock(s_mutex);
    if (s_blocked.empty())
        s_blocked = "stopped this session: " + why;
    s_usable = false;
}

std::string Refusal(int createFlags, unsigned renderWidth, unsigned renderHeight, unsigned outWidth, unsigned outHeight)
{
    // LDR colour and display-size motion vectors: all three presets read them (K then without depth). A runtime that
    // does not refuses the Create and the feature goes to FSR
    if (renderWidth == 0 || renderHeight == 0 || outWidth == 0 || outHeight == 0)
        return "no render or output size";
    if (renderWidth > outWidth || renderHeight > outHeight)
        return std::format("render size {}x{} above the output {}x{}", renderWidth, renderHeight, outWidth, outHeight);
    if (outWidth > 8192 || outHeight > 8192)
        return "output above 8192";
    return {};
}

bool Info(OsrInfo& info)
{
    std::lock_guard lock(s_mutex);

    if (s_infoContext == nullptr)
        return false;

    info = {};
    info.size = sizeof(info);
    return s_api.GetInfo(s_infoContext, &info) == OSR_OK;
}

std::wstring DlssPath()
{
    std::lock_guard lock(s_mutex);
    return s_dlssPath;
}

std::string DlssShown()
{
    std::lock_guard lock(s_mutex);
    return s_dlssShown;
}

uint32_t PresetFromConfig()
{
    const auto preset = Config::Instance()->OpenSrPreset.value_or_default();
    return _stricmp(preset.c_str(), "M") == 0 ? OSR_PRESET_M : _stricmp(preset.c_str(), "L") == 0 ? OSR_PRESET_L : OSR_PRESET_K;
}
// Model choice and the runtime's actual preset are distinct. Upstream OpenNR-OptiScaler
// 4865ca776168f9d9ecab3a7151ba009a911f0a85 (GPL-3.0), adjusted for the local INI and retry policy.
uint32_t Options()
{
    const auto& cfg = *Config::Instance();
    // Per-context flags: two simultaneous builds must not change one another's process environment.
    // The runtime also understands OSR_RRL_TEX=0 as an explicit diagnostic override.
    char diagnostic[2] {};
    if (GetEnvironmentVariableA("OSR_RRL_TEX", diagnostic, sizeof diagnostic) == 1 && diagnostic[0] == '0')
        LOG_INFO("OpenSR: OSR_RRL_TEX=0, geçmiş dokuları kapalı");
    return OSR_OPTION_GIVEN | (cfg.OpenSrFast.value_or_default() ? OSR_OPTION_FAST : 0) |
           (cfg.OpenSrHistoryFilter.value_or_default() ? 0 : OSR_OPTION_FILTER_FAST) |
           (cfg.OpenSrHistoryTexture.value_or_default() ? OSR_OPTION_HISTORY_TEX : 0);
}

int32_t Create(const OsrApi& api, OsrCreateInfo& info, void** context)
{
    int32_t rc = api.Create(&info, context);
    if (rc != OSR_FAILED || *context || (info.preset != OSR_PRESET_L && info.preset != OSR_PRESET_M))
        return rc;

    // 0.1.6 Check verifies K by content. Confirm K again by actually creating it.
    // OOM, an invalid DLL, driver and device errors are not "K only".
    char error[512] {};
    api.GetLastError(error, sizeof error);
    error[sizeof error - 1] = 0;
    const std::string_view reason(error);
    const bool isL = info.preset == OSR_PRESET_L;
    if (!reason.starts_with("nvngx_dlss.dll: the weights of 310.9.16 were not found in this file: ") ||
        (reason.find(isL ? "preset L" : "preset M") == std::string_view::npos &&
         !reason.ends_with("the noise table")))
        return rc;

    OsrCreateInfo k = info;
    k.preset = OSR_PRESET_K;
    rc = api.Create(&k, context);
    if (rc == OSR_OK && *context)
    {
        info.preset = OSR_PRESET_K;
        LOG_WARN("OpenSR: tercih {}, nvngx_dlss.dll bu modelin ağırlıklarını taşımıyor. Doğrulanan K çalışıyor.",
                 isL ? "L" : "M");
    }
    else
        LOG_ERROR("OpenSR: K modeli de başlatılamadı, FSR kullanılacak");
    return rc;
}

const OsrApi2* Api2()
{
    std::lock_guard lock(s_mutex);
    return Load() && s_api2.PrepareVkDevice != nullptr ? &s_api2 : nullptr;
}

std::string LastError()
{
    std::lock_guard lock(s_mutex);
    return RuntimeError();
}

void SetInfoContext(void* context)
{
    std::lock_guard lock(s_mutex);
    s_infoContext = context;
}

void ClearInfoContext(void* context)
{
    std::lock_guard lock(s_mutex);
    if (s_infoContext == context)
        s_infoContext = nullptr;
}
} // namespace OpenSr

OpenSrFeatureDx12::OpenSrFeatureDx12(unsigned int InHandleId, NVSDK_NGX_Parameter* InParameters)
    : IFeature(InHandleId, InParameters), IFeature_Dx12(InHandleId, InParameters)
{
    std::lock_guard lock(s_mutex);
    _moduleLoaded = Load();
}

// The game releases a feature without waiting for its command lists. Keep the
// previous grace period for late submits, then fence the observed render queue.
// A borrowed swapchain queue can belong to another device or another feature.
namespace
{
struct OpenSrRetirement
{
    void* context = nullptr;
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> queue;
    Dx12Retirement::Marker marker;
    uint64_t earliest = 0;
    bool checked = false, warned = false;
};

void CollectOpenSr(std::shared_ptr<OpenSrRetirement> item)
{
    DeferredRelease::Enqueue([item]
    {
        if (State::Instance().isShuttingDown)
            return;
        if (GetTickCount64() < item->earliest)
        {
            CollectOpenSr(item);
            return;
        }
        if (!item->checked)
        {
            // A missing queue is not a completed fence. The first present may establish
            // its identity later. Marker::Arm also checks that both devices are identical.
            if (!item->queue.Get())
                item->queue.Attach(DlssNr::AmdBridge::AcquireConfirmedRenderQueue());
            if (item->device.Get() && !item->marker.Arm(item->device.Get(), item->queue.Get()) &&
                SUCCEEDED(item->device.Get()->GetDeviceRemovedReason()))
            {
                if (!item->warned)
                    LOG_WARN("OpenSR: queue marker refused, deferring release until confirmed");
                item->warned = true;
                item->queue = nullptr; // reacquire in case the first queue belonged to another device
                CollectOpenSr(item);
                return;
            }
            item->checked = true;
        }
        if (item->marker.Pending())
            CollectOpenSr(item);
        else
            s_api.Destroy(item->context);
    });
}
} // namespace

void OpenSrFeatureDx12::DestroyLater(void* context)
{
    auto item = std::make_shared<OpenSrRetirement>();
    item->context = context;
    item->device = Device;
    item->queue.Attach(DlssNr::AmdBridge::AcquireConfirmedRenderQueue());
    item->earliest = GetTickCount64() + 2000;
    CollectOpenSr(std::move(item));
}

OpenSrFeatureDx12::~OpenSrFeatureDx12()
{
    if (State::Instance().isShuttingDown || _context == nullptr)
        return;

    {
        std::lock_guard lock(s_mutex);
        if (s_infoContext == _context)
            s_infoContext = nullptr;
    }

    DestroyLater(_context);
    _context = nullptr;
}

bool OpenSrFeatureDx12::InitInternal(ID3D12GraphicsCommandList* InCommandList, NVSDK_NGX_Parameter* InParameters)
{
    if (IsInited())
        return true;

    if (!InParameters || !ModuleLoaded() || Device == nullptr)
        return false;

    _initParameters = SetInitParameters(InParameters);

    if (!_initParameters)
        return false;

    if (!OpenSr::Usable(Device->GetAdapterLuid(), true))
    {
        LOG_ERROR("OpenSR: not usable: {}", OpenSr::Reason());
        return false;
    }

    _maxRenderWidth = RenderWidth();
    _maxRenderHeight = RenderHeight();

    // display-size motion vectors would be cut to the render size the dual feature gives as the target
    if (!LowResMV() && DualFeatureSplit())
    {
        LOG_WARN("OpenSR: not used for this feature: display-size motion vectors with the DLSS-NR dual feature");
        return false;
    }

    // The feature's own flags, after OptiScaler's [InitFlags] overrides
    const int flags = (IsHdr() ? NVSDK_NGX_DLSS_Feature_Flags_IsHDR : 0) |
                      (LowResMV() ? NVSDK_NGX_DLSS_Feature_Flags_MVLowRes : 0);
    if (const auto why = OpenSr::Refusal(flags, _maxRenderWidth, _maxRenderHeight, TargetWidth(), TargetHeight());
        !why.empty())
    {
        LOG_WARN("OpenSR: not used for this feature: {}", why);
        return false;
    }

    const auto dlss = OpenSr::DlssPath();
    const uint32_t preset = OpenSr::PresetFromConfig();
    _preset = preset;

    OsrCreateInfo info {};
    info.size = sizeof(info);
    info.preset = preset;
    info.backend = OSR_BACKEND_D3D12;
    info.d3d12_device = Device;
    info.max_render_width = _maxRenderWidth;
    info.max_render_height = _maxRenderHeight;
    info.output_width = TargetWidth();
    info.output_height = TargetHeight();
    info.dlss_path = dlss.c_str();
    info.flags = 0;
    if (IsHdr())
        info.flags |= OSR_CREATE_HDR;
    if (LowResMV())
        info.flags |= OSR_CREATE_MV_LOW_RES;
    if (DepthInverted())
        info.flags |= OSR_CREATE_DEPTH_INVERTED;
    if (JitteredMV())
        info.flags |= OSR_CREATE_MV_JITTERED;
    if (OsrAutoExposure())
        info.flags |= OSR_CREATE_AUTO_EXPOSURE;

    info.options = OpenSr::Options();

    const auto createStart = GetTickCount64();
    int32_t rc;
    {
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedNoReShadeLayer noReShadeLayer {};
        ScopedCreatingD3DDevice creatingDevice {};
        ScopedSkipSpoofingGlobal skipSpoofing {};
        rc = OpenSr::Create(s_api, info, &_context);
        _preset = info.preset;
    }

    LOG_INFO("OpenSR: Create preset {} at {}x{} took {} ms, rc={}", _preset, info.max_render_width,
             info.max_render_height, GetTickCount64() - createStart, rc);

    if (rc != OSR_OK || _context == nullptr)
    {
        const auto error = RuntimeError();
        LOG_ERROR("OpenSR: Create rc={}: {}", rc, error);
        // A new request or an explicit menu rescan can follow a repaired model.
        if (rc == OSR_DEVICE_LOST || FAILED(Device->GetDeviceRemovedReason()))
            OpenSr::Block(std::format("Create failed ({})", error));
        _context = nullptr;
        return false;
    }

    _dlssPath = dlss;
    _createInfo = info;
    _createInfo.dlss_path = _dlssPath.c_str();

    {
        std::lock_guard lock(s_mutex);
        s_infoContext = _context;
    }

    LOG_INFO("OpenSR: created, preset {}, render {}x{} -> output {}x{} (display {}x{}), colour {}, depth {}, MV {} {}, "
             "exposure {}, weights from {}",
             _preset == OSR_PRESET_M ? "M" : _preset == OSR_PRESET_L ? "L" : "K", _maxRenderWidth, _maxRenderHeight,
             TargetWidth(), TargetHeight(), DisplayWidth(), DisplayHeight(), IsHdr() ? "HDR" : "LDR",
             DepthInverted() ? "reversed Z" : "standard Z", LowResMV() ? "render-size" : "display-size",
             JitteredMV() ? "jittered" : "not jittered", OsrAutoExposure() ? "auto" : "the game's texture",
             wstring_to_string(dlss));

    if (!IsHdr())
        _warnFloatLdr = true;

    SetInit(true);
    return true;
}

// The game's AutoExposure flag or the INI's, never the one OptiScaler's FSR path leaves behind: with the DLL a game
// without an exposure texture and without the flag runs at exposure 1, and K's auto exposure changes the image.
bool OpenSrFeatureDx12::OsrAutoExposure() const
{
    const auto& cfg = *Config::Instance();
    return cfg.AutoExposure.has_value() ? cfg.AutoExposure.value()
                                        : (GetFeatureFlags() & NVSDK_NGX_DLSS_Feature_Flags_AutoExposure) != 0;
}

// Prefer a context up to output size, so subsequent DRS changes need no allocation.
void OpenSrFeatureDx12::Grow()
{
    OsrCreateInfo info = _createInfo;
    info.max_render_width = info.output_width;
    info.max_render_height = info.output_height;

    void* context = nullptr;
    const auto create = [&]()
    {
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedNoReShadeLayer noReShadeLayer {};
        ScopedCreatingD3DDevice creatingDevice {};
        ScopedSkipSpoofingGlobal skipSpoofing {};
        const auto start = GetTickCount64();
        const auto result = s_api.Create(&info, &context);
        LOG_INFO("OpenSR: grow at {}x{} took {} ms, rc={}", info.max_render_width, info.max_render_height,
                 GetTickCount64() - start, result);
        return result;
    };
    int32_t rc = create();

    // A full-output allocation can fail even though the frame fits. Try the smallest
    // non-shrinking envelope once per feature, never once per DRS step. An invalid
    // request or a lost device must not be retried.
    if (rc == OSR_FAILED && !context && !_growthRetryUsed && SUCCEEDED(Device->GetDeviceRemovedReason()))
    {
        _growthRetryUsed = true;
        info.max_render_width = (std::max)(_maxRenderWidth, RenderWidth());
        info.max_render_height = (std::max)(_maxRenderHeight, RenderHeight());
        LOG_WARN("OpenSR: full-size growth failed ({}), retrying once at {}x{}", RuntimeError(),
                 info.max_render_width, info.max_render_height);
        rc = create();
    }

    if (rc != OSR_OK || context == nullptr)
    {
        LOG_WARN("OpenSR: render {}x{} past the {}x{} it was created with, and a larger context rc={}: {}", RenderWidth(),
                 RenderHeight(), _maxRenderWidth, _maxRenderHeight, rc, RuntimeError());
        // Decline this frame before barriers. A smaller rectangle here would silently
        // upscale a cropped image. Do not blacklist all future features on a transient failure.
        FallBack("the render size exceeds the available context",
                 rc == OSR_DEVICE_LOST || FAILED(Device->GetDeviceRemovedReason()));
        return;
    }

    LOG_INFO("OpenSR: render {}x{} past the {}x{} it was created with, takes up to {}x{} now", RenderWidth(), RenderHeight(),
             _maxRenderWidth, _maxRenderHeight, info.max_render_width, info.max_render_height);
    {
        std::lock_guard lock(s_mutex);
        if (s_infoContext == _context)
            s_infoContext = context;
    }
    DestroyLater(_context);
    _context = context;
    _maxRenderWidth = info.max_render_width;
    _maxRenderHeight = info.max_render_height;
    _resetAfterGap = true;
}

void OpenSrFeatureDx12::FallBack(const std::string& why, bool blockSession)
{
    if (_fellBack)
        return;

    _fellBack = true;
    LOG_ERROR("OpenSR: {}; switching to FSR", why);
    if (Device != nullptr && FAILED(Device->GetDeviceRemovedReason()))
        Util::GetDeviceRemovedReason(Device);
    ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "OpenSR stopped, the upscaler goes back to FSR (see the log)" });

    if (blockSession)
        OpenSr::Block(why);

    auto& state = State::Instance();
    state.newBackend = Upscaler::FFX;
    state.changeBackend[Handle()->Id] = true;
}

bool OpenSrFeatureDx12::EvaluateInternal(ID3D12GraphicsCommandList* InCommandList, NVSDK_NGX_Parameter* InParameters)
{
    if (!InCommandList || !InParameters || !Device || !IsInited() || _context == nullptr || _fellBack)
        return false;

    const auto& cfg = *Config::Instance();
    auto& state = State::Instance();

    if (_frameCount % 30 == 0)
    {
        OsrInfo info {};
        info.size = sizeof(info);

        if (s_api.GetInfo(_context, &info) == OSR_OK)
        {
            if (_frameCount % 600 == 0)
                LOG_INFO("OpenSR: {}, {} frames, GPU {:.2f} ms (avg {:.2f}: copies {:.2f}, input {:.2f}, network {:.2f}, "
                         "output {:.2f}), network {}x{}",
                         info.message, info.frames, info.gpu_ms_last, info.gpu_ms_average, info.gpu_ms_parts[0],
                         info.gpu_ms_parts[1], info.gpu_ms_parts[2], info.gpu_ms_parts[3], info.network_width,
                         info.network_height);

            if (info.state == OSR_STATE_FAILED)
            {
                FallBack(std::format("the runtime failed: {}", info.message));
                return false;
            }
        }
    }

    const auto get = [InParameters](const char* key)
    {
        ID3D12Resource* resource = nullptr;
        TryGetNGXVoidPointer(*InParameters, key, resource);
        return resource;
    };

    ID3D12Resource* color = get(NVSDK_NGX_Parameter_Color);
    ID3D12Resource* depth = get(NVSDK_NGX_Parameter_Depth);
    ID3D12Resource* motion = get(NVSDK_NGX_Parameter_MotionVectors);
    ID3D12Resource* output = get(NVSDK_NGX_Parameter_Output);
    ID3D12Resource* exposure = OsrAutoExposure() ? nullptr : get(NVSDK_NGX_Parameter_ExposureTexture);

    // display-size motion vectors: K does not read depth (L and M always do)
    const bool readsDepth = LowResMV() || _preset != OSR_PRESET_K;
    if (color == nullptr || (depth == nullptr && readsDepth) || motion == nullptr || output == nullptr)
    {
        FallBack(std::format("the game gave no {}", color == nullptr    ? "colour"
                                                    : motion == nullptr ? "motion vectors"
                                                    : depth == nullptr  ? "depth"
                                                                        : "output"));
        return false;
    }

    // The states FSR assumes: inputs readable by compute, output a UAV; the INI's barriers say otherwise, and Unreal
    // keeps the colour as a render target and the motion vectors as a UAV. The AMD NR replacement colour is already
    // readable and is never moved.
    const bool unreal = state.NVNGX_Engine == NVSDK_NGX_ENGINE_TYPE_UNREAL || state.gameEngine == GameEngineType::Unreal ||
                        state.gameQuirks & GameQuirk::ForceUnrealEngine;
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    const auto uav = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    const bool amdReplacement = DlssNr::AmdBridge::HasReplacement(InParameters);
    // Engine identification is only a hint. Unreal plug-ins can hand us read-only copies
    // instead of the original render target or writable motion image. The flags can rule
    // those states out, never prove the current state. Preserve explicit INI overrides.
    const bool mayRender = unreal && !amdReplacement &&
                           (color->GetDesc().Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET) != 0;
    const bool mayWrite = unreal && (motion->GetDesc().Flags & D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS) != 0;
    const auto colorState =
        amdReplacement ? read : Barrier(cfg.ColorResourceBarrier, mayRender ? D3D12_RESOURCE_STATE_RENDER_TARGET : read);
    const auto motionState = Barrier(cfg.MVResourceBarrier, mayWrite ? uav : read);
    const auto depthState = Barrier(cfg.DepthResourceBarrier, read);
    const auto exposureState = Barrier(cfg.ExposureResourceBarrier, read);
    const auto outputState = Barrier(cfg.OutputResourceBarrier, uav);

    OsrFrame frame {};
    frame.size = sizeof(frame);

    unsigned int width = 0;
    unsigned int height = 0;
    const unsigned previousWidth = RenderWidth(), previousHeight = RenderHeight();
    GetRenderResolution(InParameters, &width, &height);
    frame.render_width = width;
    frame.render_height = height;

    InParameters->Get(NVSDK_NGX_Parameter_Jitter_Offset_X, &frame.jitter_x);
    InParameters->Get(NVSDK_NGX_Parameter_Jitter_Offset_Y, &frame.jitter_y);
    if (!std::isfinite(frame.jitter_x))
        frame.jitter_x = 0.0f;
    if (!std::isfinite(frame.jitter_y))
        frame.jitter_y = 0.0f;

    // A missing, non-finite or zero component counts as one, as NGX does; a negative one is the game's axis.
    if (InParameters->Get(NVSDK_NGX_Parameter_MV_Scale_X, &frame.mv_scale_x) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.mv_scale_x) || frame.mv_scale_x == 0.0f)
        frame.mv_scale_x = 1.0f;
    if (InParameters->Get(NVSDK_NGX_Parameter_MV_Scale_Y, &frame.mv_scale_y) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.mv_scale_y) || frame.mv_scale_y == 0.0f)
        frame.mv_scale_y = 1.0f;

    if (InParameters->Get(NVSDK_NGX_Parameter_DLSS_Pre_Exposure, &frame.pre_exposure) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.pre_exposure) || frame.pre_exposure <= 0.0f)
        frame.pre_exposure = 1.0f;
    if (InParameters->Get(NVSDK_NGX_Parameter_DLSS_Exposure_Scale, &frame.exposure_scale) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.exposure_scale) || frame.exposure_scale <= 0.0f)
        frame.exposure_scale = 1.0f;

    if (uint32_t reset = 0; InParameters->Get(NVSDK_NGX_Parameter_Reset, &reset) == NVSDK_NGX_Result_Success && reset == 1)
        frame.flags |= OSR_FRAME_RESET;

    const auto subrect = [InParameters](OsrTexture& t, const char* baseX, const char* baseY)
    {
        unsigned int x = 0, y = 0;
        InParameters->Get(baseX, &x);
        InParameters->Get(baseY, &y);
        t.x = x;
        t.y = y;
    };

    frame.color = { color, (uint32_t) read };
    subrect(frame.color, NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X,
            NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y);
    frame.depth = { depth, (uint32_t) read };
    subrect(frame.depth, NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X,
            NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y);
    frame.motion = { motion, (uint32_t) read };
    subrect(frame.motion, NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X,
            NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y);
    frame.exposure = { exposure, (uint32_t) read };
    frame.output = { output, (uint32_t) uav };

    // RCAS, output scaling and other intermediate targets start at (0, 0).
    if (!_intermediateOutput)
        subrect(frame.output, NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_X,
                NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y);

    // Validate the actual rectangle, including offsets, before allocating a new
    // context or recording any barriers. A malformed frame must not poison the
    // size cached by GetRenderResolution and used by ChangeFeature.
    const auto fits = [](const OsrTexture& texture, uint32_t w, uint32_t h)
    {
        const auto desc = static_cast<ID3D12Resource*>(texture.resource)->GetDesc();
        return uint64_t(texture.x) + w <= desc.Width && uint64_t(texture.y) + h <= desc.Height;
    };
    const auto outW = _createInfo.output_width, outH = _createInfo.output_height;
    if (output == color || output == motion || output == depth || output == exposure ||
        !(output->GetDesc().Flags & D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS) ||
        !width || !height || width > outW || height > outH || !fits(frame.color, width, height) ||
        (readsDepth && !fits(frame.depth, width, height)) ||
        !fits(frame.motion, LowResMV() ? width : outW, LowResMV() ? height : outH) ||
        !fits(frame.output, outW, outH))
    {
        _renderWidth = previousWidth;
        _renderHeight = previousHeight;
        // Tolerate a short resize gap. A persistent mismatch belongs to this
        // feature, so switching to FSR must leave OpenSR available to later ones.
        if (++_consecutiveInvalidRects == 1)
            LOG_WARN("OpenSR: refusing invalid resources or render rectangle {}x{} for output {}x{}", width, height, outW, outH);
        _resetAfterGap = true;
        if (_consecutiveInvalidRects >= 3)
            FallBack("three consecutive invalid render rectangles", false);
        return false;
    }
    if (width > _maxRenderWidth || height > _maxRenderHeight)
    {
        Grow();
        if (_fellBack)
            return false;
    }
    if (_resetAfterGap)
        frame.flags |= OSR_FRAME_RESET;

    // Into the states above for the runtime, back afterwards
    struct Move
    {
        ID3D12Resource* resource;
        D3D12_RESOURCE_STATES from, to;
    };
    const Move moves[] = { { color, colorState, read },
                           { motion, motionState, read },
                           { depth, depthState, read },
                           { exposure, exposureState, read },
                           { output, outputState, uav } };
    for (const auto& m : moves)
        if (m.resource != nullptr && m.from != m.to)
            ResourceBarrier(InCommandList, m.resource, m.from, m.to);

    const int32_t rc = s_api.Evaluate(_context, &frame, InCommandList);

    for (const auto& m : moves)
        if (m.resource != nullptr && m.from != m.to)
            ResourceBarrier(InCommandList, m.resource, m.to, m.from);

    if (rc != OSR_OK)
    {
        FallBack(std::format("Evaluate rc={}: {}", rc, RuntimeError()));
        return false;
    }

    if (_warnFloatLdr)
    {
        _warnFloatLdr = false;
        const auto f = color->GetDesc().Format;
        if (f == DXGI_FORMAT_R16G16B16A16_FLOAT || f == DXGI_FORMAT_R11G11B10_FLOAT || f == DXGI_FORMAT_R32G32B32A32_FLOAT)
            LOG_WARN("OpenSR: the colour is floating point but the game says LDR; set [InitFlags] HDR=true if the image "
                     "looks dull");
    }

    if (_frameCount == 0)
        LOG_INFO("OpenSR: first frame {}x{} -> {}x{}, colour {} depth {} motion {} output {} exposure {}, pre-exposure "
                 "{:.3f}, MV scale {:.1f} x {:.1f}",
                 frame.render_width, frame.render_height, TargetWidth(), TargetHeight(), (int) color->GetDesc().Format,
                 depth != nullptr ? (int) depth->GetDesc().Format : -1, (int) motion->GetDesc().Format, (int) output->GetDesc().Format,
                 exposure != nullptr ? (int) exposure->GetDesc().Format : -1, frame.pre_exposure, frame.mv_scale_x,
                 frame.mv_scale_y);

    _consecutiveInvalidRects = 0;
    _resetAfterGap = false;
    _hasColor = true;
    _hasDepth = depth != nullptr;
    _hasMV = true;
    _hasOutput = true;
    _hasExposure = exposure != nullptr;
    _frameCount++;
    return true;
}
