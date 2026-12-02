#include "pch.h"
#include <upscalers/opensr/OpenSrFeature_Dx12.h>
#include <dlssnr/amd/AmdBridge.h>
#include "Util.h"
#include "Config.h"

#include "NVNGX_DLSS.h"
#include "NVNGX_Parameter.h"
#include "proxies/NVNGX_Proxy.h"
#include "dlssnr/DlssNr.h"
#include "dlssnr/DlssNr_ExposureScan.h"
#include <upscalers/dlss/DLSSFeature_Dx12.h>
#include <shaders/output_scaling/OS_Dx12.h>
#include <proxies/FfxApi_Proxy.h>

#include <upscalers/FeatureProvider_Dx12.h>
#include "upscalers/dlss/DLSSFeature_Dx12.h"
#include "upscalers/dlssd/DLSSDFeature.h"

#include <framegen/nvngx/Nvngx_FG.h>
#include <framegen/dlssg/DanielOptionsCache.h>
#include "FG/FSR3_Dx12_FG.h"
#include "FG/Upscaler_Inputs_Dx12.h"
#include "FG/XeFG_Inputs_Dx12.h"

#include <imgui/ImGuiNotify.hpp>

#include <hooks/D3D12_Hooks.h>

#include <dxgi1_4.h>
#include <shared_mutex>
#include <mutex>
#include "detours/detours.h"
#include <ankerl/unordered_dense.h>
#include <misc/IdentifyGpu.h>

static ankerl::unordered_dense::map<unsigned int, ContextData<IFeature_Dx12>> Dx12Contexts;
// Numeric IDs are provider-private. Local SR and a distinct FG proxy can have the same ID.
enum class Dx12HandleOwner { PendingLocal, Local, Native, FrameGeneration };
class Dx12HandleCall;
struct Dx12HandleRecord
{
    Dx12HandleOwner owner;
    NVSDK_NGX_Feature feature;
    uint32_t id;
    const Dx12HandleCall* activeCall = nullptr;
};
static std::unordered_map<const NVSDK_NGX_Handle*, Dx12HandleRecord> HandleToFeature;
static std::mutex handleRegistryMutex;

static void RegisterDx12Handle(const NVSDK_NGX_Handle* handle, NVSDK_NGX_Feature feature, Dx12HandleOwner owner)
{
    std::scoped_lock lock(handleRegistryMutex);
    HandleToFeature.insert_or_assign(handle, Dx12HandleRecord {owner, feature, handle->Id});
}

// Only the registry is locked. Provider callbacks and checked FG retirement can reenter on another handle.
class Dx12HandleCall
{
    const NVSDK_NGX_Handle* handle;
    bool released = false;

  public:
    Dx12HandleRecord record {};
    NVSDK_NGX_Result result = NVSDK_NGX_Result_FAIL_InvalidParameter;
    bool fgCreated = false;

    explicit Dx12HandleCall(const NVSDK_NGX_Handle* key, bool checkFrameGeneration = false) : handle(key)
    {
        std::scoped_lock lock(handleRegistryMutex);
        const auto it = HandleToFeature.find(key);
        if (it == HandleToFeature.end() || it->second.owner == Dx12HandleOwner::PendingLocal)
            return;
        if (it->second.activeCall)
        {
            result = NVSDK_NGX_Result_FAIL_Denied;
            return;
        }
        record = it->second;
        it->second.activeCall = this;
        result = NVSDK_NGX_Result_Success;
        if (checkFrameGeneration)
            fgCreated = std::any_of(HandleToFeature.begin(), HandleToFeature.end(), [](const auto& entry) {
                return entry.second.feature == NVSDK_NGX_Feature_FrameGeneration;
            });
    }

    Dx12HandleCall(const Dx12HandleCall&) = delete;
    Dx12HandleCall& operator=(const Dx12HandleCall&) = delete;

    void MarkReleased(NVSDK_NGX_Result value) { released = value == NVSDK_NGX_Result_Success; }

    ~Dx12HandleCall()
    {
        if (result != NVSDK_NGX_Result_Success)
            return;
        std::scoped_lock lock(handleRegistryMutex);
        const auto it = HandleToFeature.find(handle);
        // A provider can reuse its freed address for a new creation before Release returns.
        if (it != HandleToFeature.end() && it->second.activeCall == this)
        {
            if (released)
                HandleToFeature.erase(it);
            else
                it->second.activeCall = nullptr;
        }
    }
};

static ID3D12Device* D3D12Device = nullptr;
static int evalCounter = 0;
static bool shutdown = false;
static bool _skipInit = false;
static wchar_t const** paths;

class ScopedInitDx12
{
  private:
    bool previousState;

  public:
    ScopedInitDx12()
    {
        previousState = _skipInit;
        _skipInit = true;
    }

    ~ScopedInitDx12() { _skipInit = previousState; }
};

static void UpdateInitPaths(NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    State::Instance().NVNGX_FeatureInfo_Paths.clear();

    if (InFeatureInfo != nullptr)
    {
        auto exePath = Util::ExePath().remove_filename();

        std::optional<std::filesystem::path> nvngxDlssPath = std::nullopt;
        std::optional<std::filesystem::path> nvngxDlssDPath = std::nullopt;
        std::optional<std::filesystem::path> nvngxDlssGPath = std::nullopt;

        // Check DLSS path
        if (State::Instance().NVNGX_DLSS_Path.has_value())
        {
            nvngxDlssPath = std::filesystem::path(State::Instance().NVNGX_DLSS_Path.value());
        }
        else
        {
            auto path = Util::FindFilePath(exePath, "nvngx_dlss.dll");

            if (path.has_value())
                nvngxDlssPath = path.value();
        }

        // Check DLSS-D path
        if (State::Instance().NVNGX_DLSSD_Path.has_value())
        {
            nvngxDlssDPath = std::filesystem::path(State::Instance().NVNGX_DLSSD_Path.value());
        }
        else
        {
            auto path = Util::FindFilePath(exePath, "nvngx_dlssd.dll");

            if (path.has_value())
                nvngxDlssDPath = path.value();
        }

        // Check DLSS-G path
        if (State::Instance().NVNGX_DLSSG_Path.has_value())
        {
            nvngxDlssGPath = std::filesystem::path(State::Instance().NVNGX_DLSSG_Path.value());
        }
        else
        {
            auto path = Util::FindFilePath(exePath, "nvngx_dlssg.dll");

            if (path.has_value())
                nvngxDlssGPath = path.value();
        }

        // Override locations
        if (Config::Instance()->DLSSFeaturePath.has_value())
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(Config::Instance()->DLSSFeaturePath.value());

        // If DLSS path is overriden
        if (Config::Instance()->NVNGX_DLSS_Library.has_value() && nvngxDlssPath.has_value())
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(nvngxDlssPath.value().parent_path().wstring());

        // OptiDll Path
        State::Instance().NVNGX_FeatureInfo_Paths.push_back(Config::Instance()->MainDllPath.value());

        // Original paths from NVNGX
        for (size_t i = 0; i < InFeatureInfo->PathListInfo.Length; i++)
        {
            const wchar_t* path = InFeatureInfo->PathListInfo.Path[i];
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(std::wstring(path));
        }

        // Exe path
        State::Instance().NVNGX_FeatureInfo_Paths.push_back(exePath.wstring());

        // If DLSS path is not overriden
        if (!Config::Instance()->NVNGX_DLSS_Library.has_value() && nvngxDlssPath.has_value())
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(nvngxDlssPath.value().parent_path().wstring());

        // Add found locations
        if (nvngxDlssDPath.has_value())
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(nvngxDlssDPath.value().parent_path().wstring());

        if (nvngxDlssGPath.has_value())
            State::Instance().NVNGX_FeatureInfo_Paths.push_back(nvngxDlssGPath.value().parent_path().wstring());

        // Build pointer array
        paths = new const wchar_t*[State::Instance().NVNGX_FeatureInfo_Paths.size()];
        for (size_t i = 0; i < State::Instance().NVNGX_FeatureInfo_Paths.size(); ++i)
        {
            paths[i] = State::Instance().NVNGX_FeatureInfo_Paths[i].c_str();
            LOG_DEBUG("Feature Path [{}]: {}", i, wstring_to_string(State::Instance().NVNGX_FeatureInfo_Paths[i]));
        }

        InFeatureInfo->PathListInfo.Path = paths;
        InFeatureInfo->PathListInfo.Length = (int) State::Instance().NVNGX_FeatureInfo_Paths.size();
    }
}

