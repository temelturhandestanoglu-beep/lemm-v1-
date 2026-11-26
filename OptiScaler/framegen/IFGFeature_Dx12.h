#pragma once
#include "SysUtils.h"
#include "IFGFeature.h"

#include <upscalers/IFeature.h>

#include <shaders/resource_flip/RF_Dx12.h>
#include <shaders/hudless_compare/HC_Dx12.h>
#include <shaders/render_ui/RUI_Dx12.h>
#include <shaders/reproject/Reproject_Dx12.h>

#include <misc/PresentDrawResources.h>
#include <mutex>
#include <dxgi1_6.h>
#include <d3d12.h>
#include <framegen/lifecycle/FrameBundle.h>
#include <framegen/lifecycle/FrameLifecycleDx12.h>

struct Dx12Resource
{
    FG_ResourceType type;
    ID3D12Resource* resource = nullptr;
    UINT top = 0;
    UINT left = 0;
    UINT64 width = 0;
    UINT height = 0;
    ID3D12GraphicsCommandList* cmdList = nullptr;
    D3D12_RESOURCE_STATES state = D3D12_RESOURCE_STATE_COMMON;
    FG_ResourceValidity validity = FG_ResourceValidity::ValidNow;

    // TODO: make private?
    ID3D12Resource* copy = nullptr;
    int frameIndex = -1;
    bool waitingExecution = false;
    bool nativeGameHudless = false; // only actual game API HUDless tags, never Hudfix/menu snapshots
    UINT64 nativeHudlessFrame = 0;
    UINT64 nativeHudlessSource = 0, nativeHudlessGeneration = 0;

    // A native Streamline input can supply linear or display-resolution depth.
    std::optional<uint32_t> streamlineDepthType;
    // Populated only by a verified frame adapter. An empty receipt is unknown,
    // never inferred from the provider's latest frame counter.
    FrameLifecycle::ResourceReceipt receipt{};
    FrameLifecycle::Dx12::RecordingUse103 copyProducer103;

    ID3D12Resource* GetResource() { return (copy == nullptr) ? resource : copy; }

    void RecordCopyReceipt(ID3D12GraphicsCommandList* recording, std::uint64_t generation)
    {
        const auto frame = receipt.identity;
        // This is a newly recorded output, not the source's completed image.
        // Preserve only the explicit same-call frame identity. The real ECL
        // observer supplies submission/fence proof later; no source fence is
        // relabelled as completion of this copy.
        receipt = {};
        receipt.identity = frame;
        receipt.resource = reinterpret_cast<std::uintptr_t>(GetResource());
        receipt.commandList = reinterpret_cast<std::uintptr_t>(recording);
        receipt.recordingGeneration = generation;
        receipt.trackedState = receipt.expectedState = state;
        receipt.stateKnown = copy != nullptr;
        receipt.lifetime = FrameLifecycle::ResourceLifetime::Owned;
        copyProducer103 = FrameLifecycle::Dx12::Uses().CaptureRecording(
            reinterpret_cast<std::uintptr_t>(recording), generation);
    }
};

struct LockedDx12Resource
{
    Dx12Resource* resource = nullptr;
    std::shared_lock<std::shared_mutex> lock;

    Dx12Resource* operator->() { return resource; }
    Dx12Resource& operator*() { return *resource; }

    explicit operator bool() const { return resource != nullptr; }
};

class IFGFeature_Dx12 : public virtual IFGFeature
{
  private:
    ID3D12GraphicsCommandList* _copyCommandList[BUFFER_COUNT] {};
    ID3D12CommandAllocator* _copyCommandAllocator[BUFFER_COUNT] {};

    bool InitCopyCmdList();
    void DestroyCopyCmdList();
    bool WaitForUIAllocator(UINT index);

  protected:
    // All derived FG providers share the same ordered, fenced UI submission.
    bool SubmitUICommandList(UINT index);
    void ReleasePresentCommandLists();
    bool RecoverSCSignal(UINT slot);
    bool OwnedRecordingRoom103(std::vector<FrameLifecycle::Dx12::RecordingUse103>& retired);
    bool EndOwnedRecording103(ID3D12GraphicsCommandList* list, ID3D12CommandAllocator* allocator,
                             std::vector<FrameLifecycle::Dx12::RecordingUse103>& retired);

    // One Present owns its command list until submission or exit. The lock
    // is acquired only by paths that actually record swap-chain GPU work.
    class SCRecording
    {
        IFGFeature_Dx12& owner;
        UINT preferred;
        UINT slot = BUFFER_COUNT;
        std::unique_lock<std::mutex> lock;

      public:
        SCRecording(IFGFeature_Dx12& owner, UINT preferred)
            : owner(owner), preferred(preferred), lock(owner._scRecordingMutex, std::defer_lock) {}
        ~SCRecording();
        ID3D12GraphicsCommandList* Get(UINT* recordingSlot = nullptr);
        // May be used after Get succeeds, until Submit or CancelEmpty.
        PresentDrawResources& Resources() { return owner._scDrawResources[slot]; }
        bool Submit();
        void CancelEmpty();
    };

    ID3D12Device* _device = nullptr;
    IDXGISwapChain* _swapChain = nullptr;
    ID3D12CommandQueue* _gameCommandQueue = nullptr;

    HWND _hwnd = NULL;

    UINT64 _fgFramePresentId = 0;
    UINT64 _lastFGFramePresentId = 0;

