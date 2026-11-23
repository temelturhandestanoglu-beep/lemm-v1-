#pragma once
#include <d3d12.h>

namespace DanielRuntime::Gpu
{
// Mark the actual D3D12 recording before passing it to the public host. The
// logical-list wrapper forwards private data to its current physical segment.
bool TrackFgList(ID3D12GraphicsCommandList* list);
bool TrackNrList(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* queue);

// Calls the native submission exactly once. False means no execution happened.
// The shared submission mutex is never held across virtual ExecuteCommandLists.
bool ExecuteOwned(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
} // namespace DanielRuntime::Gpu
