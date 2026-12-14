#pragma once
#include <d3d12.h>
#include <wrl/client.h>
#include <cstdint>

namespace Dx12Retirement
{
// Only on a context switch. Signal on a queue from the same device, never
// block Present or the game's render thread. A removed device cannot execute.
struct Marker
{
    Microsoft::WRL::ComPtr<ID3D12Fence> fence;
    bool Arm(ID3D12Device* device, ID3D12CommandQueue* queue)
    {
        if (!device || !queue || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT)
            return false;
        Microsoft::WRL::ComPtr<ID3D12Device> owner;
        Microsoft::WRL::ComPtr<IUnknown> a, b;
        if (FAILED(queue->GetDevice(IID_PPV_ARGS(&owner))) || FAILED(owner.As(&a)) ||
            FAILED(device->QueryInterface(IID_PPV_ARGS(&b))) || a.Get() != b.Get())
            return false;

        Microsoft::WRL::ComPtr<ID3D12Fence> next;
        if (FAILED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&next))) ||
            FAILED(queue->Signal(next.Get(), 1)))
            return false;
        fence = next;
        return true;
    }
    bool Pending() const { return fence && fence->GetCompletedValue() == 0; }
};

inline bool FrameComplete(uint64_t completed, uint64_t submitted)
{
    return completed != UINT64_MAX && completed >= submitted;
}
} // namespace Dx12Retirement
