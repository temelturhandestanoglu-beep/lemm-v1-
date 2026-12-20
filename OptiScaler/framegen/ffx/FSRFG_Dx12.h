#pragma once
#include "SysUtils.h"
#include <optional>
#include <framegen/IFGFeature_Dx12.h>
#include <proxies/FfxApi_Proxy.h>
#include <shaders/format_transfer/FT_Dx12.h>
#include <shaders/hud_copy/HudCopy_Dx12.h>
#include <shaders/hudless_compare_compute/HCC_Dx12.h>
#include <shaders/reproject/Reproject_Dx12.h>

#include <ffx_framegeneration.h>

struct FfxModule;

class FSRFG_Dx12 : public virtual IFGFeature_Dx12
{
  private:
    std::optional<UINT64> _lastFrameId;
    // The callback can lag one or more presents. Publish only after submitting
    // Prepare, and never use a newer frame's guide status or scene-cut flag.
    // All access is guarded by _callbackResourceMutex, outside provider calls.
    struct PreparedFrames221
    {
        struct Frame
        {
            UINT64 id;
            bool finalImage;
            bool reset;
        };
        struct Slot
        {
            UINT64 generation = 0;
            std::optional<Frame> ready;
        } slots[BUFFER_COUNT] {};
        std::optional<UINT64> consumed;

        UINT64 Begin(UINT64 id)
        {
            auto& slot = slots[id % BUFFER_COUNT];
            slot.ready.reset();
            return ++slot.generation;
        }
        bool Publish(UINT64 generation, UINT64 id, bool finalImage, bool reset)
        {
            auto& slot = slots[id % BUFFER_COUNT];
            if (generation != slot.generation || (consumed && id <= *consumed))
                return false;
            slot.ready = Frame { id, finalImage, reset };
            return true;
        }
        std::optional<Frame> Consume(UINT64 id)
        {
            auto& slot = slots[id % BUFFER_COUNT];
            if (!slot.ready || slot.ready->id != id || (consumed && id <= *consumed))
                return std::nullopt;
            consumed = id;
            auto result = slot.ready;
            slot.ready.reset();
            return result;
        }
        void Cancel()
        {
            for (auto& slot : slots)
            {
                slot.ready.reset();
                ++slot.generation;
            }
            consumed.reset();
        }
    } _final221;
    bool _amdRetiring22 = false;
    const FfxModule* _amd22 = nullptr;
    const FfxModule& Api22() const;
    void BindAmdMfg22(IDXGIFactory* factory, ID3D12CommandQueue* queue);

    ffxContext _swapChainContext = nullptr;
    ffxContext _fgContext = nullptr;
    FfxApiSurfaceFormat _lastHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;
    FfxApiSurfaceFormat _usingHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;
    feature_version _version { 0, 0, 0 };

    bool _linkedHudlesDesc = false;

    uint32_t _maxRenderWidth = 0;
    uint32_t _maxRenderHeight = 0;

    // Callbacks run on FFX's thread, guards what they use against ReleaseResourceCopies
    std::mutex _callbackResourceMutex;

    // Dispatched in order on the same queue, one buffer is enough
    std::unique_ptr<HudCopy_Dx12> _hudCopy;
    std::unique_ptr<HCC_Dx12> _hudlessCompareCompute;

    std::unique_ptr<FT_Dx12> _hudlessTransfer[BUFFER_COUNT];
    ID3D12Resource* _hudlessCopyResource[BUFFER_COUNT] {};
    std::unique_ptr<FT_Dx12> _uiTransfer[BUFFER_COUNT];

    std::pair<InputDelta, uint64_t> _deltaSimToFake[BUFFER_COUNT];

    ID3D12GraphicsCommandList* _fgCommandList[BUFFER_COUNT] {};
    ID3D12CommandAllocator* _fgCommandAllocator[BUFFER_COUNT] {};

    static FfxApiResourceState GetFfxApiState(D3D12_RESOURCE_STATES state)
    {
        switch (state)
        {
        case D3D12_RESOURCE_STATE_COMMON:
            return FFX_API_RESOURCE_STATE_COMMON;
        case D3D12_RESOURCE_STATE_UNORDERED_ACCESS:
            return FFX_API_RESOURCE_STATE_UNORDERED_ACCESS;
        case D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE:
            return FFX_API_RESOURCE_STATE_COMPUTE_READ;
        case D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE:
            return FFX_API_RESOURCE_STATE_PIXEL_READ;
        case (D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE):
            return FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ;
        case D3D12_RESOURCE_STATE_COPY_SOURCE:
            return FFX_API_RESOURCE_STATE_COPY_SRC;
        case D3D12_RESOURCE_STATE_COPY_DEST:
            return FFX_API_RESOURCE_STATE_COPY_DEST;
        case D3D12_RESOURCE_STATE_GENERIC_READ:
            return FFX_API_RESOURCE_STATE_GENERIC_READ;
        case D3D12_RESOURCE_STATE_INDIRECT_ARGUMENT:
            return FFX_API_RESOURCE_STATE_INDIRECT_ARGUMENT;
        case D3D12_RESOURCE_STATE_RENDER_TARGET:
            return FFX_API_RESOURCE_STATE_RENDER_TARGET;
        default:
            return FFX_API_RESOURCE_STATE_COMMON;
        }
    }

    bool ExecuteCommandList(int index);
    bool FinalInputs221(const ffxDispatchDescFrameGenerationPrepare& input) const;
    ffxReturnCode_t DispatchProvider221(ffxDispatchDescFrameGeneration* params);
    bool Dispatch();
    void ConfigureFramePaceTuning();
    bool HudlessFormatTransfer(int index, ID3D12Device* device, DXGI_FORMAT targetFormat, Dx12Resource* resource);
    bool UIFormatTransfer(int index, ID3D12Device* device, ID3D12GraphicsCommandList* cmdList, DXGI_FORMAT targetFormat,
                          Dx12Resource* resource);

  protected:
    void ReleaseObjects() override final;
    void ReleaseResourceCopies() override final;
    void CreateObjects(ID3D12Device* InDevice) override final;

  public:
    // IFGFeature
    const char* Name() override final;
    feature_version Version() override final;
    HWND Hwnd() override final;

    void* FrameGenerationContext() override final;
    void* SwapchainContext() override final;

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

    bool Present() override final;

    bool SetResource(Dx12Resource* inputResource) override final;
    void SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) override final;

    ffxReturnCode_t PresentCallback(ffxCallbackDescFrameGenerationPresent* params);
    ffxReturnCode_t DispatchCallback(ffxDispatchDescFrameGeneration* params);

    FSRFG_Dx12() : IFGFeature_Dx12(), IFGFeature()
    {
        //
    }

    ~FSRFG_Dx12();

    // Inherited via IFGFeature_Dx12
    bool SetInterpolatedFrameCount(UINT interpolatedFrameCount) override;
    // bool HasReprojection() override final { return true; };
};
