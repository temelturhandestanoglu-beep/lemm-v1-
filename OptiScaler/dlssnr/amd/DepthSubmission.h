#pragma once
#include "DepthProvenance.h"
#include "../submission/SubmissionTls.h"
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <framegen/lifecycle/TemporalSubmission104.h>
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
inline thread_local unsigned internalDepth = 0;
inline std::atomic<uint64_t> recordingEpoch{};
using RecordingObserver = void (*)(ID3D12GraphicsCommandList*);
inline std::atomic<RecordingObserver> recordingObserver{};
// Reset observers run even when optional depth capture is inactive.
inline std::atomic<RecordingObserver> recordingResetObserver{};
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
struct QueueHook {
    std::atomic<void*> target{};
    std::atomic<RawExecute> trampoline{};
    std::atomic_bool native{};
    void Bind(void* implementation,RawExecute raw,bool proven) {
        native=proven; trampoline=raw; target.store(implementation,std::memory_order_release);
    }
    RawExecute Get(ID3D12CommandQueue* q,bool requireNative) const {
        if(!q || target.load(std::memory_order_acquire)!=(*reinterpret_cast<void***>(q))[10] ||
           (requireNative && !native.load())) return nullptr;
        return trampoline.load();
    }
};
inline QueueHook amdQueueHook,submissionQueueHook;
inline RawExecute QueueRaw(ID3D12CommandQueue* q,bool requireNative=true) {
    auto raw=amdQueueHook.Get(q,requireNative);
    return raw?raw:submissionQueueHook.Get(q,requireNative);
}
inline bool NativeQueue(ID3D12CommandQueue* q) {return QueueRaw(q)!=nullptr;}
inline thread_local unsigned forwardingNative=0;
inline bool NativeImplementation(ID3D12Device* dev,ID3D12CommandQueue* q) {
    ComPtr<ID3D12CommandQueue> probe;
    D3D12_COMMAND_QUEUE_DESC desc{};
    return dev && q && SUCCEEDED(dev->CreateCommandQueue(&desc,IID_PPV_ARGS(&probe))) &&
        (*reinterpret_cast<void***>(probe.Get()))[10]==(*reinterpret_cast<void***>(q))[10];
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
        if (!d || d->GetNodeCount()!=1 || resource || charge) return false;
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
        if (!source || !device || device->GetNodeCount()!=1) return {};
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
    uint64_t epoch=0, metadata=0;
    // A failed metadata read may hide a Reset or writer in an existing cookie. Invalidate all
    // older proofs without making the source permanently unusable. Only an observed successful
    // native Reset renews a record's generation; a delayed old list remains opaque after recovery.
    inline static std::atomic<uint64_t> metadataEpoch{1};
    static void Unreadable() {
        auto previous=metadataEpoch.load();
        while(previous!=UINT64_MAX && !metadataEpoch.compare_exchange_weak(previous,previous+1)) {}
    }
    bool Known() const {
        const auto current=metadataEpoch.load();
        return current!=UINT64_MAX && stamp.known && metadata==current;
    }
    bool tagged=false;
    ~NativeRecord() { if(tagged) --taggedCount; --recordCount; }
    void Write(const Capture& c, uint64_t selection) {
        stamp.Write(c.index,c.serial,selection);
        if (!tagged) { tagged=true; ++taggedCount; }
    }
    static ComPtr<NativeRecord> Read(ID3D12Object* list) {
        ComPtr<NativeRecord> r;
        if (!internalDepth && list && recordCount.load()) {
            const auto hr=Get(list,r);
            if(FAILED(hr) && hr!=DXGI_ERROR_NOT_FOUND) Unreadable();
        }
        return r;
    }
    static void Reset(ID3D12GraphicsCommandList* list, bool proven) {
        if (!list || internalDepth) return;
        ComPtr<NativeRecord> r;
        const auto hr=Get(list,r);
        if(FAILED(hr) && hr!=DXGI_ERROR_NOT_FOUND) { Unreadable(); return; }
        const auto current=recordingEpoch.load(std::memory_order_acquire);
        if (!current) {
            // Successful Reset discards this recording. Remove our cookie while inactive so idle lists
            // do not keep paying GetPrivateData costs once the last previously tagged recording is gone.
            if (r) list->SetPrivateDataInterface(__uuidof(NativeRecord),nullptr);
            return;
        }
        if (hr==DXGI_ERROR_NOT_FOUND && proven) {
            if (recordCount.fetch_add(1)>=4096) { --recordCount; return; }
            r.Attach(new(std::nothrow) NativeRecord);
            if (!r) { --recordCount; return; }
            if (FAILED(list->SetPrivateDataInterface(__uuidof(NativeRecord),r.Get()))) return;
        }
        if (!r) return;
        if (r->tagged) { r->tagged=false; --taggedCount; }
        r->stamp={};
        r->epoch=current;
        r->metadata=metadataEpoch.load();
        if (proven) r->stamp.Reset();
    }
    static ComPtr<NativeRecord> Observe(ID3D12GraphicsCommandList* list) {
        ComPtr<NativeRecord> r;
        if (!list || internalDepth) return r;
        const auto hr=Get(list,r);
        if (SUCCEEDED(hr)) return r;
        if (hr!=DXGI_ERROR_NOT_FOUND) {
            Unreadable();
            return {};
        }
        if (recordCount.fetch_add(1)>=4096) { --recordCount; return {}; }
        r.Attach(new(std::nothrow) NativeRecord);
        if (!r) { --recordCount; return {}; }
        // No observed creation/reset: preserve unknown eligibility, but journal a selected-source miss.
        if (FAILED(list->SetPrivateDataInterface(__uuidof(NativeRecord),r.Get()))) return {};
        return r;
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
    if (l) if (auto reset=recordingResetObserver.load(std::memory_order_acquire)) reset(l);
    if (internalDepth || !l) return;
    const auto epoch=recordingEpoch.load(std::memory_order_acquire);
    if (!epoch && !taggedCount.load(std::memory_order_acquire)) return;
    auto targets=listTargets.load(std::memory_order_acquire);
    NativeRecord::Reset(l,epoch && targets && targets->Matches(l));
    if (epoch)
        if (auto notify=recordingObserver.load(std::memory_order_acquire)) notify(l);
}
inline void Created(HRESULT hr,void** out) {
    if(SUCCEEDED(hr) && out && *out && !internalDepth &&
       (recordingEpoch.load(std::memory_order_acquire) || taggedCount.load(std::memory_order_acquire))) {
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

inline std::atomic<unsigned> liveSnapshots{};
struct Snapshot
{
    static constexpr UINT MaxBatch=4096;
    std::array<ID3D12CommandList*,MaxBatch+1> batch{};
    Proof proof;
    Plane plane;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<Capture> input;
    UINT64 bytes=0;
    Snapshot() { ++liveSnapshots; }
    ~Snapshot() { --liveSnapshots; }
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
    std::array<Freshness,CaptureCount> freshness{};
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
    using PhysicalOrder = void (*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*, RawExecute);
    inline static std::atomic<PhysicalOrder> physicalOrder {};
    static SubmissionBook& Instance() {
        // No allocation on the first intercepted game Execute, and no static teardown of pending work.
        union Storage { SubmissionBook value; Storage():value(){} ~Storage(){} };
        static Storage storage;
        return storage.value;
    }
    void Select(std::shared_ptr<Selection> s) {
        std::shared_ptr<Snapshot> prev;
        { std::lock_guard guard(book); selected.swap(s); newest.swap(prev); for(auto& f:freshness) f.Reset(); }
    }
    std::shared_ptr<Snapshot> Take() {
        std::shared_ptr<Snapshot> s;
        { std::lock_guard guard(book);
          if (selected && freshness[selected->capture->index].Take()) s.swap(newest); }
        return s;
    }
    void Service(bool trim=false) {
        if (trim ? !liveSnapshots.load() : !pending.load()) return;
        InternalRecording scope;
        for(unsigned i=0;i<slots.size();++i) {
            if(checkout[i].exchange(true)) continue;
            if(slots[i].use_count()==1 && Collect(slots[i]) && trim) slots[i].reset();
            checkout[i]=false;
        }
    }
    void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw) {
        if(internalDepth || !lists || !n ||
           (!recordingEpoch.load(std::memory_order_acquire) && !taggedCount.load())) {
            raw(q,n,lists); return;
        }
        // Snapshot the whole recording; Present may change selection before these lists reach the queue.
        std::array<RecordingStamp::Writer,CaptureCount> writers{};
        bool tagged=false, opaque=false;
        for(UINT i=0;i<n;++i) {
            auto r=NativeRecord::Read(lists[i]);
            // An absent/unreadable cookie or an unobserved recording cannot prove that the
            // selected source was untouched. Veto this entire physical batch, in either order.
            if(!r || !r->Known()) { opaque=true; continue; }
            for(unsigned k=0;k<CaptureCount;++k) if(r->stamp.writers[k].capture) {
                writers[k]=r->stamp.writers[k]; tagged=true;
            }
        }
        if(!tagged && !opaque) { raw(q,n,lists); return; }
        std::array<uint64_t,CaptureCount> tickets{};
        std::shared_ptr<Selection> sel;
        std::shared_ptr<Snapshot> old;
        uint64_t writer=0;
        { std::lock_guard guard(book);
          for(unsigned i=0;i<CaptureCount;++i)
              if(opaque || writers[i].capture) tickets[i]=freshness[i].Begin();
          sel=selected;
          if(sel && (opaque || writers[sel->capture->index].capture==sel->capture->serial)) {
              writer=writers[sel->capture->index].selection; newest.swap(old);
          }
        }
        const auto finish=[&](bool accepted,const std::shared_ptr<Snapshot>& sample) {
            std::lock_guard guard(book);
            for(unsigned i=0;i<CaptureCount;++i) if(tickets[i]) {
                auto& f=freshness[i];
                const bool current=accepted && sel && selected==sel && i==sel->capture->index;
                f.End(tickets[i],current);
                if(current && f.accepted==tickets[i]) newest=sample;
            }
        };
        old.reset();
        std::shared_ptr<Snapshot> snap;
        unsigned occupied=UINT_MAX;
        bool suffix=false;
        try {
            InternalRecording scope;
            if(!opaque && sel && writer==sel->generation &&
               NativeQueue(q) && Identity(q)==sel->owner && n<=Snapshot::MaxBatch) {
                // Prefer a compatible idle slot. If a cold replacement cannot fit, trim all other
                // completed slots once; never let an empty first slot starve a reusable later one.
                for(unsigned phase=0;phase<3 && !suffix;++phase) {
                  if (phase==2) Service(true);
                  for(unsigned i=0;i<slots.size();++i) {
                    if(checkout[i].exchange(true)) continue;
                    if(slots[i].use_count()>1 || !Collect(slots[i])) {checkout[i]=false; continue;}
                    const bool compatible=slots[i] && slots[i]->bytes==sel->capture->bytes &&
                        slots[i]->proof.owner==sel->owner;
                    if (phase==0 && !compatible) {checkout[i]=false; continue;}
                    occupied=i;
                    snap=std::move(slots[i]);
                    if(!compatible) {
                        snap.reset();
                        snap=std::make_shared<Snapshot>();
                        if(!snap->Init(q,sel->device.Get(),sel->capture->bytes)) {
                            snap.reset(); Put(occupied,{}); occupied=UINT_MAX; continue;
                        }
                    }
                    for (UINT k=0;k<n;++k) snap->batch[k]=lists[k];
                    snap->batch[n]=snap->list.Get();
                    if(!snap->Record(sel->capture.Get())) {snap.reset(); break;}
                    suffix=snap->proof.Arm();
                    break;
                  }
                  if (occupied!=UINT_MAX && !suffix) break;
                }
            }
        } catch(...) { snap.reset(); }
        // No optional allocation or callback after raw that can cause the game work to be resubmitted.
        bool accepted=false;
        if(suffix) ++pending;
        try {
            const UINT count=suffix?n+1:n;
            auto native=suffix?snap->batch.data():lists;
            // The depth snapshot suffix is part of this submission. A second
            // hook forwarding the expanded array must not stamp it again.
            DlssNr::Submission::PhysicalSubmissionScope104 forwarded(q,count,native,suffix);
            raw(q,count,native);
            if(suffix) accepted=snap->proof.Signal();
        } catch(...) {
            finish(false,{});
            if(occupied!=UINT_MAX) Put(occupied,std::move(snap));
            throw;
        }
        finish(accepted,snap);
        if(occupied!=UINT_MAX) Put(occupied,std::move(snap));
    }
};
// Adapt the existing raw-function-pointer ABI without presenting AE helper
// lists to the depth/Daniel metadata readers. Their analysis sees the original
// game recording; temporal expansion happens only at the final native call.
class TemporalPhysicalScope104
{
    inline static thread_local TemporalPhysicalScope104* current=nullptr;
    TemporalPhysicalScope104* previous;
    RawExecute raw;
    bool proven=true;
  public:
    explicit TemporalPhysicalScope104(RawExecute execute)
        : previous(current),raw(execute==Forward && current?current->raw:execute)
    {current=this;}
    ~TemporalPhysicalScope104(){current=previous;}
    TemporalPhysicalScope104(const TemporalPhysicalScope104&)=delete;
    TemporalPhysicalScope104& operator=(const TemporalPhysicalScope104&)=delete;
    bool Proven() const{return proven;}
    static void WINAPI Forward(ID3D12CommandQueue* queue,UINT count,ID3D12CommandList* const* native)
    {
        auto* held=current;
        const bool result=FrameLifecycle::Dx12::ExecuteTemporal104(queue,count,native,
            [held](ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists) {
                DlssNr::Submission::PhysicalSubmissionScope104 forwarded(q,n,lists);
                held->raw(q,n,lists);
            });
        held->proven=held->proven && result;
    }
};
inline void PhysicalExecute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw) {
    // Direct/passive entries must take the same gate as logical expansion
    // before any Daniel ordering mutex or reentrant native callback.
    std::lock_guard submitLock(DlssNr::Submission::g_submissionMutex104);
    if(DlssNr::Submission::PhysicalSubmissionScope104::Contains(q,n,lists)) {
        raw(q,n,lists);return;
    }
    DlssNr::Submission::PhysicalSubmissionScope104 physical(q,n,lists);
    // The logical proxy is stamped by its caller; physical native lists are
    // stamped here, including helper lists and arbitrarily large batches.
    auto& uses=FrameLifecycle::Dx12::Uses();
    const auto batch=(q && lists && raw)?
        uses.Before(n,[&](std::size_t i){return reinterpret_cast<std::uintptr_t>(lists[i]);},false,q):
        FrameLifecycle::Dx12::GpuUseTracker103::Submission{};
    try {
        TemporalPhysicalScope104 temporal(raw);
        if (auto order=SubmissionBook::physicalOrder.load(std::memory_order_acquire))
            order(q,n,lists,TemporalPhysicalScope104::Forward);
        else SubmissionBook::Instance().Execute(q,n,lists,TemporalPhysicalScope104::Forward);
        if(!temporal.Proven()){uses.Unproven(batch);return;}
    } catch(...) {uses.Unproven(batch);throw;}
    if(batch)uses.Submitted(batch,FrameLifecycle::Dx12::Timelines().Signal(q));
}
inline void LogicalPhysicalExecute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists) {
    if(auto raw=QueueRaw(q,false)) PhysicalExecute(q,n,lists,raw);
    else {
        // If an unknown wrapper forwards into a hooked native queue, that hook must bypass logical expansion.
        struct Forward { Forward(){++forwardingNative;} ~Forward(){--forwardingNative;} } scope;
        VirtualExecute(q,n,lists);
    }
}
}
