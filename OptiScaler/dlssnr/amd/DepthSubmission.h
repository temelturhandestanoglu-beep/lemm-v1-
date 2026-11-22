#pragma once
#include "DepthProvenance.h"
#include "../submission/SubmissionTls.h"
#include <dxgi.h>
#include <wrl/client.h>
#include <array>
#include <atomic>
#include <memory>
#include <mutex>
#include <new>
#include <utility>
#include <vector>

namespace Dx12SceneDepth
{
using Microsoft::WRL::ComPtr;
using RawExecute = DlssNr::Submission::PFN_RawExecuteCommandLists;
inline thread_local unsigned internalDepth = 0, physicalDepth = 0;
struct InternalRecording : DlssNr::Submission::SuppressProxyWrap
{
    InternalRecording() { ++internalDepth; }
    ~InternalRecording() { --internalDepth; }
};
inline ComPtr<IUnknown> Identity(IUnknown* obj)
{
    ComPtr<IUnknown> result;
    if (obj) obj->QueryInterface(IID_PPV_ARGS(&result));
    return result;
}
inline std::atomic<void*> nativeQueueTarget {};
inline bool NativeQueue(ID3D12CommandQueue* q) {
    return q && (*reinterpret_cast<void***>(q))[10] == nativeQueueTarget.load(std::memory_order_acquire);
}
inline void WINAPI VirtualExecute(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists)
{ q->ExecuteCommandLists(n, lists); }

inline std::atomic<UINT64> planeBytes {};
inline constexpr UINT64 PlaneBudget = 256ull << 20;
struct Plane
{
    ComPtr<ID3D12Resource> resource;
    UINT64 charge = 0;
    Plane() = default;
    Plane(const Plane&) = delete;
    ~Plane() { resource.Reset(); planeBytes.fetch_sub(charge); }
    bool Create(ID3D12Device* d, const D3D12_RESOURCE_DESC& rd) {
        const auto size = d->GetResourceAllocationInfo(0,1,&rd).SizeInBytes;
        if (!size || size > PlaneBudget) return false;
        auto old = planeBytes.load();
        do { if (old > PlaneBudget-size) return false; }
        while (!planeBytes.compare_exchange_weak(old,old+size));
        charge = size;
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        hp.CreationNodeMask = hp.VisibleNodeMask = 1;
        return SUCCEEDED(d->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rd,
            D3D12_RESOURCE_STATE_COMMON,nullptr,IID_PPV_ARGS(&resource)));
    }
};
inline D3D12_RESOURCE_DESC BufferDesc(UINT64 size) {
    D3D12_RESOURCE_DESC rd{};
    rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width = size;
    rd.Height = rd.DepthOrArraySize = rd.MipLevels = rd.SampleDesc.Count = 1;
    rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    return rd;
}

