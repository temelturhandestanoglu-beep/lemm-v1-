#pragma once
#include <d3d12.h>
#include <d3dx/d3dx12.h>
#include <shaders/Shader_Dx12Utils.h>
#include <shaders/Shader_Dx12.h>
#include <framegen/lifecycle/TemporalSubmission104.h>

#define AE_NUM_OF_HEAPS 4

// Computes an FSR2 style auto exposure from the renderSize part of color into a 1x1 R32_FLOAT texture
class AE_Dx12 : public Shader_Dx12
{
  private:
    struct InternalConstants
    {
        uint32_t RenderWidth;
        uint32_t RenderHeight;
        uint32_t GroupCountX;
        uint32_t GroupCount;
        float DeltaTime;
        uint32_t Reset;
        uint32_t PassIndex;
        float PreExposure;
    };

    FrameDescriptorHeap _frameHeaps[AE_NUM_OF_HEAPS];
    FrameDescriptorHeap _fallbackHeaps104[AE_NUM_OF_HEAPS];
    ID3D12PipelineState* _fallbackPipeline104 = nullptr;

    struct PhysicalSlot104
    {
        ID3D12Resource* data = nullptr;
        ID3D12Resource* exposure = nullptr;
        uint32_t elements = 0;
    };
    PhysicalSlot104 _slots104[AE_NUM_OF_HEAPS];
    unsigned _slot104 = 0;
    struct TemporalState104;
    std::shared_ptr<TemporalState104> _temporal104;
    // Borrowed alias to the last successful Dispatch only.
    ID3D12Resource* _exposure = nullptr;

    bool CreateRootSignature(ID3D12Device* InDevice);
    bool EnsureDataBuffer(uint32_t InElements);
    bool PrepareTemporal104(ID3D12GraphicsCommandList* list, FrameDescriptorHeap& heap,
                            ID3D12Resource* color);

  public:
    // Leaves Exposure() in NON_PIXEL_SHADER_RESOURCE
    bool Dispatch(ID3D12GraphicsCommandList* InCmdList, ID3D12Resource* InColor, uint32_t InRenderWidth,
                  uint32_t InRenderHeight, float InPreExposure, float InDeltaTimeSeconds, bool InReset);

    ID3D12Resource* Exposure() { return _exposure; }
    // Called only when custom AE cannot be recorded. Writes the current active
    // render rectangle to the real output; no exposure/history or settings change.
    bool Fallback(ID3D12GraphicsCommandList* list, ID3D12Resource* color, ID3D12Resource* output,
                  uint32_t renderWidth, uint32_t renderHeight);

    AE_Dx12(std::string InName, ID3D12Device* InDevice);

    ~AE_Dx12();
};
