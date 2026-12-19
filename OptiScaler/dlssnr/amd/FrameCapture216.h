#pragma once
// One click, one aligned frame. No file access or GPU allocation while inactive.
#include "FrameCompare216.h"
#include <windows.h>
#include <d3d12.h>
#include <wrl/client.h>
#include <atomic>
#include <cwchar>
#include <memory>
#include <new>
#include <string>

namespace LemmyCapture216
{
enum Status : uint64_t
{
    Ready,
    Pending,
    Saving,
    Saved,
    Unsupported,
    Error
};
inline std::atomic<uint64_t> state { Ready }; // values above Error are request deadlines

inline Status Current()
{
    uint64_t value = state.load();
    if (value > Error && GetTickCount64() > value && state.compare_exchange_strong(value, Unsupported))
        return Unsupported;
    return value > Error ? Pending : Status(value);
}

inline void Request()
{
    auto value = state.load();
    if (value <= Error && value != Saving)
        state.compare_exchange_strong(value, GetTickCount64() + 2000);
}

inline bool Take()
{
    uint64_t value = state.load(std::memory_order_relaxed);
    if (value <= Error)
        return false;
    const bool fresh = GetTickCount64() <= value;
    return state.compare_exchange_strong(value, fresh ? Saving : Unsupported) && fresh;
}

struct Job
{
    Microsoft::WRL::ComPtr<ID3D12Resource> buffer;
    HMODULE owner = nullptr;
    unsigned w = 0, h = 0;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint[3] {};
    UINT64 bytes = 0, ticket = 0;
    bool networkRan = false;

    bool Save(const std::filesystem::path& dir)
    {
        Microsoft::WRL::ComPtr<ID3D12Device> device;
        if (FAILED(buffer->GetDevice(IID_PPV_ARGS(&device))) || FAILED(device->GetDeviceRemovedReason()))
            return false;
        D3D12_RANGE range { 0, SIZE_T(bytes) };
        void* raw = nullptr;
        if (FAILED(buffer->Map(0, &range, &raw)))
            return false;
        struct Unmap
        {
            ID3D12Resource* r;
            ~Unmap()
            {
                D3D12_RANGE none {};
                r->Unmap(0, &none);
            }
        } unmap { buffer.Get() };
        Plane planes[3] {};
        for (unsigned i = 0; i < 3; ++i)
        {
            const auto& fp = footprint[i];
            const bool bgra = fp.Footprint.Format == DXGI_FORMAT_B8G8R8A8_UNORM ||
                              fp.Footprint.Format == DXGI_FORMAT_B8G8R8A8_TYPELESS;
            planes[i] = { static_cast<const uint8_t*>(raw) + fp.Offset, fp.Footprint.RowPitch, bgra };
        }
        return Compare(dir, planes, w, h);
    }

    bool WriteLocal()
    {
        wchar_t base[32768];
        const auto n = GetEnvironmentVariableW(L"LOCALAPPDATA", base, 32768);
        if (n < 3 || n >= 32768 || base[1] != L':' || base[2] != L'\\')
            return false;
        const std::filesystem::path folder = std::filesystem::path(base) / L"Lemmylevni" / L"Kareler";
        if (GetDriveTypeW(folder.root_path().c_str()) != DRIVE_FIXED)
            return false;
        std::filesystem::create_directories(folder);
        SYSTEMTIME t {};
        GetLocalTime(&t);
        wchar_t name[96];
        if (swprintf_s(name, L"%04u%02u%02u-%02u%02u%02u-%03u-%lu-%llu", unsigned(t.wYear), unsigned(t.wMonth),
                       unsigned(t.wDay), unsigned(t.wHour), unsigned(t.wMinute), unsigned(t.wSecond),
                       unsigned(t.wMilliseconds), GetCurrentProcessId(), ticket) < 0)
            return false;
        return Save(folder / name);
    }

    // Only the readback and a module reference cross threads. No context, game texture, logging or settings.
    static void CALLBACK Write(PTP_CALLBACK_INSTANCE instance, void* data) noexcept
    {
        std::unique_ptr<Job> j(static_cast<Job*>(data));
        FreeLibraryWhenCallbackReturns(instance, j->owner);
        bool success = false;
        try
        {
            success = j->WriteLocal();
        }
        catch (...)
        {
        }
        j.reset();
        state.store(success ? Saved : Error);
    }
};

struct Capture
{
    std::unique_ptr<Job> job;

    // A removed device cannot still use the buffer. A timeout on a live device never enters here.
    void Removed() noexcept
    {
        // An abandoned submission already reported its failure. A different context may own a new request now.
        if (job && job->ticket)
            state.store(Error);
        job.reset();
    }

