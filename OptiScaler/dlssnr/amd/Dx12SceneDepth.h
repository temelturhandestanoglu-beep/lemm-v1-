#pragma once
// Lemmylevni 1.3.1: the scene depth of a native D3D12 game, for the final-image guides (F5 motion, XeFG) on the D3D12
// frame generation route (MenuOverlayDx::FinalImageFrameGen). Until now these took a synthetic depth.
//
// Found from the game's own command lists (hooks/D3D12_Hooks.cpp: ResourceBarrier, draws, Reset, Release): a depth
// texture at the back buffer's size, single-sampled, one mip and one slice, that leaves DEPTH_WRITE after a run of draws
// recorded while it was in it. The one with the most such draws in a frame is followed in the next.
//
// Its depth is copied only where its state is known for certain: right after the game's own barrier takes it (all of
// it, or its first subresource: the depth plane) out of DEPTH_WRITE, into the state that barrier names. There this
// appends to the game's list: that subresource to COPY_SOURCE (when the state does not hold it), a copy of it into a
// buffer of ours, and back to the game's state. Only runs of at least half the largest run of the last frame are
// copied, so a weapon or HUD pass into a depth buffer cleared again does not replace the scene's. The buffer is
// created COMMON and only ever used through implicit promotion, so no state of ours depends on which queue runs the
// game's list. A game that never takes its depth out of DEPTH_WRITE with ResourceBarrier (enhanced barriers, a depth
// buffer that stays writable) gives none: its guides keep the synthetic depth.
//
// At Present, on the queue XeFG takes (the game's), a compute pass turns the buffer into an R32_FLOAT texture in the
// convention [XeFG] DepthInverted asks for. Until that convention is known, it samples every 16th pixel: a standard-Z
// scene is nearly all above one half (far is 1), a reversed-Z one nearly all below (far is 0). Frames carry the depth
// once 30 frames in a row had a fresh copy and the convention is known (three to one over at least 30 frames of
// counts); after 120 frames without a copy they carry none, and in between the last one stands.
// [DlssNr] SceneDepth=false turns it off.
#include <misc/GpuRetirement.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <unordered_map>
#include <utility>
#include <vector>

namespace Dx12SceneDepth
{
using Microsoft::WRL::ComPtr;
using PFN_Barrier = void(STDMETHODCALLTYPE*)(ID3D12GraphicsCommandList*, UINT, const D3D12_RESOURCE_BARRIER*);

class Tracker
{
    static constexpr uint32_t MinDraws = 4;
    static constexpr unsigned OnAfter = 30, OffAfter = 120, Candidates = 16, Marks = 4, Ring = 3;
    static constexpr UINT DescriptorsPerSlot = 3; // input SRV, output UAV, histogram UAV
    static constexpr size_t MaxLists = 4096;

    // A command list being recorded: its draws, and where depth buffers went into DEPTH_WRITE in it.
    struct ListState
    {
        uint64_t session = 0;
        uint32_t draws = 0;
        ID3D12Resource* entered[Marks] {};
        uint32_t mark[Marks] {};
        void Clear(uint64_t newSession = 0)
        {
            *this = {};
            session = newSession;
        }
        uint32_t Since(ID3D12Resource* r) const
        {
            for (unsigned i = 0; i < Marks; ++i)
                if (entered[i] == r)
                    return mark[i];
            return 0;
        }
        void Enter(ID3D12Resource* r)
        {
            for (unsigned i = 0; i < Marks; ++i)
                if (entered[i] == r || !entered[i])
                {
                    entered[i] = r;
                    mark[i] = draws;
                    return;
                }
            entered[Marks - 1] = r;
            mark[Marks - 1] = draws;
        }
        void Leave(ID3D12Resource* r)
        {
            for (unsigned i = 0; i < Marks; ++i)
                if (entered[i] == r)
                    entered[i] = nullptr;
        }
    };
    // Never erased: a list's state stays where it is, so the per-thread cache below never dangles. A list's Release
    // clears it; the address may come back for another list.
    std::mutex listsMutex;
    std::unordered_map<ID3D12GraphicsCommandList*, std::unique_ptr<ListState>> lists;
    static inline thread_local ID3D12GraphicsCommandList* cachedList = nullptr;
    static inline thread_local ListState* cachedState = nullptr;
    // Set while this records commands of its own: their barriers are not the game's.
    static inline thread_local bool recording = false;
    struct Recording
    {
        Recording() { recording = true; }
        ~Recording() { recording = false; }
    };

