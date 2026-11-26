#pragma once

#include <nvsdk_ngx.h>
#include <array>
#include <optional>
#include <misc/StageTiming103.h>

// Public-core NGX call boundary only: no loading, private NeuralHub bootstrap,
// menu selection, or graphics execution is performed by this class itself.
// The owner keeps the injected module alive, serializes calls, validates native
// feature handles, and explicitly releases features before Shutdown. Caller
// parameter objects and native feature handles are borrowed, never deleted.
// Destruction makes no implicit SDK calls or retries after a failed teardown.
class DanielNgxBridge
{
  public:
    using Result = NVSDK_NGX_Result;
    struct Functions
    {
        decltype(&NVSDK_NGX_D3D12_Init) init = nullptr;
        decltype(&NVSDK_NGX_D3D12_GetCapabilityParameters) getCapabilityParameters = nullptr;
        decltype(&NVSDK_NGX_D3D12_DestroyParameters) destroyParameters = nullptr;
        PFN_NVSDK_NGX_Parameter_GetI getI = nullptr;
        PFN_NVSDK_NGX_Parameter_GetVoidPointer getVoidPointer = nullptr;
        decltype(&NVSDK_NGX_D3D12_GetScratchBufferSize) getScratchBufferSize = nullptr;
        decltype(&NVSDK_NGX_D3D12_CreateFeature) createFeature = nullptr;
        decltype(&NVSDK_NGX_D3D12_EvaluateFeature) evaluateFeature = nullptr;
        decltype(&NVSDK_NGX_D3D12_ReleaseFeature) releaseFeature = nullptr;
        decltype(&NVSDK_NGX_D3D12_Shutdown1) shutdown1 = nullptr;
    };
    struct CapabilityStatus
    {
        std::optional<Result> queryResult;
        std::optional<Result> cleanupResult;
        // Diagnostic observations survive a cleanup failure. They are not
        // advertised capabilities until the complete query/cleanup succeeds.
        std::optional<int> available;
        std::optional<int> maxGeneratedFrames;
        bool parametersReturned = false;
        Result result = NVSDK_NGX_Result_FAIL_NotInitialized;
    };
    using StartupTrace = void (*)(const char* stage, bool begin, Result result);

    // Exact pre3's callback (RVA 0x6a080 in the pinned evidence) consumes the
    // second parameter pointer and ignores the first argument. The wrapper still
    // validates/resolves its native handle before invoking this two-pointer ABI.
    using CurrentSettingsFunction = Result (NVSDK_CONV *)(NVSDK_NGX_Handle*, NVSDK_NGX_Parameter*);

    explicit DanielNgxBridge(Functions functions, StartupTrace trace = nullptr) : functions_(functions), trace_(trace) {}
    DanielNgxBridge(const DanielNgxBridge&) = delete;
    DanielNgxBridge& operator=(const DanielNgxBridge&) = delete;
    Result Init(unsigned long long applicationId, const wchar_t* dataPath, ID3D12Device* device,
                const NVSDK_NGX_FeatureCommonInfo* featureInfo, NVSDK_NGX_Version version)
    {
        if (initAttempted_)
            return NVSDK_NGX_Result_FAIL_FeatureAlreadyExists;
        initAttempted_ = true;
        if (!device)
            return *(initResult_ = NVSDK_NGX_Result_FAIL_InvalidParameter);
        if (!ExportsComplete())
            return *(initResult_ = NVSDK_NGX_Result_FAIL_FeatureNotSupported);

        if (trace_) trace_("Init", true, NVSDK_NGX_Result_FAIL_NotInitialized);
        initResult_ = functions_.init(applicationId, dataPath, device, featureInfo, version);
        if (trace_) trace_("Init", false, *initResult_);
        if (*initResult_ == NVSDK_NGX_Result_Success)
        {
            device_ = device;
            ready_ = true;
        }
        return *initResult_;
    }
    bool IsReady() const { return ready_; }
    std::optional<Result> InitResult() const { return initResult_; }
    Result QueryCapabilities()
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (capabilityAttempted_)
            return capabilityStatus_.result;
        capabilityAttempted_ = true;

