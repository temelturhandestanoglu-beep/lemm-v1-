#pragma once

#include <framegen/IFGFeature_Dx12.h>
#include <framegen/dlssg/DLSSG_Common.h>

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
    uint32_t _guideHoldSince = 0;
    uint32_t _guideFreeAttempt = 0;
    bool GuideHoldExpired() const;
    void ReleaseGuideHold(bool forceRetry);

    bool Dispatch(sl::FrameToken*& frameToken);

  protected:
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
    // Host live transition: checked off first, then free after the client queues drain.
    void PauseForMissingHostGuides();
    bool HostGuidePresentSafe() const;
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
            (!DanielPresentSafe() || (_guideFormat.Pending() && !_danielOffConfirmed.load())))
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
