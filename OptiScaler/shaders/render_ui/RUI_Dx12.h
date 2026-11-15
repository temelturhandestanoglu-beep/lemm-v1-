#pragma once

#include "SysUtils.h"
#include <misc/PresentDrawResources.h>

#include <d3d12.h>
#include <d3dx/d3dx12.h>
#include <dxgi1_6.h>
#include <shaders/Shader_Dx12Utils.h>
#include <shaders/Shader_Dx12.h>

struct RuiRegion
{
    UINT left = 0, top = 0;
    UINT64 width = 0;
    UINT height = 0, targetLeft = 0, targetTop = 0;
};

class RUI_Dx12 : public Shader_Dx12
{
  private:
    bool _pm = false;
    DXGI_FORMAT _pipelineFormat = DXGI_FORMAT_UNKNOWN;
    FrameDescriptorHeap _frameHeaps[BUFFER_COUNT];
    ID3D12Resource* _buffer[BUFFER_COUNT] {};
    ID3D12Resource* _uiBuffer[BUFFER_COUNT] {};

    bool EnsurePipeline(DXGI_FORMAT format);
    static void ResourceBarrier(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* resource,
                                D3D12_RESOURCE_STATES beforeState, D3D12_RESOURCE_STATES afterState);

  public:
    bool Dispatch(IDXGISwapChain3* sc, ID3D12GraphicsCommandList* cmdList, ID3D12Resource* ui,
                  D3D12_RESOURCE_STATES state, UINT recordingSlot, RuiRegion region,
                  PresentDrawResources& resources);

    bool IsPreMultipliedAlpha() const { return _pm; }

    RUI_Dx12(std::string InName, ID3D12Device* InDevice, bool preMultipliedAlpha);
    ~RUI_Dx12();
};