        NVSDK_NGX_Parameter* owned = nullptr;
        if (trace_) trace_("CapabilityQuery", true, NVSDK_NGX_Result_FAIL_NotInitialized);
        capabilityStatus_.queryResult = functions_.getCapabilityParameters(&owned);
        if (trace_) trace_("CapabilityQuery", false, *capabilityStatus_.queryResult);
        capabilityStatus_.parametersReturned = owned != nullptr;
        std::array<std::optional<int>, CapabilityKeys.size()> values {};
        std::optional<int> maxGeneratedFrames;
        void* currentSettings = nullptr;
        void* estimateVRAM = nullptr;
        if (*capabilityStatus_.queryResult == NVSDK_NGX_Result_Success && owned)
        {
            for (size_t index = 0; index < CapabilityKeys.size(); ++index)
            {
                int value = 0;
                if (functions_.getI(owned, CapabilityKeys[index], &value) == NVSDK_NGX_Result_Success)
                    values[index] = value;
            }
            int count = 0;
            if (functions_.getI(owned, "DLSSG.MultiFrameCountMax", &count) == NVSDK_NGX_Result_Success)
            {
                capabilityStatus_.maxGeneratedFrames = count;
                if (count > 0) maxGeneratedFrames = count;
            }
            capabilityStatus_.available = values[0];
            void* callback = nullptr;
            if (functions_.getVoidPointer(owned, "DLSSG.GetCurrentSettingsCallback", &callback) == NVSDK_NGX_Result_Success)
                currentSettings = callback;
            callback = nullptr;
            if (functions_.getVoidPointer(owned, "DLSSG.EstimateVRAMCallback", &callback) == NVSDK_NGX_Result_Success)
                estimateVRAM = callback;
        }

        // Even a malformed error response can hand out an owned object. Make
        // one cleanup attempt, keep its result, and never destroy caller maps.
        if (owned)
        {
            if (trace_) trace_("CapabilityCleanup", true, NVSDK_NGX_Result_FAIL_NotInitialized);
            capabilityStatus_.cleanupResult = functions_.destroyParameters(owned);
            if (trace_) trace_("CapabilityCleanup", false, *capabilityStatus_.cleanupResult);
        }
        capabilityStatus_.result = *capabilityStatus_.queryResult;
        if (capabilityStatus_.result == NVSDK_NGX_Result_Success && !owned)
            capabilityStatus_.result = NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (capabilityStatus_.result == NVSDK_NGX_Result_Success && capabilityStatus_.cleanupResult &&
            *capabilityStatus_.cleanupResult != NVSDK_NGX_Result_Success)
            capabilityStatus_.result = *capabilityStatus_.cleanupResult;

