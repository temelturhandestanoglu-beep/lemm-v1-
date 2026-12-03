#pragma once
#include "XeFGMemoryTelemetry.h"
#include "XeFGInputUses103.h"
#include <framegen/lifecycle/ProviderInput103.h>

#include <framegen/IFGFeature_Dx12.h>

#include <proxies/XeLL_Proxy.h>
#include <proxies/XeFG_Proxy.h>

#include "shaders/depth_invert/DI_Dx12.h"
#include "XeFG_DynamicCount.h"
#include "XeFG_DynamicCap.h"
#include "XeFG_DynamicSamples.h"
#include "XeFG_Capacity.h"
#include "XeFGFrameAdmission.h"
#include "XeFGCutContinuity.h"
#include "XeFGPresentObservation.h"
#include "XeFGTagReject.h"
#include "XeFGAdmissionRecovery.h"
#include <atomic>

#include <xell.h>
#include <xell_d3d12.h>
#include <xefg_swapchain.h>
#include <xefg_swapchain_d3d12.h>
#include <xefg_swapchain_debug.h>

namespace Lemmylevni::Telemetry { enum class Issue; }

class XeFG_Dx12 : public virtual IFGFeature_Dx12
{
  private:
    xefg_swapchain_handle_t _swapChainContext = nullptr;
    // A retained handle after failed cleanup is not a completed XeLL attachment.
    bool _swapChainContextReady = false;
    // Only this context's successful acquire may release the shared XeLL owner.
    bool _xefgXellAcquired = false;
    std::atomic<bool> _destroyCallInProgress { false };
    // A failed SDK Destroy does not certify that the retained context still works.
    std::atomic<bool> _swapchainDestroyUncertain { false };
    enum class SdkGeneration { Off, On, LatencyOnly, Uncertain };
    std::atomic<SdkGeneration> _sdkGeneration { SdkGeneration::Off };
    xefg_swapchain_result_t SetSdkEnabled(bool enabled, bool* deferred = nullptr);
    xefg::GenerationAccess _generationAccess;
    xefg::PresentObservation _presentObservation;
    xefg_swapchain_handle_t _fgContext = nullptr;

    uint32_t _width = 0;
    uint32_t _height = 0;
    bool _infiniteDepth = false;
    bool _initializedReversedDepth = false;
    bool _slInputFlagsKnown=false;
    uint32_t _slInputFlags=0;
    std::optional<bool> _haveHudless = std::nullopt;
    bool _uiComposition = false;
    XeFGCapacity _capacity;
    bool _capacityReady=false;
    bool _interpolationFailed = false; // Blocked until successful swapchain initialization after a fatal SDK error.

    // The overlay can run inside the provider's Present while Mutex is held.
    // Its status readers must neither acquire that mutex nor call the provider.
    // Zero means that this context has no confirmed value/observation yet.
    std::atomic<int> _publishedCapacity { 0 };
    std::atomic<int> _requestedInterpolations { 0 };
    std::atomic<int> _acceptedInterpolations { 0 };
    std::atomic<unsigned> _lastPresentedFrames { 0 };
    std::atomic<uint64_t> _contextCreates { 0 };
    std::atomic<uint64_t> _contextDestroys { 0 };
    std::atomic<uint64_t> _guideFormatChanges { 0 };
    std::atomic<uint64_t> _missingGuideFrames { 0 };
    std::atomic<uint64_t> _presentedInterpolations { 0 };
    std::atomic<DXGI_FORMAT> _motionFormat { DXGI_FORMAT_UNKNOWN };
    std::atomic<DXGI_FORMAT> _depthFormat { DXGI_FORMAT_UNKNOWN };
    void ResetPresentState();
    xefg::MemoryTelemetry _memoryTelemetry;
    void ObserveMemoryBudget(ID3D12Device* device);
    void ClearPublishedContext();
    void ResetPublishedState();
    void PublishInitializedCapacity();
    void PublishTelemetryFailure(Lemmylevni::Telemetry::Issue issue);

    // Dynamic MFG
    XeFG_DynamicCount _dynamicCount;
    XeFG_DynamicCap _dynamicCap; // with "Use target as cap": holds the target, no rounding band, no 1X
    xefg::DynamicSamples _dynamicSamples;
    bool _dynamicActive = false;
    bool _dynamicCapActive = false;
    double _dynamicLogMs = 0.0;
    int _refreshRate = 0;
    double _refreshCheckedMs = 0.0;
    float DisplayRefreshFps(double nowMs);
    void SetGenerationOff(bool off); // Dynamic MFG 1X
    float DynamicTargetFps(double nowMs);

    std::unique_ptr<DI_Dx12> _depthInvert;

    static void xefgLogCallback(const char* message, xefg_swapchain_logging_level_t level, void* userData);

    bool CreateSwapchainContext(ID3D12Device* device);
    bool PrepareSwapchainInitialization();
    bool DestroySwapchainContext();
    bool TryDeactivate(); // SDK Off acknowledgement, never a proxy-retirement result.
    xefg_swapchain_d3d12_resource_data_t GetResourceData(FG_ResourceType type, int index = -1);

