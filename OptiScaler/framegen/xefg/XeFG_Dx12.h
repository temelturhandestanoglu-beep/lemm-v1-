#pragma once

#include <framegen/IFGFeature_Dx12.h>

#include <proxies/XeLL_Proxy.h>
#include <proxies/XeFG_Proxy.h>

#include "shaders/depth_invert/DI_Dx12.h"
#include "XeFG_DynamicCount.h"
#include "XeFG_DynamicCap.h"
#include "XeFG_DynamicSamples.h"
#include "XeFG_Capacity.h"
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
    xefg_swapchain_handle_t _fgContext = nullptr;

    uint32_t _width = 0;
    uint32_t _height = 0;
    bool _infiniteDepth = false;
    std::optional<bool> _haveHudless = std::nullopt;
    bool _uiComposition = false;
    XeFGCapacity _capacity;
    bool _capacityReady=false;
    bool _interpolationFailed = false; // SDK requires a new swapchain after non-argument count errors

    // The overlay can run inside the provider's Present while Mutex is held.
    // Its status readers must neither acquire that mutex nor call the provider.
    // Zero means that this context has no confirmed value/observation yet.
    std::atomic<int> _publishedCapacity { 0 };
    std::atomic<int> _requestedInterpolations { 0 };
    std::atomic<int> _acceptedInterpolations { 0 };
    std::atomic<unsigned> _lastPresentedFrames { 0 };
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
    bool DestroySwapchainContext();
    xefg_swapchain_d3d12_resource_data_t GetResourceData(FG_ResourceType type, int index = -1);

    bool Dispatch();

  protected:
    void ReleaseObjects() override final;
    void CreateObjects(ID3D12Device* InDevice) override final;

  public:
    // Uses a temporary context, works before our FG swapchain exists. Returns 0 on failure
    static int QueryMaxInterpolationCount(ID3D12Device* device);
    unsigned LastPresentedFrameCount();
    int InitializedCapacity();
    bool HasInitializedCapacity() const { return _publishedCapacity.load(std::memory_order_acquire) > 0; }
    int RequestedInterpolationCount() const { return _requestedInterpolations.load(std::memory_order_acquire); }
    int AcceptedInterpolationCount() const { return _acceptedInterpolations.load(std::memory_order_acquire); }
    unsigned ObservedPresentedFrameCount() const { return _lastPresentedFrames.load(std::memory_order_acquire); }
    // A single ticket pairs the existing provider query with its owning epoch.
    xefg::PresentTicket CapturePresentTicket();
    void PublishPresentStatus(const xefg::PresentTicket& ticket, xefg_swapchain_result_t result,
                              const xefg_swapchain_present_status_t& status);
    void PublishTelemetryPresent(const xefg::PresentTicket& ticket, bool presentSucceeded, xefg_swapchain_result_t result,
                                 const xefg_swapchain_present_status_t& status);

    // IFGFeature
    const char* Name() override final;
    feature_version Version() override final;
    HWND Hwnd() override final;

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
    // The native FFX observer holds a successful nonblocking FG mutex lease
    // through evaluation and resource tagging; normal callers use EvaluateState.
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
};
