#include "pch.h"
#include "Nvngx_Daniel.h"
#include "Nvngx_FG.h"
#include "DanielRuntime.h"
#include "DanielRuntimeGpu.h"
#include "DanielFgCapabilityPolicy.h"
#include "DanielEvaluationHealth.h"

namespace
{
void ReportDanielResult(const char* operation, NVSDK_NGX_Result result)
{
    LOG_INFO("Daniel MFG {}: 0x{:08X}", operation, static_cast<unsigned>(result));
    if (result != NVSDK_NGX_Result_Success)
        DanielRuntime::SetProviderStatus(std::format("{} başarısız (0x{:08X}); başka motora geçilmedi",
                                                   operation, static_cast<unsigned>(result)));
}
}
bool Nvngx_Daniel::PrepareSession()
{
    if (session_) return true;
    // Capability/frame boundaries may complete a retained explicit Init, but
    // they only observe runtime readiness: no load, wait, or per-frame retry.
    if (!DanielRuntime::FgReady()) return false;
    DanielNgxBridge::Functions functions;
#define DANIEL_EXPORT(member, name) functions.member = reinterpret_cast<decltype(functions.member)>(DanielRuntime::GetExport(name))
    DANIEL_EXPORT(init, "NVSDK_NGX_D3D12_Init");
    DANIEL_EXPORT(getCapabilityParameters, "NVSDK_NGX_D3D12_GetCapabilityParameters");
    DANIEL_EXPORT(destroyParameters, "NVSDK_NGX_D3D12_DestroyParameters");
    DANIEL_EXPORT(getI, "NVSDK_NGX_Parameter_GetI");
    DANIEL_EXPORT(getVoidPointer, "NVSDK_NGX_Parameter_GetVoidPointer");
    DANIEL_EXPORT(getScratchBufferSize, "NVSDK_NGX_D3D12_GetScratchBufferSize");
    DANIEL_EXPORT(createFeature, "NVSDK_NGX_D3D12_CreateFeature");
    DANIEL_EXPORT(evaluateFeature, "NVSDK_NGX_D3D12_EvaluateFeature");
    DANIEL_EXPORT(releaseFeature, "NVSDK_NGX_D3D12_ReleaseFeature");
    DANIEL_EXPORT(shutdown1, "NVSDK_NGX_D3D12_Shutdown1");
#undef DANIEL_EXPORT
    requirements_ = reinterpret_cast<decltype(requirements_)>(
        DanielRuntime::GetExport("NVSDK_NGX_D3D12_GetFeatureRequirements"));
    session_ = std::make_unique<DanielProviderSession>(functions);
    return true;
}
bool Nvngx_Daniel::isDx12Available() { return DanielRuntime::IsAvailable(); }
int Nvngx_Daniel::getMaxFakeFramesCount()
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    return session_ ? session_->MaxGeneratedFrames() : 0;
}
feature_version Nvngx_Daniel::version()
{
    const auto runtimeVersion = DanielRuntime::StartedVersion();
    if (runtimeVersion == "v0.9.0-pre3") return {0, 9, 0};
    if (runtimeVersion == "v0.10.0-pre.1") return {0, 10, 0};
    return {};
}
NVSDK_NGX_Result Nvngx_Daniel::InitializeSessionLocked(
    unsigned long long app, const wchar_t* path, ID3D12Device* device,
    const NVSDK_NGX_FeatureCommonInfo* info, NVSDK_NGX_Version version)
{
    if (!PrepareSession()) return NVSDK_NGX_Result_FAIL_NotInitialized;
    // The native host can retain the device even when its later capability query
    // fails. Ownership must precede Init, not depend on the combined result.
    device_ = device;
    pendingInit_ = false;
    initResult_ = session_->Init(app, path, device, info, version);
    if (initResult_ == NVSDK_NGX_Result_Success)
        DanielRuntime::SetProviderStatus(std::format(
            "NGX yetenek sorgusu kabul edildi; bildirilen üst sınır {}x. GPU kare üretimi henüz doğrulanmadı.",
            session_->MaxGeneratedFrames() + 1));
    ReportDanielResult("Init/capability", initResult_);
    return initResult_;
}
NVSDK_NGX_Result Nvngx_Daniel::CompletePendingInitLocked()
{
    if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (!pendingInit_ || !initRequest_ || !DanielRuntime::FgReady()) return initResult_;
    const auto& request = *initRequest_;
    return InitializeSessionLocked(request.applicationId, request.DataPath(), request.device,
                                   request.Info(), request.version);
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_Init(unsigned long long app, const wchar_t* path, ID3D12Device* device,
                                         const NVSDK_NGX_FeatureCommonInfo* info, NVSDK_NGX_Version version)
{
    if (!device) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    std::unique_lock lock(DanielRuntime::ApiMutex());
    if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (session_)
        return device_.Get() == device ? initResult_ : NVSDK_NGX_Result_FAIL_FeatureAlreadyExists;
    const bool canDefer = DanielInitRequest::CanDefer(info);
    std::unique_ptr<DanielInitRequest> request;
    if (canDefer)
    {
        request = std::make_unique<DanielInitRequest>(app, path, device, info, version);
        if (!request->Valid()) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    }
    initRequest_ = std::move(request);
    pendingInit_ = canDefer;
    initResult_ = NVSDK_NGX_Result_FAIL_NotInitialized;
    device_ = device;
    const auto requestId = ++requestId_;
    // Do not hold the provider mutex across the bounded startup wait. Menu/read
    // accessors remain observational, and Shutdown can cancel this request.
    lock.unlock();
    const bool ready = DanielRuntime::EnsureStarted();
    lock.lock();
    if (stopped_ || requestId != requestId_) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (!ready && !DanielRuntime::FgReady())
    {
        if (!canDefer)
        {
            device_.Reset();
            DanielRuntime::SetProviderStatus(
                "InternalData işaretçisinin ömrü bilinmediği için gecikmeli Init saklanmadı; runtime hazırken açık Init çağrısı gerekir.");
        }
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    }
    // Another explicit NGX boundary may already have completed our safe request
    // while EnsureStarted was returning. Never issue native Init twice.
    if (session_) return initResult_;
    return canDefer ? CompletePendingInitLocked() : InitializeSessionLocked(app, path, device, info, version);
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_Init_Ext(unsigned long long app, const wchar_t* path, ID3D12Device* device,
                                             NVSDK_NGX_Version version, const NVSDK_NGX_FeatureCommonInfo* info)
{
    return D3D12_Init(app, path, device, info, version);
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_Shutdown() { return D3D12_Shutdown1(nullptr); }
NVSDK_NGX_Result Nvngx_Daniel::D3D12_ValidateShutdown(ID3D12Device* device, const void** sessionIdentity)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    if (sessionIdentity) *sessionIdentity = session_.get();
    if (session_) return session_->ValidateShutdown(device);
    // Match deferred/unstarted Shutdown1 admission without canceling Init,
    // releasing its pinned device, or starting the host.
    if (device && device_.Get() != device) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    return NVSDK_NGX_Result_Success;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_Shutdown1(ID3D12Device* device)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    if (!session_)
    {
        if (device && device_.Get() != device) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        stopped_ = true;
        pendingInit_ = false;
        ++requestId_;
        initRequest_.reset();
        device_.Reset();
        DanielRuntime::SetProviderStatus("Bekleyen Daniel Init iptal edildi; NGX oturumu başlatılmadı.");
        return NVSDK_NGX_Result_Success;
    }
    const auto result = session_->Shutdown(device, DanielRuntime::RetainDeviceForNr());
    // Session Shutdown is terminal after an attempted host shutdown even when
    // that host returns an error. A busy rejection with live features retains
    // readiness and must leave the active session usable.
    if (!session_->IsReady()) stopped_ = true;
    ReportDanielResult("Shutdown", result);
    if (result == NVSDK_NGX_Result_Success)
        DanielRuntime::SetProviderStatus("NGX oturumu kapandı; yeniden başlatmak için oyunu yeniden açın.");
    return result; // Pinned host/hook/device lifetime intentionally extends to process exit.
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_GetScratchBufferSize(NVSDK_NGX_Feature feature,
                                                        const NVSDK_NGX_Parameter* parameters, size_t* bytes)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    CompletePendingInitLocked();
    return session_ ? session_->Scratch(feature, parameters, bytes) : NVSDK_NGX_Result_FAIL_NotInitialized;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_CreateFeature(ID3D12GraphicsCommandList* list, NVSDK_NGX_Feature feature,
                                                 NVSDK_NGX_Parameter* parameters, NVSDK_NGX_Handle** handle)
{
    if (handle) *handle = nullptr;
    std::lock_guard lock(DanielRuntime::ApiMutex());
    CompletePendingInitLocked();
    if (session_ && session_->IsReady() && !DanielRuntime::Gpu::TrackFgList(list))
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    const auto result = session_ ? session_->Create(list, feature, parameters, handle) : NVSDK_NGX_Result_FAIL_NotInitialized;
    ReportDanielResult("CreateFeature", result);
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_ReleaseFeature(NVSDK_NGX_Handle* handle)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    const auto result = session_ ? session_->Release(handle) : NVSDK_NGX_Result_FAIL_NotInitialized;
    ReportDanielResult("ReleaseFeature", result);
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_GetFeatureRequirements(
    IDXGIAdapter* adapter, const NVSDK_NGX_FeatureDiscoveryInfo* info, NVSDK_NGX_FeatureRequirement* out)
{
    if (!adapter || !info || !out) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    if (info->FeatureID != NVSDK_NGX_Feature_FrameGeneration) return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
    std::lock_guard lock(DanielRuntime::ApiMutex());
    if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
    CompletePendingInitLocked();
    if (!DanielRuntime::FgReady()) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (!requirements_) requirements_ = reinterpret_cast<decltype(requirements_)>(
        DanielRuntime::GetExport("NVSDK_NGX_D3D12_GetFeatureRequirements"));
    return requirements_ ? requirements_(adapter, info, out) : NVSDK_NGX_Result_FAIL_NotInitialized;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_EvaluateFeature(ID3D12GraphicsCommandList* list,
    const NVSDK_NGX_Handle* handle, NVSDK_NGX_Parameter* parameters, PFN_NVSDK_NGX_ProgressCallback callback)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    if (const auto failure = DanielEvaluationHealth::FirstFailure())
        return *failure;
    if (session_ && session_->IsReady() && !DanielRuntime::Gpu::TrackFgList(list))
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    const auto nativeCalls = session_ ? session_->Observation().evaluations : 0;
    const auto result = session_ ? session_->Evaluate(list, handle, parameters, callback) : NVSDK_NGX_Result_FAIL_NotInitialized;
    // Local argument/handle guards did not enter the runtime and must not
    // poison a healthy session. Only the session's native call increments this.
    const bool nativeEvaluation = list && handle && parameters && session_ &&
                                  session_->Observation().evaluations != nativeCalls;
    if (nativeEvaluation)
        DanielEvaluationHealth::Observe(result);
    if (!lastEvaluationResult_ || *lastEvaluationResult_ != result)
    {
        ReportDanielResult("EvaluateFeature", result);
        if (result == NVSDK_NGX_Result_Success)
            DanielRuntime::SetProviderStatus("Daniel MFG Evaluate kabul edildi. Bu dönüş, ekranda sunulan kare sayısı değildir.");
        else if (nativeEvaluation)
            DanielRuntime::SetProviderStatus(std::format(
                "Kare üretimi durduruldu (0x{:08X}); gerçek kareye dönüş bekleniyor. Yeniden denemek için oyunu yeniden başlatın.",
                static_cast<unsigned>(result)));
        lastEvaluationResult_ = result;
    }
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_GetCurrentSettings(NVSDK_NGX_Handle* handle, NVSDK_NGX_Parameter* parameters)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    return session_ ? session_->CurrentSettings(handle, parameters) : NVSDK_NGX_Result_FAIL_NotInitialized;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter* parameters)
{
    if (!parameters) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    std::lock_guard lock(DanielRuntime::ApiMutex());
    CompletePendingInitLocked();
    return DanielFgCapabilityPolicy::Publish(parameters, true, [&](NVSDK_NGX_Parameter* p) {
        return session_ ? session_->Populate(p, reinterpret_cast<void*>(&Nvngx_FG::D3D12_GetCurrentSettings)) :
                          NVSDK_NGX_Result_FAIL_NotInitialized;
    });
}