template<class T> struct Cookie : IUnknown
{
    std::atomic<ULONG> refs{1};
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** out) override {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (iid != IID_IUnknown && iid != __uuidof(T)) return E_NOINTERFACE;
        *out = static_cast<T*>(this); AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++refs; }
    ULONG STDMETHODCALLTYPE Release() override {
        const ULONG left = --refs;
        if (!left) delete static_cast<T*>(this);
        return left;
    }
    static HRESULT Get(ID3D12Object* owner, ComPtr<T>& result) {
        UINT size = sizeof(IUnknown*);
        ComPtr<IUnknown> found;
        auto hr = owner->GetPrivateData(__uuidof(T),&size,found.GetAddressOf());
        if (FAILED(hr)) return hr;
        if (size != sizeof(IUnknown*) || !found) return E_NOINTERFACE;
        return found.As(&result);
    }
};
inline std::atomic<unsigned> captureMask {};
inline std::atomic<uint64_t> captureSerial {};
struct __declspec(uuid("3356bbde-d7a1-41cc-be4d-4015c18aa85e")) Capture : Cookie<Capture>
{
    Plane plane;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};
    UINT mode = 0, index = CaptureCount;
    UINT64 serial = ++captureSerial, bytes = 0;
    ~Capture() { if (index < CaptureCount) captureMask.fetch_and(~(1u<<index)); }
    bool Reserve() {
        for (unsigned i=0;i<CaptureCount;++i) {
            if (!(captureMask.fetch_or(1u<<i) & (1u<<i))) { index=i; return true; }
        }
        return false;
    }
    // Caller serializes installation. The attachment never owns its source.
    static ComPtr<Capture> Acquire(ID3D12Resource* source, ID3D12Device* device) {
        ComPtr<ID3D12Device> host;
        if (FAILED(source->GetDevice(IID_PPV_ARGS(&host))) || Identity(host.Get()) != Identity(device)) return {};
        ComPtr<Capture> cap;
        auto hr=Get(source,cap);
        if (SUCCEEDED(hr)) return cap;
        if (hr!=DXGI_ERROR_NOT_FOUND) return {};
        cap.Attach(new(std::nothrow) Capture);
        if (!cap || !cap->Reserve()) return {};
        auto rd=source->GetDesc();
        UINT rows=0; UINT64 row=0,total=0;
        auto& fp=cap->footprint;
        device->GetCopyableFootprints(&rd,0,1,0,&fp,&rows,&row,&total);
        if (rd.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || rd.SampleDesc.Count!=1 ||
            rd.MipLevels!=1 || rd.DepthOrArraySize!=1 || !rd.Width || !rd.Height ||
            fp.Offset!=0 || rows!=rd.Height || fp.Footprint.Width!=rd.Width ||
            fp.Footprint.Height!=rd.Height || fp.Footprint.Depth!=1 || row>fp.Footprint.RowPitch ||
            !total || total>PlaneBudget || total<UINT64(rows-1)*fp.Footprint.RowPitch+row) return {};
        auto f=fp.Footprint.Format;
        switch (rd.Format) {
        case DXGI_FORMAT_D16_UNORM: case DXGI_FORMAT_R16_TYPELESS:
            if (row!=rd.Width*2 || (f!=DXGI_FORMAT_R16_TYPELESS && f!=DXGI_FORMAT_D16_UNORM && f!=DXGI_FORMAT_R16_UNORM)) return {};
            cap->mode=2; break;
        case DXGI_FORMAT_D24_UNORM_S8_UINT: case DXGI_FORMAT_R24G8_TYPELESS:
            if (row!=rd.Width*4 || (f!=DXGI_FORMAT_R24_UNORM_X8_TYPELESS && f!=DXGI_FORMAT_R32_TYPELESS &&
                f!=DXGI_FORMAT_D24_UNORM_S8_UINT && f!=DXGI_FORMAT_R24G8_TYPELESS)) return {};
            cap->mode=1; break;
        case DXGI_FORMAT_D32_FLOAT_S8X24_UINT: case DXGI_FORMAT_R32G8X24_TYPELESS:
        case DXGI_FORMAT_D32_FLOAT: case DXGI_FORMAT_R32_TYPELESS:
            if (row!=rd.Width*4 || (f!=DXGI_FORMAT_R32_FLOAT && f!=DXGI_FORMAT_R32_TYPELESS &&
                f!=DXGI_FORMAT_D32_FLOAT && f!=DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS)) return {};
            break;
        default: return {};
        }
        cap->bytes=(total+3)&~UINT64(3);
        if (!cap->plane.Create(device,BufferDesc(cap->bytes)) ||
            FAILED(source->SetPrivateDataInterface(__uuidof(Capture),cap.Get()))) return {};
        return cap;
    }
};
inline std::atomic<unsigned> recordCount {}, taggedCount {};
struct __declspec(uuid("140b80b8-f103-4f4b-b1a1-90771366bef0")) NativeRecord : Cookie<NativeRecord>
{
    RecordingStamp stamp;
    bool tagged=false;
    ~NativeRecord() { if(tagged) --taggedCount; --recordCount; }
    void Write(const Capture& c, uint64_t selection) {
        stamp.Write(c.index,c.serial,selection);
        if (!tagged) { tagged=true; ++taggedCount; }
    }
    static ComPtr<NativeRecord> Read(ID3D12Object* list) {
        ComPtr<NativeRecord> r;
        if (!internalDepth && list && recordCount.load()) Get(list,r);
        return r;
    }
    static void Reset(ID3D12GraphicsCommandList* list, bool proven) {
        if (!list || internalDepth) return;
        ComPtr<NativeRecord> r;
        const auto hr=Get(list,r);
        if (hr==DXGI_ERROR_NOT_FOUND && proven) {
            if (recordCount.fetch_add(1)>=4096) { --recordCount; return; }
            r.Attach(new(std::nothrow) NativeRecord);
            if (!r) { --recordCount; return; }
            if (FAILED(list->SetPrivateDataInterface(__uuidof(NativeRecord),r.Get()))) return;
        }
        if (!r) return;
        if (r->tagged) { r->tagged=false; --taggedCount; }
        r->stamp={};
        if (proven) r->stamp.Reset();
    }
};

