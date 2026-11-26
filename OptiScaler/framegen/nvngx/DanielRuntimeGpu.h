#pragma once
#include <d3d12.h>

namespace DanielRuntime::Gpu
{
// Mark the actual D3D12 recording before passing it to the public host. The
// logical-list wrapper forwards private data to its current physical segment.
void FeatureCreated(const void* handle);
void FeatureReleased(const void* handle);
void EvaluatedOutput(const void* handle,ID3D12GraphicsCommandList* list,ID3D12Resource* output);
bool HasCompletedOutput();
bool TrackFgList(ID3D12GraphicsCommandList* list);
bool TrackNrList(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* queue);
// Cancel only a proven unsubmitted NR recording. Submitted fences remain live.
void CancelNrList(ID3D12GraphicsCommandList* list);

// Calls the native submission exactly once. False means no execution happened.
// A post-submit synchronization failure cannot turn a physical execution into
// an unsubmitted recording; its resources must stay retained by their owner.
bool ExecuteOwned(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
} // namespace DanielRuntime::Gpu
