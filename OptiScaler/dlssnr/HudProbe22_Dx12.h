#pragma once

#include "HudEvidence22.h"
#include <misc/DeferredRelease.h>
#include <d3d12.h>
#include <wrl/client.h>
#include <string_view>
#include <utility>

namespace Hud22
{
// Only the Present thread touches the readback slot. It shares the UI list's
// existing signal. One outstanding sample at most, never map before completion.
struct Probe
{
    static constexpr UINT Pitch = D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT;
    static constexpr UINT Plane = Patches * Pitch;
    static constexpr UINT Bytes = 3 * Plane;
    static_assert(Pitch % D3D12_TEXTURE_DATA_PITCH_ALIGNMENT == 0 && Pixels * 4 <= Pitch && Bytes <= 65536);

    struct Contract
    {
        UINT width, height, input;
        DXGI_FORMAT format;
        bool premul;
        bool operator==(const Contract&) const = default;
    } contract {};
    Microsoft::WRL::ComPtr<ID3D12Resource> buffer;
    History history;
    Pair captured, current;
    UINT64 previous = 0, frame = 0, fence = 0, tagged = 0;
    bool relevant = false, stopped = false, rejected = false;
    std::string_view reported;

    ~Probe()
    {
        if (fence && buffer)
        {
            auto* outstanding = buffer.Detach();
            DeferredRelease::Release(outstanding);
        }
    }

    void Reset()
    {
        previous = 0;
        relevant = false;
        current = {};
        history = {};
    }

    bool Init(ID3D12Device* device)
    {
        D3D12_HEAP_PROPERTIES props { D3D12_HEAP_TYPE_READBACK };
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        desc.Width = Bytes;
        desc.Height = desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        return SUCCEEDED(device->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &desc,
                                                         D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
                                                         IID_PPV_ARGS(&buffer)));
    }

    void Fail()
    {
        Reset();
        stopped = true;
        LOG_WARN("XeFG HUD probe stopped, no further reads or extra UI tags in this session");
    }

    void Begin(UINT64 id, Contract desc, Pair pair, UINT64 completed)
    {
        if (completed == UINT64_MAX)
            return Fail();
        if (previous + 1 != id || contract != desc || !!current.ui != !!pair.ui)
            Reset();
        previous = id;
        current = pair;
        contract = desc;
        if (!fence || completed < fence)
            return;
        fence = 0;
        if (!relevant || id <= frame || id - frame > Interval)
            return;
        void* bytes = nullptr;
        D3D12_RANGE read { 0, captured.ui ? Bytes : 2 * Plane }, none {};
        if (FAILED(buffer->Map(0, &read, &bytes)))
            return Fail();
        auto* base = static_cast<const uint8_t*>(bytes);
        const auto finding = Inspect(base, base + Plane, captured.ui ? base + 2 * Plane : nullptr, Pitch, desc.premul);
        buffer->Unmap(0, &none);
        history.Observe(frame, captured, finding);
        // A single empty observation is insufficient. A diagnostic never drops a HUD-less tag.
        const char* result = history.confirmed ? "repeated-empty" : Name(finding);
        if (reported != result)
        {
            reported = result;
            LOG_INFO("XeFG HUD probe frame={} result={} ui={} size={}x{}", frame, result, captured.ui != 0, desc.width,
                     desc.height);
        }
    }

    bool Due() const { return !stopped && !fence && (!relevant || previous - frame >= Interval); }

    void Copy(ID3D12GraphicsCommandList* list, UINT plane, ID3D12Resource* texture, D3D12_RESOURCE_STATES state)
    {
        D3D12_RESOURCE_BARRIER barrier {};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = { texture, 0, state, D3D12_RESOURCE_STATE_COPY_SOURCE };
        if (state != D3D12_RESOURCE_STATE_COPY_SOURCE)
            list->ResourceBarrier(1, &barrier);
        D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
        src.pResource = texture;
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = buffer.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint = { contract.format, Pixels, 1, 1, Pitch };
        const unsigned phase = unsigned((frame / Interval) % 7);
        for (unsigned i = 0; i < Patches; ++i)
        {
            // Move within each cell to avoid testing only the same patch of the HUD.
            const unsigned dx = 1 + (phase + 3 * i) % 7, dy = 1 + (phase + 5 * i) % 7;
            const UINT x = (8 * (i % Columns) + dx) * (contract.width - Pixels) / (8 * Columns);
            const UINT y = (8 * (i / Columns) + dy) * (contract.height - 1) / (8 * Rows);
            const D3D12_BOX region { x, y, 0, x + Pixels, y + 1, 1 };
            dst.PlacedFootprint.Offset = plane * Plane + i * Pitch;
            list->CopyTextureRegion(&dst, 0, 0, 0, &src, &region);
        }
        if (state != D3D12_RESOURCE_STATE_COPY_SOURCE)
        {
            std::swap(barrier.Transition.StateBefore, barrier.Transition.StateAfter);
            list->ResourceBarrier(1, &barrier);
        }
    }
};
} // namespace Hud22