#pragma region DLSS Init Calls

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Init_Ext(unsigned long long InApplicationId,
                                                        const wchar_t* InApplicationDataPath, ID3D12Device* InDevice,
                                                        NVSDK_NGX_Version InSDKVersion,
                                                        const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    LOG_FUNC();

    NVSDK_NGX_FeatureCommonInfo localFeatureInfo = {};

    if (InFeatureInfo != nullptr)
        std::memcpy(&localFeatureInfo, InFeatureInfo, sizeof(NVSDK_NGX_FeatureCommonInfo));

    if (!_skipInit)
        UpdateInitPaths(&localFeatureInfo);

    State::Instance().NVNGX_ApplicationId = InApplicationId;
    State::Instance().NVNGX_ApplicationDataPath = std::wstring(InApplicationDataPath);
    State::Instance().NVNGX_Version = InSDKVersion;
    State::Instance().NVNGX_FeatureInfo = &localFeatureInfo;
    State::Instance().NVNGX_Version = InSDKVersion;

    if (Config::Instance()->DLSSEnabled.value_or_default() && !_skipInit)
    {
        if (Config::Instance()->UseGenericAppIdWithDlss.value_or_default())
            InApplicationId = app_id_override;

        if (NVNGXProxy::NVNGXModule() == nullptr)
            NVNGXProxy::InitNVNGX();

        if (NVNGXProxy::NVNGXModule() != nullptr && NVNGXProxy::D3D12_Init_Ext() != nullptr)
        {
            LOG_INFO("calling NVNGXProxy::D3D12_Init_Ext");

            auto result = NVNGXProxy::D3D12_Init_Ext()(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion,
                                                       &localFeatureInfo);
            LOG_INFO("calling NVNGXProxy::D3D12_Init_Ext result: {0:X}", (UINT) result);

            if (result == NVSDK_NGX_Result_Success)
                NVNGXProxy::SetDx12Inited(true);
        }
        else
        {
            LOG_WARN("NVNGXProxy::NVNGXModule or NVNGXProxy::D3D12_Init_Ext is nullptr!");
        }
    }

    if (InFeatureInfo != nullptr && InSDKVersion > 0x0000013)
        State::Instance().NVNGX_Logger = InFeatureInfo->LoggingInfo;

    if (State::Instance().nvngxDx12Inited && InDevice == D3D12Device)
    {
        // The general SR core may already be initialized while the selected
        // Daniel host is still starting. Its independent session must see an
        // explicit retry, with this call's still-valid argument lifetimes.
        if (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
            Nvngx_FG::D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);
        LOG_WARN("NVNGX already inited");
        return NVSDK_NGX_Result_Success;
    }

    if (State::Instance().activeFgNvngx != FGNvngxReplacement::None)
    {
        Nvngx_FG::D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);
    }

    LOG_INFO("AppId: {0}", InApplicationId);
    LOG_INFO("SDK: {0:x}", (unsigned int) InSDKVersion);
    LOG_INFO(L"InApplicationDataPath {0}", std::wstring(InApplicationDataPath));

    D3D12Device = InDevice;
    State::Instance().currentD3D12Device = InDevice;
    D3D12Hooks::HookDevice(InDevice);

    State::Instance().nvngxDx12Inited = true;

    UpscalerInputsDx12::Init(InDevice);

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Init(unsigned long long InApplicationId,
                                                    const wchar_t* InApplicationDataPath, ID3D12Device* InDevice,
                                                    const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo,
                                                    NVSDK_NGX_Version InSDKVersion)
{
    LOG_FUNC();

    NVSDK_NGX_FeatureCommonInfo localFeatureInfo = {};

    if (InFeatureInfo != nullptr)
        std::memcpy(&localFeatureInfo, InFeatureInfo, sizeof(NVSDK_NGX_FeatureCommonInfo));

    if (!_skipInit)
        UpdateInitPaths(&localFeatureInfo);

    if (Config::Instance()->DLSSEnabled.value_or_default() && !_skipInit)
    {
        if (Config::Instance()->UseGenericAppIdWithDlss.value_or_default())
            InApplicationId = app_id_override;

        if (NVNGXProxy::NVNGXModule() == nullptr)
            NVNGXProxy::InitNVNGX();

        if (NVNGXProxy::NVNGXModule() != nullptr && NVNGXProxy::D3D12_Init() != nullptr)
        {
            LOG_INFO("calling NVNGXProxy::D3D12_Init");

            auto result = NVNGXProxy::D3D12_Init()(InApplicationId, InApplicationDataPath, InDevice, &localFeatureInfo,
                                                   InSDKVersion);

            LOG_INFO("calling NVNGXProxy::D3D12_Init result: {0:X}", (UINT) result);

            if (result == NVSDK_NGX_Result_Success)
                NVNGXProxy::SetDx12Inited(true);
        }
    }

    if (State::Instance().nvngxDx12Inited && InDevice == D3D12Device)
    {
        if (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
            Nvngx_FG::D3D12_Init(InApplicationId, InApplicationDataPath, InDevice, &localFeatureInfo, InSDKVersion);
        LOG_WARN("NVNGX already inited");
        return NVSDK_NGX_Result_Success;
    }

    // if (State::Instance().activeFgInput == FGInput::NvngxFG)
    //{
    //     Nvngx_FG::D3D12_Init(InApplicationId, InApplicationDataPath, InDevice, InFeatureInfo, InSDKVersion);
    // }

    ScopedInitDx12 scopedInit {};
    auto result =
        NVSDK_NGX_D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);

    LOG_DEBUG("was called NVSDK_NGX_D3D12_Init_Ext");
    return result;
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Init_ProjectID(const char* InProjectId,
                                                              NVSDK_NGX_EngineType InEngineType,
                                                              const char* InEngineVersion,
                                                              const wchar_t* InApplicationDataPath,
                                                              ID3D12Device* InDevice, NVSDK_NGX_Version InSDKVersion,
                                                              const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    LOG_FUNC();

    NVSDK_NGX_FeatureCommonInfo localFeatureInfo = {};

    if (InFeatureInfo != nullptr)
        std::memcpy(&localFeatureInfo, InFeatureInfo, sizeof(NVSDK_NGX_FeatureCommonInfo));

    if (!_skipInit)
        UpdateInitPaths(&localFeatureInfo);

    if (Config::Instance()->DLSSEnabled.value_or_default() && !_skipInit)
    {
        if (Config::Instance()->UseGenericAppIdWithDlss.value_or_default())
            InProjectId = project_id_override;

        if (NVNGXProxy::NVNGXModule() == nullptr)
            NVNGXProxy::InitNVNGX();

        if (NVNGXProxy::NVNGXModule() != nullptr && NVNGXProxy::D3D12_Init_ProjectID() != nullptr)
        {
            LOG_INFO("calling NVNGXProxy::D3D12_Init_ProjectID");

            auto result =
                NVNGXProxy::D3D12_Init_ProjectID()(InProjectId, InEngineType, InEngineVersion, InApplicationDataPath,
                                                   InDevice, InSDKVersion, &localFeatureInfo);

            LOG_INFO("calling NVNGXProxy::D3D12_Init_ProjectID result: {0:X}", (UINT) result);

            if (result == NVSDK_NGX_Result_Success)
                NVNGXProxy::SetDx12Inited(true);
        }
    }

    LOG_INFO("InProjectId: {0}", InProjectId);
    LOG_INFO("InEngineType: {0}", (int) InEngineType);
    LOG_INFO("InEngineVersion: {0}", InEngineVersion);

    State::Instance().NVNGX_ProjectId = std::string(InProjectId);
    State::Instance().NVNGX_Engine = InEngineType;
    State::Instance().NVNGX_EngineVersion = std::string(InEngineVersion);

    if (State::Instance().nvngxDx12Inited && InDevice == D3D12Device)
    {
        if (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
            Nvngx_FG::D3D12_Init_Ext(0x1337, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);
        LOG_WARN("NVNGX already inited");
        return NVSDK_NGX_Result_Success;
    }

    ScopedInitDx12 scopedInit {};
    auto result = NVSDK_NGX_D3D12_Init_Ext(0x1337, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);
    return result;
}

// Not sure about this one, original nvngx does not export this method
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Init_with_ProjectID(
    const char* InProjectId, NVSDK_NGX_EngineType InEngineType, const char* InEngineVersion,
    const wchar_t* InApplicationDataPath, ID3D12Device* InDevice, const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo,
    NVSDK_NGX_Version InSDKVersion)
{
    LOG_FUNC();

    LOG_INFO("InProjectId: {0}", InProjectId);
    LOG_INFO("InEngineType: {0}", (int) InEngineType);
    LOG_INFO("InEngineVersion: {0}", InEngineVersion);

    State::Instance().NVNGX_ProjectId = std::string(InProjectId);
    State::Instance().NVNGX_Engine = InEngineType;
    State::Instance().NVNGX_EngineVersion = std::string(InEngineVersion);

    if (State::Instance().nvngxDx12Inited)
    {
        if (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
        {
            // Use this explicit call's live Info, never the earlier Init's
            // stack-backed State::NVNGX_FeatureInfo. Daniel owns deferred copies.
            NVSDK_NGX_FeatureCommonInfo localFeatureInfo = {};
            if (InFeatureInfo)
                std::memcpy(&localFeatureInfo, InFeatureInfo, sizeof(localFeatureInfo));
            Nvngx_FG::D3D12_Init_Ext(0x1337, InApplicationDataPath, InDevice, InSDKVersion, &localFeatureInfo);
        }
        LOG_WARN("NVNGX already inited");
        return NVSDK_NGX_Result_Success;
    }

    auto result = NVSDK_NGX_D3D12_Init_Ext(0x1337, InApplicationDataPath, InDevice, InSDKVersion, InFeatureInfo);

    return result;
}

#pragma endregion

#pragma region DLSS Shutdown Calls

static NVSDK_NGX_Result PrepareDanielDx12Shutdown(ID3D12Device* device, bool typed)
{
    const void* session = nullptr;
    const auto admission = Nvngx_FG::D3D12_ValidateDanielShutdown(device, &session);
    if (admission != NVSDK_NGX_Result_Success) return admission;

    auto* fg = State::Instance().activeFgInput == FGInput::Upscaler ? State::Instance().currentFG : nullptr;
    const bool cacheable = session && (!fg || State::Instance().activeFgOutput == FGOutput::DLSSG);
    const bool exiting = State::Instance().isShuttingDown;
    // Daniel's native session is process-long and terminal after shutdown. Cache
    // only our successful local+native transaction for this exact source and
    // unchanged lifecycle epoch. Destruction/recreation and option/context
    // mutations invalidate it, including reuse of the same source address.
    static std::mutex receiptMutex;
    static const void* completedSession = nullptr;
    static const void* completedSource = nullptr;
    static std::optional<std::uint64_t> completedEpoch;
    static bool completedExit = false;
    {
        std::lock_guard lock(receiptMutex);
        if (cacheable && !State::Instance().nvngxDx12Inited && !D3D12Device && !State::Instance().currentFeature &&
            completedSession == session && completedSource == fg && completedExit == exiting && completedEpoch &&
            DlssgOptions::MutationClock::IsCurrent(*completedEpoch))
            return NVSDK_NGX_Result_Success;
    }

    if (fg)
    {
        const bool retired = exiting ? fg->Shutdown() : fg->TryDestroyFGContext();
        if (!retired) return NVSDK_NGX_Result_FAIL_Denied;
    }
    const auto cleanupEpoch = DlssgOptions::MutationClock::Snapshot();

    // Validation is not a reservation: the provider rechecks device/live handles
    // under its lock. A late refusal leaves SR state intact; do not re-enable FG.
    // An accepted off setter is not itself proof of next-Present/GPU completion.
    const auto result = typed ? Nvngx_FG::D3D12_Shutdown1(device) : Nvngx_FG::D3D12_Shutdown();
    if (result == NVSDK_NGX_Result_Success && cacheable && cleanupEpoch &&
        DlssgOptions::MutationClock::IsCurrent(*cleanupEpoch))
    {
        std::lock_guard lock(receiptMutex);
        completedSession = session;
        completedSource = fg;
        completedEpoch = cleanupEpoch;
        completedExit = exiting;
    }
    return result;
}

static NVSDK_NGX_Result ShutdownDx12Common(bool providerAlreadyStopped)
{
    // Preserve SR globals until Daniel admission and checked local cleanup both
    // succeed. Other providers retain their existing shutdown order.
    if (!providerAlreadyStopped && State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
    {
        const auto result = PrepareDanielDx12Shutdown(nullptr, false);
        if (result != NVSDK_NGX_Result_Success) return result;
        providerAlreadyStopped = true;
    }
    shutdown = true;
    State::Instance().nvngxDx12Inited = false;

    D3D12Device = nullptr;

    if (const auto feature = State::Instance().currentFeature)
    {
        const bool usesDx12Dlss = feature->GetUpscalerType() == Upscaler::DLSS && feature->Api() == API::DX12;

        if (usesDx12Dlss)
        {
            const auto dlssFeature = dynamic_cast<DLSSFeatureDx12*>(feature);
            dlssFeature->Shutdown(D3D12Device);
        }
    }

    State::Instance().currentFeature = nullptr;

    // Unhooking and cleaning stuff causing issues during shutdown.
    // Disabled for now to check if it cause any issues
    // UnhookAll();

    // Added `&& !State::Instance().isShuttingDown` hack for crash on exit
    if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::IsDx12Inited() &&
        NVNGXProxy::D3D12_Shutdown() != nullptr && !State::Instance().isShuttingDown)
    {
        auto result = NVNGXProxy::D3D12_Shutdown()();
        NVNGXProxy::SetDx12Inited(false);
    }

    // Unhooking and cleaning stuff causing issues during shutdown.
    // Disabled for now to check if it cause any issues
    // HooksDx::UnHook();

    // Disabled to prevent crash
    if (State::Instance().currentFG != nullptr && State::Instance().activeFgInput == FGInput::Upscaler)
    {
        // Daniel already accepted local cleanup before its provider stopped.
        if (!providerAlreadyStopped)
        {
            if (State::Instance().isShuttingDown)
                State::Instance().currentFG->Shutdown();
            else
                State::Instance().currentFG->DestroyFGContext();
        }

        State::Instance().clearCapturedHudlesses = true;
    }

    shutdown = false;

    if (!providerAlreadyStopped && State::Instance().activeFgNvngx != FGNvngxReplacement::None)
    {
        Nvngx_FG::D3D12_Shutdown();
    }

    State::Instance().nvngxDx12Inited = false;

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown(void)
{
    return ShutdownDx12Common(false);
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_Shutdown1(ID3D12Device* InDevice)
{
    const bool daniel = State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel;
    if (daniel)
    {
        const auto result = PrepareDanielDx12Shutdown(InDevice, true);
        if (result != NVSDK_NGX_Result_Success) return result;
    }
    shutdown = true;
    State::Instance().nvngxDx12Inited = false;

    if (!daniel && State::Instance().activeFgNvngx != FGNvngxReplacement::None)
    {
        Nvngx_FG::D3D12_Shutdown1(InDevice);
    }

    // Added `&& !State::Instance().isShuttingDown` hack for crash on exit
    if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::IsDx12Inited() &&
        NVNGXProxy::D3D12_Shutdown1() != nullptr && !State::Instance().isShuttingDown)
    {
        unsigned int remaining = 0;
        auto result = NVNGXProxy::D3D12_Shutdown1()(InDevice, &remaining);
        NVNGXProxy::SetDx12Inited(false);
    }

    // The typed Daniel shutdown has already been admitted and executed once.
    return ShutdownDx12Common(daniel);
}

#pragma endregion

#pragma region DLSS Parameter Calls

/**
 * @brief [Deprecated NGX API] Superceeded by NVSDK_NGX_AllocateParameters and NVSDK_NGX_GetCapabilityParameters.
 *
 * Retrieves a common NVSDK parameter map for providing params to the SDK. The lifetime of this
 * map is NOT managed by the application. It is expected to be managed internally by the SDK.
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_GetParameters(NVSDK_NGX_Parameter** OutParameters)
{
    LOG_FUNC();

    if (OutParameters == nullptr)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    // If DLSS is enabled and the real DLSS module is loaded, get native NGX table
    if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::NVNGXModule() != nullptr &&
        NVNGXProxy::D3D12_GetParameters() != nullptr)
    {
        LOG_INFO("Calling NVNGXProxy::D3D12_GetParameters");
        auto result = NVNGXProxy::D3D12_GetParameters()(OutParameters);
        LOG_INFO("Calling NVNGXProxy::D3D12_GetParameters result: {0:X}, ptr: {1:X}", (UINT) result,
                 (UINT64) *OutParameters);

        // Copy OptiScaler config to real NGX param table
        if (result == NVSDK_NGX_Result_Success)
        {
            InitNGXParameters(*OutParameters, API::DX12);
            SetNGXParamAllocType(*(*OutParameters), NGX_AllocTypes::NVPersistent);
            return NVSDK_NGX_Result_Success;
        }
    }

    // Get custom parameters if using custom backend
    static NVNGX_Parameters oldParams = NVNGX_Parameters(API::DX12, true);
    *OutParameters = &oldParams;
    InitNGXParameters(*OutParameters, API::DX12);

    LOG_DEBUG("Returning custom Opti parameters");

    return NVSDK_NGX_Result_Success;
}

/**
 * @brief Allocates a new NVSDK parameter map pre-populated with NGX capabilities and information about available
 * features. The output parameter map may also be used in the same ways as a parameter map allocated with
 * AllocateParameters(). The lifetime of this map is managed by the calling application with DestroyParameters().
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_GetCapabilityParameters(NVSDK_NGX_Parameter** OutParameters)
{
    LOG_FUNC();

    if (OutParameters == nullptr)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    *OutParameters = nullptr;

    // Get native DLSS params if DLSS is enabled and the module is loaded
    if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::NVNGXModule() != nullptr &&
        NVNGXProxy::IsDx12Inited() && NVNGXProxy::D3D12_GetCapabilityParameters() != nullptr)
    {
        LOG_INFO("Calling NVNGXProxy::D3D12_GetCapabilityParameters");
        auto result = NVNGXProxy::D3D12_GetCapabilityParameters()(OutParameters);
        LOG_INFO("Calling NVNGXProxy::D3D12_GetCapabilityParameters result: {0:X}, ptr: {1:X}", (UINT) result,
                 (UINT64) *OutParameters);

        if (result == NVSDK_NGX_Result_Success)
        {
            if (*OutParameters == nullptr)
                return NVSDK_NGX_Result_Fail;
            // Init external NGX table with current configuration and mark as dynamic+external
            InitNGXParameters(*OutParameters, API::DX12);
            SetNGXParamAllocType(*(*OutParameters), NGX_AllocTypes::NVDynamic);
            return NVSDK_NGX_Result_Success;
        }
    }

    // Get custom parameters if using custom backend
    auto& params = *(new NVNGX_Parameters(API::DX12, false));
    InitNGXParameters(&params, API::DX12);
    *OutParameters = &params;

    LOG_DEBUG("Returning custom Opti parameters");

    return NVSDK_NGX_Result_Success;
}

/**
 * @brief Allocates a new parameter map used to provide parameters needed by the DLSS API. The lifetime of this map
 * is managed by the calling application with DestroyParameters().
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_AllocateParameters(NVSDK_NGX_Parameter** OutParameters)
{
    LOG_FUNC();

    if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::NVNGXModule() != nullptr &&
        NVNGXProxy::D3D12_AllocateParameters() != nullptr)
    {
        LOG_INFO("Calling NVNGXProxy::D3D12_AllocateParameters");
        auto result = NVNGXProxy::D3D12_AllocateParameters()(OutParameters);
        LOG_INFO("Calling NVNGXProxy::D3D12_AllocateParameters result: {0:X}, ptr: {1:X}", (UINT) result,
                 (UINT64) *OutParameters);

        if (result == NVSDK_NGX_Result_Success)
        {
            SetNGXParamAllocType(*(*OutParameters), NGX_AllocTypes::NVDynamic);
            return result;
        }
    }

    auto* params = new NVNGX_Parameters(API::DX12, false);
    *OutParameters = params;

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter* InParameters)
{
    LOG_FUNC();

    if (InParameters == nullptr)
        return NVSDK_NGX_Result_Fail;

    InitNGXParameters(InParameters, API::DX12);

    if (State::Instance().activeFgNvngx != FGNvngxReplacement::None)
    {
        Nvngx_FG::D3D12_PopulateParameters_Impl(InParameters);
    }

    return NVSDK_NGX_Result_Success;
}

/**
 * @brief Destroys a given input parameter map created with AllocateParameters or GetCapabilityParameters.
 Must not be called on maps returned by GetParameters(). Unsupported tables will not be freed.
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_DestroyParameters(NVSDK_NGX_Parameter* InParameters)
{
    LOG_FUNC();

    if (InParameters == nullptr)
        return NVSDK_NGX_Result_Fail;

    const bool isUsingDlss = Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::NVNGXModule();
    const bool success = TryDestroyNGXParameters(InParameters, NVNGXProxy::D3D12_DestroyParameters());

    if (isUsingDlss)
        UpscalerInputsDx12::Reset();

    return success ? NVSDK_NGX_Result_Success : NVSDK_NGX_Result_Fail;
}

#pragma endregion

#pragma region DLSS Feature Calls

static Upscaler GetUpscalerBackend()
{
    Upscaler upscaler = Upscaler::XeSS; // Default

    auto primaryGpu = IdentifyGpu::getPrimaryGpu();

    // present publish and evaluate gates are written (AmdPreSr::ArmDlssNgx).
    if (NVNGXProxy::IsDx12Inited() && (primaryGpu.dlssCapable))
        upscaler = Upscaler::DLSS;

    if (primaryGpu.fsr4Support != FSR4Support::None)
        upscaler = Upscaler::FFX;

    if (Config::Instance()->Dx12Upscaler.has_value())
        upscaler = Config::Instance()->Dx12Upscaler.value();

    // FSR-RR is only ever created for Ray Reconstruction requests; fall back to the
    // regular FFX backend for ordinary upscaling requests while it is configured.
    if (upscaler == Upscaler::FSR_RR)
        upscaler = Upscaler::FFX;

    return upscaler;
}

static bool EnsureD3D12Device(ID3D12GraphicsCommandList* cmdList)
{
    if (D3D12Device)
        return true;

    LOG_DEBUG("Get D3D12 device from InCmdList!");

    if (FAILED(cmdList->GetDevice(IID_PPV_ARGS(&D3D12Device))) || !D3D12Device)
    {
        LOG_ERROR("Can't get Dx12Device from InCmdList!");
        return false;
    }

    return true;
}

static NVSDK_NGX_Result TryEvaluateOptiFeature(ID3D12GraphicsCommandList* InCmdList, uint32_t handleId,
                                               NVSDK_NGX_Parameter* InParameters,
                                               PFN_NVSDK_NGX_ProgressCallback InCallback);

static NVSDK_NGX_Result TryCreateOptiFeature(ID3D12GraphicsCommandList* InCmdList, NVSDK_NGX_Feature InFeatureID,
                                             NVSDK_NGX_Parameter* InParameters, NVSDK_NGX_Handle** OutHandle)
{
    State& state = State::Instance();
    const Config& cfg = *Config::Instance();

    state.api = DX12;

    const uint32_t handleId = IFeature::GetNextHandleId();
    LOG_INFO("Creating OptiScaler feature, HandleId: {}", handleId);

    EnsureD3D12Device(InCmdList);

    // Determine backend name
    Upscaler upscalerBackend;
    if (InFeatureID == NVSDK_NGX_Feature_SuperSampling)
    {
        upscalerBackend = GetUpscalerBackend();
        if (upscalerBackend == Upscaler::OpenSr &&
            (D3D12Device == nullptr || !OpenSr::Usable(D3D12Device->GetAdapterLuid())))
            upscalerBackend = Upscaler::FFX;
        LOG_INFO("Creating {} upscaler feature", UpscalerDisplayName(upscalerBackend));
    }
    else
    {
        DLSSDFeature::SyncCreateParams(InParameters);

        const auto primaryGpu = IdentifyGpu::getPrimaryGpu();
        const bool dlssdCapable =
            (primaryGpu.vendorId == VendorId::Nvidia) && state.NVNGX_DLSSD_Path.has_value();
        const Upscaler preferredUpscaler = GetUpscalerBackend();
        const bool preferDlssd =
            primaryGpu.vendorId == VendorId::Nvidia ||
            (dlssdCapable && (preferredUpscaler == Upscaler::DLSS || preferredUpscaler == Upscaler::DLSSD ||
                              !FfxApiProxy::IsDenoiserApiImplementedDx12()));

        if (preferDlssd)
        {
            upscalerBackend = Upscaler::DLSSD;
            LOG_INFO("Creating DLSSD (Ray Reconstruction) feature");
        }
        else
        {
            upscalerBackend = Upscaler::FSR_RR;
            LOG_INFO("Creating FSR_RR (Ray Regeneration) feature");
        }
    }

    // Root signature restoration setup
    const bool restoreCompute = cfg.RestoreComputeSignature.value_or_default();
    const bool restoreGraphics = cfg.RestoreGraphicSignature.value_or_default();
    const bool shouldRestoreSigs = restoreCompute || restoreGraphics;

    // To avoid capturing the upscaler creation
    D3D12Hooks::SetRootSignatureTracking(false);

    if (shouldRestoreSigs)
        D3D12Hooks::HookToCommandListLate(InCmdList);

    // Create context entry
    Dx12Contexts[handleId] = {};

    // Retrieve feature implementation
    if (!FeatureProvider_Dx12::GetFeature(upscalerBackend, handleId, InParameters, &Dx12Contexts[handleId].feature))
    {
        LOG_ERROR("Failed to retrieve feature implementation for '{}'", UpscalerDisplayName(upscalerBackend));

        D3D12Hooks::SetRootSignatureTracking(true);

        Dx12Contexts.erase(handleId);
        return NVSDK_NGX_Result_Fail;
    }

    // Ensure D3D12 device
    if (!EnsureD3D12Device(InCmdList))
    {
        LOG_ERROR("Failed to acquire D3D12 device");

        D3D12Hooks::SetRootSignatureTracking(true);

        // Partial cleanup � handle is allocated but context is incomplete
        Dx12Contexts.erase(handleId);
        return NVSDK_NGX_Result_Fail;
    }

    // Caller-supplied storage remains borrowed. Only this allocation belongs to the
    // context and survives an internal backend switch until a successful release.
    if (*OutHandle == nullptr)
    {
        auto& owner = Dx12Contexts.at(handleId).ownedPublicHandle;
        owner = std::make_unique<NVSDK_NGX_Handle>(NVSDK_NGX_Handle { handleId });
        *OutHandle = owner.get();
    }
    else
    {
        Dx12Contexts.at(handleId).borrowedPublicHandle = *OutHandle;
        (*OutHandle)->Id = handleId;
    }

    state.autoExposure.reset();

    IFeature_Dx12* feature = Dx12Contexts[handleId].feature.get();

    // Initialize feature
    if (feature->Init(D3D12Device, InCmdList, InParameters))
    {
        Dx12Contexts[handleId].featureKey = upscalerBackend;
        Dx12Contexts[handleId].featureID = InFeatureID;
        state.currentFeature = feature;
        evalCounter = 0;
        UpscalerInputsDx12::Reset();
    }
    else
    {
        LOG_ERROR("Feature '{}' initialization failed falling back to FSR 2.1.2", UpscalerDisplayName(upscalerBackend));
        if (upscalerBackend == Upscaler::OpenSr)
            OpenSr::Block("OpenSR başlatılamadı");
        state.newBackend = upscalerBackend == Upscaler::OpenSr ? Upscaler::FFX : Upscaler::FSR21;
        Dx12Contexts[handleId].featureKey = state.newBackend;
        Dx12Contexts[handleId].featureID = InFeatureID;
        state.changeBackend[handleId] = true;
    }

    // Restore root signatures
    if (shouldRestoreSigs)
        D3D12Hooks::RestoreRoot(InCmdList);

    D3D12Hooks::SetRootSignatureTracking(true);

    if (state.activeFgInput == FGInput::Upscaler)
        state.fgChanged = true;

    return NVSDK_NGX_Result_Success;
}

/**
 * @brief Instantiates a new feature based on the given unique feature ID and param table and
 * provides a handle used to reference the feature elsewhere in the API. Currently supports
 * various TSR and Frame Generation algorithms, including a special case for DLSS-RR passthrough.
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_CreateFeature(ID3D12GraphicsCommandList* InCmdList,
                                                             NVSDK_NGX_Feature InFeatureID,
                                                             NVSDK_NGX_Parameter* InParameters,
                                                             NVSDK_NGX_Handle** OutHandle)
{
    LOG_FUNC();

    if (!InCmdList)
    {
        LOG_ERROR("InCmdList is null");
        return NVSDK_NGX_Result_Fail;
    }

    if (!OutHandle)
    {
        LOG_ERROR("OutHandle is null");
        return NVSDK_NGX_Result_Fail;
    }

    const State& state = State::Instance();
    const Config& cfg = *Config::Instance();

    // DLSSG replacements passthrough
    if (State::Instance().activeFgNvngx != FGNvngxReplacement::None &&
        (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel || Nvngx_FG::isDx12Available()) &&
        InFeatureID == NVSDK_NGX_Feature_FrameGeneration)
    {
        LOG_INFO("Passthrough to DLSSG Replacement's CreateFeature for FrameGeneration");

        NVSDK_NGX_Result res = Nvngx_FG::D3D12_CreateFeature(InCmdList, InFeatureID, InParameters, OutHandle);

        if (res == NVSDK_NGX_Result_Success && *OutHandle)
        {
            LOG_INFO("Created modded DLSSG feature with HandleId: {}", (*OutHandle)->Id);
            RegisterDx12Handle(*OutHandle, InFeatureID, Dx12HandleOwner::FrameGeneration);
        }

        return res;
    }

    // Native DLSS passthrough (exclude SuperSampling and RayReconstruction)
    if (InFeatureID != NVSDK_NGX_Feature_SuperSampling && InFeatureID != NVSDK_NGX_Feature_RayReconstruction)
    {
        if (cfg.DLSSEnabled.value_or_default() && NVNGXProxy::InitDx12(D3D12Device) &&
            NVNGXProxy::D3D12_CreateFeature() != nullptr)
        {
            LOG_INFO("Passthrough to native NGX CreateFeature for feature {}", (int) InFeatureID);

            NVSDK_NGX_Result res = NVNGXProxy::D3D12_CreateFeature()(InCmdList, InFeatureID, InParameters, OutHandle);

            if (res == NVSDK_NGX_Result_Success && *OutHandle)
            {
                LOG_INFO("Native CreateFeature success, HandleId: {}", (*OutHandle)->Id);
                RegisterDx12Handle(*OutHandle, InFeatureID, Dx12HandleOwner::Native);
            }
            else
            {
                LOG_INFO("Native CreateFeature failed: 0x{:X}", (uint32_t) res);
            }

            return res;
        }

        LOG_WARN("Native DLSS passthrough not available for feature {}", (int) InFeatureID);
        return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
    }

    // OptiScaler internal handling (SuperSampling or RayReconstruction)
    // Reserve borrowed storage before backend callbacks can create a second context at the same address.
    // Its incoming ID need not be initialized. An internally allocated handle stays private until publication.
    auto* localHandle = *OutHandle;
    const auto* borrowed = localHandle;
    if (borrowed)
    {
        std::scoped_lock lock(handleRegistryMutex);
        const Dx12HandleRecord reservation {Dx12HandleOwner::PendingLocal, InFeatureID, 0};
        if (!HandleToFeature.try_emplace(borrowed, reservation).second)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
    }
    auto tryResult = TryCreateOptiFeature(InCmdList, InFeatureID, InParameters, &localHandle);

    if (tryResult == NVSDK_NGX_Result_Success)
    {
        RegisterDx12Handle(localHandle, InFeatureID, Dx12HandleOwner::Local);
        *OutHandle = localHandle;
    }
    else if (borrowed)
    {
        std::scoped_lock lock(handleRegistryMutex);
        const auto it = HandleToFeature.find(borrowed);
        if (it != HandleToFeature.end() && it->second.owner == Dx12HandleOwner::PendingLocal)
            HandleToFeature.erase(it);
    }

    return tryResult;
}

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_ReleaseFeature(NVSDK_NGX_Handle* InHandle)
{
    LOG_FUNC();

    if (!InHandle)
        return NVSDK_NGX_Result_Success;

    Dx12HandleCall call(InHandle);
    if (call.result != NVSDK_NGX_Result_Success)
        return call.result;

    const auto handleId = call.record.id;
    const bool providerHandle = call.record.owner == Dx12HandleOwner::FrameGeneration;
    // Do not drop exposure refs, source inputs/params, or the SR feature when
    // the checked FG cleanup refuses. The caller can retry the same handle.
    if (!providerHandle && State::Instance().currentFG != nullptr && State::Instance().activeFgInput == FGInput::Upscaler &&
        !State::Instance().currentFG->TryDestroyFGContext())
        return NVSDK_NGX_Result_FAIL_Denied;

    // Capture the actual native/GPU state before releasing the source feature.
    // Diagnostic only: do not infer that game-owned work has retired here.
    if (!shutdown)
        DlssNr::AmdBridge::TraceContextRelease(handleId, false);

    // Before any feature's resources are freed, drop the exposure scan's references to whatever it
    // captured. The scan AddRef's candidates and never released them; a Streamline/DLSS-D resource it
    // pinned would otherwise be used after its heap is freed here -- the Cyberpunk device-removal.
    // Capture is gated on NR being enabled (not the scan source), so this drops whatever was captured
    // whenever NR is on; a no-op only when NR is off.
    DlssNr::ExposureScan::ReleaseTrackedResources();

    // A provider-owned FG handle is not an SR source context. Its release can
    // occur while the SDK is applying the source's off options; do not reenter
    // that local retirement or reset the source inputs.
    if (providerHandle)
    {
        LOG_INFO("D3D12_ReleaseFeature modded DLSSG with HandleId: {0}", handleId);
        const auto result = Nvngx_FG::D3D12_ReleaseFeature(InHandle);
        call.MarkReleased(result);
        return result;
    }

    // Clean up framegen
    if (State::Instance().currentFG != nullptr && State::Instance().activeFgInput == FGInput::Upscaler)
    {
        State::Instance().fgChanged = true;
        State::Instance().clearCapturedHudlesses = true;
        UpscalerInputsDx12::Reset();
    }

    if (!shutdown)
        LOG_INFO("releasing feature with id {0}", handleId);

    if (call.record.owner == Dx12HandleOwner::Native)
    {
        if (Config::Instance()->DLSSEnabled.value_or_default() && NVNGXProxy::D3D12_ReleaseFeature() != nullptr)
        {
            if (!shutdown)
                LOG_INFO("calling D3D12_ReleaseFeature for ({0})", handleId);

            // Clean up real DLSS feature
            auto result = NVNGXProxy::D3D12_ReleaseFeature()(InHandle);
            call.MarkReleased(result);

            if (!shutdown)
                LOG_INFO("D3D12_ReleaseFeature result for ({0}): {1:X}", handleId, (UINT) result);

            return result;
        }
        else
        {
            if (!shutdown)
                LOG_INFO("D3D12_ReleaseFeature not available for ({0})", handleId);

            return NVSDK_NGX_Result_FAIL_FeatureNotFound;
        }
    }
    // Remove feature from context map
    if (auto it = Dx12Contexts.find(handleId); it != Dx12Contexts.end())
    {
        auto& entry = it->second;
        auto* createParams = entry.createParamsOwned ? entry.createParams : nullptr;

        if (auto* deviceContext = entry.feature.get())
        {
            // Clear global reference if it matches
            if (deviceContext == State::Instance().currentFeature)
                State::Instance().currentFeature = nullptr;
        }

        // Recreation can leave the feature empty while its creation table is owned.
        // Destroy any feature before releasing that table; never free the game's table.
        call.MarkReleased(NVSDK_NGX_Result_Success);
        State::Instance().changeBackend.erase(handleId);
        Dx12Contexts.erase(it);
        if (createParams != nullptr)
            TryDestroyNGXParameters(createParams, NVNGXProxy::D3D12_DestroyParameters());
        if (!shutdown)
            DlssNr::AmdBridge::TraceContextRelease(handleId, true);
    }
    else
    {
        // Fallback Error Handling
        if (!shutdown)
            LOG_ERROR("can't release feature with id {0}!", handleId);
        return NVSDK_NGX_Result_FAIL_FeatureNotFound;
    }

    return NVSDK_NGX_Result_Success;
}

/**
 * @brief Used by the client application to check for feature support.
 * @param Adapter Device the feature is for.
 * @param FeatureDiscoveryInfo Specifies the feature being queried.
 * @param OutSupported Used to indicate whether a feature is supported and its requirements.
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_GetFeatureRequirements(
    IDXGIAdapter* Adapter, const NVSDK_NGX_FeatureDiscoveryInfo* FeatureDiscoveryInfo,
    NVSDK_NGX_FeatureRequirement* OutSupported)
{
    if (!FeatureDiscoveryInfo)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;
    if (FeatureDiscoveryInfo->FeatureID == NVSDK_NGX_Feature_FrameGeneration &&
        State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel)
        return Nvngx_FG::D3D12_GetFeatureRequirements(Adapter, FeatureDiscoveryInfo, OutSupported);
    LOG_DEBUG("for ({0})", (int) FeatureDiscoveryInfo->FeatureID);

    const bool isUpscaling = FeatureDiscoveryInfo->FeatureID == NVSDK_NGX_Feature_SuperSampling;
    const bool isFG = FeatureDiscoveryInfo->FeatureID == NVSDK_NGX_Feature_FrameGeneration;
    const bool dlssgAdjacent = Nvngx_FG::isDx12Available() || State::Instance().activeFgInput == FGInput::DLSSG;

    if (isUpscaling || (isFG && dlssgAdjacent))
    {
        if (OutSupported == nullptr)
        {
            static auto tmp = NVSDK_NGX_FeatureRequirement();
            OutSupported = &tmp;
        }

        OutSupported->FeatureSupported = NVSDK_NGX_FeatureSupportResult_Supported;
        OutSupported->MinHWArchitecture = 0;

        // Some old windows 10 os version
        strcpy_s(OutSupported->MinOSVersion, "10.0.10240.16384");
        return NVSDK_NGX_Result_Success;
    }

    // FSR Ray Regen check
    if (IdentifyGpu::getPrimaryGpu().vendorId != VendorId::Nvidia &&
        FeatureDiscoveryInfo->FeatureID == NVSDK_NGX_Feature_RayReconstruction)
    {
        if (!FfxApiProxy::IsDenoiserReady())
            FfxApiProxy::InitFfxDx12();

        /* Somewhat flawed check. ffxQuery can't be used for RR to check support because
        this runs before the D3D12Device* is captured, and the newer FFX APIs require it
        to validate support. Slightly inconvenient, but actually a non-issue.

        InitNGXParameters() executes later, after the device is available, so full validation
        can be done there. All this does is allow the game to actually checks the params
        instead of failing early.
        */
        if (FfxApiProxy::IsSRReady() && FfxApiProxy::IsDenoiserReady())
        {
            LOG_DEBUG("Reporting support for DLSSD -> FSR Ray Regeneration");

            if (OutSupported == nullptr)
            {
                static auto tmp = NVSDK_NGX_FeatureRequirement();
                OutSupported = &tmp;
            }

            OutSupported->FeatureSupported = NVSDK_NGX_FeatureSupportResult_Supported;
            OutSupported->MinHWArchitecture = 0;
            strcpy_s(OutSupported->MinOSVersion, "10.0.10240.16384");
            return NVSDK_NGX_Result_Success;
        }
        else
            LOG_DEBUG("DLSSD -> FSR Ray Regeneration not supported");
    }

    if (Config::Instance()->DLSSEnabled.value_or_default() &&
        (IdentifyGpu::getPrimaryGpu().dlssCapable) &&
        NVNGXProxy::NVNGXModule() == nullptr)
    {
        NVNGXProxy::InitNVNGX();
    }

    if (Config::Instance()->DLSSEnabled.value_or_default() &&
        (IdentifyGpu::getPrimaryGpu().dlssCapable) &&
        NVNGXProxy::D3D12_GetFeatureRequirements() != nullptr)
    {
        LOG_DEBUG("D3D12_GetFeatureRequirements for ({0})", (int) FeatureDiscoveryInfo->FeatureID);
        auto result = NVNGXProxy::D3D12_GetFeatureRequirements()(Adapter, FeatureDiscoveryInfo, OutSupported);
        LOG_DEBUG("D3D12_GetFeatureRequirements result for ({0}): {1:X}", (int) FeatureDiscoveryInfo->FeatureID,
                  (UINT) result);

        return result;
    }
    else
    {
        LOG_DEBUG("D3D12_GetFeatureRequirements not available for ({0})", (int) FeatureDiscoveryInfo->FeatureID);
    }

    OutSupported->FeatureSupported = NVSDK_NGX_FeatureSupportResult_AdapterUnsupported;
    return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
}

static NVSDK_NGX_Result TryEvaluateOptiFeature(ID3D12GraphicsCommandList* InCmdList, uint32_t handleId,
                                               NVSDK_NGX_Parameter* InParameters,
                                               PFN_NVSDK_NGX_ProgressCallback InCallback)
{
    State& state = State::Instance();
    const Config& cfg = *Config::Instance();
    auto ctxIt = Dx12Contexts.find(handleId);

    if (ctxIt == Dx12Contexts.end())
    {
        LOG_WARN("No context found for handle {}", handleId);
        return NVSDK_NGX_Result_FAIL_FeatureNotFound;
    }

    ContextData<IFeature_Dx12>& ctxData = ctxIt->second;
    IFeature_Dx12* feature = ctxData.feature.get();

    if (feature == nullptr) // Prevent source api name flicker when dlssg is active
        state.setInputApiName = state.currentInputApiName;

    const auto targetApiName =
        !state.setInputApiName.has_value() ? ApiUpscalerInput::DLSS_DX12 : state.setInputApiName.value();

    if (state.currentInputApiName != targetApiName)
        state.currentInputApiName = targetApiName;

    state.setInputApiName.reset();
    evalCounter++;

    // Skip evaluation for the first N frames if configured
    if (cfg.SkipFirstFrames.has_value() && evalCounter < cfg.SkipFirstFrames.value())
        return NVSDK_NGX_Result_Success;

    // Root signature restoration setup
    const bool restoreCompute = cfg.RestoreComputeSignature.value_or_default();
    const bool restoreGraphics = cfg.RestoreGraphicSignature.value_or_default();
    const bool shouldRestoreSigs = restoreCompute || restoreGraphics;

    if (shouldRestoreSigs)
    {
        D3D12Hooks::HookToCommandListLate(InCmdList);

        if (!D3D12Hooks::CanRestoreRootSignature(InCmdList))
        {
            LOG_DEBUG("Skipping upscaling because can't restore root signature");
            return NVSDK_NGX_Result_Success;
        }
    }

    if (InCallback)
        LOG_INFO("Progress callback provided but unused in synchronous OptiScaler path");

    // Resolution change detection (only for upscalers that may require recreation)
    if (feature != nullptr)
    {
        const bool isFFX =
            feature->GetUpscalerType() == Upscaler::FFX || feature->GetUpscalerType() == Upscaler::FFX_on12;
        const bool isFSR31OrLater = isFFX && feature->Version() >= feature_version { 3, 1, 0 };

        // FSR 3.1 supports upscaleSize that doesn't need reinit to change output resolution
        if (!isFSR31OrLater && feature->UpdateOutputResolution(InParameters))
            state.changeBackend[handleId] = true;
    }

    // To avoid capturing potential upscaler change (creation) and then upscaling itself
    D3D12Hooks::SetRootSignatureTracking(false);

    // Backend change or recreation requested
    if (state.changeBackend[handleId])
    {
        UpscalerInputsDx12::Reset();

        auto successfulPhase = FeatureProvider_Dx12::ChangeFeature(state.newBackend, D3D12Device, InCmdList, handleId,
                                                                   InParameters, &ctxData);
        feature = ctxData.feature.get();

        evalCounter = 0;

        if (ctxData.changeBackendCounter != 0 || !successfulPhase)
        {
            D3D12Hooks::SetRootSignatureTracking(true);
            return NVSDK_NGX_Result_Success;
        }
    }

    // Fallback to FSR 2.1.2 if feature failed to initialize and user didn't explicitly request it
    if (!feature->IsInited() && cfg.Dx12Upscaler.value_or_default() != Upscaler::FSR21)
    {
        LOG_WARN("Feature '{}' failed to initialize. Falling back to FSR 2.1.2", feature->Name());
        ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "Falling back to FSR 2.1.2" });

        state.newBackend = Upscaler::FSR21;
        state.changeBackend[handleId] = true;

        D3D12Hooks::SetRootSignatureTracking(true);

        return NVSDK_NGX_Result_Success;
    }

    state.currentFeature = feature;

    // Prepare upscaling inputs
    UpscalerInputsDx12::UpscaleStart(InCmdList, InParameters, feature);
    FSR3FG::SetUpscalerInputs(InCmdList, InParameters, feature);
    XeFGInputs::SetUpscalerInputs(InCmdList, InParameters, feature);

    // Evaluate the feature
    bool evalSuccess = false;
    {
        ScopedSkipHeapCapture skip {};
        const auto ngxFeature = ctxData.featureID;
        const bool requestNrPlacement = ngxFeature == NVSDK_NGX_Feature_SuperSampling ||
                                        ngxFeature == NVSDK_NGX_Feature_RayReconstruction;
        evalSuccess = feature->EvaluateWithNrPlacement(InCmdList, InParameters, requestNrPlacement);

        // Resource tracking
        UpscalerInputsDx12::UpscaleEnd(InCmdList, InParameters, feature);
    }

    if (!evalSuccess)
    {
        // A feature that asked to be rebuilt from inside its own evaluate declined this one frame on
        // purpose and returns on the next: a preset change can land the render size past the
        // allocation ceiling the context was created with, and releasing those resources mid-frame
        // would pull them out from under command lists already submitted. The player sees the preset
        // apply normally, so reporting it as a failure only says the upscaler broke when it did not.
        if (state.changeBackend[handleId])
        {
            LOG_INFO("Feature '{}' declined this frame and asked to be rebuilt", feature->Name());
        }
        else
        {
            LOG_ERROR("Feature evaluation failed for '{}'", feature->Name());
            ImGui::InsertNotification({ ImGuiToastType::Error, 10000, "Upscaler failed to run!" });
        }
    }

    // Restore root signatures
    if (shouldRestoreSigs)
        D3D12Hooks::RestoreRoot(InCmdList);

    D3D12Hooks::SetRootSignatureTracking(true);

    return evalSuccess ? NVSDK_NGX_Result_Success : NVSDK_NGX_Result_Fail;
}