    // This frame's candidates: held until Present hands them to the retirement fence.
    struct Candidate
    {
        ComPtr<ID3D12Resource> resource;
        uint64_t draws = 0;
        uint32_t runs = 0, largest = 0;
    };
    std::mutex mutex;
    // A zero session stops hook admission. Only Present starts a new session, under mutex.
    std::atomic<uint64_t> trackingSession { 0 };
    uint64_t nextSession = 0;
    std::atomic_bool failed { false };
    std::atomic<UINT> width { 0 }, height { 0 };
    Candidate frame[Candidates];
    unsigned frameUsed = 0;
    uint64_t transitions = 0;

    // The depth texture followed, its copy and how to read it.
    ComPtr<ID3D12Resource> selected, buffer;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint {};
    UINT mode = 0; // 0: 32-bit float, 1: 24-bit unorm in 32 bits, 2: 16-bit unorm
    uint32_t threshold = MinDraws;
    uint32_t copiesThisFrame = 0;

    // Present side, on the game's queue.
    ComPtr<ID3D12Device> device;
    ID3D12CommandQueue* queue = nullptr; // compared only
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> converted, stats;
    ComPtr<ID3D12Resource> readback[Ring];
    ComPtr<ID3D12CommandAllocator> allocator[Ring];
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    HANDLE event = nullptr;
    UINT64 fenceValue = 0, slotValue[Ring] {};
    unsigned slot = 0;
    bool readPending[Ring] {};

    // The convention: -1 unknown, 0 standard, 1 reversed.
    int reversed = -1;
    uint64_t below = 0, above = 0;
    unsigned countedFrames = 0;
    bool on = false, convertedOnce = false;
    // What this let go, held three more frames (a game may submit lists recorded before a Present after it), then
    // released once the queue is past a fence signalled then.
    std::vector<std::pair<uint64_t, IUnknown*>> graveyard;
    unsigned freshRun = 0, staleRun = 0;
    uint64_t frames = 0, freshFrames = 0, switches = 0;
    unsigned reports = 0;

    Tracker() = default;

    static void Check(HRESULT hr, const char* what)
    {
        if (FAILED(hr))
            throw std::runtime_error(what);
    }

    static bool DepthFormat(DXGI_FORMAT f)
    {
        switch (f)
        {
        case DXGI_FORMAT_D24_UNORM_S8_UINT:
        case DXGI_FORMAT_R24G8_TYPELESS:
        case DXGI_FORMAT_D32_FLOAT:
        case DXGI_FORMAT_R32_TYPELESS:
        case DXGI_FORMAT_D32_FLOAT_S8X24_UINT:
        case DXGI_FORMAT_R32G8X24_TYPELESS:
        case DXGI_FORMAT_D16_UNORM:
        case DXGI_FORMAT_R16_TYPELESS:
            return true;
        default:
            return false;
        }
    }

    // How a copy of the texture's first plane reads in a buffer: its footprint's texel.
    static bool ModeOf(DXGI_FORMAT source, DXGI_FORMAT footprint, UINT& out)
    {
        switch (source)
        {
        case DXGI_FORMAT_D24_UNORM_S8_UINT:
        case DXGI_FORMAT_R24G8_TYPELESS:
            out = 1;
            break;
        case DXGI_FORMAT_D32_FLOAT:
        case DXGI_FORMAT_R32_TYPELESS:
        case DXGI_FORMAT_D32_FLOAT_S8X24_UINT:
        case DXGI_FORMAT_R32G8X24_TYPELESS:
            out = 0;
            break;
        case DXGI_FORMAT_D16_UNORM:
        case DXGI_FORMAT_R16_TYPELESS:
            out = 2;
            break;
        default:
            return false;
        }
        // The plane's texel as the copy lays it out must be the size this reads.
        switch (footprint)
        {
        case DXGI_FORMAT_R16_TYPELESS:
        case DXGI_FORMAT_R16_UNORM:
        case DXGI_FORMAT_D16_UNORM:
            return out == 2;
        case DXGI_FORMAT_UNKNOWN:
            return false;
        default:
            return out != 2;
        }
    }