struct NativeListTargets {
    void* reset=nullptr;
    void* barrier=nullptr;
    void* predicate=nullptr;
    void* begin=nullptr;
    void* end=nullptr;
    bool Matches(ID3D12GraphicsCommandList* list) const {
        if(!list || list->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT) return false;
        auto** v=*reinterpret_cast<void***>(list);
        if(v[10]!=reset || v[26]!=barrier || v[55]!=predicate) return false;
        ComPtr<ID3D12GraphicsCommandList4> ext;
        const auto hr=list->QueryInterface(IID_PPV_ARGS(&ext));
        if(hr==E_NOINTERFACE) return true;
        if(FAILED(hr) || !ext || !begin || !end) return false;
        auto** v4=*reinterpret_cast<void***>(ext.Get());
        return v4[68]==begin && v4[69]==end;
    }
};
inline std::atomic<const NativeListTargets*> listTargets{};
inline void NewRecording(ID3D12GraphicsCommandList* l) {
    auto targets=listTargets.load(std::memory_order_acquire);
    if(targets && !internalDepth && l) NativeRecord::Reset(l,targets->Matches(l));
}
inline void Created(HRESULT hr,void** out) {
    if(SUCCEEDED(hr) && out && *out && !internalDepth && listTargets.load()) {
        ComPtr<ID3D12GraphicsCommandList> list;
        if(SUCCEEDED(static_cast<IUnknown*>(*out)->QueryInterface(IID_PPV_ARGS(&list)))) NewRecording(list.Get());
    }
}

// Each proof has a single owner while it is being recorded, issued or polled.
// A failed signal can be covered only by a subsequent signal on this same queue.
struct Proof
{
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<IUnknown> owner;
    ComPtr<ID3D12Fence> fence;
    UINT64 value=0;
    bool pending=false, confirmed=false;
    bool Init(ID3D12CommandQueue* q, ID3D12Device* device) {
        queue=q; owner=Identity(q);
        return owner && SUCCEEDED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)));
    }
    bool Arm() {
        if (pending || value>=UINT64_MAX-1) return false;
        ++value; pending=true; confirmed=false; return true;
    }
    bool Signal() { confirmed=SUCCEEDED(queue->Signal(fence.Get(),value)); return confirmed; }
    enum class State { Busy, Complete, Removed };
    State Poll() {
        if (!pending) return State::Complete;
        const auto done=fence->GetCompletedValue();
        if (done==UINT64_MAX) return State::Removed;
        if (!confirmed) { Signal(); return State::Busy; }
        if (done<value) return State::Busy;
        pending=false;
        return State::Complete;
    }
};

