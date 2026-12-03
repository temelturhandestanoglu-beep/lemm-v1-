#pragma once

#include <framegen/IFGFeature_Dx12.h>
#include <framegen/dlssg/DLSSG_Common.h>
#include <framegen/dlssg/DLSSGInputUses103.h>
#include <misc/QueueIdle.h>

// DLSSG_Common overriding IFGFeature next to the API base is intended (C4250)
#pragma warning(push)
#pragma warning(disable : 4250)

class DLSSG_Dx12 : public virtual IFGFeature_Dx12, public DLSSG_Common
{
  private:
    uint32_t _width = 0;
    uint32_t _height = 0;
    std::optional<bool> _haveHudless = std::nullopt;

    // One format per SDK viewport, shared by all ring slots of this provider.
    OwnedMutex _hudlessWrite;
    DXGI_FORMAT _hudlessFormat = DXGI_FORMAT_UNKNOWN;

    ID3D12Fence* dlssgFence[BUFFER_COUNT] = {};
    // Explicit state keeps tick zero valid; unsigned elapsed time handles wrap.
    bool _guideHolding = false;
    bool _guideOffConfirmed = false;
    bool _guideRetiring = false;
    bool _guideHoldUsesPoll = false;
    enum class GuidePresentState : unsigned char { Open, NeedsOff, Changing };
    std::atomic<GuidePresentState> _guidePresentState { GuidePresentState::Open };
    // The FG owner keeps the lifecycle fields above under its existing lease.
    // Native workers read only this publication. Both it and NativeUse's count
    // use seq_cst: close admission before checking the count; readers increment
    // before checking admission. Neither side can miss the other and proceed.
    class GuidePresentUpdate
    {
        DLSSG_Dx12& _owner;
        bool _ownsLease = false;
        bool _publish = false;
        bool _admitted = false;
      public:
        explicit GuidePresentUpdate(DLSSG_Dx12& owner, bool allowNested = true) : _owner(owner)
        {
            // Public host/retirement callers do not always own the FG lease.
            // Borrow only this thread's lease; a foreign owner is never nested.
            if (!owner.Mutex.isOwnedByCurrentThread())
            {
                if (!owner.Mutex.try_lock(539))
                    return;
                _ownsLease = true;
            }
            if (!allowNested && owner._guidePresentState.load() == GuidePresentState::Changing)
                return;
            _publish = owner._guidePresentState.exchange(GuidePresentState::Changing) != GuidePresentState::Changing;
            _admitted = true;
        }
        ~GuidePresentUpdate()
        {
            // Nested retirement/free calls must not reopen the outer update.
            if (_publish)
                _owner._guidePresentState.store(_owner._guideHolding && !_owner._guideOffConfirmed ?
                    GuidePresentState::NeedsOff : GuidePresentState::Open);
            if (_ownsLease)
                _owner.Mutex.unlockThis(539);
        }
        explicit operator bool() const { return _admitted; }
        bool NativeIdle() const { return !_owner._guideFormat.NativeInUse(); }
        GuidePresentUpdate(const GuidePresentUpdate&) = delete;
        GuidePresentUpdate& operator=(const GuidePresentUpdate&) = delete;
    };
    uint32_t _guideHoldSince = 0;
    uint32_t _guideFreeAttempt = 0;
    std::optional<QueueIdle> _guideRetireIdle;
    bool GuideHoldExpired() const;
    void ReleaseGuideHold(bool forceRetry);
    void DeactivateUnderLock();
    bool FreeGuideResources();

    bool Dispatch(sl::FrameToken*& frameToken);
    DLSSGInputUses103 _inputUses103;
    DLSSGInputUses103::Key InputOwner103(std::uint64_t frame = 0) const;
    void BeginInputPresent103(std::uint64_t id) override;
    bool NeedsInputPresent103(std::uint64_t id) const override;
    void CaptureInputPresent103(std::uint64_t id, const sl::DLSSGState& state) override;
    void EndInputPresent103(std::uint64_t id, bool attributable) override;

  protected:
    bool ApplyOptions(const sl::DLSSGOptions& options, bool gameMarkersReachStreamline, uint64_t dispatchEpoch = 0,
                      const DlssgOptions::IdleShutdown* idleShutdown = nullptr) override final;
    void ReleaseObjects() override final;
    bool TryReleaseObjects(bool cleanupRenderTarget);
    void CreateObjects(ID3D12Device* InDevice) override final;

  public:
    HWND Hwnd() override final;

    // IFGFeature_Dx12
    bool CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                 IDXGISwapChain** swapChain) override final;
    bool CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                  DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                  IDXGISwapChain1** swapChain) override final;

    bool ReleaseSwapchain(HWND hwnd) override final;
    // Final-image guide transition (native and host): checked off first,
    // current-frame recovery, then free after the existing bounded hold expires.
    void PauseForMissingHostGuides();
    bool HostGuidePresentSafe() const;
    // The native caller holds this provider's Present lease.
    bool GuideHoldActive() const { return _guideHolding || _pendingDisable.load(std::memory_order_acquire) != 0; }
    bool PrepareDanielPresentation() override final;
    void Deactivate() override final;
    bool SuspendForHostSwitch();
    bool FreeForHostSwitch();

    void CreateContext(ID3D12Device* device, FG_Constants& fgConstants) override final;
    void DestroyFGContext() override final;
    bool TryDestroyFGContext() override final;
    bool Shutdown() override final;

    void EvaluateState(ID3D12Device* device, FG_Constants& fgConstants) override final;
    // The caller retains this provider's FG mutex through final-image Present.
    void EvaluateStateUnderLock(ID3D12Device* device, FG_Constants& fgConstants);

    bool Present() override final;
    bool PresentWithToken(sl::FrameToken*& frameToken);
    template<class Forward> HRESULT ForwardWithGuideSafety(Forward&& forward, bool ownerIdentityKnown = true,
                                                           const GuideFormatState::NativeMask* inherited = nullptr)
    {
        const auto generation = streamlineInputGeneration.Get();
        const auto chain = ownerIdentityKnown ? State::Instance().currentFGSwapchain : nullptr;
        GuideFormatState::NativeUse native(_guideFormat, generation, chain);
        if (!(inherited && inherited->Grants(_guideFormat, generation, chain)) &&
            (!HostGuidePresentSafe() || !DanielPresentSafe() ||
             (_guideFormat.Pending() && !_danielOffConfirmed.load())))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        return forward();
    }

    bool SetResource(Dx12Resource* inputResource) override final;
    void SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) override final;

    void* FrameGenerationContext() override final;
    void* SwapchainContext() override final;

    DLSSG_Dx12() : IFGFeature_Dx12(), DLSSG_Common(), IFGFeature()
    {
        if (StreamlineProxy::Module() == nullptr)
            StreamlineProxy::LoadStreamline();

        if (StreamlineProxy::Module() != nullptr && !StreamlineProxy::IsD3D12Inited() &&
            State::Instance().currentD3D12Device != nullptr)
        {
            StreamlineProxy::InitWithD3D12(State::Instance().currentD3D12Device);
        }
    }

    ~DLSSG_Dx12();

  private:
    bool _previousDanielIdle = false;
    bool DeactivateForIdle(bool consecutive);
};

#pragma warning(pop)
