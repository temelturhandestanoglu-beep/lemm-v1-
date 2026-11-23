#pragma once
#include <d3d12.h>
#include <memory>
#include <type_traits>

namespace DanielRuntime::Gpu
{
// Mark the actual D3D12 recording before passing it to the public host. The
// logical-list wrapper forwards private data to its current physical segment.
bool TrackFgList(ID3D12GraphicsCommandList* list);
bool TrackNrList(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* queue);

using Submit = void (*)(void*);
bool OrderBatch(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*, bool owned, Submit, void*);

// Only use for mod-owned batches whose entire contents can be discarded when
// the prior GPU wait fails. An ordinary game submission always runs exactly once.
template<class Fn>
bool ExecuteOwned(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists, Fn&& work)
{
    return OrderBatch(q, n, lists, true,
        [](void* ctx) { (*static_cast<std::remove_reference_t<Fn>*>(ctx))(); }, std::addressof(work));
}
} // namespace DanielRuntime::Gpu