        if (capabilityStatus_.result == NVSDK_NGX_Result_Success)
        {
            capabilityValues_ = values;
            maxGeneratedFrames_ = maxGeneratedFrames;
            currentSettings_ = currentSettings;
            estimateVRAM_ = estimateVRAM;
        }
        return capabilityStatus_.result;
    }
    std::optional<int> MaxGeneratedFrames() const { return ready_ ? maxGeneratedFrames_ : std::nullopt; }
    std::optional<bool> FrameGenerationAvailable() const
    {
        if (!ready_ || !capabilityValues_[0]) return std::nullopt;
        return *capabilityValues_[0] != 0;
    }
    const CapabilityStatus& CapabilityObservation() const { return capabilityStatus_; }
    // The caller supplies a wrapper->native trampoline. Never publish the raw
    // host GCS function into a table whose consumer holds wrapper handles.
    // Unknown capacity does not become an assumed 2x advertisement or a partial
    // capability write. Other absent fields are omitted, not manufactured.
    Result Populate(NVSDK_NGX_Parameter* caller, void* currentSettingsTrampoline)
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!caller)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (capabilityStatus_.result != NVSDK_NGX_Result_Success)
            return capabilityStatus_.result;
        if (!maxGeneratedFrames_)
            return NVSDK_NGX_Result_FAIL_MissingInput;
        if (currentSettings_ && !currentSettingsTrampoline)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;

        for (size_t index = 0; index < CapabilityKeys.size(); ++index)
            if (capabilityValues_[index])
                caller->Set(CapabilityKeys[index], *capabilityValues_[index]);
        caller->Set("DLSSG.MultiFrameCountMax", *maxGeneratedFrames_);
        caller->Set("DLSSG.GetCurrentSettingsCallback", currentSettings_ ? currentSettingsTrampoline : nullptr);
        // Opaque pass-through: the bridge does not infer or call the VRAM ABI.
        caller->Set("DLSSG.EstimateVRAMCallback", estimateVRAM_);
        return NVSDK_NGX_Result_Success;
    }

    Result GetScratchBufferSize(NVSDK_NGX_Feature feature, const NVSDK_NGX_Parameter* caller, size_t* size)
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (feature != NVSDK_NGX_Feature_FrameGeneration)
            return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
        if (!caller || !size)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        return functions_.getScratchBufferSize(feature, caller, size);
    }

    Result CreateFeature(ID3D12GraphicsCommandList* commandList, NVSDK_NGX_Feature feature,
                         NVSDK_NGX_Parameter* caller, NVSDK_NGX_Handle** handle)
    {
        if (handle)
            *handle = nullptr;
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (feature != NVSDK_NGX_Feature_FrameGeneration)
            return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
        if (!commandList || !caller || !handle)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;

        const auto result = functions_.createFeature(commandList, feature, caller, handle);
        if (result == NVSDK_NGX_Result_Success && !*handle)
            return NVSDK_NGX_Result_Fail;
        // Preserve even a malformed error+handle response for explicit caller
        // cleanup. It is an error, not a successfully created usable feature.
        return result;
    }

    Result EvaluateFeature(ID3D12GraphicsCommandList* commandList, const NVSDK_NGX_Handle* nativeHandle,
                           NVSDK_NGX_Parameter* caller, PFN_NVSDK_NGX_ProgressCallback callback)
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!commandList || !nativeHandle || !caller)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        using namespace Lemmylevni::Diagnostics::Stage103;
        NativeScope timing(Kind::HostSdk, "DanielMFG.NGX.Evaluate",
                           reinterpret_cast<std::uintptr_t>(nativeHandle), Domain::NGX);
        const auto result = functions_.evaluateFeature(commandList, nativeHandle, caller, callback);
        timing.Returned(static_cast<std::uint32_t>(result), result == NVSDK_NGX_Result_Success);
        return result;
    }

    Result GetCurrentSettings(NVSDK_NGX_Handle* nativeHandle, NVSDK_NGX_Parameter* caller)
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!nativeHandle || !caller)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (capabilityStatus_.result != NVSDK_NGX_Result_Success)
            return capabilityStatus_.result;
        if (!currentSettings_)
            return NVSDK_NGX_Result_FAIL_FeatureNotSupported;
        return reinterpret_cast<CurrentSettingsFunction>(currentSettings_)(nativeHandle, caller);
    }

    Result ReleaseFeature(NVSDK_NGX_Handle* nativeHandle)
    {
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!nativeHandle)
            return NVSDK_NGX_Result_FAIL_InvalidParameter;
        // A failed release remains a failed release; the owner still holds the
        // handle and may explicitly decide what cleanup to attempt next.
        return functions_.releaseFeature(nativeHandle);
    }

    Result Shutdown()
    {
        if (shutdownResult_)
            return *shutdownResult_;
        if (!ready_)
            return NVSDK_NGX_Result_FAIL_NotInitialized;
        // Even a failed shutdown leaves the SDK state unproven. Do not start
        // dependent work again or implicitly repeat shutdown/init afterwards.
        ready_ = false;
        shutdownResult_ = functions_.shutdown1(device_);
        return *shutdownResult_;
    }
    std::optional<Result> ShutdownResult() const { return shutdownResult_; }

  private:
    static constexpr std::array<const char*, 10> CapabilityKeys {
        "FrameGeneration.Available", "FrameGeneration.NeedsUpdatedDriver",
        "FrameGeneration.MinDriverVersionMajor", "FrameGeneration.MinDriverVersionMinor",
        "FrameGeneration.FeatureInitResult", "FrameInterpolation.Available",
        "FrameInterpolation.NeedsUpdatedDriver", "FrameInterpolation.MinDriverVersionMajor",
        "FrameInterpolation.MinDriverVersionMinor", "FrameInterpolation.FeatureInitResult"
    };
    bool ExportsComplete() const
    {
        return functions_.init && functions_.getCapabilityParameters && functions_.destroyParameters &&
               functions_.getI && functions_.getVoidPointer && functions_.getScratchBufferSize &&
               functions_.createFeature && functions_.evaluateFeature && functions_.releaseFeature &&
               functions_.shutdown1;
    }

    const Functions functions_;
    const StartupTrace trace_;
    bool initAttempted_ = false;
    bool ready_ = false;
    ID3D12Device* device_ = nullptr;
    std::optional<Result> initResult_;
    std::optional<Result> shutdownResult_;
    bool capabilityAttempted_ = false;
    CapabilityStatus capabilityStatus_;
    std::array<std::optional<int>, CapabilityKeys.size()> capabilityValues_ {};
    std::optional<int> maxGeneratedFrames_;
    void* currentSettings_ = nullptr;
    void* estimateVRAM_ = nullptr;
};