    bool Fits(ID3D12Resource* r, D3D12_RESOURCE_DESC& d) const
    {
        d = r->GetDesc();
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.Width == width.load() &&
               d.Height == height.load() && d.DepthOrArraySize == 1 && d.MipLevels == 1 && d.SampleDesc.Count == 1 &&
               DepthFormat(d.Format);
    }

    ListState* Lookup(ID3D12GraphicsCommandList* l, uint64_t session)
    {
        if (l != cachedList || !cachedState)
        {
            std::lock_guard guard(listsMutex);
            auto it = lists.find(l);
            if (it == lists.end())
            {
                if (lists.size() >= MaxLists)
                    return nullptr;
                it = lists.emplace(l, std::make_unique<ListState>()).first;
            }
            cachedList = l;
            cachedState = it->second.get();
        }
        // Only the thread recording this list touches its marks. Present cannot clear them concurrently.
        if (cachedState->session != session)
            cachedState->Clear(session);
        return cachedState;
    }

    void Append(ID3D12GraphicsCommandList* l, ID3D12Resource* r, D3D12_RESOURCE_STATES state, PFN_Barrier barrier)
    {
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition.pResource = r;
        b.Transition.Subresource = 0;
        const bool readable = (state & D3D12_RESOURCE_STATE_COPY_SOURCE) != 0;
        if (!readable)
        {
            b.Transition.StateBefore = state;
            b.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
            barrier(l, 1, &b);
        }
        D3D12_TEXTURE_COPY_LOCATION to {}, from {};
        to.pResource = buffer.Get();
        to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        to.PlacedFootprint = footprint;
        from.pResource = r;
        from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        from.SubresourceIndex = 0;
        l->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        if (!readable)
        {
            b.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_SOURCE;
            b.Transition.StateAfter = state;
            barrier(l, 1, &b);
        }
    }

  public:
    // Never destroyed: the hooks may run while the process exits.
    static Tracker& Instance()
    {
        static Tracker* instance = new Tracker;
        return *instance;
    }

    bool Active() const { return trackingSession.load() != 0 && !failed.load(); }

    void OnReset(ID3D12GraphicsCommandList* l)
    {
        const auto session = trackingSession.load();
        if (!session || !l)
            return;
        if (auto* s = Lookup(l, session))
            s->Clear(session);
    }
    void OnRelease(ID3D12GraphicsCommandList* l)
    {
        if (!l)
            return;
        std::lock_guard guard(listsMutex);
        auto it = lists.find(l);
        if (it != lists.end())
            it->second->Clear();
    }
    void OnDraw(ID3D12GraphicsCommandList* l)
    {
        const auto session = trackingSession.load();
        if (!session || !l)
            return;
        if (auto* s = Lookup(l, session))
            ++s->draws;
    }

