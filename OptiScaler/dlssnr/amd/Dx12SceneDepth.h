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
#include "DepthGuideLease.h"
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

// Each slot is an independent queue epoch. Rebinding requires completion and release of every handoff.
struct Conversion
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> stats,readback;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    std::shared_ptr<Output> out;
    std::shared_ptr<Snapshot> input;
    UINT width=0,height=0;
    uint64_t sampleGeneration=0;
    bool possiblySubmitted=false;
    static void Check(HRESULT hr, const char* what)
    {
        if (FAILED(hr))
            throw std::runtime_error(what);
    }


    void Setup(ID3D12CommandQueue* q, ID3D12Device* d, UINT w, UINT h) {
        device=d; width=w; height=h;
        out=std::make_shared<Output>();
        out->device=d;
        if(!out->conversion.Init(q,d)) Check(E_FAIL,"conversion fence");
        D3D12_RESOURCE_DESC tex{};
        tex.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D; tex.Width=w; tex.Height=h;
        tex.DepthOrArraySize=tex.MipLevels=tex.SampleDesc.Count=1;
        tex.Format=DXGI_FORMAT_R32_FLOAT; tex.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        if(!out->plane.Create(d,tex)) Check(E_OUTOFMEMORY,"conversion plane");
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
        hd.NumDescriptors = 3;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "descriptor heap");
        stats = Buffer(8, D3D12_HEAP_TYPE_DEFAULT, true);
        readback = Buffer(8, D3D12_HEAP_TYPE_READBACK, false);
        Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "allocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
                                        IID_PPV_ARGS(&list)),
              "command list");
        Check(list->Close(),"list close");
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


    bool Dispatch(ID3D12CommandQueue* q,const std::shared_ptr<Snapshot>& snapshot,
                  const D3D12_PLACED_SUBRESOURCE_FOOTPRINT& footprint,UINT mode,int reversed,bool wantReversed) {
        auto& buffer=snapshot->plane.resource;
        auto& converted=out->plane.resource;
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        // This slot's fence also protects the shader-visible descriptors bound to its pending dispatch.
        const UINT tableOffset = 0;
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

        Check(allocator->Reset(), "allocator");
        Check(list->Reset(allocator.Get(), pipeline.Get()), "list");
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
        const UINT w = width, h = height;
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
            list->CopyBufferRegion(readback.Get(), 0, stats.Get(), 0, 8);
            barrier(stats.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        }
        else
            barrier(stats.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        barrier(converted.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        barrier(buffer.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Check(list->Close(), "list close");
        ID3D12CommandList* lists[] { list.Get() };
        if (!out->conversion.Arm()) return false;
        possiblySubmitted=true;
        input=snapshot;
        auto raw = QueueRaw(q);
        if (!raw) return false;
        raw(q,1,lists);
        return out->conversion.Signal();
    }
};

class Tracker
{
    Tracker() {
        recordingObserver.store([](ID3D12GraphicsCommandList* list) { Instance().OnReset(list); },
                                std::memory_order_release);
    }
    static constexpr uint32_t MinDraws=4;
    static constexpr unsigned OnAfter=30, OffAfter=120, Candidates=16, Marks=4, Ring=3;
    static constexpr size_t MaxLists=4096;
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
    // Stable addresses keep the per-thread cache valid. Every observed creation and successful Reset clears
    // the score before reuse; no callback dereferences an object after its final Release.
    std::mutex listsMutex;
    std::unordered_map<ID3D12GraphicsCommandList*, std::unique_ptr<ListState>> lists;
    static inline thread_local ID3D12GraphicsCommandList* cachedList = nullptr;
    static inline thread_local ListState* cachedState = nullptr;
    struct Candidate
    {
        ComPtr<ID3D12Resource> resource;
        uint64_t draws = 0;
        uint32_t runs = 0, largest = 0;
    };
    std::mutex mutex;
    // A zero session stops hook admission. Only Present starts a new session, under mutex.
    std::atomic<uint64_t>& trackingSession=recordingEpoch;
    uint64_t nextSession = 0;
    std::mutex presentMutex;
    std::atomic<UINT> width { 0 }, height { 0 };
    Candidate frame[Candidates];
    unsigned frameUsed = 0;
    uint64_t transitions = 0;


    std::shared_ptr<Selection> selection;
    uint64_t nextSelection=0;
    uint32_t threshold=MinDraws;
    ComPtr<ID3D12Device> device;
    ComPtr<IUnknown> owner;
    std::array<std::unique_ptr<Conversion>,Ring> slots{};
    int published=-1,reversed=-1;
    uint64_t below=0,above=0;
    unsigned countedFrames=0,freshRun=0,staleRun=0;
    bool on=false;
    std::atomic<unsigned> conversionPending{};
    std::atomic_bool idleCleanup{};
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
                try { it = lists.emplace(l, std::make_unique<ListState>()).first; }
                catch (...) { return nullptr; }
            }
            cachedList = l;
            cachedState = it->second.get();
        }
        // Only the thread recording this list touches its marks. Present cannot clear them concurrently.
        if (cachedState->session != session)
            cachedState->Clear(session);
        return cachedState;
    }

    void Append(ID3D12GraphicsCommandList* l, ID3D12Resource* r, D3D12_RESOURCE_STATES state, PFN_Barrier barrier, const Capture& cap)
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
        to.pResource = cap.plane.resource.Get();
        to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        to.PlacedFootprint = cap.footprint;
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
        union Storage { Tracker value; Storage():value(){} ~Storage(){} };
        static Storage storage;
        return storage.value;
    }


    bool Active() const { return trackingSession.load()!=0; }
    void OnReset(ID3D12GraphicsCommandList* l) {
        const auto session=trackingSession.load();
        if(session && !internalDepth && l)
            if(auto* s=Lookup(l,session)) s->Clear(session);
    }
    void OnDraw(ID3D12GraphicsCommandList* l)
    {
        const auto session = trackingSession.load();
        if (!session || internalDepth || !l)
            return;
        if (auto* s = Lookup(l, session))
            ++s->draws;
    }

    // After the game's ResourceBarrier was recorded: barrier is the original (not the hook).
    void OnBarrier(ID3D12GraphicsCommandList* l, UINT n, const D3D12_RESOURCE_BARRIER* barriers, PFN_Barrier barrier)
    {
        const auto session = trackingSession.load();
        if (!session || internalDepth || !l || !barriers || !barrier || width.load() == 0)
            return;
        if(l->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT) return;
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
            {
                // A full score table cannot establish whether this was a qualifying scene
                // write. Journal a miss for the selected depth plane instead of preserving P.
                if (outOf && (t.Subresource == D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES || t.Subresource == 0))
                {
                    std::shared_ptr<Selection> unscored;
                    {
                        std::lock_guard guard(mutex);
                        if (trackingSession.load() != session) return;
                        if (selection && t.pResource == selection->source.Get()) unscored=selection;
                    }
                    if (unscored)
                    {
                        if (auto record=NativeRecord::Observe(l))
                            record->Write(*unscored->capture.Get(),UINT64_MAX);
                    }
                }
                continue;
            }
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
            if (depthPlane && selection && t.pResource == selection->source.Get() && run >= threshold && pendingCount < 4)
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
                    return false; // No heap-overlap proof for a placed resource in this barrier array.
            }
            return true;
        };
        std::shared_ptr<Selection> current;
        {
            std::lock_guard guard(mutex);
            if(trackingSession.load()!=session) return;
            current=selection;
        }
        if(!current) return;
        auto record=NativeRecord::Observe(l);
        if(!record) return;
        for(unsigned k=0;k<pendingCount;++k) {
            const auto& p=pending[k];
            if(p.resource!=current->source.Get()) continue;
            if(!sole(p) || !record->Known() || !record->stamp.Eligible() || record->epoch!=session) {
                record->Write(*current->capture.Get(),UINT64_MAX);
                continue;
            }
            record->Write(*current->capture.Get(),current->generation);
            InternalRecording scope;
            Append(l,p.resource,p.state,barrier,*current->capture.Get());
        }
    }


  private:
    void Select(std::shared_ptr<Selection> next) {
        std::shared_ptr<Selection> previous;
        { std::lock_guard lock(mutex);
          previous.swap(selection); selection=next; threshold=MinDraws; }
        SubmissionBook::Instance().Select(std::move(next));
        on=false; published=-1; freshRun=staleRun=countedFrames=0;
        reversed=-1; below=above=0;
    }

    void Collect() {
        for(unsigned i=0;i<Ring;++i) {
            auto& slot=slots[i];
            if(!slot) continue;
            if(FAILED(slot->device->GetDeviceRemovedReason())) {
                if(slot->possiblySubmitted) --conversionPending;
                if(published==int(i)) published=-1;
                slot.reset(); // Terminal disposal is never a usable completion.
                continue;
            }
            if(!slot->possiblySubmitted) continue;
            const auto state=slot->out->conversion.Poll();
            if(state==Proof::State::Busy) continue;
            slot->possiblySubmitted=false; --conversionPending;
            slot->input.reset();
            if(state==Proof::State::Removed) {
                if(published>=0 && slots[published]==slot) published=-1;
                slot.reset(); continue;
            }
            if(!selection || reversed>=0 || slot->sampleGeneration!=selection->generation) continue;
            void* mapped=nullptr;
            const D3D12_RANGE range{0,8},none{0,0};
            if(FAILED(slot->readback->Map(0,&range,&mapped)) || !mapped) continue;
            uint32_t v[2]{}; std::memcpy(v,mapped,8); slot->readback->Unmap(0,&none);
            below+=v[0]; above+=v[1]; ++countedFrames;
            if(countedFrames>=OnAfter && above+below) {
                if(above>=below*3) reversed=0;
                else if(below>=above*3) reversed=1;
            }
        }
    }
    void Trim() {
        bool remains=false;
        for(unsigned i=0;i<Ring;++i) {
            auto& slot=slots[i];
            if(slot && !slot->possiblySubmitted && slot->out.use_count()==1 && int(i)!=published) slot.reset();
            remains=remains || bool(slot);
        }
        // Dropping converters above can release the last non-pool snapshot reference.
        SubmissionBook::Instance().Service(true);
        idleCleanup=!trackingSession.load() && remains;
    }
    bool Convert(ID3D12CommandQueue* q,const std::shared_ptr<Snapshot>& snapshot,bool wantReversed) {
      for(unsigned phase=0;phase<2;++phase) {
        for(unsigned j=1;j<=Ring;++j) {
            const unsigned i=(unsigned(published+1)+j-1)%Ring;
            auto& slot=slots[i];
            if(slot && (slot->possiblySubmitted || slot->out.use_count()!=1)) continue;
            const bool compatible=slot && slot->out->conversion.owner==owner &&
                slot->width==width && slot->height==height;
            if(phase==0 && !compatible) continue;
            try {
                InternalRecording scope;
                if(!compatible) {
                    slot.reset();
                    auto fresh=std::make_unique<Conversion>();
                    fresh->Setup(q,device.Get(),width,height);
                    slot=std::move(fresh);
                }
                slot->sampleGeneration=reversed<0?selection->generation:0;
                const bool accepted=slot->Dispatch(q,snapshot,selection->capture->footprint,selection->capture->mode,
                                                   reversed,wantReversed);
                if(slot->possiblySubmitted) ++conversionPending;
                if(accepted) published=static_cast<int>(i);
                else if(published==static_cast<int>(i)) published=-1;
                return accepted;
            } catch(...) {
                if(slot && slot->possiblySubmitted) ++conversionPending;
                else slot.reset();
                if(published==static_cast<int>(i)) published=-1;
                if(slot && slot->possiblySubmitted) return false;
            }
        }
      }
        return false;
    }
  public:
    GuideLease Present(ID3D12CommandQueue* q,UINT w,UINT h,bool wantReversed,bool enabled) {
        const bool armed=enabled && q && w && h && NativeQueue(q);
        GuideLease::Service();
        SubmissionBook::Instance().Service(!armed);
        if(!armed && !trackingSession.load() && !conversionPending.load() && !idleCleanup.load()) return {};
        std::lock_guard present(presentMutex);
        Collect();
        Candidate candidates[Candidates];
        unsigned count=0;
        { std::lock_guard guard(mutex);
          count=frameUsed; frameUsed=0;
          for(unsigned i=0;i<count;++i) candidates[i]=std::move(frame[i]); }
        if(!armed) {
            if(trackingSession.exchange(0)) { Select({}); owner.Reset(); device.Reset(); }
            Trim();
            return {};
        }
        if(device && FAILED(device->GetDeviceRemovedReason())) {
            trackingSession=0; Select({}); Trim(); device.Reset(); owner.Reset();
        }
        auto identity=Identity(q);
        if(!identity) return {};
        if(identity!=owner || w!=width || h!=height || !trackingSession.load()) {
            trackingSession=0; Select({}); Trim();
            device.Reset(); owner.Reset();
            if(FAILED(q->GetDevice(IID_PPV_ARGS(&device))) || FAILED(device->GetDeviceRemovedReason())) return {};
            owner=std::move(identity); width=w; height=h;
            trackingSession=++nextSession;
            idleCleanup=false;
            return {};
        }
        const Candidate* best=nullptr;
        for(unsigned k=0;k<count;++k)
            if(!best || candidates[k].draws>best->draws) best=&candidates[k];
        if(best && best->draws>=MinDraws && (!selection || best->resource!=selection->source)) {
            try {
                auto cap=Capture::Acquire(best->resource.Get(),device.Get());
                if(!cap) { Trim(); cap=Capture::Acquire(best->resource.Get(),device.Get()); }
                if(cap) {
                    auto sel=std::make_shared<Selection>();
                    sel->source=best->resource; sel->capture=std::move(cap); sel->device=device; sel->owner=owner;
                    sel->generation=++nextSelection; Select(std::move(sel));
                } else Select({});
            } catch(...) { Select({}); }
        }
        if(selection) for(unsigned k=0;k<count;++k) if(candidates[k].resource==selection->source) {
            std::lock_guard guard(mutex); threshold=(std::max)(MinDraws,candidates[k].largest/2); break;
        }
        auto snapshot=SubmissionBook::Instance().Take();
        const bool fresh=snapshot && selection && Convert(q,snapshot,wantReversed);
        if(fresh) {
            staleRun=0; if(freshRun<OnAfter) ++freshRun;
            if(freshRun>=OnAfter && reversed>=0) on=true;
        } else {
            freshRun=0;
            if(staleRun<=OffAfter*4) ++staleRun;
            if(staleRun>OffAfter) on=false;
            if(selection && staleRun>OffAfter*4) Select({});
        }
        return on && published>=0 ? GuideLease::HandOff(slots[published]->out) : GuideLease{};
    }
};
} // namespace Dx12SceneDepth