    // Input and composed output have been restored by Frame and Compose. The raw answer is still a compute SRV.
    // No barriers until every plane and the single allocation have been validated.
    bool Record(ID3D12Device* device, ID3D12GraphicsCommandList* cmd, UINT w, UINT h, ID3D12Resource* input,
                ID3D12Resource* nr, ID3D12Resource* result, D3D12_RESOURCE_STATES backState) noexcept
    {
        if (job || !w || !h || w > 8192 || h > 8192 || !input || !nr || !result)
            return false;
        std::unique_ptr<Job> j(new (std::nothrow) Job);
        if (!j)
            return false;
        j->w = w;
        j->h = h;
        ID3D12Resource* images[] = { input, nr, result };
        constexpr UINT64 limit = 128ull << 20;
        for (unsigned i = 0; i != 3; ++i)
        {
            auto d = images[i]->GetDesc();
            if (d.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || d.SampleDesc.Count != 1 ||
                d.DepthOrArraySize != 1 || d.MipLevels != 1 || d.Width < w || d.Height < h ||
                (d.Format != DXGI_FORMAT_R8G8B8A8_UNORM && d.Format != DXGI_FORMAT_B8G8R8A8_UNORM &&
                 d.Format != DXGI_FORMAT_R8G8B8A8_TYPELESS && d.Format != DXGI_FORMAT_B8G8R8A8_TYPELESS))
                return false;
            d.Width = w;
            d.Height = h;
            UINT64 size = 0;
            auto& fp = j->footprint[i];
            device->GetCopyableFootprints(&d, 0, 1, 0, &fp, nullptr, nullptr, &size);
            if (!size || size > limit || fp.Footprint.RowPitch < w * 4)
                return false;
            fp.Offset = (j->bytes + 511) & ~511ull;
            j->bytes = fp.Offset + size;
            if (j->bytes > limit)
                return false;
        }
        D3D12_HEAP_PROPERTIES heap { D3D12_HEAP_TYPE_READBACK };
        D3D12_RESOURCE_DESC b {};
        b.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        b.Width = j->bytes;
        b.Height = b.DepthOrArraySize = b.MipLevels = b.SampleDesc.Count = 1;
        b.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &b, D3D12_RESOURCE_STATE_COPY_DEST,
                                                   nullptr, IID_PPV_ARGS(&j->buffer))))
            return false;
        const D3D12_RESOURCE_STATES before[] = { D3D12_RESOURCE_STATE_COMMON,
                                                 D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, backState };
        const D3D12_BOX box { 0, 0, 0, w, h, 1 };
        for (unsigned i = 0; i < 3; ++i)
        {
            D3D12_RESOURCE_BARRIER v {};
            v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            v.Transition = { images[i], 0, before[i], D3D12_RESOURCE_STATE_COPY_SOURCE };
            cmd->ResourceBarrier(1, &v);
            D3D12_TEXTURE_COPY_LOCATION from {}, to {};
            from.pResource = images[i];
            from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            to.pResource = j->buffer.Get();
            to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            to.PlacedFootprint = j->footprint[i];
            cmd->CopyTextureRegion(&to, 0, 0, 0, &from, &box);
            v.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_SOURCE;
            v.Transition.StateAfter = before[i];
            cmd->ResourceBarrier(1, &v);
        }
        job = std::move(j);
        return true;
    }

    // Called only after the host's normal completion check. A zero ticket after submission means no fence coverage.
    void Collect(ID3D12Fence* fence) noexcept
    {
        if (!job)
            return;
        const auto done = fence->GetCompletedValue();
        if (done == UINT64_MAX)
            return Removed();
        if (!job->ticket || done < job->ticket)
            return;
        auto owned = std::move(job);
        if (!owned->networkRan)
        {
            state.store(Unsupported);
            return;
        }
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&state),
                               &owned->owner))
        {
            auto* pending = owned.release();
            if (TrySubmitThreadpoolCallback(Job::Write, pending, nullptr))
                return;
            owned.reset(pending);
            FreeLibrary(owned->owner);
        }
        state.store(Error);
    }
};

// Between accepting a request and successfully signalling the ordinary frame fence, Frame can throw.
// Once submission starts, a failed Signal leaves no proof that the readback can be freed on a live device.
struct Attempt
{
    Capture& capture;
    ID3D12Fence* fence;
    bool active = Take(), submitted = false;

    void Reject(Status reason) noexcept
    {
        active = false;
        state.store(reason);
    }
    bool* BeginSubmit() noexcept
    {
        if (!active)
            return nullptr;
        submitted = true;
        return &capture.job->networkRan;
    }
    void Covered(UINT64 ticket) noexcept
    {
        if (active)
        {
            capture.job->ticket = ticket;
            active = false;
        }
    }
    ~Attempt()
    {
        if (!active)
            return;
        if (!submitted || fence->GetCompletedValue() == UINT64_MAX)
            capture.job.reset();
        Reject(Error);
    }
};
} // namespace LemmyCapture216
