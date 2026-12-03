#pragma once

#include "LegacyUpscaleBlit.h"
#include "BridgeCopyPolicy.h"
#include <telemetry/FrameDropTrace.h>
#include <dlssnr/backend/LegacyFrameHistory.h>
#include <memory>
#include <atomic>
#include "SysUtils.h"
#include <Config.h>

#include "dxgi1_6.h"
#include "d3d11_4.h"
#include "d3d12.h"

#include <vector>
#include "dx11_depth_crossing.h"
#include "dx11_scene_depth.h"
#include <framegen/GuideGapHold.h>

using Microsoft::WRL::ComPtr;

class DECLSPEC_UUID("23b064bb-482d-416c-93b1-829acedfb3d0") Dx11wDx12SC final : public IDXGISwapChain4
{
  public:
    Dx11wDx12SC(IDXGISwapChain* real, IDXGISwapChain4* fgSC, ID3D11Device* pDevice, HWND hWnd, UINT flags);
    virtual ~Dx11wDx12SC();
    uint32_t HostPresentBoundary(uint64_t generation);
    // A pending bridge copy still owns the provider's SDK swapchain. Creation
    // must not reuse that provider until final retirement has succeeded.
    static bool BeginFGCreation();
    static void EndFGCreation();
    static bool RetirePendingReleases();

    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID riid, void** ppvObject) override;
    ULONG STDMETHODCALLTYPE AddRef() override;
    ULONG STDMETHODCALLTYPE Release() override;

    HRESULT STDMETHODCALLTYPE SetPrivateData(REFGUID Name, UINT DataSize, const void* pData) override;
    HRESULT STDMETHODCALLTYPE SetPrivateDataInterface(REFGUID Name, const IUnknown* pUnknown) override;
    HRESULT STDMETHODCALLTYPE GetPrivateData(REFGUID Name, UINT* pDataSize, void* pData) override;
    HRESULT STDMETHODCALLTYPE GetParent(REFIID riid, void** ppParent) override;

    HRESULT STDMETHODCALLTYPE GetDevice(REFIID riid, void** ppDevice) override;

    HRESULT STDMETHODCALLTYPE Present(UINT SyncInterval, UINT Flags) override;
    HRESULT STDMETHODCALLTYPE GetBuffer(UINT Buffer, REFIID riid, void** ppSurface) override;
    HRESULT STDMETHODCALLTYPE SetFullscreenState(BOOL Fullscreen, IDXGIOutput* pTarget) override;
    HRESULT STDMETHODCALLTYPE GetFullscreenState(BOOL* pFullscreen, IDXGIOutput** ppTarget) override;
    HRESULT STDMETHODCALLTYPE GetDesc(DXGI_SWAP_CHAIN_DESC* pDesc) override;
    HRESULT STDMETHODCALLTYPE ResizeBuffers(UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT NewFormat,
                                            UINT SwapChainFlags) override;
    HRESULT STDMETHODCALLTYPE ResizeTarget(const DXGI_MODE_DESC* pNewTargetParameters) override;
    HRESULT STDMETHODCALLTYPE GetContainingOutput(IDXGIOutput** ppOutput) override;
    HRESULT STDMETHODCALLTYPE GetFrameStatistics(DXGI_FRAME_STATISTICS* pStats) override;
    HRESULT STDMETHODCALLTYPE GetLastPresentCount(UINT* pLastPresentCount) override;

    HRESULT STDMETHODCALLTYPE GetDesc1(DXGI_SWAP_CHAIN_DESC1* pDesc) override;
    HRESULT STDMETHODCALLTYPE GetFullscreenDesc(DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pDesc) override;
    HRESULT STDMETHODCALLTYPE GetHwnd(HWND* pHwnd) override;
    HRESULT STDMETHODCALLTYPE GetCoreWindow(REFIID refiid, void** ppUnk) override;
    HRESULT STDMETHODCALLTYPE Present1(UINT SyncInterval, UINT PresentFlags,
                                       const DXGI_PRESENT_PARAMETERS* pPresentParameters) override;
    BOOL STDMETHODCALLTYPE IsTemporaryMonoSupported(void) override;
    HRESULT STDMETHODCALLTYPE GetRestrictToOutput(IDXGIOutput** ppRestrictToOutput) override;
    HRESULT STDMETHODCALLTYPE SetBackgroundColor(const DXGI_RGBA* pColor) override;
    HRESULT STDMETHODCALLTYPE GetBackgroundColor(DXGI_RGBA* pColor) override;
    HRESULT STDMETHODCALLTYPE SetRotation(DXGI_MODE_ROTATION Rotation) override;
    HRESULT STDMETHODCALLTYPE GetRotation(DXGI_MODE_ROTATION* pRotation) override;

    HRESULT STDMETHODCALLTYPE SetSourceSize(UINT Width, UINT Height) override;
    HRESULT STDMETHODCALLTYPE GetSourceSize(UINT* pWidth, UINT* pHeight) override;
    HRESULT STDMETHODCALLTYPE SetMaximumFrameLatency(UINT MaxLatency) override;
    HRESULT STDMETHODCALLTYPE GetMaximumFrameLatency(UINT* pMaxLatency) override;
    HANDLE STDMETHODCALLTYPE GetFrameLatencyWaitableObject(void) override;
    HRESULT STDMETHODCALLTYPE SetMatrixTransform(const DXGI_MATRIX_3X2_F* pMatrix) override;
    HRESULT STDMETHODCALLTYPE GetMatrixTransform(DXGI_MATRIX_3X2_F* pMatrix) override;

    UINT STDMETHODCALLTYPE GetCurrentBackBufferIndex(void) override;
    HRESULT STDMETHODCALLTYPE CheckColorSpaceSupport(DXGI_COLOR_SPACE_TYPE ColorSpace,
                                                     UINT* pColorSpaceSupport) override;
    HRESULT STDMETHODCALLTYPE SetColorSpace1(DXGI_COLOR_SPACE_TYPE ColorSpace) override;
    HRESULT STDMETHODCALLTYPE ResizeBuffers1(UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT Format,
                                             UINT SwapChainFlags, const UINT* pCreationNodeMask,
                                             IUnknown* const* ppPresentQueue) override;

    HRESULT STDMETHODCALLTYPE SetHDRMetaData(DXGI_HDR_METADATA_TYPE Type, UINT Size, void* pMetaData) override;

  private:
    bool _FinishFinalRelease();
    bool _finalReleaseFailed = false;
    bool _finalReleasePrepared = false;
    bool _finalReleaseDetached = false;
    bool _finalReleaseImage = false;
    DlssNr::LegacyFrame::SourceStamp _finalReleaseSource {};
    Dx11wDx12SC* _nextFinalRelease = nullptr;
    ComPtr<ID3D12Resource> _finalReleaseMotion, _finalReleaseDepth;
    bool _PrepareHostNativeFallback();
    bool _EnableHostNativeFallback();
    void _RestoreHostHiddenWindow();
    HRESULT _PresentHostNative(UINT interval, UINT flags);
    bool _hostFallbackPrepared = false, _hostNativeFallback = false, _hostNativePresented = false;
    HWND _hostFallbackWindow = nullptr, _hostFallbackParent = nullptr;
    LONG_PTR _hostFallbackStyle = 0, _hostFallbackExStyle = 0;
    RECT _hostFallbackRect {};
    // Unsafe SDK retirement is terminal for live switching. Retain these objects
    // for the process lifetime instead of freeing resources still owned by an SDK.
    IFGFeature_Dx12* _hostUnsafeProvider = nullptr;
    IDXGISwapChain4* _hostUnsafeChain = nullptr;
    bool _InitInteropObjects();
    bool _RequestSharedBackBuffer(UINT index);
    bool _CopyDx11BackBufferToShared(UINT index, Lemmylevni::Telemetry::FrameDrop::Frame* trace = nullptr);
    bool _WaitDx11ThenDx12();
    bool _CopyDx11SharedToDx12FGBackBuffer(UINT dx11Index, Lemmylevni::Telemetry::FrameDrop::Frame* trace = nullptr);
    bool _WaitForCopyQueueIdle();
    HRESULT _BridgeFailure(UINT interval, UINT flags, const char* step);
    bool _RecoverCopyTimeline();
    void _ReleaseInteropBackBuffers();
    void _ReleaseInteropObjects();
    void _RefreshCachedSwapchainDesc();
    bool _ResizeFgToReal();
    UINT _GetDx11BackBufferIndexForPresent() const;
    void _AdvanceFakeBackBufferIndex();
    bool _WaitForInteropCopyOnPresentQueue();

    IDXGISwapChain* _real = nullptr;
    IDXGISwapChain1* _real1 = nullptr;
    IDXGISwapChain2* _real2 = nullptr;
    IDXGISwapChain3* _real3 = nullptr;
    IDXGISwapChain4* _real4 = nullptr;

    IDXGISwapChain4* _fgSwapChain = nullptr;

    int _id = 0;
    LONG _refcount = 1;
    UINT _lastFlags = 0;

    IFGFeature_Dx12* _fg = nullptr;

    ID3D11Device* _dx11Device = nullptr;
    ID3D11Device5* _dx11Device5 = nullptr;
    ID3D11DeviceContext* _dx11Context = nullptr;
    ID3D11DeviceContext4* _dx11Context4 = nullptr;

    ID3D12Device* _dx12Device = nullptr;
    ID3D12CommandQueue* _dx12CommandQueue = nullptr;
    std::vector<ID3D12CommandAllocator*> _copyAllocators;
    std::vector<ID3D12GraphicsCommandList*> _copyCommandLists;

    UINT64 _lastInteropCopyFenceValue = 0;

    std::vector<UINT64> _copyAllocatorFenceValues;
    std::vector<UINT64> _sourceReadFenceValues;
    BridgeCopy::Timeline _copyTimeline;
    BridgeCopy::Recovery _bridgeRecovery;
    ULONGLONG _copyWaitStarted = 0;
    UINT _copyWaitRemaining = BridgeCopy::PresentWaitBudgetMs;
    HANDLE _copyFenceEvent = nullptr;

    ID3D12Fence* _copyFence = nullptr;
    UINT64 _copyFenceValue = 0;

    ID3D11Fence* _dx11Fence = nullptr;
    HANDLE _dx11FenceEvent = nullptr;
    ID3D12Fence* _dx12SharedFence = nullptr;
    HANDLE _sharedFenceHandle = nullptr;
    UINT64 _sharedFenceValue = 1;

    std::vector<ID3D11Texture2D*> _sharedDx11BackBufferCopies;
    std::vector<ID3D12Resource*> _openedDx11BackBuffers;
    std::vector<HANDLE> _sharedBackBufferHandles;
    std::vector<D3D12_RESOURCE_STATES> _openedDx11BackBufferStates;

    UINT _bufferCount = 0;
    UINT _currentFakeIndex = 0;
    DXGI_FORMAT _bufferFormat = DXGI_FORMAT_UNKNOWN;
    bool _interopInitialized = false;
    // Frames in a row Present could not cross to the D3D12 swapchain, and whether the last one failed on its size.
    UINT _presentFallbacks = 0;
    UINT _guideMisses = 0;
    Lemmylevni::GuideGapHold::Tracker _guideGap;
    ULONGLONG _lastGuideWarningMs = 0;
    // First ANR use only: motion, depth, then the first accepted pair's visible Present.
    std::atomic<std::uint32_t> _anrFirstUseStages { 0 };
    // When the game's last Present returned: what the game renders in until the next one is XeFG's frame time.
    double _presentReturnedMs = 0;
    std::uint64_t _dropSequence = 0;
    bool _fgSizeDiffers = false;
    // FSR upscaling for legacy games: the D3D12 swapchain takes the window's size while the game's stays smaller.
    std::unique_ptr<LegacyUpscale::Blit> _upscale;
    bool _upscaleActive = false, _upscaleFailed = false;
    bool _UpscaleTarget(UINT realWidth, UINT realHeight, UINT& width, UINT& height);
    // The bridge host's scene depth for the final-image guides (dx11_depth_crossing.h).
    Dx11DepthCrossing _depthCrossing;

    HWND _handle = nullptr;
};