    std::atomic<std::uint64_t> _admissionEpoch{1};
    uint32_t _sdkIdHighWatermark=0;
    std::atomic<uint64_t> _sdkContextGeneration{0};
    void NoteSdkIdAttempt(uint32_t id) { _sdkIdHighWatermark=std::max(_sdkIdHighWatermark,id); }
    std::atomic<std::uintptr_t> _presentOwnerIdentity{0}; // borrowed identity, valid only for this publication epoch
    static std::uintptr_t PresentOwnerIdentity(IUnknown* source);
    xefg::SlotAdmission _admissionSlots[BUFFER_COUNT] {};
    xefg::InputUses103 _inputUses103;
    // Borrowed from the live native swapchain; each exposed input lease takes
    // its own strong reference before passing the resource to the SDK.
    ID3D12CommandQueue* _applicationCommandQueue103=nullptr;
    xefg::FrameKey _preparedFrame {};
    bool _presentPrepared=false, _admissionSuppressed=false, _admissionFailed=false;
    std::uint64_t _suppressedThrough=0, _successfulPresents=0, _probeCompleteSerial=0;
    bool _admissionRejected=false;
    // 1.1.7.2: a failed SetEnabled on the admission path (see XeFGAdmissionRecovery.h).
    xefg::AdmissionRecovery::Tracker _admissionRecovery;
    void NoteAdmissionFailure(int result, const char* where);
    bool TryRecoverAdmission();
    xefg::TagRejectLog _tagRejects;
    xefg::CutContinuity _finalImageContinuity;
    bool SetResourceInternal(Dx12Resource* resource);
    bool Dispatch(const xefg::FrameKey& key, const std::unique_lock<std::shared_mutex>& resourceLock);
    bool OpenAdmissionSlot(int index);
    xefg::ColorRect DisplayRegion() const;
    xefg::ColorRect ColorRegion(unsigned index) const;
    bool TagStoredResource(FG_ResourceType type, const xefg::FrameKey& key);
    bool InputProducersReady103(const xefg::FrameKey& key);
    bool RearmAdmission();

  protected:
    void ReleaseObjects() override final;
    void CreateObjects(ID3D12Device* InDevice) override final;