    ID3D12GraphicsCommandList* _scCommandList[BUFFER_COUNT] {};
    ID3D12CommandAllocator* _scCommandAllocator[BUFFER_COUNT] {};
    std::mutex _scRecordingMutex;
    bool _scSlotUnavailable[BUFFER_COUNT] {};
    UINT64 _scAllocatorFenceValues[BUFFER_COUNT] {};
    // Independent timelines prevent a later submission on another queue from
    // making an earlier physical allocator appear complete.
    ID3D12Fence* _scFences[BUFFER_COUNT] {};
    // Only populated after Execute succeeded and its Signal failed.
    ID3D12CommandQueue* _scUnsignaledQueues[BUFFER_COUNT] {};
    PresentDrawResources _scDrawResources[BUFFER_COUNT];
    std::vector<FrameLifecycle::Dx12::RecordingUse103> _scRetiredRecordings103[BUFFER_COUNT];
    bool _scEmptyRecording103[BUFFER_COUNT] {};

    ID3D12GraphicsCommandList* _uiCommandList[BUFFER_COUNT] {};
    ID3D12CommandAllocator* _uiCommandAllocator[BUFFER_COUNT] {};
    bool _uiCommandListResetted[BUFFER_COUNT] { false, false, false, false };
    std::vector<FrameLifecycle::Dx12::RecordingUse103> _uiRetiredRecordings103[BUFFER_COUNT];
    bool _uiEmptyRecording103[BUFFER_COUNT] {}, _uiSlotUnavailable103[BUFFER_COUNT] {};
    UINT64 _uiAllocatorFenceValues[BUFFER_COUNT] {};
    UINT64 _uiFenceValue = 0;
    ID3D12Fence* _uiFence = nullptr;
    HANDLE _uiFenceEvent = nullptr;

    std::unordered_map<FG_ResourceType, Dx12Resource> _frameResources[BUFFER_COUNT] {};
    std::unordered_map<FG_ResourceType, ID3D12Resource*> _resourceCopy[BUFFER_COUNT] {};
    std::shared_mutex _resourceMutex[BUFFER_COUNT];

    std::unique_ptr<RF_Dx12> _mvFlip;
    std::unique_ptr<RF_Dx12> _depthFlip;
    std::unique_ptr<HC_Dx12> _hudlessCompare;
    std::unique_ptr<RUI_Dx12> _renderUI;
    std::unique_ptr<Reproject_Dx12> _reproject;

    bool CreateBufferResource(ID3D12Device* InDevice, ID3D12Resource* InSource, D3D12_RESOURCE_STATES InState,
                              ID3D12Resource** OutResource, bool UAV = false, bool depth = false);
    bool CreateBufferResourceWithSize(ID3D12Device* device, ID3D12Resource* source, D3D12_RESOURCE_STATES state,
                                      ID3D12Resource** target, UINT width, UINT height, bool UAV, bool depth);
    void ResourceBarrier(ID3D12GraphicsCommandList* InCommandList, ID3D12Resource* InResource,
                         D3D12_RESOURCE_STATES InBeforeState, D3D12_RESOURCE_STATES InAfterState);
    bool CopyResource(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* source, ID3D12Resource** target,
                      D3D12_RESOURCE_STATES sourceState);

    void NewFrame() override final;
    bool FlipResource(Dx12Resource* resource);

    // Frees per frame copies and helper buffers, they get recreated on demand
    virtual void ReleaseResourceCopies();

    virtual bool CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue,
                                         DXGI_SWAP_CHAIN_DESC* desc, IDXGISwapChain** swapChain) = 0;
    virtual bool CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                          DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                          IDXGISwapChain1** swapChain) = 0;

  protected:
    virtual void ReleaseObjects() = 0;
    virtual void CreateObjects(ID3D12Device* InDevice) = 0;

  public:
    // UI the game recorded through the FSR FG present callback while FG is off or paused
    bool SubmitPendingUI();
    // Called under the swapchain owner's maintenance lease before native Resize.
    // Discards only this provider's completed recordings; never waits or resets
    // game-owned / SDK-private lists.
    bool PrepareForResize103() override;

  public:
    virtual void* FrameGenerationContext() = 0;
    virtual void* SwapchainContext() = 0;
    virtual HWND Hwnd() = 0;
    // Checked before a factory can resize or retire a published proxy.
    virtual bool CanEnterSwapchainFactory(bool) const { return true; }

    bool CreateSwapchain(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                         IDXGISwapChain** swapChain, bool readyToRelease);
    bool CreateSwapchain1(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd, DXGI_SWAP_CHAIN_DESC1* desc,
                          DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc, IDXGISwapChain1** swapChain,
                          bool readyToRelease);

    virtual void CreateContext(ID3D12Device* device, FG_Constants& fgConstants) = 0;
    virtual void EvaluateState(ID3D12Device* device, FG_Constants& fgConstants) = 0;

    virtual bool SetResource(Dx12Resource* inputResource) = 0;
    virtual void SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) = 0;

    ID3D12GraphicsCommandList* GetUICommandList(int index = -1);

    LockedDx12Resource GetResource(FG_ResourceType type, int index = -1);
    bool GetResourceCopy(FG_ResourceType type, D3D12_RESOURCE_STATES bufferState, ID3D12Resource* output);
    ID3D12CommandQueue* GetCommandQueue();

    bool HasResource(FG_ResourceType type, int index = -1) override final;

    const Reproject* GetReproject() const override { return _reproject.get(); };

    IFGFeature_Dx12() = default;
    virtual ~IFGFeature_Dx12()
    {
        ReleasePresentCommandLists();
        DestroyCopyCmdList();
    }
};
