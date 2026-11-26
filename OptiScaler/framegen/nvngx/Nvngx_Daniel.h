#pragma once
#include "IFGNvngx.h"
#include "DanielProviderSession.h"
#include "DanielInitRequest.h"
#include <memory>
#include <mutex>
#include <array>
#include <string_view>
#include <thread>

// A core NGX host is not a DLSSG snippet. In particular, it must never receive
// Opti's parameter map through foreign Populate/Destroy exports.
class Nvngx_Daniel final : public IFGNvngx
{
  public:
    Nvngx_Daniel() = default; // Discovery/menu construction executes no external code.
    ~Nvngx_Daniel() override;
    int getMaxFakeFramesCount() override;
    FGNvngxReplacement getType() override { return FGNvngxReplacement::Daniel; }
    bool isDx12Available() override;
    bool isVulkanAvailable() override { return false; }
    feature_version version() override;
    NVSDK_NGX_Result D3D12_Init(unsigned long long, const wchar_t*, ID3D12Device*,
                               const NVSDK_NGX_FeatureCommonInfo*, NVSDK_NGX_Version) override;
    NVSDK_NGX_Result D3D12_Init_Ext(unsigned long long, const wchar_t*, ID3D12Device*, NVSDK_NGX_Version,
                                   const NVSDK_NGX_FeatureCommonInfo*) override;
    NVSDK_NGX_Result D3D12_Shutdown() override;
    NVSDK_NGX_Result D3D12_Shutdown1(ID3D12Device*) override;
    NVSDK_NGX_Result D3D12_ValidateShutdown(ID3D12Device*, const void** sessionIdentity = nullptr);
    NVSDK_NGX_Result D3D12_GetScratchBufferSize(NVSDK_NGX_Feature, const NVSDK_NGX_Parameter*, size_t*) override;
    NVSDK_NGX_Result D3D12_CreateFeature(ID3D12GraphicsCommandList*, NVSDK_NGX_Feature,
                                        NVSDK_NGX_Parameter*, NVSDK_NGX_Handle**) override;
    NVSDK_NGX_Result D3D12_ReleaseFeature(NVSDK_NGX_Handle*) override;
    NVSDK_NGX_Result D3D12_GetFeatureRequirements(IDXGIAdapter*, const NVSDK_NGX_FeatureDiscoveryInfo*,
                                                NVSDK_NGX_FeatureRequirement*) override;
    NVSDK_NGX_Result D3D12_EvaluateFeature(ID3D12GraphicsCommandList*, const NVSDK_NGX_Handle*,
                                          NVSDK_NGX_Parameter*, PFN_NVSDK_NGX_ProgressCallback) override;
    NVSDK_NGX_Result D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter*) override;
    NVSDK_NGX_Result D3D12_GetCurrentSettings(NVSDK_NGX_Handle*, NVSDK_NGX_Parameter*) override;
  private:
    enum class DiagnosticStage { Init, Requirements, Populate, Create, Evaluate, Count };
    struct DiagnosticState
    {
        std::string_view gate;
        std::optional<NVSDK_NGX_Result> result;
        unsigned changes = 0, starts = 0;
    };
    // Called under ApiMutex. Each stage has a fixed output budget, independent
    // of the number of game frames or repeated failed API calls.
    bool ReportBoundary(DiagnosticStage stage, const char* gate, NVSDK_NGX_Result result);
    bool BeginCall(DiagnosticStage stage);
    void EndCall(DiagnosticStage stage, bool traced, NVSDK_NGX_Result result, bool nativeCall);
    static const char* StageName(DiagnosticStage stage);
    std::array<DiagnosticState, static_cast<size_t>(DiagnosticStage::Count)> diagnostics_ {};
    bool PrepareSession(); // Nonblocking; only binds exports after runtime startup.
    NVSDK_NGX_Result CompletePendingInitLocked();
    NVSDK_NGX_Result InitializeSessionLocked(unsigned long long, const wchar_t*, ID3D12Device*,
                                              const NVSDK_NGX_FeatureCommonInfo*, NVSDK_NGX_Version);
    // Destroy the worker before any state it accesses.
    std::unique_ptr<DanielProviderSession> session_;
    Microsoft::WRL::ComPtr<ID3D12Device> device_;
    std::unique_ptr<DanielInitRequest> initRequest_;
    std::uint64_t requestId_ = 0;
    bool pendingInit_ = false, stopped_ = false;
    NVSDK_NGX_Result initResult_ = NVSDK_NGX_Result_FAIL_NotInitialized;
    decltype(&NVSDK_NGX_D3D12_GetFeatureRequirements) requirements_ = nullptr;
    std::optional<NVSDK_NGX_Result> lastEvaluationResult_;
    std::jthread initWorker_;
};