    // After the game's ResourceBarrier was recorded: barrier is the original (not the hook).
    void OnBarrier(ID3D12GraphicsCommandList* l, UINT n, const D3D12_RESOURCE_BARRIER* barriers, PFN_Barrier barrier)
    {
        const auto session = trackingSession.load();
        if (!session || recording || !l || !barriers || !barrier || width.load() == 0)
            return;
        ListState* s = nullptr;
        struct Pending
        {
            ID3D12Resource* resource;
            D3D12_RESOURCE_STATES state;
            UINT index;
        } pending[4];
        unsigned pendingCount = 0;
        for (UINT i = 0; i < n; ++i)
        {
            const auto& b = barriers[i];
            if (b.Type != D3D12_RESOURCE_BARRIER_TYPE_TRANSITION || b.Flags != D3D12_RESOURCE_BARRIER_FLAG_NONE ||
                !b.Transition.pResource)
                continue;
            const auto& t = b.Transition;
            const bool into = (t.StateAfter & D3D12_RESOURCE_STATE_DEPTH_WRITE) &&
                              !(t.StateBefore & D3D12_RESOURCE_STATE_DEPTH_WRITE);
            const bool outOf = (t.StateBefore & D3D12_RESOURCE_STATE_DEPTH_WRITE) &&
                               !(t.StateAfter & D3D12_RESOURCE_STATE_DEPTH_WRITE);
            if (!into && !outOf)
                continue;
            D3D12_RESOURCE_DESC d {};
            if (!Fits(t.pResource, d))
                continue;
            if (!s && !(s = Lookup(l, session)))
                return;
            if (into)
            {
                s->Enter(t.pResource);
                continue;
            }
            const uint32_t run = s->draws - s->Since(t.pResource);
            s->Leave(t.pResource);
            const bool depthPlane = t.Subresource == D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES || t.Subresource == 0;
            std::lock_guard guard(mutex);
            if (trackingSession.load() != session)
                return;
            ++transitions;
            Candidate* c = nullptr;
            for (unsigned k = 0; k < frameUsed; ++k)
                if (frame[k].resource.Get() == t.pResource)
                    c = &frame[k];
            if (!c && frameUsed < Candidates)
            {
                c = &frame[frameUsed++];
                *c = {};
                c->resource = t.pResource;
            }
            if (c)
            {
                c->draws += run;
                ++c->runs;
                c->largest = (std::max) (c->largest, run);
            }
            if (depthPlane && t.pResource == selected.Get() && buffer && run >= threshold && pendingCount < 4 &&
                l->GetType() == D3D12_COMMAND_LIST_TYPE_DIRECT)
            {
                pending[pendingCount++] = { t.pResource, t.StateAfter, i };
            }
        }
        if (!pendingCount)
            return;
        // The state is known only when no other barrier of the same call touches the depth plane again.
        const auto sole = [&](const Pending& p)
        {
            for (UINT i = 0; i < n; ++i)
            {
                if (i == p.index)
                    continue;
                const auto& b = barriers[i];
                if (b.Type == D3D12_RESOURCE_BARRIER_TYPE_TRANSITION)
                {
                    if (b.Transition.pResource == p.resource &&
                        (b.Transition.Subresource == D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES ||
                         b.Transition.Subresource == 0))
                        return false;
                }
                else if (b.Type == D3D12_RESOURCE_BARRIER_TYPE_ALIASING)
                {
                    if (b.Aliasing.pResourceBefore == p.resource || b.Aliasing.pResourceAfter == p.resource)
                        return false;
                }
            }
            return true;
        };
        std::lock_guard guard(mutex);
        if (trackingSession.load() != session)
            return;
        Recording mine;
        for (unsigned k = 0; k < pendingCount; ++k)
            if (pending[k].resource == selected.Get() && buffer && sole(pending[k]))
            {
                Append(l, pending[k].resource, pending[k].state, barrier);
                ++copiesThisFrame;
            }
    }

    // At the game's Present, on the queue XeFG takes, before the final-image guides are made. The R32_FLOAT texture
    // (COMMON) the guides take as this frame's depth, or null.
    ID3D12Resource* Present(ID3D12CommandQueue* q, UINT w, UINT h, bool wantReversed, bool enabled)
    {
        if (!enabled || !q || !w || !h)
        {
            if (trackingSession.load())
            {
                std::lock_guard guard(mutex);
                trackingSession = 0;
            }
            return nullptr;
        }
        std::lock_guard guard(mutex);
        if (failed.load())
            return nullptr;
        try
        {
            return PresentLocked(q, w, h, wantReversed);
        }
        catch (const std::exception& e)
        {
            LOG_WARN("Scene depth (D3D12): {}; guides keep the synthetic depth", e.what());
            failed = true;
            trackingSession = 0;
            return nullptr;
        }
    }

