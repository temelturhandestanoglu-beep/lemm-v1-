#pragma once
#include "DanielNgxBridge.h"
#include <cstdint>
#include <mutex>
#include <set>

// Serializes the verified host's public FG calls. This owns feature identities,
// not the DLL or COM device. The Windows owner keeps both alive. No implicit
// destructor calls enter the host and no failed cleanup is reported as success.
class DanielProviderSession
{
  public:
    using Result = NVSDK_NGX_Result;
    struct Stats
    {
        std::uint64_t evaluations = 0, successes = 0, failures = 0;
        std::optional<Result> lastEvaluate;
    };
    struct StartupStats
    {
        std::optional<Result> initResult;
        DanielNgxBridge::CapabilityStatus capability;
        Result result;
        bool usable;
    };
    explicit DanielProviderSession(DanielNgxBridge::Functions functions, DanielNgxBridge::StartupTrace trace = nullptr)
        : bridge_(functions, trace) {}
    Result Init(unsigned long long app, const wchar_t* path, ID3D12Device* device,
                const NVSDK_NGX_FeatureCommonInfo* info, NVSDK_NGX_Version version)
    {
        std::lock_guard lock(mutex_);
        if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (attempted_)
            return device != device_ ? NVSDK_NGX_Result_FAIL_FeatureAlreadyExists : initResult_;
        if (!device) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        attempted_ = true;
        device_ = device;
        initResult_ = bridge_.Init(app, path, device, info, version);
        if (initResult_ == NVSDK_NGX_Result_Success)
            initResult_ = bridge_.QueryCapabilities();
        if (initResult_ == NVSDK_NGX_Result_Success &&
            (!bridge_.FrameGenerationAvailable().value_or(false) || !bridge_.MaxGeneratedFrames()))
            initResult_ = NVSDK_NGX_Result_FAIL_MissingInput;
        usable_ = initResult_ == NVSDK_NGX_Result_Success;
        return initResult_;
    }
    bool IsReady() const { std::lock_guard lock(mutex_); return usable_ && !stopped_; }
    int MaxGeneratedFrames() const
    {
        std::lock_guard lock(mutex_);
        return usable_ && !stopped_ ? bridge_.MaxGeneratedFrames().value_or(0) : 0;
    }
    Result Populate(NVSDK_NGX_Parameter* parameters, void* trampoline)
    {
        std::lock_guard lock(mutex_);
        if (!usable_ || stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        return bridge_.Populate(parameters, trampoline);
    }
    Result Scratch(NVSDK_NGX_Feature feature, const NVSDK_NGX_Parameter* parameters, size_t* bytes)
    {
        std::lock_guard lock(mutex_);
        if (!usable_ || stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        return bridge_.GetScratchBufferSize(feature, parameters, bytes);
    }
    Result Create(ID3D12GraphicsCommandList* list, NVSDK_NGX_Feature feature,
                  NVSDK_NGX_Parameter* parameters, NVSDK_NGX_Handle** out)
    {
        if (!out) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        *out = nullptr;
        std::lock_guard lock(mutex_);
        if (!usable_ || stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        NVSDK_NGX_Handle* native = nullptr;
        const auto result = bridge_.CreateFeature(list, feature, parameters, &native);
        if (native && features_.contains(native))
            return NVSDK_NGX_Result_FAIL_FeatureAlreadyExists; // Never release an earlier feature.
        if (result != NVSDK_NGX_Result_Success)
        {
            if (native && bridge_.ReleaseFeature(native) != NVSDK_NGX_Result_Success)
                features_.insert(native); // Retain failed-cleanup ownership; shutdown must not run over it.
            return result;
        }
        features_.insert(native);
        *out = native;
        return result;
    }
    Result Evaluate(ID3D12GraphicsCommandList* list, const NVSDK_NGX_Handle* handle,
                    NVSDK_NGX_Parameter* parameters, PFN_NVSDK_NGX_ProgressCallback callback)
    {
        std::lock_guard lock(mutex_);
        if (!usable_ || stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!handle) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (!features_.contains(handle)) return NVSDK_NGX_Result_FAIL_FeatureNotFound;
        const auto result = bridge_.EvaluateFeature(list, handle, parameters, callback);
        ++stats_.evaluations;
        if (result == NVSDK_NGX_Result_Success) ++stats_.successes;
        else ++stats_.failures;
        stats_.lastEvaluate = result; // API return, never a claim of GPU completion or displayed frames.
        return result;
    }
    Result CurrentSettings(NVSDK_NGX_Handle* handle, NVSDK_NGX_Parameter* parameters)
    {
        std::lock_guard lock(mutex_);
        if (!usable_ || stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        if (!handle) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (!features_.contains(handle)) return NVSDK_NGX_Result_FAIL_FeatureNotFound;
        return bridge_.GetCurrentSettings(handle, parameters);
    }
    Result Release(NVSDK_NGX_Handle* handle)
    {
        std::lock_guard lock(mutex_);
        if (!handle) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (!features_.contains(handle)) return NVSDK_NGX_Result_FAIL_FeatureNotFound;
        if (stopped_) return NVSDK_NGX_Result_FAIL_NotInitialized;
        const auto result = bridge_.ReleaseFeature(handle);
        if (result == NVSDK_NGX_Result_Success) features_.erase(handle);
        return result;
    }
    // Read-only admission check, not a reservation. Shutdown repeats this under
    // the same lock because a feature may be created after validation returns.
    Result ValidateShutdown(ID3D12Device* device) const
    {
        std::lock_guard lock(mutex_);
        return ValidateShutdownLocked(device);
    }
    Result Shutdown(ID3D12Device* device, bool retainDeviceForNr = false)
    {
        std::lock_guard lock(mutex_);
        const auto admission = ValidateShutdownLocked(device);
        if (admission != NVSDK_NGX_Result_Success || stopped_) return admission;
        stopped_ = true;
        usable_ = false;
        // NR and FG share the verified host's per-device state. Stopping the
        // FG session must not destroy NR's device while its context is alive.
        // The logical terminal result is still stable on repeated Shutdown.
        shutdownResult_ = retainDeviceForNr ? NVSDK_NGX_Result_Success : bridge_.Shutdown();
        return *shutdownResult_;
    }
    std::size_t LiveFeatures() const { std::lock_guard lock(mutex_); return features_.size(); }
    Stats Observation() const { std::lock_guard lock(mutex_); return stats_; }
    StartupStats StartupObservation() const
    {
        std::lock_guard lock(mutex_);
        return {bridge_.InitResult(), bridge_.CapabilityObservation(), initResult_, usable_ && !stopped_};
    }
  private:
    Result ValidateShutdownLocked(ID3D12Device* device) const
    {
        if (device && device != device_) return NVSDK_NGX_Result_FAIL_InvalidParameter;
        if (stopped_) return shutdownResult_.value_or(NVSDK_NGX_Result_FAIL_NotInitialized);
        if (!features_.empty()) return NVSDK_NGX_Result_FAIL_Denied;
        return NVSDK_NGX_Result_Success;
    }
    mutable std::mutex mutex_;
    DanielNgxBridge bridge_;
    bool attempted_ = false, usable_ = false, stopped_ = false;
    ID3D12Device* device_ = nullptr;
    Result initResult_ = NVSDK_NGX_Result_FAIL_NotInitialized;
    std::optional<Result> shutdownResult_;
    std::set<const NVSDK_NGX_Handle*> features_;
    Stats stats_;
};

