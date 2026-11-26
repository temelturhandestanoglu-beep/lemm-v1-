#include "pch.h"
#include "Nvngx_Daniel.h"
#include "Nvngx_FG.h"
#include "DanielRuntime.h"
#include "DanielRuntimeGpu.h"
#include "DanielFgCapabilityPolicy.h"
#include "DanielEvaluationHealth.h"

namespace
{
void ReportDanielStartupStage(const char* stage, bool begin, NVSDK_NGX_Result result)
{
    // Init/query/cleanup are each attempted once. The entry survives a host
    // call that never returns; host startup itself is not public NGX readiness.
    if (begin)
        LOG_INFO("Daniel MFG stage={} event=begin", stage);
    else
        LOG_INFO("Daniel MFG stage={} event=end result=0x{:08X}", stage, static_cast<unsigned>(result));
}
std::string ObservedResult(std::optional<NVSDK_NGX_Result> value)
{
    return value ? std::format("0x{:08X}", static_cast<unsigned>(*value)) : "unobserved";
}
std::string ObservedValue(std::optional<int> value)
{
    return value ? std::to_string(*value) : "unknown";
}
void ReportDanielResult(const char* operation, NVSDK_NGX_Result result, bool emitLog = true)
{
    if (emitLog) LOG_INFO("Daniel MFG {}: 0x{:08X}", operation, static_cast<unsigned>(result));
    if (result != NVSDK_NGX_Result_Success)
        DanielRuntime::SetProviderStatus(std::format("{} başarısız (0x{:08X}); başka motora geçilmedi",
                                                   operation, static_cast<unsigned>(result)));
}
}
Nvngx_Daniel::~Nvngx_Daniel()
{
    // Process teardown has terminated sibling threads. A jthread stop callback
    // or join may otherwise touch a mutex held by a terminated thread.
    if(initWorker_.joinable() && DanielRuntime::ProcessTerminating())initWorker_.detach();
}
const char* Nvngx_Daniel::StageName(DiagnosticStage stage)
{
    static constexpr const char* names[] {"Init", "Requirements", "Populate", "Create", "Evaluate"};
    return names[static_cast<size_t>(stage)];
}
bool Nvngx_Daniel::ReportBoundary(DiagnosticStage stage, const char* gate, NVSDK_NGX_Result result)
{
    auto& diagnostic = diagnostics_[static_cast<size_t>(stage)];
    if (diagnostic.changes >= 8 || (diagnostic.result == result && diagnostic.gate == gate)) return false;
    diagnostic.result = result;
    diagnostic.gate = gate;
    ++diagnostic.changes;
    LOG_INFO("Daniel MFG stage={} event=state gate={} result=0x{:08X} host_started={} fg_ready={} pending_init={} session_ready={} stopped={}",
             StageName(stage), gate, static_cast<unsigned>(result), int(DanielRuntime::IsStarted()),
             int(DanielRuntime::FgReady()), int(pendingInit_), int(session_ && session_->IsReady()), int(stopped_));
    return true;
}
bool Nvngx_Daniel::BeginCall(DiagnosticStage stage)
{
    auto& diagnostic = diagnostics_[static_cast<size_t>(stage)];
    if (diagnostic.starts >= 2) return false;
    ++diagnostic.starts;
    LOG_INFO("Daniel MFG stage={} event=begin scope=provider", StageName(stage));
    return true;
}
void Nvngx_Daniel::EndCall(DiagnosticStage stage, bool traced, NVSDK_NGX_Result result, bool nativeCall)
{
    if (traced)
        LOG_INFO("Daniel MFG stage={} event=end result=0x{:08X} native_call={}",
                 StageName(stage), static_cast<unsigned>(result), int(nativeCall));
}
bool Nvngx_Daniel::PrepareSession()
{
    if (session_) return true;
    // Only the explicit Init caller or its owned preparation worker binds the exports.
    if (!DanielRuntime::FgReady()) return false;
    DanielNgxBridge::Functions functions;
#define DANIEL_EXPORT(member, name) \
    functions.member = reinterpret_cast<decltype(functions.member)>(DanielRuntime::GetExport(name)); \
    if (!functions.member) LOG_INFO("Daniel MFG stage=Exports missing_export={}", name)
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
    if (!requirements_)
        LOG_INFO("Daniel MFG stage=Exports missing_export=NVSDK_NGX_D3D12_GetFeatureRequirements");
    session_ = std::make_unique<DanielProviderSession>(functions, &ReportDanielStartupStage);
    return true;
}
bool Nvngx_Daniel::isDx12Available() { return DanielRuntime::IsAvailable(); }
int Nvngx_Daniel::getMaxFakeFramesCount()
{
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return 0;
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
    const auto observed = session_->StartupObservation();
    LOG_INFO("Daniel MFG stage=Capabilities event=observed init={} query={} cleanup={} parameters_returned={} available={} max_generated={} combined=0x{:08X} session_ready={}",
             ObservedResult(observed.initResult), ObservedResult(observed.capability.queryResult),
             ObservedResult(observed.capability.cleanupResult), int(observed.capability.parametersReturned),
             ObservedValue(observed.capability.available), ObservedValue(observed.capability.maxGeneratedFrames),
             static_cast<unsigned>(observed.result), int(observed.usable));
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
    if (pendingInit_) return device_.Get() == device ? NVSDK_NGX_Result_FAIL_NotInitialized :
                                                       NVSDK_NGX_Result_FAIL_FeatureAlreadyExists;
    const bool canDefer = DanielInitRequest::CanDefer(info);
    if (DanielRuntime::FgReady())
    {
        if (info && info->PathListInfo.Length && !info->PathListInfo.Path)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        return InitializeSessionLocked(app, path, device, info, version);
    }
    if (!canDefer)
    {
        DanielRuntime::SetProviderStatus("InternalData veya günlük callback'i sahibinin çağrısında hazırlanmalı.");
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    }
    auto request = std::make_unique<DanielInitRequest>(app,path,device,info,version);
    if (!request->Valid()) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    if (!DanielRuntime::PinFgWorker()) return NVSDK_NGX_Result_FAIL_NotInitialized;
    initRequest_ = std::move(request);
    device_ = device;
    pendingInit_ = true;
    const auto generation = ++requestId_;
    ReportBoundary(DiagnosticStage::Init, "runtime-pending", NVSDK_NGX_Result_FAIL_NotInitialized);
    try {
        initWorker_ = std::jthread([this,generation](std::stop_token stop) {
            const bool ready = DanielRuntime::AwaitFgStartup(stop);
            std::lock_guard lock(DanielRuntime::ApiMutex());
            if (stop.stop_requested() || stopped_ || generation != requestId_) return;
            try {
                if (ready) CompletePendingInitLocked();
            } catch (...) {
                initResult_ = NVSDK_NGX_Result_FAIL_NotInitialized;
                DanielRuntime::SetProviderStatus("Daniel MFG başlatma çağrısı istisnayla sonlandı.");
            }
            pendingInit_ = false;
        });
    } catch (const std::system_error&) {
        pendingInit_ = false;
        initRequest_.reset();
        device_.Reset();
    }
    return NVSDK_NGX_Result_FAIL_NotInitialized;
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
        initWorker_.request_stop();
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
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return NVSDK_NGX_Result_FAIL_NotInitialized;
    return session_ ? session_->Scratch(feature, parameters, bytes) : NVSDK_NGX_Result_FAIL_NotInitialized;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_CreateFeature(ID3D12GraphicsCommandList* list, NVSDK_NGX_Feature feature,
                                                 NVSDK_NGX_Parameter* parameters, NVSDK_NGX_Handle** handle)
{
    if (handle) *handle = nullptr;
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (session_ && session_->IsReady() && !DanielRuntime::Gpu::TrackFgList(list))
    {
        ReportBoundary(DiagnosticStage::Create, "gpu-ordering", NVSDK_NGX_Result_FAIL_NotInitialized);
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    }
    const bool nativeCall = session_ && session_->IsReady() && list && parameters && handle &&
                            feature == NVSDK_NGX_Feature_FrameGeneration;
    const bool traced = nativeCall && BeginCall(DiagnosticStage::Create);
    const auto result = session_ ? session_->Create(list, feature, parameters, handle) : NVSDK_NGX_Result_FAIL_NotInitialized;
    if(nativeCall && result==NVSDK_NGX_Result_Success && *handle)DanielRuntime::Gpu::FeatureCreated(*handle);
    EndCall(DiagnosticStage::Create, traced, result, nativeCall);
    ReportDanielResult("CreateFeature", result, ReportBoundary(DiagnosticStage::Create, nativeCall ? "native" : "local", result));
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_ReleaseFeature(NVSDK_NGX_Handle* handle)
{
    std::lock_guard lock(DanielRuntime::ApiMutex());
    const auto result = session_ ? session_->Release(handle) : NVSDK_NGX_Result_FAIL_NotInitialized;
    if(result==NVSDK_NGX_Result_Success)DanielRuntime::Gpu::FeatureReleased(handle);
    ReportDanielResult("ReleaseFeature", result);
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_GetFeatureRequirements(
    IDXGIAdapter* adapter, const NVSDK_NGX_FeatureDiscoveryInfo* info, NVSDK_NGX_FeatureRequirement* out)
{
    if (!adapter || !info || !out) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    if (info->FeatureID != NVSDK_NGX_Feature_FrameGeneration) return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (!DanielRuntime::FgReady())
    {
        ReportBoundary(DiagnosticStage::Requirements, "fg-slot-unready", NVSDK_NGX_Result_FAIL_NotInitialized);
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    }
    if (!requirements_) requirements_ = reinterpret_cast<decltype(requirements_)>(
        DanielRuntime::GetExport("NVSDK_NGX_D3D12_GetFeatureRequirements"));
    const bool traced = requirements_ && BeginCall(DiagnosticStage::Requirements);
    const auto result = requirements_ ? requirements_(adapter, info, out) : NVSDK_NGX_Result_FAIL_NotInitialized;
    EndCall(DiagnosticStage::Requirements, traced, result, requirements_ != nullptr);
    ReportBoundary(DiagnosticStage::Requirements, requirements_ ? "native" : "export-missing", result);
    return result;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_EvaluateFeature(ID3D12GraphicsCommandList* list,
    const NVSDK_NGX_Handle* handle, NVSDK_NGX_Parameter* parameters, PFN_NVSDK_NGX_ProgressCallback callback)
{
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (const auto failure = DanielEvaluationHealth::FirstFailure())
    {
        ReportBoundary(DiagnosticStage::Evaluate, "terminal-evaluate-failure", *failure);
        return *failure;
    }
    if (session_ && session_->IsReady() && !DanielRuntime::Gpu::TrackFgList(list))
    {
        ReportBoundary(DiagnosticStage::Evaluate, "gpu-ordering", NVSDK_NGX_Result_FAIL_NotInitialized);
        return NVSDK_NGX_Result_FAIL_NotInitialized;
    }
    const auto nativeCalls = session_ ? session_->Observation().evaluations : 0;
    const bool traced = session_ && session_->IsReady() && list && handle && parameters && BeginCall(DiagnosticStage::Evaluate);
    const auto result = session_ ? session_->Evaluate(list, handle, parameters, callback) : NVSDK_NGX_Result_FAIL_NotInitialized;
    // Local argument/handle guards did not enter the runtime and must not
    // poison a healthy session. Only the session's native call increments this.
    const bool nativeEvaluation = list && handle && parameters && session_ &&
                                  session_->Observation().evaluations != nativeCalls;
    EndCall(DiagnosticStage::Evaluate, traced, result, nativeEvaluation);
    const bool reportState = ReportBoundary(DiagnosticStage::Evaluate, nativeEvaluation ? "native" : "local", result);
    if (nativeEvaluation)
    {
        if(result==NVSDK_NGX_Result_Success){
            ID3D12Resource* output=nullptr;
            if(parameters->Get("DLSSG.OutputInterpolated",&output)==NVSDK_NGX_Result_Success)
                DanielRuntime::Gpu::EvaluatedOutput(handle,list,output);
        }
        DanielEvaluationHealth::Observe(result);
    }
    if (!lastEvaluationResult_ || *lastEvaluationResult_ != result)
    {
        // Repeated changing local errors also obey the fixed diagnostic budget.
        // The first actual host failure remains visible even after that budget
        // was consumed; the existing sticky-health gate makes it once-only.
        ReportDanielResult("EvaluateFeature", result,
                           reportState || (nativeEvaluation && result != NVSDK_NGX_Result_Success));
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
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) return NVSDK_NGX_Result_FAIL_NotInitialized;
    return session_ ? session_->CurrentSettings(handle, parameters) : NVSDK_NGX_Result_FAIL_NotInitialized;
}
NVSDK_NGX_Result Nvngx_Daniel::D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter* parameters)
{
    if (!parameters) return NVSDK_NGX_Result_FAIL_InvalidParameter;
    std::unique_lock lock(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!lock) { DanielFgCapabilityPolicy::Unavailable(parameters, NVSDK_NGX_Result_FAIL_NotInitialized); return NVSDK_NGX_Result_FAIL_NotInitialized; }
    const auto result = DanielFgCapabilityPolicy::Publish(parameters, true, [&](NVSDK_NGX_Parameter* p) {
        return session_ ? session_->Populate(p, reinterpret_cast<void*>(&Nvngx_FG::D3D12_GetCurrentSettings)) :
                          NVSDK_NGX_Result_FAIL_NotInitialized;
    });
    ReportBoundary(DiagnosticStage::Populate, session_ && session_->IsReady() ? "session" : "session-unready", result);
    return result;
}