  public:
    // G1 diagnostics (read-only): last reason SetResourceInternal declined a tag and per-reason counts.
    xefg::TagReject LastTagReject() const { return _tagRejects.Last(); }
    std::uint64_t TagRejectCount(xefg::TagReject reason) const { return _tagRejects.Count(reason); }
    bool AdmissionSuppressed() const { return _admissionSuppressed; }
    // G3 (read-only, present thread): presents that carried a frame Dispatch() prepared, since the last
    // ResetPresentState. Non-zero means XeFG dispatched at least once.
    std::uint64_t SuccessfulPresents() const { return _successfulPresents; }
    // Uses a temporary context, works before our FG swapchain exists. Returns 0 on failure
    static int QueryMaxInterpolationCount(ID3D12Device* device);
    unsigned LastPresentedFrameCount();
    int InitializedCapacity();
    bool HasInitializedCapacity() const { return _publishedCapacity.load(std::memory_order_acquire) > 0; }
    int RequestedInterpolationCount() const { return _requestedInterpolations.load(std::memory_order_acquire); }
    int AcceptedInterpolationCount() const { return _acceptedInterpolations.load(std::memory_order_acquire); }
    unsigned ObservedPresentedFrameCount() const { return _lastPresentedFrames.load(std::memory_order_acquire); }
    struct PresentSource
    {
        std::uintptr_t owner=0;
        std::uint64_t epoch=0;
        bool foreign=false;
        explicit operator bool() const { return owner != 0 && epoch != 0; }
    };
    PresentSource QualifyPresentSource(IDXGISwapChain* source) const;
    xefg::NativePresentKey NativeKey(const PresentSource& source) const
    {
        if (!source || source.owner != _presentOwnerIdentity || source.epoch != _admissionEpoch) return {};
        return { this, source.owner, source.epoch, _sdkContextGeneration };
    }
    xefg::NativePresentKey SdkPresentKey(IDXGISwapChain* entry) const
    {
        // Canonical identity also matches the native inner wrapper on XeFG.
        // Select the producer role without COM callbacks before its lifecycle
        // lease. The canonical source is qualified only inside that lease.
        if (!entry || entry != _swapChain || !_swapChainContext || !_swapChainContextReady ||
            _swapchainDestroyUncertain) return {};
        return { this, _presentOwnerIdentity, _admissionEpoch, _sdkContextGeneration };
    }
    bool IsSdkPresentEntry(IDXGISwapChain* entry, const PresentSource& source,
                           const xefg::NativePresentKey& key) const
    {
        return key && key == SdkPresentKey(entry) && key == NativeKey(source);
    }
    bool PresentSafe(bool prepared) const;
    xefg::GenerationAccess* GenerationAccess() { return &_generationAccess; }
    xefg::PresentObservation* Observation() { return &_presentObservation; }
    struct PresentTicket
    {
        xefg::PresentTicket sample {};
        xefg::FrameKey frame {};
        std::uintptr_t sourceOwner=0;
        bool prepared=false;
    };
    void ObserveInputPresent103(const PresentTicket& ticket,bool matches);
    std::uint64_t BeginFinalImageSource(const PresentSource& source,DlssNr::LegacyFrame::SourceStamp stamp);
    bool PrepareFinalImageReset(const xefg::FrameKey& key,xefg::SourceFrame source,const xefg::SceneCutEvidence& cut);
    void AcknowledgeFinalImage(const PresentTicket& ticket,HRESULT originalResult,bool sdkRetainedReset);
    uint64_t StreamlineStatusGeneration() const { return _streamlineStatusGeneration.load(std::memory_order_acquire); }
    uint64_t SdkContextGeneration() const { return _sdkContextGeneration; }
    std::optional<uint32_t> UsedSdkIdWatermark() const { return _presentOwnerIdentity ? std::optional(_sdkIdHighWatermark) : std::nullopt; }
    bool CanRestoreRetainedSwapchain() const;
    bool RebindRetainedSwapchain(IDXGISwapChain* swapchain, void* context, std::uint64_t sdkGeneration,
                                std::uintptr_t queueOwnerIdentity);
    bool MatchesStreamlineConventions(bool reversed, bool jittered, bool highRes) const
    {
        return _slInputFlagsKnown && reversed == ((_slInputFlags & XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH) != 0) &&
            jittered == ((_slInputFlags & XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV) != 0) &&
            highRes == ((_slInputFlags & XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV) != 0);
    }
    // Caller holds the existing FG ownership lease. Bind before any SDK tag.
    std::optional<xefg::FrameKey> BindSourceFrame(std::uint64_t sourceSerial, std::uint32_t sdkId);
    bool SetSourceInfiniteDepth(const xefg::FrameKey& key, bool infinite);
    bool SetResourceForFrame(const xefg::FrameKey& key, Dx12Resource* resource);
    std::optional<xefg::FrameKey> AcceptedSourceFrame() const;
    bool Present(const xefg::FrameKey& key);
    bool SuppressAdmission();
    bool RecoverableAdmission() const { return !_admissionFailed && (_admissionRejected || _admissionSuppressed); }
    void SkipPresentAdmission();
    void BeginPresentAdmission();
    PresentTicket CapturePresentTicket(IDXGISwapChain* source);
    PresentTicket CapturePresentTicket(const PresentSource& source);
    bool QualifyPresentReceipt(const PresentTicket& ticket, HRESULT originalResult) const;
    bool PublishPresentStatus(const PresentTicket& ticket, HRESULT originalResult, xefg_swapchain_result_t result,
                              const xefg_swapchain_present_status_t& status);
    void PublishTelemetryPresent(const PresentTicket& ticket, HRESULT originalResult, xefg_swapchain_result_t result,
                                 const xefg_swapchain_present_status_t& status);

    // IFGFeature
    const char* Name() override final;
    feature_version Version() override final;
    HWND Hwnd() override final;
    bool CanEnterSwapchainFactory(bool hasPublishedSwapchain) const override final;
    ID3D12CommandQueue* GuideReadQueue(IDXGISwapChain* chain);

    // IFGFeature_Dx12
    bool CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                 IDXGISwapChain** swapChain) override final;
    bool CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                  DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                  IDXGISwapChain1** swapChain) override final;

    bool ReleaseSwapchain(HWND hwnd) override final;

    void CreateContext(ID3D12Device* device, FG_Constants& fgConstants) override final;
    void Activate() override final;
    void Deactivate() override final;
    void DestroyFGContext() override final;
    bool Shutdown() override final;

    void EvaluateState(ID3D12Device* device, FG_Constants& fgConstants) override final;
    // Caller must hold an actually acquired FG lease and retains ownership on every return.
    // Native final-image and modern input callers hold it through their remaining work;
    // standalone callers use the synchronized EvaluateState wrapper.
    void EvaluateStateUnderLock(ID3D12Device* device, FG_Constants& fgConstants);

    bool Present() override final;

    bool SetResource(Dx12Resource* inputResource) override final;
    void SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) override final;

    void* FrameGenerationContext() override final;
    void* SwapchainContext() override final;

    XeFG_Dx12() : IFGFeature_Dx12(), IFGFeature()
    {
        if (XeFGProxy::Module() == nullptr)
            XeFGProxy::InitXeFG();
    }

    ~XeFG_Dx12();

    // Inherited via IFGFeature_Dx12
    bool SetInterpolatedFrameCount(UINT interpolatedFrameCount) override;

  private:
    // Read-only menu observation invalidation; never a render-admission gate.
    std::atomic<uint64_t> _streamlineStatusGeneration{1};
    // Reject synchronous/reentrant teardown; not a general provider lifetime lock.
    std::atomic<bool> _shutdownInProgress{false};
};