/**
 * @brief Per-frame feature execution. Runs a feature (upscaler, framegen, etc.) on a given command list using a
 * preexisting feature instance referenced by a unique handle.
 */
NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_EvaluateFeature(ID3D12GraphicsCommandList* InCmdList,
                                                               const NVSDK_NGX_Handle* InFeatureHandle,
                                                               NVSDK_NGX_Parameter* InParameters,
                                                               PFN_NVSDK_NGX_ProgressCallback InCallback)
{
    if (!InFeatureHandle)
    {
        LOG_DEBUG("InFeatureHandle is null");
        return NVSDK_NGX_Result_FAIL_FeatureNotFound;
    }

    if (InCmdList == nullptr || InParameters == nullptr)
    {
        LOG_ERROR("Command list or parameter table is null");
        State::Instance().dlssgDetectedInterpolationCount = 0;
        ReflexHooks::setDlssgFrameCount(0);
        return NVSDK_NGX_Result_Fail;
    }

    Dx12HandleCall call(InFeatureHandle, true);
    if (call.result != NVSDK_NGX_Result_Success)
        return call.result;

    const auto handleId = call.record.id;
    LOG_DEBUG("EvaluateFeature - Handle: {}, CmdList: {:p}", handleId, (void*) InCmdList);

    const Config& cfg = *Config::Instance();
    const auto feature = call.record.feature;
    static size_t evalWithoutFG = 0;
    static std::optional<float> lastDlssgCameraNear {};
    static std::optional<float> lastDlssgCameraFar {};

    if (feature == NVSDK_NGX_Feature_FrameGeneration)
    {
        evalWithoutFG = 0;

        // Older DLSSG inputs omit this optional parameter (one generated frame).
        int frameCount = 1;
        if (InParameters->Get("DLSSG.MultiFrameCount", &frameCount) != NVSDK_NGX_Result_Success)
            frameCount = 1;
        frameCount = std::clamp(frameCount, 0, 255);
        State::Instance().dlssgDetectedInterpolationCount = frameCount;
        ReflexHooks::setDlssgFrameCount(frameCount);

        float dlssgCameraNear = 0.0f;
        float dlssgCameraFar = 0.0f;

        if (InParameters->Get("DLSSG.CameraNear", &dlssgCameraNear) == NVSDK_NGX_Result_Success)
            lastDlssgCameraNear = dlssgCameraNear;

        if (InParameters->Get("DLSSG.CameraFar", &dlssgCameraFar) == NVSDK_NGX_Result_Success)
            lastDlssgCameraFar = dlssgCameraFar;
    }
    else if (call.fgCreated)
    {
        evalWithoutFG++;

        if (evalWithoutFG == 6)
        {
            // Report FG as disabled
            State::Instance().dlssgDetectedInterpolationCount = 0;
            ReflexHooks::setDlssgFrameCount(0);
        }
    }

    // Native DLSS passthrough
    if (call.record.owner == Dx12HandleOwner::Native)
    {
        if (cfg.DLSSEnabled.value_or_default() && NVNGXProxy::D3D12_EvaluateFeature() != nullptr)
        {
            LOG_DEBUG("Passthrough to native DLSS EvaluateFeature for handle {}", handleId);

            // Pre-SR placement runs on the render-resolution colour of Super Resolution and of Ray Reconstruction.
            if (feature == NVSDK_NGX_Feature_SuperSampling || feature == NVSDK_NGX_Feature_RayReconstruction)
                DlssNr::EvaluateBeforeUpscale(InCmdList, InParameters);

            NVSDK_NGX_Result result =
                NVNGXProxy::D3D12_EvaluateFeature()(InCmdList, InFeatureHandle, InParameters, InCallback);
            DlssNr::AmdBridge::Restore(InParameters);
            LOG_DEBUG("Native DLSS EvaluateFeature result: 0x{:X}", (uint32_t) result);

            // Generic post-upscale remains inactive in EvaluateAtSeam.
            if (result == NVSDK_NGX_Result_Success && feature != NVSDK_NGX_Feature_FrameGeneration)
                DlssNr::EvaluateAfterUpscale(InCmdList, InParameters, nullptr,
                                             feature == NVSDK_NGX_Feature_RayReconstruction);

            return result;
        }

        LOG_DEBUG("Native DLSS EvaluateFeature not available for handle {}", handleId);
        return NVSDK_NGX_Result_FAIL_FeatureNotFound;
    }

    // DLSSG replacements passthrough
    if (call.record.owner == Dx12HandleOwner::FrameGeneration)
    {
        LOG_DEBUG("Passthrough to DLSSG Replacement's EvaluateFeature for handle {}", handleId);
        const auto result = Nvngx_FG::D3D12_EvaluateFeature(InCmdList, InFeatureHandle, InParameters, InCallback);
        if (result != NVSDK_NGX_Result_Success)
        {
            State::Instance().dlssgDetectedInterpolationCount = 0;
            ReflexHooks::setDlssgFrameCount(0);
        }
        return result;
    }

    if (lastDlssgCameraNear.has_value())
        InParameters->Set("DLSSG.CameraNear", lastDlssgCameraNear.value());

    if (lastDlssgCameraFar.has_value())
        InParameters->Set("DLSSG.CameraFar", lastDlssgCameraFar.value());

    // The actual Opti feature chooses once after its per-frame pipeline Setup.
    // Native SS/RR requests placement; FSR-RR retains the composed seam.
    const NVSDK_NGX_Result optiResult = TryEvaluateOptiFeature(InCmdList, handleId, InParameters, InCallback);

    DlssNr::AmdBridge::Restore(InParameters);

    // Generic post-upscale remains inactive; placement was decided inside the feature.
    if (optiResult == NVSDK_NGX_Result_Success && feature != NVSDK_NGX_Feature_FrameGeneration)
        DlssNr::EvaluateAfterUpscale(InCmdList, InParameters, nullptr, feature == NVSDK_NGX_Feature_RayReconstruction);

    return optiResult;
}

#pragma endregion

#pragma region DLSS Buffer Size Call

NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_GetScratchBufferSize(NVSDK_NGX_Feature InFeatureId,
                                                                    const NVSDK_NGX_Parameter* InParameters,
                                                                    size_t* OutSizeInBytes)
{
    if (OutSizeInBytes == nullptr)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    if (State::Instance().activeFgNvngx != FGNvngxReplacement::None && InFeatureId == NVSDK_NGX_Feature_FrameGeneration)
    {
        return Nvngx_FG::D3D12_GetScratchBufferSize(InFeatureId, InParameters, OutSizeInBytes);
    }

    LOG_WARN("-> 52428800");
    *OutSizeInBytes = 52428800;
    return NVSDK_NGX_Result_Success;
}

#pragma endregion