  private:
    // Under mutex.
    void Retire(ID3D12CommandQueue* q, std::vector<IUnknown*>& objects)
    {
        for (auto* o : objects)
            if (o)
                graveyard.emplace_back(frames, o);
        objects.clear();
        std::vector<IUnknown*> due;
        for (auto it = graveyard.begin(); it != graveyard.end();)
            if (it->first + 3 <= frames)
            {
                due.push_back(it->second);
                it = graveyard.erase(it);
            }
            else
                ++it;
        if (due.empty())
            return;
        if (!fence || FAILED(q->Signal(fence.Get(), ++fenceValue)))
        {
            // No proof the GPU is done with them: kept for the process's life.
            return;
        }
        auto* batch = new GpuRetirement::Batch(fence.Get(), fenceValue);
        for (auto* o : due)
            batch->Take(o);
        batch->Schedule();
    }

    void Setup(ID3D12CommandQueue* q)
    {
        ComPtr<ID3D12Device> d;
        Check(q->GetDevice(IID_PPV_ARGS(&d)), "device");
        if (d == device && root)
            return;
        device = d;
        static constexpr char shader[] =
            "ByteAddressBuffer src:register(t0);RWTexture2D<float> dst:register(u0);RWByteAddressBuffer stats:register(u1);"
            "cbuffer C:register(b0){uint width,height,pitch,mode,invert,passMode;};"
            "[numthreads(8,8,1)]void main(uint3 id:SV_DispatchThreadID){"
            "if(passMode==1){if(id.x==0&&id.y==0)stats.Store2(0,uint2(0,0));return;}"
            "if(id.x>=width||id.y>=height)return;float z;"
            "if(mode==2){uint o=id.y*pitch+id.x*2;uint v=src.Load(o&~3u);z=((o&2)?(v>>16):(v&0xFFFF))/65535.0;}"
            "else{uint v=src.Load(id.y*pitch+id.x*4);z=mode==1?(v&0xFFFFFF)/16777215.0:asfloat(v);}"
            "z=saturate(z);dst[id.xy]=invert?1-z:z;"
            "if(passMode==0&&((id.x|id.y)&15)==0){uint u;stats.InterlockedAdd(z>0.5?4:0,1,u);}}";
        D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 },
                                             { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 1 } };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 6 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        ComPtr<ID3DBlob> blob, error, code;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &error), "root signature");
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root)),
              "root signature");
        Check(D3DCompile(shader, sizeof(shader) - 1, "Lemmylevni scene depth", nullptr, nullptr, "main", "cs_5_0",
                         D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &error),
              "shader");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
        pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)), "pipeline");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = Ring * DescriptorsPerSlot;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "descriptor heap");
        stats = Buffer(8, D3D12_HEAP_TYPE_DEFAULT, true);
        for (auto& r : readback)
            r = Buffer(8, D3D12_HEAP_TYPE_READBACK, false);
        for (auto& a : allocator)
            Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&a)), "allocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator[0].Get(), nullptr,
                                        IID_PPV_ARGS(&list)),
              "command list");
        list->Close();
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "fence");
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        fenceValue = 0;
        for (auto& v : slotValue)
            v = 0;
        for (auto& p : readPending)
            p = false;
        slot = 0;
    }

    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, D3D12_HEAP_TYPE type, bool uav)
    {
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = type;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        rd.Flags = uav ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd,
                                              type == D3D12_HEAP_TYPE_READBACK ? D3D12_RESOURCE_STATE_COPY_DEST
                                                                               : D3D12_RESOURCE_STATE_COMMON,
                                              nullptr, IID_PPV_ARGS(&r)),
              "buffer");
        return r;
    }

    void ResetSampling()
    {
        // Forget sample ownership, never allocator/slot completion. In-flight commands still own their slots.
        for (auto& pending : readPending)
            pending = false;
        copiesThisFrame = 0;
        reversed = -1;
        below = above = 0;
        countedFrames = 0;
        on = convertedOnce = false;
        freshRun = staleRun = 0;
        threshold = MinDraws;
    }

    // Follows r from the next frame: a buffer for its depth plane and how to read it. Under mutex.
    bool Select(ID3D12Resource* r, std::vector<IUnknown*>& drop)
    {
        const auto d = r->GetDesc();
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp {};
        UINT rows = 0;
        UINT64 rowBytes = 0, total = 0;
        device->GetCopyableFootprints(&d, 0, 1, 0, &fp, &rows, &rowBytes, &total);
        UINT m = 0;
        if (!total || !ModeOf(d.Format, fp.Footprint.Format, m))
        {
            static bool logged = false;
            if (!logged)
                LOG_INFO("Scene depth (D3D12): a {}x{} depth texture of format {} (copy texel format {}) is not read",
                         d.Width, d.Height, static_cast<UINT>(d.Format), static_cast<UINT>(fp.Footprint.Format));
            logged = true;
            return false;
        }
        auto next = Buffer(total, D3D12_HEAP_TYPE_DEFAULT, false);
        if (selected)
            drop.push_back(selected.Detach());
        if (buffer)
            drop.push_back(buffer.Detach());
        selected = r;
        buffer = std::move(next);
        footprint = fp;
        mode = m;
        ResetSampling();
        ++switches;
        LOG_INFO("Scene depth (D3D12): following a {}x{} depth texture of format {} (copy texel format {}, pitch {})",
                 d.Width, d.Height, static_cast<UINT>(d.Format), static_cast<UINT>(fp.Footprint.Format),
                 fp.Footprint.RowPitch);
        return true;
    }

    void Drop(std::vector<IUnknown*>& drop)
    {
        if (selected)
            drop.push_back(selected.Detach());
        if (buffer)
            drop.push_back(buffer.Detach());
        ResetSampling();
    }

    void Report()
    {
        LOG_INFO("Scene depth (D3D12) over the last frames: {} transitions out of DEPTH_WRITE of back-buffer-sized depth "
                 "textures, following {}, convention {}, {} of the last frames fresh",
                 transitions, selected ? "one" : "none",
                 reversed < 0 ? "unknown" : reversed ? "reversed Z" : "standard Z", freshFrames);
        transitions = 0;
    }

    ID3D12Resource* PresentLocked(ID3D12CommandQueue* q, UINT w, UINT h, bool wantReversed)
    {
        std::vector<IUnknown*> drop;
        Recording mine;
        const bool ownerChanged = q != queue || w != width.load() || h != height.load();
        if (ownerChanged || !trackingSession.load())
        {
            // A pause or owner change invalidates all previously collected evidence.
            Drop(drop);
            for (unsigned k = 0; k < frameUsed; ++k)
                drop.push_back(frame[k].resource.Detach());
            frameUsed = 0;
            if (ownerChanged)
            {
                if (converted)
                    drop.push_back(converted.Detach());
                Setup(q);
                queue = q;
                width = w;
                height = h;
            }
            trackingSession = ++nextSession;
            LOG_INFO("Scene depth (D3D12): looking for the game's {}x{} depth texture", w, h);
            Retire(q, drop);
            return nullptr;
        }

        // The depth texture of this frame: the one that took the most draws in DEPTH_WRITE.
        const Candidate* best = nullptr;
        for (unsigned k = 0; k < frameUsed; ++k)
            if (!best || frame[k].draws > best->draws)
                best = &frame[k];
        if (best && best->draws >= MinDraws && best->resource.Get() != selected.Get())
        {
            // One of the same format takes the place of the old in the same buffer (a game that alternates two).
            if (selected && buffer && best->resource->GetDesc().Format == selected->GetDesc().Format)
            {
                drop.push_back(selected.Detach());
                selected = best->resource;
                ++switches;
            }
            else
                Select(best->resource.Get(), drop);
        }
        // Half of the largest run the followed one took this frame: a later pass into it cleared again is smaller.
        for (unsigned k = 0; k < frameUsed; ++k)
            if (frame[k].resource.Get() == selected.Get())
                threshold = (std::max) (MinDraws, frame[k].largest / 2);
        const bool fresh = copiesThisFrame > 0 && selected && buffer;
        copiesThisFrame = 0;
        for (unsigned k = 0; k < frameUsed; ++k)
            drop.push_back(frame[k].resource.Detach());
        frameUsed = 0;

        ++frames;
        freshFrames += fresh ? 1 : 0;
        if (fresh)
            staleRun = 0;
        else
        {
            freshRun = 0;
            ++staleRun;
        }
        if (!fresh && on && staleRun > OffAfter)
        {
            on = false;
            LOG_INFO("Scene depth (D3D12): no fresh depth for {} frames; frames carry none", OffAfter);
        }
        if (!fresh && selected && staleRun > OffAfter * 4)
        {
            LOG_INFO("Scene depth (D3D12): the followed depth texture went quiet; looking again");
            Drop(drop);
        }

        Collect();
        if (fresh)
        {
            ++freshRun;
            Convert(q, wantReversed);
        }
        if (fresh && !on && freshRun >= OnAfter && reversed >= 0)
        {
            on = true;
            LOG_INFO("Scene depth (D3D12): frames carry the game's depth ({})",
                     reversed ? "reversed Z" : "standard Z");
        }
        if (reports < 10 && (frames == 120 || frames == 600 || frames % 3600 == 0))
        {
            ++reports;
            Report();
            freshFrames = 0;
        }
        Retire(q, drop);
        return on && convertedOnce ? converted.Get() : nullptr;
    }

    // The convention from the counts of finished frames.
    void Collect()
    {
        if (reversed >= 0)
            return;
        for (unsigned k = 0; k < Ring; ++k)
        {
            if (!readPending[k] || fence->GetCompletedValue() < slotValue[k])
                continue;
            readPending[k] = false;
            void* data = nullptr;
            const D3D12_RANGE range { 0, 8 };
            if (FAILED(readback[k]->Map(0, &range, &data)) || !data)
                continue;
            uint32_t v[2] {};
            std::memcpy(v, data, 8);
            const D3D12_RANGE none { 0, 0 };
            readback[k]->Unmap(0, &none);
            below += v[0];
            above += v[1];
            ++countedFrames;
        }
        if (countedFrames >= OnAfter && below + above > 0)
        {
            if (above >= below * 3)
                reversed = 0;
            else if (below >= above * 3)
                reversed = 1;
            if (reversed >= 0)
                LOG_INFO("Scene depth (D3D12): the game draws {} ({} of {} samples above one half)",
                         reversed ? "reversed Z" : "standard Z", above, above + below);
            else if (countedFrames % 600 == 0)
                LOG_INFO("Scene depth (D3D12): convention not clear yet ({} of {} samples above one half)", above,
                         above + below);
        }
    }

    void Convert(ID3D12CommandQueue* q, bool wantReversed)
    {
        const unsigned s = slot;
        if (slotValue[s] && fence->GetCompletedValue() < slotValue[s])
        {
            Check(fence->SetEventOnCompletion(slotValue[s], event), "fence wait");
            // A previous timed-out registration can still signal this shared event.
            if (WaitForSingleObject(event, 100) != WAIT_OBJECT_0 || fence->GetCompletedValue() < slotValue[s])
                return;
        }
        if (!converted)
        {
            D3D12_HEAP_PROPERTIES hp {};
            hp.Type = D3D12_HEAP_TYPE_DEFAULT;
            D3D12_RESOURCE_DESC rd {};
            rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
            rd.Width = width.load();
            rd.Height = height.load();
            rd.DepthOrArraySize = rd.MipLevels = 1;
            rd.Format = DXGI_FORMAT_R32_FLOAT;
            rd.SampleDesc.Count = 1;
            rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
            Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                                  IID_PPV_ARGS(&converted)),
                  "depth texture");
        }
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        // This slot's fence also protects the shader-visible descriptors bound to its pending dispatch.
        const UINT tableOffset = s * DescriptorsPerSlot * stride;
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        cpu.ptr += tableOffset;
        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();
        gpu.ptr += tableOffset;
        D3D12_SHADER_RESOURCE_VIEW_DESC sv {};
        sv.Format = DXGI_FORMAT_R32_TYPELESS;
        sv.ViewDimension = D3D12_SRV_DIMENSION_BUFFER;
        sv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        sv.Buffer.NumElements = static_cast<UINT>(buffer->GetDesc().Width / 4);
        sv.Buffer.Flags = D3D12_BUFFER_SRV_FLAG_RAW;
        device->CreateShaderResourceView(buffer.Get(), &sv, cpu);
        cpu.ptr += stride;
        D3D12_UNORDERED_ACCESS_VIEW_DESC tv {};
        tv.Format = DXGI_FORMAT_R32_FLOAT;
        tv.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(converted.Get(), nullptr, &tv, cpu);
        cpu.ptr += stride;
        D3D12_UNORDERED_ACCESS_VIEW_DESC bv {};
        bv.Format = DXGI_FORMAT_R32_TYPELESS;
        bv.ViewDimension = D3D12_UAV_DIMENSION_BUFFER;
        bv.Buffer.NumElements = 2;
        bv.Buffer.Flags = D3D12_BUFFER_UAV_FLAG_RAW;
        device->CreateUnorderedAccessView(stats.Get(), nullptr, &bv, cpu);

        Check(allocator[s]->Reset(), "allocator");
        Check(list->Reset(allocator[s].Get(), pipeline.Get()), "list");
        const auto barrier = [&](ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
        {
            D3D12_RESOURCE_BARRIER x {};
            x.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            x.Transition.pResource = r;
            x.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
            x.Transition.StateBefore = a;
            x.Transition.StateAfter = b;
            list->ResourceBarrier(1, &x);
        };
        const auto uavBarrier = [&](ID3D12Resource* r)
        {
            D3D12_RESOURCE_BARRIER x {};
            x.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV;
            x.UAV.pResource = r;
            list->ResourceBarrier(1, &x);
        };
        barrier(buffer.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        barrier(converted.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        barrier(stats.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        ID3D12DescriptorHeap* heaps[] { heap.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root.Get());
        list->SetComputeRootDescriptorTable(0, gpu);
        const UINT w = width.load(), h = height.load();
        // Until the convention is known the depth is written as it is; only the counts are used.
        const UINT invert = reversed >= 0 && (reversed == 1) != wantReversed ? 1u : 0u;
        const bool sample = reversed < 0;
        // Pass 0 converts and samples, 1 clears the histogram, and 2 only converts.
        UINT constants[6] { w, h, footprint.Footprint.RowPitch, mode, invert, 1u };
        if (sample)
        {
            list->SetComputeRoot32BitConstants(1, 6, constants, 0);
            list->Dispatch(1, 1, 1);
            uavBarrier(stats.Get());
        }
        constants[5] = sample ? 0u : 2u;
        list->SetComputeRoot32BitConstants(1, 6, constants, 0);
        list->Dispatch((w + 7) / 8, (h + 7) / 8, 1);
        if (sample)
        {
            uavBarrier(stats.Get());
            barrier(stats.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
            list->CopyBufferRegion(readback[s].Get(), 0, stats.Get(), 0, 8);
            barrier(stats.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        }
        else
            barrier(stats.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        barrier(converted.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        barrier(buffer.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Check(list->Close(), "list close");
        ID3D12CommandList* lists[] { list.Get() };
        q->ExecuteCommandLists(1, lists);
        Check(q->Signal(fence.Get(), ++fenceValue), "signal");
        slotValue[s] = fenceValue;
        readPending[s] = sample;
        slot = (s + 1) % Ring;
        convertedOnce = true;
    }
};
} // namespace Dx12SceneDepth