struct Snapshot
{
    Proof proof;
    Plane plane;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<Capture> input;
    UINT64 bytes=0;
    bool Init(ID3D12CommandQueue* queue,ID3D12Device* device,UINT64 size) {
        bytes=size;
        return proof.Init(queue,device) && plane.Create(device,BufferDesc(size)) &&
           SUCCEEDED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator))) &&
           SUCCEEDED(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),nullptr,IID_PPV_ARGS(&list))) &&
           SUCCEEDED(list->Close());
    }
    bool Record(Capture* c) {
        input=c;
        if (FAILED(allocator->Reset()) || FAILED(list->Reset(allocator.Get(),nullptr))) return false;
        D3D12_RESOURCE_BARRIER b{};
        b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={c->plane.resource.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,
            D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_COPY_SOURCE};
        list->ResourceBarrier(1,&b);
        list->CopyBufferRegion(plane.resource.Get(),0,c->plane.resource.Get(),0,bytes);
        return SUCCEEDED(list->Close());
    }
};
struct Selection
{
    ComPtr<ID3D12Resource> source;
    ComPtr<Capture> capture;
    ComPtr<ID3D12Device> device;
    ComPtr<IUnknown> owner;
    uint64_t generation=0;
};
class SubmissionBook
{
    std::mutex book;
    std::shared_ptr<Selection> selected;
    std::shared_ptr<Snapshot> newest;
    Freshness freshness;
    std::array<std::shared_ptr<Snapshot>,3> slots{};
    std::array<std::atomic_bool,3> checkout{};
    std::atomic<unsigned> pending{};
    void Put(unsigned i, std::shared_ptr<Snapshot>&& slot) {
        slots[i]=std::move(slot);
        checkout[i].store(false,std::memory_order_release);
    }
    bool Collect(std::shared_ptr<Snapshot>& s) {
        if (!s || !s->proof.pending) return true;
        const auto state=s->proof.Poll();
        if (state==Proof::State::Busy) return false;
        --pending;
        if (state==Proof::State::Removed) s.reset();
        else s->input.Reset();
        return true;
    }
  public:
    static SubmissionBook& Instance() { static auto* b=new SubmissionBook; return *b; }
    void Select(std::shared_ptr<Selection> s) {
        std::shared_ptr<Snapshot> prev;
        { std::lock_guard guard(book); selected.swap(s); newest.swap(prev); freshness.Reset(); }
    }
    std::shared_ptr<Snapshot> Take() {
        std::shared_ptr<Snapshot> s;
        { std::lock_guard guard(book); if (freshness.Take()) s.swap(newest); }
        return s;
    }
    void Service() {
        if (!pending.load()) return;
        InternalRecording scope;
        for(unsigned i=0;i<slots.size();++i) {
            if(checkout[i].exchange(true)) continue;
            if(slots[i].use_count()==1) Collect(slots[i]);
            checkout[i]=false;
        }
    }
    void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw) {
        if(internalDepth || physicalDepth || !taggedCount.load() || !lists || !n || !NativeQueue(q)) {
            raw(q,n,lists); return;
        }
        std::shared_ptr<Selection> sel;
        { std::lock_guard guard(book); sel=selected; }
        if(!sel) { raw(q,n,lists); return; }
        uint64_t writer=0;
        for(UINT i=0;i<n;++i) {
            if(auto r=NativeRecord::Read(lists[i])) {
                auto last=r->stamp.Last(sel->capture->index,sel->capture->serial);
                if(last) writer=last;
            }
        }
        if(!writer) { raw(q,n,lists); return; }
        uint64_t ordinal=0;
        std::shared_ptr<Snapshot> old;
        { std::lock_guard guard(book);
          if(selected==sel) { ordinal=freshness.Begin(); newest.swap(old); } }
        if(!ordinal) { raw(q,n,lists); return; }
        old.reset();
        std::shared_ptr<Snapshot> snap;
        std::vector<ID3D12CommandList*> batch;
        unsigned occupied=UINT_MAX;
        bool suffix=false;
        try {
            InternalRecording scope;
            if(writer==sel->generation && Identity(q)==sel->owner && n<UINT_MAX) {
                for(unsigned i=0;i<slots.size();++i) {
                    if(checkout[i].exchange(true)) continue;
                    if(slots[i].use_count()>1 || !Collect(slots[i])) {checkout[i]=false; continue;}
                    occupied=i;
                    snap=std::move(slots[i]);
                    if(!snap || snap->bytes!=sel->capture->bytes || snap->proof.owner!=sel->owner) {
                        snap.reset();
                        snap=std::make_shared<Snapshot>();
                        if(!snap->Init(q,sel->device.Get(),sel->capture->bytes)) {snap.reset(); break;}
                    }
                    batch.assign(lists,lists+n);
                    batch.push_back(snap->list.Get());
                    if(!snap->Record(sel->capture.Get())) {snap.reset(); break;}
                    suffix=snap->proof.Arm();
                    break;
                }
            }
        } catch(...) { snap.reset(); }
        // No optional allocation or callback after raw that can cause the game work to be resubmitted.
        struct PhysicalScope { PhysicalScope(){++physicalDepth;} ~PhysicalScope(){--physicalDepth;} };
        bool accepted=false;
        if(suffix) ++pending;
        try {
            PhysicalScope scope;
            raw(q,suffix?n+1:n,suffix?batch.data():lists);
            if(suffix) accepted=snap->proof.Signal();
        } catch(...) {
            { std::lock_guard guard(book); freshness.End(ordinal,false); }
            if(occupied!=UINT_MAX) Put(occupied,std::move(snap));
            throw;
        }
        { std::lock_guard guard(book);
          freshness.End(ordinal,accepted);
          if(freshness.accepted==ordinal) newest=snap; }
        if(occupied!=UINT_MAX) Put(occupied,std::move(snap));
    }
};
inline void PhysicalExecute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw) {
    SubmissionBook::Instance().Execute(q,n,lists,raw);
}
inline void LogicalPhysicalExecute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists) {
    auto raw=DlssNr::Submission::g_rawExecuteCommandLists;
    if (raw && NativeQueue(q)) PhysicalExecute(q,n,lists,raw);
    else VirtualExecute(q,n,lists); // preserve a wrapper's own this/dispatch
}
}
