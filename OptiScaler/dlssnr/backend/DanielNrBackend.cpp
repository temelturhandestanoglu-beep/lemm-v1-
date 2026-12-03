#include "pch.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include "DanielNrBackend.h"
#include "NrHandover.h"
#include "DanielFastDx12.h"
#include "DanielPreparationEvidence.h"
#include "NrWorkspaceCache.h"
#include <dxgi1_4.h>
#include "DanielFastFrame.h"
#include "../amd/ColorEncoding.h"
#include "../submission/SubmissionTls.h"
#include <framegen/nvngx/DanielRuntime.h>
#include <framegen/nvngx/DanielRuntimeGpu.h>
#include <misc/StageTiming103.h>
// The core dynamically resolves entries on the owned carrier. Only the carrier exports them.
#define FFX_API_ENTRY
#include "../transport/DanielNrFfxApi.h"
#include "../transport/sdk/upscalers/include/ffx_upscale.h"
#include "../transport/sdk/api/include/dx12/ffx_api_dx12.h"
#include <atomic>
#include <array>
#include <chrono>
#include <cmath>
#include <mutex>
#include <optional>
#include <typeinfo>
namespace DanielRuntime::Gpu { void CancelNrList(ID3D12GraphicsCommandList*); }

namespace DlssNr::Backend
{
namespace
{
using Microsoft::WRL::ComPtr;
constexpr auto ReadState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr auto ImageFormat = DXGI_FORMAT_R16G16B16A16_FLOAT;
std::atomic<void*> contextOwner { nullptr };
std::atomic<std::uint64_t> nextCookie { 0 };

template<class T> T CarrierExport(const char* name)
{
    return reinterpret_cast<T>(DanielRuntime::GetNrCarrierExport(name));
}
bool SameObject(IUnknown* first, IUnknown* second)
{
    if (first == second) return first != nullptr;
    ComPtr<IUnknown> a, b;
    return first && second && SUCCEEDED(first->QueryInterface(IID_PPV_ARGS(&a))) &&
           SUCCEEDED(second->QueryInterface(IID_PPV_ARGS(&b))) && a.Get() == b.Get();
}
bool OnDevice(ID3D12Device* device, ID3D12DeviceChild* child)
{
    ComPtr<ID3D12Device> actual;
    return child && SUCCEEDED(child->GetDevice(IID_PPV_ARGS(&actual))) && SameObject(actual.Get(), device);
}
void Transition(ID3D12GraphicsCommandList* list, ID3D12Resource* resource, D3D12_RESOURCE_STATES before,
                D3D12_RESOURCE_STATES after)
{
    if (!resource || before == after) return;
    D3D12_RESOURCE_BARRIER barrier {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = {resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after};
    list->ResourceBarrier(1, &barrier);
}
bool Texture(ID3D12Resource* image, ID3D12Device* device, UINT w, UINT h)
{
    if (!OnDevice(device, image)) return false;
    const auto d = image->GetDesc();
    return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.MipLevels == 1 && d.DepthOrArraySize == 1 &&
           d.SampleDesc.Count == 1 && !d.SampleDesc.Quality && d.Width >= w && d.Height >= h;
}
// A typed sRGB texture cannot generally take a raw UNORM view. Copy its encoded
// components unchanged to a compatible typeless allocation before numeric conversion.
DXGI_FORMAT StagingFormat(DXGI_FORMAT format)
{
    if (format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB) return DXGI_FORMAT_R8G8B8A8_TYPELESS;
    if (format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB) return DXGI_FORMAT_B8G8R8A8_TYPELESS;
    return DXGI_FORMAT_UNKNOWN;
}
bool ColourFormat(DXGI_FORMAT format)
{
    switch (format)
    {
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_TYPELESS: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_TYPELESS: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
    case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R16G16B16A16_FLOAT:
    case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R32G32B32A32_FLOAT: return true;
    default: return false;
    }
}
int FindList(ID3D12CommandList* list, UINT n, ID3D12CommandList* const* lists)
{
    if (list && lists)
        for (UINT i = 0; i < n; ++i)
            if (lists[i] == list) return static_cast<int>(i);
    return -1;
}
} // namespace

struct DanielNrBackend::Impl
{
    mutable std::recursive_mutex mutex;
    std::atomic<bool> exiting {false}, resetRequested{false};
    std::atomic<ID3D12CommandList*> watched{nullptr};
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    std::chrono::steady_clock::time_point fastRetryAfter {};
    PfnFfxCreateContext create = nullptr;
    PfnFfxDestroyContext destroy = nullptr;
    PfnFfxDispatch dispatch = nullptr;
    LemmyFfxCopyBindFn bind = nullptr;
    LemmyFfxCopyObserveFn observe = nullptr;
    LemmyFfxCopyRetainSourceFn retainSource = nullptr;
    // Native hooks can retain the addresses of this context and public descriptors.
    ffxContext context = nullptr;
    ffxCreateContextDescUpscale upscale {};
    ffxCreateBackendDX12Desc backend {};
    std::uint64_t contextId = 0, nextFence = 0;
    NrFrameReceipt last;
    bool broken = false, reset = true, stopped = false, destroyFailed = false, recreate = false;
    bool deviceLost = false; // 1.1.7.1: device removal keeps every handover gate closed.
    std::atomic<bool> active{false};
    bool recordDeferred=false;
    bool contextDispatchObserved=false;
    struct Workspace {
        ComPtr<ID3D12Resource> output, staging;
        std::unique_ptr<AmdPreSr::ColorEncoding> convert;
        DanielFast::Dx12 fast;
    };
    struct Slot {
        LmvEvidence::Correlation evidence{};
        Workspace work;
        ComPtr<ID3D12GraphicsCommandList> recording;
        ComPtr<ID3D12Resource> colour, motion, depth, exposure, recordedSource;
        NrFrameReceipt pending;
        bool submissionStarted=false;
    };
    // Matches the existing three private pre-SR reservations. No CPU fence wait
    // is allowed under the caller's shared submission/lifecycle locks.
    static constexpr unsigned SlotCount=3;
    std::array<Slot,SlotCount> slots;
    unsigned activeSlot=SlotCount;
    unsigned capacity=SlotCount;
    using WorkspaceBank=std::array<Workspace,SlotCount>;
    NrWorkspaceCache<WorkspaceBank,2> inactive{96ull*1024*1024};
    Slot* Current() { return activeSlot<SlotCount?&slots[activeSlot]:nullptr; }
    const Slot* Current() const { return activeSlot<SlotCount?&slots[activeSlot]:nullptr; }
    unsigned LiveJobs() const {
        unsigned count=0;
        for(const auto& slot:slots)if(slot.recording)++count;
        return count;
    }
    bool HasWork() const { return LiveJobs()!=0; }
    DlssNr::Backend::Handover::State HandoverState() const {
        return {broken, HasWork(), exiting, deviceLost, retired, context!=nullptr};
    }
    WorkspaceBank TakeWorkspaces() {
        WorkspaceBank bank;
        for(unsigned i=0;i<SlotCount;++i)bank[i]=std::move(slots[i].work);
        return bank;
    }
    void RestoreWorkspaces(WorkspaceBank bank) {
        for(unsigned i=0;i<SlotCount;++i)slots[i].work=std::move(bank[i]);
    }
    std::optional<WorkspaceKey> prepared;
    std::atomic<bool> background{false};
    bool retired=true;
    std::uint64_t Headroom()const {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDXGIAdapter3> adapter;
        DXGI_QUERY_VIDEO_MEMORY_INFO budget{};
        if(FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) ||
           FAILED(factory->EnumAdapterByLuid(device->GetAdapterLuid(),IID_PPV_ARGS(&adapter))) ||
           FAILED(adapter->QueryVideoMemoryInfo(0,DXGI_MEMORY_SEGMENT_GROUP_LOCAL,&budget)))return 0;
        return budget.Budget>budget.CurrentUsage?budget.Budget-budget.CurrentUsage:0;
    }
    std::uint64_t WorkspaceBytes()const {
        std::uint64_t total=0;
        const auto add=[&](std::uint64_t bytes){
            total=bytes>UINT64_MAX-total?UINT64_MAX:total+bytes;
        };
        for(const auto& slot:slots){
            const auto& work=slot.work;
            add(work.fast.AllocationBytes(device.Get()));
            if(work.convert)add(work.convert->AllocationBytes());
            for(auto* image:{work.output.Get(),work.staging.Get()}) if(image){
                auto desc=image->GetDesc();
                add(device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes);
            }
        }
        return total;
    }
    struct Job {Impl* owner; HMODULE module; WorkspaceKey key; bool retire; DXGI_FORMAT stage; bool convert; bool inverted; bool useFast;LmvEvidence::Correlation evidence{};};
    std::uint64_t RequiredBytes(const Job& job) const {
        auto width=job.key.width,height=job.key.height;
        std::uint64_t bytes=0;
        const auto add=[&](UINT w,UINT h,DXGI_FORMAT format,bool uav){
            D3D12_RESOURCE_DESC desc{};
            desc.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;desc.Width=w;desc.Height=h;
            desc.MipLevels=desc.DepthOrArraySize=1;desc.SampleDesc.Count=1;desc.Format=format;
            desc.Flags=uav?D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS:D3D12_RESOURCE_FLAG_NONE;
            const auto allocation=device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes;
            bytes=allocation>UINT64_MAX-bytes?UINT64_MAX:bytes+allocation;
        };
        add(width,height,ImageFormat,true);
        if(job.stage!=DXGI_FORMAT_UNKNOWN)add(width,height,job.stage,false);
        if(job.convert)add(width,height,ImageFormat,true);
        if(job.useFast){
            add(width,height,DXGI_FORMAT_R16G16_FLOAT,true);
            add(width,height,ImageFormat,true);
            const auto w=nr::fast::low(width),h=nr::fast::low(height);
            add(w,h,DXGI_FORMAT_R32G32B32A32_FLOAT,true);add(w,h,DXGI_FORMAT_R32G32B32A32_FLOAT,true);
        }
        return bytes>UINT64_MAX/SlotCount?UINT64_MAX:bytes*SlotCount;
    }
    static DWORD WINAPI Worker(void* opaque) {
        auto job=std::unique_ptr<Job>(static_cast<Job*>(opaque));
        auto& s=*job->owner;
        const auto module=job->module;
        {
        LmvEvidence::Context context(job->evidence);
        LmvEvidence::Scope work(LmvEvidence::Site::DanielWorker,LmvEvidence::EvidenceClass::ApplicationWork,job->evidence,LmvEvidence::Object(job->owner));
        LmvEvidence::Milestone(LmvEvidence::Site::DanielWorker,LmvEvidence::EventKind::Started,LmvEvidence::Value(job->retire));
        auto outcome=LmvEvidence::Outcome::Deferred;
        unsigned preparedCapacity=0;
        using DanielPreparation::Phase;
        DanielPreparation::Evidence preparation;
        preparation.Enter(Phase::Retirement);
        try {
            std::lock_guard lock(s.mutex);
            std::lock_guard api(DanielRuntime::ApiMutex());
            const auto headroom=s.Headroom();
            s.inactive.Trim(headroom);
            const auto bytes=s.prepared?s.WorkspaceBytes():0;
            const bool canRetire=!s.exiting && !s.HasWork();
            if(canRetire)outcome=LmvEvidence::Outcome::Failed;
            else preparation.result.reason=s.exiting?DanielPreparation::Reason::Exiting:DanielPreparation::Reason::InFlight;
            if(preparation.Finish(canRetire && s.DestroyContext(true,&preparation.result),outcome)){
                if(s.prepared)
                    s.inactive.Store(*s.prepared,s.TakeWorkspaces(),bytes,headroom,[&]{
                        return !s.broken && !s.HasWork();
                    });
                s.prepared.reset();s.RestoreWorkspaces({});
                s.last={};s.retired=true;
                if(job->retire){
                    s.inactive.Trim(0); // model/owner retired, no reusable descriptor from its epoch
                    outcome=LmvEvidence::Outcome::Returned;
                }else{
                    outcome=LmvEvidence::Outcome::Failed;
                    const auto& key=job->key;
                    auto cached=s.inactive.Take(key);
                    // A previous layout is optional. Reserve room for all
                    // selected model/Fast images before allocating anything new.
                    if(!cached){
                        const auto required=s.RequiredBytes(*job);
                        const auto available=s.Headroom();
                        if(required>=available)s.inactive.Trim(0);
                        else s.inactive.Trim(available-required);
                    }
                    preparation.Enter(Phase::Carrier);
                    bool contextReady=false;
                    if(preparation.Boolean(DanielRuntime::NrCarrierHooksReady())){
                        preparation.Enter(Phase::Context);
                        contextReady=preparation.Finish(s.EnsureContext(key.width,key.height,job->inverted,nullptr,&preparation.result));
                    }
                    if(contextReady){
                        s.retired=false;
                        if(cached)s.RestoreWorkspaces(std::move(*cached));
                        s.capacity=0;
                        for(auto& slot:s.slots){
                            auto& work=slot.work;
                            bool ready=false;
                            try {
                                const auto index=s.capacity;
                                preparation.Enter(Phase::Output,index);
                                ready=preparation.Finish(s.Fit(work.output,ImageFormat,key.width,key.height,true,nullptr,&preparation.result));
                                if(ready && job->stage!=DXGI_FORMAT_UNKNOWN){
                                    preparation.Enter(Phase::Staging,index);
                                    ready=preparation.Finish(s.Fit(work.staging,job->stage,key.width,key.height,false,nullptr,&preparation.result));
                                }
                                if(ready && job->convert){
                                    preparation.Enter(Phase::Conversion,index);
                                    if(!work.convert)work.convert=std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
                                    work.convert->Prepare(key.width,key.height);
                                    preparation.Finish(true);
                                }
                                if(ready && job->useFast){
                                    preparation.Enter(Phase::Fast,index);
                                    ready=preparation.Boolean(work.fast.Prepare(s.device.Get(),key.width,key.height));
                                }
                            }catch(...){preparation.Caught();ready=false;}
                            if(!ready)break;
                            ++s.capacity;
                        }
                        // An optional extra workspace must not disable a fully
                        // prepared full-quality one. Never admit a partial slot.
                        for(unsigned i=s.capacity;i<SlotCount;++i)s.slots[i].work={};
                        if(s.capacity){
                            preparedCapacity=s.capacity;
                            outcome=LmvEvidence::Outcome::Returned;
                            s.prepared=key;s.prepareRetryAfter={};
                            s.status=s.capacity==SlotCount?"Daniel NR: üç çalışma alanı hazır":
                                "Daniel NR: sınırlı çalışma alanı kapasitesiyle hazır";
                        }
                    }
                    if(!s.prepared)s.prepareRetryAfter=std::chrono::steady_clock::now()+std::chrono::milliseconds(500);
                }
                LOG_DEBUG("Daniel NR workspace cached_bytes={} cache_limit={} headroom_bytes={} evictions={} retired={} capacity={}",
                          s.inactive.Bytes(),s.inactive.Limit(),headroom,s.inactive.Evictions(),s.retired,s.capacity);
            }
        }catch(...){
            preparation.Caught();
            outcome=LmvEvidence::Outcome::Failed;
            std::lock_guard lock(s.mutex);
            s.prepared.reset();
            s.prepareRetryAfter=std::chrono::steady_clock::now()+std::chrono::milliseconds(500);
        }
        if(outcome==LmvEvidence::Outcome::Returned){
            if(job->retire)LmvEvidence::Milestone(LmvEvidence::Site::DanielWorker,LmvEvidence::EventKind::Transition,LmvEvidence::Value(true));
            else LmvEvidence::Milestone(LmvEvidence::Site::DanielWorker,LmvEvidence::EventKind::Prepared,LmvEvidence::Value(preparedCapacity));
        }
        preparation.FinishWorker(work,outcome);
        }
        // Release the argument before exiting the thread without unwinding its stack.
        delete job.release();
        s.background.store(false,std::memory_order_release);
        FreeLibraryAndExitThread(module,0);
        return 0;
    }
    bool Schedule(Job args){
        if(background || !GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
           reinterpret_cast<LPCWSTR>(&Worker),&args.module))return false;
        auto* task=new(std::nothrow) Job(args);
        background=true;
        auto worker=task?CreateThread(nullptr,0,Worker,task,0,nullptr):nullptr;
        if(worker){
            LmvEvidence::Observe(LmvEvidence::Site::DanielWorker,LmvEvidence::EventKind::Queued,args.evidence,LmvEvidence::Object(args.owner));
            CloseHandle(worker);return true;
        }
        background=false;delete task;FreeLibrary(args.module);return false;
    }
    const char* status = "Daniel NR: ilk taşıyıcı çağrısı bekleniyor";
    std::chrono::steady_clock::time_point lastFrame {}, retryAfter {};
    std::chrono::steady_clock::time_point prepareRetryAfter {};

    Impl(ID3D12Device* d, ID3D12CommandQueue* q) : device(d), queue(q)
    {
        if (!device || !queue || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(d, q) ||
            FAILED(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
        {
            broken = true;
            status = "Daniel NR: DIRECT kuyruk/cihaz/fence doğrulanamadı";
        }
    }
    void ReleaseInputs(Slot& slot)
    {
        if(Current()==&slot){
            watched.store(nullptr,std::memory_order_release);
            activeSlot=SlotCount;
        }
        slot.recording.Reset(); slot.colour.Reset(); slot.motion.Reset(); slot.depth.Reset(); slot.exposure.Reset();
        slot.recordedSource.Reset();slot.pending={};slot.submissionStarted=false;
    }
    void Poll()
    {
        if (!HasWork() || broken) return;
        const auto completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
        {
            broken = true; deviceLost = true;
            status = "Daniel NR: GPU cihazı kaybedildi; kaynaklar tutuluyor";
            return;
        }
        for(auto& slot:slots)if(slot.pending.CoveredBy(completed)){
            auto details=LmvEvidence::Target(fence.Get(),slot.pending.fenceValue);
            details.valid|=LmvEvidence::Details::Observed;details.observed=completed;
            LmvEvidence::Observe(LmvEvidence::Site::DanielCompleted,LmvEvidence::EventKind::Completed,slot.evidence,details);
            if (last.cookie == slot.pending.cookie) last.fenceCompleted = true;
            ReleaseInputs(slot);
        }
    }
    bool DestroyContext(bool keepWorkspace=false,DanielPreparation::Result* evidence=nullptr)
    {
        // Also protects callers that did not enter through PrepareAsync.
        using DanielPreparation::Result;
        using DanielPreparation::Reason;
        if(destroyFailed)return Result::Reject(evidence,Reason::DestroyLatched);
        if(HasWork())return Result::Reject(evidence,Reason::InFlight);
        if(context){
            const bool hasDestroy=destroy!=nullptr;
            const auto rc=hasDestroy?LmvEvidence::ExactStatus(LmvEvidence::Site::DanielDestroy,LmvEvidence::ResultDomain::Ffx,
                FFX_API_RETURN_OK,[&]{return destroy(&context,nullptr);}):0u;
            if(!hasDestroy || rc!=FFX_API_RETURN_OK){
                broken=true;destroyFailed=true;
                status="Daniel NR: bağlam kapatılamadı; kaynaklar tutuluyor";
                return hasDestroy?Result::Reject(evidence,Reason::DestroyCall,LmvEvidence::ResultDomain::Ffx,rc):
                    Result::Reject(evidence,Reason::MissingDestroy);
            }
        }
        if(contextId)DanielRuntime::NrContextDestroyed();
        context = nullptr; contextId = 0; reset = true; recreate = false;
        if(!keepWorkspace){ RestoreWorkspaces({}); prepared.reset(); }
        return true;
    }
    bool EnsureContext(UINT w, UINT h, bool inverted, NrFrameReceipt* diagnostic = nullptr,
                       DanielPreparation::Result* evidence=nullptr)
    {
        using DanielPreparation::Result;
        using DanielPreparation::Reason;
        // The two placements may have different backend facades. Transfer ownership
        // only after the old context's queue fence, even if that facade is no
        // longer recording frames and therefore cannot poll its own fence.
        auto* previous = static_cast<Impl*>(contextOwner.load());
        if (previous && previous != this)
        {
            std::unique_lock lock(previous->mutex, std::try_to_lock);
            if (!lock.owns_lock()) return Result::Reject(evidence,Reason::OwnerLocked);
            previous->Poll();
            // A live owner on another actual device cannot be evicted by a
            // candidate which merely reached preparation first.
            if(previous->active && !SameObject(previous->device.Get(),device.Get()))return Result::Reject(evidence,Reason::OwnerDevice);
            const bool inFlight=previous->HasWork();
            if (inFlight || !previous->DestroyContext(false,evidence))
            {
                status = "Daniel NR: önceki bağlamın GPU kaydı bekleniyor";
                if(inFlight)return Result::Reject(evidence,Reason::OwnerInFlight);
                return false;
            }
        }
        contextOwner.store(this);
        const uint32_t flags = inverted ? FFX_UPSCALE_ENABLE_DEPTH_INVERTED : 0;
        if (context && !recreate && upscale.maxRenderSize.width == w && upscale.maxRenderSize.height == h &&
            upscale.flags == flags) return true;
        if (!DestroyContext(false,evidence)) {
            if (diagnostic) diagnostic->SetError(status);
            return false;
        }
        create = CarrierExport<PfnFfxCreateContext>("ffxCreateContext");
        destroy = CarrierExport<PfnFfxDestroyContext>("ffxDestroyContext");
        dispatch = CarrierExport<PfnFfxDispatch>("ffxDispatch");
        bind = CarrierExport<LemmyFfxCopyBindFn>("LemmylevniFfxCopyBind");
        observe = CarrierExport<LemmyFfxCopyObserveFn>("LemmylevniFfxCopyObserve");
        retainSource = CarrierExport<LemmyFfxCopyRetainSourceFn>("LemmylevniFfxCopyRetainSource");
        if (!create || !destroy || !dispatch || !bind || !observe || !retainSource) {
            if (diagnostic) diagnostic->SetError("Taşıyıcıda gerekli public FFX işlevi bulunamadı");
            return Result::Reject(evidence,Reason::MissingExports);
        }
        backend = {}; backend.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12; backend.device = device.Get();
        upscale = {}; upscale.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
        upscale.header.pNext = &backend.header; upscale.maxRenderSize = {w, h}; upscale.maxUpscaleSize = {w, h};
        upscale.flags = flags;
        LemmyFfxCopyObservation observation;
        const auto created = [&] {
            namespace Stage = Lemmylevni::Diagnostics::Stage103;
            Stage::NativeScope timing(Stage::Kind::HostSdk,"DanielNR.ffxCreateContext",
                reinterpret_cast<std::uintptr_t>(&context),Stage::Domain::FFX,Stage::Use::First);
            const auto result=LmvEvidence::ExactStatus(LmvEvidence::Site::DanielCreate, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return create(&context,&upscale.header,nullptr); });
            timing.Returned(result,result==FFX_API_RETURN_OK && context);
            return result;
        }();
        const bool canObserve = created == FFX_API_RETURN_OK && context;
        const auto observed = canObserve ? LmvEvidence::ExactStatus(LmvEvidence::Site::DanielContextObserve, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return observe(&context, &observation); }) : NrFrameReceipt::NotCalled;
        if (!canObserve || observed != FFX_API_RETURN_OK || observation.moduleId != 1 || !observation.contextId)
        {
            if(created!=FFX_API_RETURN_OK){
                Result::Reject(evidence,Reason::CreateCall,LmvEvidence::ResultDomain::Ffx,created);
                if(diagnostic)diagnostic->SetCode("ffxCreateContext","FFX",created);
            }else if(!context){
                Result::Reject(evidence,Reason::EmptyContext);
                if(diagnostic)diagnostic->SetError("Taşıyıcı boş bağlam döndürdü");
            }else if(observed!=FFX_API_RETURN_OK){
                Result::Reject(evidence,Reason::ObserveCall,LmvEvidence::ResultDomain::Ffx,observed);
                if(diagnostic)diagnostic->SetCode("LemmylevniFfxCopyObserve(context)","FFX",observed);
            }else{
                Result::Reject(evidence,Reason::InvalidIdentity);
                if(diagnostic)diagnostic->SetError("Taşıyıcı bağlam kimliği eşleşmedi");
            }
            // Cleanup has its own native scope. Keep the original preparation failure.
            DestroyContext();
            status = "Daniel NR: public FFX bağlamı doğrulanamadı";
            return false;
        }
        retired=false;
        contextId = observation.contextId;
        contextDispatchObserved=false;
        DanielRuntime::SetNrRetirementObserver([]{
            // Called under ApiMutex by the model settings worker, including when
            // the old presentation source has stopped producing frames.
            auto* old=static_cast<Impl*>(contextOwner.load());
            if(!old)return;
            std::unique_lock lock(old->mutex,std::try_to_lock);
            if(!lock || old->background || old->broken || old->exiting)return;
            old->Poll();
            if(old->context && !old->HasWork())
                old->Schedule({old,nullptr,{},true,DXGI_FORMAT_UNKNOWN,false,false,false});
        });
        DanielRuntime::NrContextCreated();
        return true;
    }
    bool Fit(ComPtr<ID3D12Resource>& image, DXGI_FORMAT format, UINT w, UINT h, bool uav,
             NrFrameReceipt* diagnostic = nullptr,DanielPreparation::Result* evidence=nullptr)
    {
        if (image && image->GetDesc().Format == format && image->GetDesc().Width == w &&
            image->GetDesc().Height == h) return true;
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        heap.CreationNodeMask = heap.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = w; d.Height = h; d.DepthOrArraySize = 1; d.MipLevels = 1;
        d.Format = format; d.SampleDesc.Count = 1;
        d.Flags = uav ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
        const auto hr = device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, ReadState, nullptr,
                                                        IID_PPV_ARGS(image.ReleaseAndGetAddressOf()));
        if(evidence){evidence->domain=LmvEvidence::ResultDomain::HResult;evidence->raw=static_cast<uint32_t>(hr);}
        if (FAILED(hr) && diagnostic) diagnostic->SetCode("CreateCommittedResource", "HRESULT", static_cast<uint32_t>(hr));
        return SUCCEEDED(hr);
    }
    ID3D12Resource* PrepareColour(Workspace& work, ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f, DXGI_FORMAT stageFormat)
    {
        ID3D12Resource* source = f.colour;
        auto state = f.colourState;
        if (stageFormat != DXGI_FORMAT_UNKNOWN)
        {
            Transition(list, source, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
            Transition(list, work.staging.Get(), ReadState, D3D12_RESOURCE_STATE_COPY_DEST);
            D3D12_TEXTURE_COPY_LOCATION from {}, to {};
            from.pResource = source; to.pResource = work.staging.Get();
            from.Type = to.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            const D3D12_BOX box {0, 0, 0, f.width, f.height, 1};
            list->CopyTextureRegion(&to, 0, 0, 0, &from, &box);
            Transition(list, work.staging.Get(), D3D12_RESOURCE_STATE_COPY_DEST, ReadState);
            Transition(list, source, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
            source = work.staging.Get(); state = ReadState;
        }
        if (source->GetDesc().Format == ImageFormat && source->GetDesc().Width == f.width &&
            source->GetDesc().Height == f.height)
        {
            Transition(list, source, state, ReadState);
            return source;
        }
        // Mode 1 preserves numeric RGB and alpha. No resampling, tone map or transfer function.
        return work.convert->Run(list, source, state, f.width, f.height, 1, false);
    }
    bool OwnsList(ID3D12CommandList* list) const { return list && Current() && Current()->recording.Get()==list; }
    void Publish(const Slot& slot) { last = slot.pending; }
};

DanielNrBackend::DanielNrBackend(ID3D12Device* device, ID3D12CommandQueue* queue, const std::filesystem::path&)
    : impl(std::make_unique<Impl>(device, queue)) {}
DanielNrBackend::~DanielNrBackend()
{
    // Includes abandoned/possibly submitted lists with no usable fence. The process
    // owns that bounded allocation until exit; destroying it here could free live GPU memory.
    if (!Shutdown()) (void)impl.release();
}
Live::Preparation DanielNrBackend::PrepareAsync(const AmdPreSr::Frame& frame,std::uint64_t epoch)
{
    using Result=Live::Preparation;
    auto& s=*impl;
    std::unique_lock lock(s.mutex,std::try_to_lock);
    if(!lock || s.background || !DanielRuntime::NrReady())return Result::Deferred;
    s.Poll();
    if(s.stopped || s.broken || s.exiting || !epoch || !frame.identity.Valid() ||
       !frame.width || !frame.height || frame.width>16384 || frame.height>16384 ||
       !Texture(frame.colour,s.device.Get(),frame.width,frame.height))return Result::Failed;
    const auto desc=frame.colour->GetDesc();
    if(!ColourFormat(desc.Format))return Result::Failed;
    const bool convert=desc.Format!=ImageFormat || desc.Width!=frame.width || desc.Height!=frame.height;
    const bool useFast=DanielRuntime::CommittedNrFastRequest().strength>1.f;
    const uint64_t layout=unsigned(frame.depthInverted) | (unsigned(convert)<<1) | (unsigned(useFast)<<2);
    const WorkspaceKey key{frame.identity.sessionGeneration,frame.identity.swapchainGeneration,epoch,layout,
        frame.width,frame.height,static_cast<UINT>(desc.Format),static_cast<UINT>(desc.Flags)};
    if(s.prepared==key && !s.recreate && contextOwner.load()==&s)return Result::Ready;
    if(s.HasWork()){
        s.status="Daniel NR: önceki neslin GPU işleri tamamlanıyor";
        return Result::Deferred;
    }
    if(std::chrono::steady_clock::now()<s.prepareRetryAfter){
        s.status="Daniel NR: başarısız hazırlığın yeniden deneme aralığı bekleniyor";
        return Result::Deferred;
    }
    auto stage=StagingFormat(desc.Format);
    if(stage==DXGI_FORMAT_UNKNOWN && (desc.Flags&D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE))stage=desc.Format;
    return s.Schedule({&s,nullptr,key,false,stage,convert,frame.depthInverted,useFast,
        LmvEvidence::Owner(LmvEvidence::LocalFrame(frame.identity,LmvEvidence::Current()),epoch)})?Result::Deferred:Result::Failed;
}
bool DanielNrBackend::RetireGeneration()
{
    auto& s=*impl;std::unique_lock lock(s.mutex,std::try_to_lock);
    if(!lock || s.background)return false;
    s.Poll();
    // 1.1.7.1: a parked backend (broken, no tracked work) is retired as-is;
    // its remaining resources are kept, never destroyed a second time.
    if(DlssNr::Backend::Handover::Parked(s.HandoverState()))return true;
    if(s.HasWork() || s.broken || s.exiting)return false;
    if(s.retired && !s.context)return true;
    s.Schedule({&s,nullptr,{},true,DXGI_FORMAT_UNKNOWN,false,false,false});
    return false;
}
bool DanielNrBackend::Quiescent()
{
    std::unique_lock lock(impl->mutex,std::try_to_lock);if(!lock || impl->background)return false;impl->Poll();
    return DlssNr::Backend::Handover::Quiescent(impl->HandoverState());
}
void DanielNrBackend::SetActive(bool active)
{
    impl->active.store(active,std::memory_order_release);
}
bool DanielNrBackend::Rebind(ID3D12CommandQueue* queue)
{
    auto& s=*impl;std::unique_lock lock(s.mutex,std::try_to_lock);if(!lock || s.background)return false;s.Poll();
    if(SameObject(s.queue.Get(),queue))return !s.stopped && !s.broken;
    if(s.HasWork() || s.broken || s.stopped || !queue ||
        queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(s.device.Get(),queue))return false;
    if(!s.retired || s.context){
        s.Schedule({&s,nullptr,{},true,DXGI_FORMAT_UNKNOWN,false,false,false});
        return false;
    }
    s.queue=queue;return true;
}
Live::Preparation DanielNrBackend::Prepare(const AmdPreSr::Frame& frame)
{
    using Result=Live::Preparation;
    auto& s=*impl;std::lock_guard lock(s.mutex);s.Poll();
    if(s.broken || s.stopped || s.exiting || !frame.width || !frame.height ||
        frame.width>16384 || frame.height>16384)return Result::Failed;
    if(s.HasWork() || !DanielRuntime::NrReady())return Result::Deferred;
    std::unique_lock api(DanielRuntime::ApiMutex(),std::try_to_lock);
    if(!api.owns_lock())return Result::Deferred;
    if(!DanielRuntime::NrCarrierHooksReady())return Result::Failed;
    if(!Texture(frame.colour,s.device.Get(),frame.width,frame.height) ||
        !ColourFormat(frame.colour->GetDesc().Format))
    {
        s.status="Daniel NR: renk dokusu/boyut/cihaz desteklenmiyor";
        return Result::Failed;
    }
    if(std::chrono::steady_clock::now()<s.prepareRetryAfter)return Result::Deferred;
    // Only expensive context/resource preparation failures start this delay.
    // Changing source identity/layout does not bypass the per-backend bound;
    // a new valid layout waits at most the remaining 500 ms. Successful cached
    // preparation remains immediately available while the old owner drains.
    auto failed=[&]{
        s.prepareRetryAfter=std::chrono::steady_clock::now()+std::chrono::milliseconds(500);
        return Result::Failed;
    };
    // Preparation can run before the game's source recording is submitted.
    // A vendor dispatch is not a reversible readiness query: the pinned host
    // advances process-level GPU progress/history and records its completion
    // marker on that list. The public carrier destroy API provides no rollback
    // contract for that work.
    // Prepare only the validated carrier/resources here. Public substitution,
    // copy and completion are acknowledged by the actual owned submission.
    s.last={};
    const auto desc=frame.colour->GetDesc();
    auto stageFormat=StagingFormat(desc.Format);
    if(desc.Flags&D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)
        stageFormat=stageFormat!=DXGI_FORMAT_UNKNOWN?stageFormat:desc.Format;
    try
    {
        if(!s.EnsureContext(frame.width,frame.height,frame.depthInverted))return failed();
        s.capacity=0;
        for(auto& slot:s.slots){
            auto& work=slot.work;
            bool ready=false;
            try {
                ready=s.Fit(work.output,ImageFormat,frame.width,frame.height,true) &&
                    (stageFormat==DXGI_FORMAT_UNKNOWN || s.Fit(work.staging,stageFormat,frame.width,frame.height,false));
                if(ready && (desc.Format!=ImageFormat || desc.Width!=frame.width || desc.Height!=frame.height)){
                    if(!work.convert)work.convert=std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
                    work.convert->Prepare(frame.width,frame.height);
                }
                const bool useFast=DanielRuntime::CommittedNrFastRequest().strength>1.f;
                if(ready && useFast)ready=work.fast.Prepare(s.device.Get(),frame.width,frame.height);
            }catch(...){ready=false;}
            if(!ready)break;
            ++s.capacity;
        }
        for(unsigned i=s.capacity;i<Impl::SlotCount;++i)s.slots[i].work={};
        if(!s.capacity){
            s.status="Daniel NR: taşıyıcı kaynakları hazırlanamadı";
            return failed();
        }
        s.prepareRetryAfter={};
        s.status="Daniel NR: taşıyıcı hazır, gerçek kayıt bekleniyor";
        return Result::Ready;
    }
    catch(const std::exception&)
    {
        s.status="Daniel NR: taşıyıcı kaynakları hazırlanamadı";
        return failed();
    }
}
ID3D12Resource* DanielNrBackend::Record(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&)
{
    std::lock_guard guard(impl->mutex);
    impl->last = {};
    return nullptr;
}
ID3D12Resource* DanielNrBackend::RecordOwned(ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f,
                                              const AmdPreSr::Settings&)
{
    auto& s = *impl;
    if (s.exiting.load(std::memory_order_acquire)) return nullptr;
    std::unique_lock guard(s.mutex,std::try_to_lock);
    if(!guard || s.background.load())return nullptr;
    s.Poll();
    if(s.resetRequested.exchange(false))s.reset=true;
    s.recordDeferred=false;
    s.last = {}; // Every call owns its result; an earlier frame cannot authorize this one.
    s.last.listIdentity = reinterpret_cast<std::uintptr_t>(list);
    s.last.queueIdentity = reinterpret_cast<std::uintptr_t>(s.queue.Get());
    s.last.colourIdentity = reinterpret_cast<std::uintptr_t>(f.colour);
    s.last.colourState = f.colourState;
    s.last.renderWidth = f.width;
    s.last.renderHeight = f.height;
    s.last.stage = NrRecordStage::RuntimeReady;
    if (s.stopped || s.broken || !DanielRuntime::NrReady() ||
        std::chrono::steady_clock::now() < s.retryAfter) return nullptr;
    s.last.liveJobs=s.LiveJobs();
    if (s.Current() || (s.HasWork() && DanielRuntime::FgReady()))
    {
        s.last.stage = NrRecordStage::WaitPriorSubmission;
        s.last.deferReason=s.Current()?NrDeferReason::Unsubmitted:NrDeferReason::SharedFg;
        s.recordDeferred=true;
        s.status = "Daniel NR: gönderilmemiş kayıt veya ortak Daniel FG sırası bekleniyor";
        return nullptr;
    }
    unsigned selected=0;
    while(selected<s.capacity && s.slots[selected].recording)++selected;
    if(selected==s.capacity){
        s.last.stage=NrRecordStage::WaitPriorSubmission;
        s.last.deferReason=NrDeferReason::PoolFull;
        s.recordDeferred=true;
        s.status="Daniel NR: hazır GPU çalışma alanlarının tümü kullanımda";
        return nullptr;
    }
    auto& job=s.slots[selected];
    auto& work=job.work;
    s.last.stage = NrRecordStage::AcquireCarrier;
    std::unique_lock api(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!api.owns_lock() || !DanielRuntime::NrCarrierHooksReady())
    {
        s.recordDeferred=!api.owns_lock();
        if(s.recordDeferred)s.last.deferReason=NrDeferReason::ApiBusy;
        s.status = "Daniel NR: public taşıyıcı hazır değil veya host meşgul";
        return nullptr;
    }
    s.last.stage = NrRecordStage::ValidateResources;
    bool owned = false;
    auto recordException = [&](const char* detail, const char* type) {
        auto& receipt = owned ? job.pending : s.last;
        receipt.SetError(detail, type);
        if (owned) { receipt.mustDiscard = true; s.Publish(job); }
        s.status = "Daniel NR: kaynak hazırlama veya kayıt başarısız";
    };
    try
    {
        if (!list || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(s.device.Get(), list) ||
            !f.width || !f.height || f.width > 16384 || f.height > 16384 || !f.colour)
        {
            s.status = "Daniel NR: komut listesi/renk dokusu/boyut/cihaz desteklenmiyor";
            s.last.SetError(s.status);
            return nullptr;
        }
        const auto desc = f.colour->GetDesc();
        // Direct callers must obey the same generation/layout drain as PrepareAsync.
        // A frame/cookie may change; the context's resources and model epoch may not.
        for(const auto& previous:s.slots)if(previous.recording){
            const auto& lease=previous.pending;
            if(previous.recording.Get()==list){
                s.last.stage=NrRecordStage::WaitPriorSubmission;
                s.last.deferReason=NrDeferReason::ListInFlight;
                s.recordDeferred=true;
                return nullptr;
            }
            if(lease.nrEpoch!=f.nrEpoch || lease.input.identity.sessionGeneration!=f.identity.sessionGeneration ||
               lease.input.identity.swapchainGeneration!=f.identity.swapchainGeneration ||
               lease.renderWidth!=f.width || lease.renderHeight!=f.height || lease.format!=desc.Format ||
               lease.flags!=desc.Flags || lease.allocationWidth!=desc.Width || lease.allocationHeight!=desc.Height ||
               s.recreate){
                s.last.stage=NrRecordStage::WaitPriorSubmission;
                s.last.deferReason=NrDeferReason::GenerationDrain;
                s.recordDeferred=true;
                return nullptr;
            }
        }
        s.last.allocationWidth = desc.Width; s.last.allocationHeight = desc.Height;
        s.last.format = desc.Format; s.last.flags = desc.Flags; s.last.sampleCount = desc.SampleDesc.Count;
        if (!Texture(f.colour, s.device.Get(), f.width, f.height) || !ColourFormat(desc.Format))
        {
            s.status = "Daniel NR: renk dokusu/boyut/cihaz desteklenmiyor";
            s.last.SetError(s.status);
            return nullptr;
        }
        auto stageFormat = StagingFormat(desc.Format);
        if (desc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)
            stageFormat = stageFormat != DXGI_FORMAT_UNKNOWN ? stageFormat : desc.Format;
        const bool convert = desc.Format != ImageFormat || desc.Width != f.width || desc.Height != f.height;
        s.last.stage = NrRecordStage::ResolveQueue;
        if (!DanielRuntime::Gpu::TrackNrList(list, s.queue.Get()))
        {
            s.last.deferReason=NrDeferReason::QueueOrder;
            s.recordDeferred=true;
            s.status = "Daniel NR: ortak NR/FG kuyruk sırası doğrulanamadı";
            return nullptr;
        }
        struct Reservation {Impl& state;ID3D12GraphicsCommandList* list;
            ~Reservation(){if(!state.Current())DanielRuntime::Gpu::CancelNrList(list);}} reservation{s,list};
        s.last.stage = NrRecordStage::PrepareContext;
        if (!s.EnsureContext(f.width, f.height, f.depthInverted, &s.last)) {
            if(s.HasWork()){s.last.deferReason=NrDeferReason::GenerationDrain;s.recordDeferred=true;}
            return nullptr;
        }
        s.last.contextGeneration = s.contextId;
        s.last.stage = NrRecordStage::PrepareOutput;
        if (!s.Fit(work.output, ImageFormat, f.width, f.height, true, &s.last)) return nullptr;
        if (stageFormat != DXGI_FORMAT_UNKNOWN) {
            s.last.stage = NrRecordStage::PrepareStaging;
            if (!s.Fit(work.staging, stageFormat, f.width, f.height, false, &s.last)) return nullptr;
        }
        if (convert && !work.convert) {
            s.last.stage = NrRecordStage::CreateConversion;
            work.convert = std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
        }
        s.activeSlot=selected;
        job.recording = list;
        s.watched.store(list,std::memory_order_release);
        owned = true;
        job.pending = s.last;
        job.pending.cookie = ++nextCookie;
        job.evidence=LmvEvidence::Owner(LmvEvidence::LocalFrame(f.identity,LmvEvidence::Current()),f.nrEpoch);
        job.evidence.job=job.pending.cookie;job.evidence.valid|=LmvEvidence::Correlation::Job;
        LmvEvidence::Context jobEvidence(job.evidence);
        job.pending.nrEpoch = f.nrEpoch;
        job.pending.input.identity = f.identity;
        using Role=FrameLifecycle::ResourceRole;
        job.pending.InputView(Role::Color,reinterpret_cast<std::uintptr_t>(f.colour),f.colourState);
        job.pending.mustDiscard = true;
        job.pending.stage = NrRecordStage::PrepareGuides;
        job.colour = f.colour;
        // Do not describe low-resolution/mismatched guides as full-size guides.
        // The host receives null descriptors for absent inputs exactly as supplied.
        auto guide = [&](ID3D12Resource* r, UINT w, UINT h) -> ID3D12Resource* {
            if (!r || r == f.colour || !Texture(r, s.device.Get(), w, h) ||
                (r->GetDesc().Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)) return nullptr;
            return r;
        };
        job.motion = guide(f.motion, f.width, f.height);
        job.depth = f.depth == f.motion ? nullptr : guide(f.depth, f.width, f.height);
        job.exposure = f.exposure == f.motion || f.exposure == f.depth ? nullptr : guide(f.exposure, 1, 1);
        job.pending.InputView(Role::Motion,reinterpret_cast<std::uintptr_t>(job.motion.Get()),f.motionState);
        job.pending.InputView(Role::Depth,reinterpret_cast<std::uintptr_t>(job.depth.Get()),f.depthState);
        job.pending.InputView(Role::Exposure,reinterpret_cast<std::uintptr_t>(job.exposure.Get()),f.exposureState);
        job.pending.stage = NrRecordStage::PrepareColour;
        auto* source = s.PrepareColour(work, list, f, stageFormat);
        job.pending.stage = NrRecordStage::Bind;
        const auto bound = LmvEvidence::ExactStatus(LmvEvidence::Site::DanielBind, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return s.bind(&s.context, job.pending.cookie, source, work.output.Get(), list); });
        if (bound != FFX_API_RETURN_OK)
        {
            job.pending.SetCode("LemmylevniFfxCopyBind", "FFX", bound);
            s.status = "Daniel NR: taşıyıcı kayıt bağlantısı reddedildi"; s.Publish(job); return nullptr;
        }
        job.pending.stage = NrRecordStage::TransitionInputs;
        Transition(list, job.motion.Get(), f.motionState, ReadState);
        Transition(list, job.depth.Get(), f.depthState, ReadState);
        Transition(list, job.exposure.Get(), f.exposureState, ReadState);
        Transition(list, work.output.Get(), ReadState, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        job.pending.stage = NrRecordStage::PrepareDispatch;
        ffxDispatchDescUpscale d {};
        d.header.type = FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
        d.commandList = list; d.color = ffxApiGetResourceDX12(source);
        d.output = ffxApiGetResourceDX12(work.output.Get(), FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
        d.depth = ffxApiGetResourceDX12(job.depth.Get());
        d.motionVectors = ffxApiGetResourceDX12(job.motion.Get());
        d.exposure = ffxApiGetResourceDX12(job.exposure.Get());
        d.renderSize = d.upscaleSize = {f.width, f.height};
        d.motionVectorScale = {f.motionScaleX, f.motionScaleY};
        d.jitterOffset = {f.jitterX, f.jitterY};
        d.preExposure = std::isfinite(f.preExposure) && f.preExposure > 0 ? f.preExposure : 1;
        const auto now = std::chrono::steady_clock::now();
        d.frameTimeDelta = s.lastFrame.time_since_epoch().count() ?
            std::chrono::duration<float, std::milli>(now - s.lastFrame).count() : 0;
        d.reset = f.reset || s.reset;
        d.cameraNear = .1f; d.cameraFar = 1000.f; d.cameraFovAngleVertical = 1; d.viewSpaceToMetersFactor = 1;
        const auto startRequest = DanielRuntime::CommittedNrFastRequest();
        job.pending.stage = NrRecordStage::Dispatch;
        job.pending.dispatchState = NrDispatchState::Entered;
        ffxReturnCode_t dispatchResult;
        {
            namespace Stage = Lemmylevni::Diagnostics::Stage103;
            Stage::NativeScope timing(Stage::Kind::HostSdk, "DanielNR.ffxDispatch",
                                      reinterpret_cast<std::uintptr_t>(&s.context), Stage::Domain::FFX,
                                      s.contextDispatchObserved?Stage::Use::Subsequent:Stage::Use::First);
            s.contextDispatchObserved=true;
            dispatchResult = LmvEvidence::ExactStatus(LmvEvidence::Site::DanielDispatch, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return s.dispatch(&s.context, &d.header); });
            timing.Returned(dispatchResult, dispatchResult == FFX_API_RETURN_OK);
        }
        job.pending.ReturnedDispatch(dispatchResult);
        if (!job.pending.apiAccepted)
        {
            s.status = "Daniel NR: taşıyıcı dispatch çağrısını reddetti";
            job.pending.SetError(s.status);
            s.Publish(job); return nullptr;
        }
        job.pending.stage = NrRecordStage::Observe;
        LemmyFfxCopyObservation o;
        const auto observed = LmvEvidence::ExactStatus(LmvEvidence::Site::DanielObserve, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return s.observe(&s.context, &o); });
        using Check=LmvEvidence::ReceiptCheck;
        constexpr auto site=LmvEvidence::Site::DanielReceipt;
        if (!LmvEvidence::Equal(site,Check::ObserveStatus,FFX_API_RETURN_OK,observed) ||
            !LmvEvidence::Equal(site,Check::Module,1,o.moduleId) ||
            !LmvEvidence::Eligible(site,Check::Cookie,job.pending.cookie!=0) ||
            !LmvEvidence::Equal(site,Check::Cookie,job.pending.cookie,o.frameCookie) ||
            !LmvEvidence::Equal(site,Check::Context,job.pending.contextGeneration,o.contextId) ||
            !LmvEvidence::Equal(site,Check::List,job.pending.listIdentity,reinterpret_cast<std::uintptr_t>(list)) ||
            !LmvEvidence::Equal(site,Check::Queue,job.pending.queueIdentity,reinterpret_cast<std::uintptr_t>(s.queue.Get())) ||
            (o.sourceSubstituted && !LmvEvidence::Eligible(site,Check::Caller,
                DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(o.dispatchCaller)))) ||
            !LmvEvidence::Equal(site,Check::Width,f.width,o.width) ||
            !LmvEvidence::Equal(site,Check::Height,f.height,o.height) ||
            !LmvEvidence::Equal(site,Check::LastResult,FFX_API_RETURN_OK,o.lastResult) ||
            !LmvEvidence::Equal(site,Check::Copy,1,o.copyRecorded!=0))
        {
            s.status = "Daniel NR: public kayıt eksik; liste atılmalı";
            if (observed != FFX_API_RETURN_OK) job.pending.SetCode("LemmylevniFfxCopyObserve", "FFX", observed);
            else if (o.lastResult != FFX_API_RETURN_OK) job.pending.SetCode("observation.lastResult", "FFX", o.lastResult);
            else job.pending.SetError("Kaynak, bağlam, çağıran, boyut veya kopya doğrulanamadı");
            s.Publish(job); return nullptr;
        }
        job.pending.stage = NrRecordStage::RetainSource;
        void* retained=nullptr;
        const auto retainedCode=LmvEvidence::ExactStatus(LmvEvidence::Site::DanielRetain, LmvEvidence::ResultDomain::Ffx, FFX_API_RETURN_OK,
                [&] { return s.retainSource(&s.context,s.contextId,job.pending.cookie,list,&retained); });
        if(retainedCode!=FFX_API_RETURN_OK || !retained){
            job.pending.SetCode("LemmylevniFfxCopyRetainSource", "FFX", retainedCode);
            s.status="Daniel NR: gerçek host kopya kaynağının ömrü doğrulanamadı";
            s.Publish(job);return nullptr;
        }
        job.recordedSource.Attach(static_cast<ID3D12Resource*>(retained));
        job.pending.stage = NrRecordStage::TransitionOutputs;
        Transition(list, work.output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, ReadState);
        Transition(list, job.exposure.Get(), ReadState, f.exposureState);
        Transition(list, job.depth.Get(), ReadState, f.depthState);
        Transition(list, job.motion.Get(), ReadState, f.motionState);
        job.pending.copyRecorded = true; job.pending.sourceSubstituted = o.sourceSubstituted != 0;
        job.pending.mustDiscard = false; s.lastFrame = now; s.reset = false;
        s.status = job.pending.HasPublicOutput() ? "Daniel NR: host kaynak değişimi ve kopya kaydedildi"
                                              : "Daniel NR: host kaynak değişimi bekleniyor";
        auto* result = job.pending.HasPublicOutput() ? work.output.Get() : nullptr;
        job.pending.stage = NrRecordStage::OptionalFilter;
        const auto request = DanielRuntime::CommittedNrFastRequest();
        if (request.strength > 1.f)
        {
            const char* detail = "Son kayıtta aynı kare için Daniel çıktısı doğrulanamadı.";
            if (result && !request.Covers(startRequest))
                detail = "Geçiş isteği bu kayıt sırasında değişti; hızlı filtre sonraki kareyi bekliyor.";
            else if (result && DanielFast::AliasesFrame(work.fast.Target(), f, source, result, SameObject))
                detail = "Hızlı filtre hedefi bu karede girdi olarak kullanıldı; Daniel çıktısı korundu.";
            else if (DanielFast::Eligible(job.pending, f.danielEncodedSdr, request.strength))
            {
                // Setup returns before recording any optional commands on failure.
                // The backend owns all intermediate allocations while recording is pending.
                auto* enhanced = now >= s.fastRetryAfter
                    ? work.fast.Record(s.device.Get(), list, source, result, f.width, f.height, request.strength) : nullptr;
                if (enhanced) {
                    result = enhanced;
                    detail = "Son doğrulanmış karede hızlı filtre komutları kaydedildi.";
                } else {
                    if (now >= s.fastRetryAfter) s.fastRetryAfter = now + std::chrono::seconds(2);
                    detail = "Son karede hızlı filtre hazırlanamadı; tek geçiş istenen Daniel çıktısı korundu.";
                }
            }
            else if (result)
                detail = "Son karede SDR renk kodlaması doğrulanamadı; tek geçiş istenen Daniel çıktısı korundu.";
            s.status = detail;
            DanielRuntime::Shared::lastFastRecording.store(detail);
        }
        else work.fast.Release();
        job.pending.stage = NrRecordStage::RestoreColour;
        if (source == f.colour) Transition(list, f.colour, ReadState, f.colourState);
        auto& output = job.pending.output;
        output.identity=f.identity;
        output.resource=reinterpret_cast<std::uintptr_t>(result);
        output.producerQueue=job.pending.queueIdentity;
        output.commandList=job.pending.listIdentity;
        output.resourceGeneration=s.contextId;
        // Bind assigned this cookie to this exact list, input, output and context.
        output.recordingGeneration=output.descriptorGeneration=job.pending.cookie;
        output.trackedState=output.expectedState=ReadState;
        output.stateKnown=result!=nullptr;
        output.lifetime=FrameLifecycle::ResourceLifetime::Owned;
        job.pending.stage = NrRecordStage::Complete;
        s.Publish(job);
        return result;
    }
    catch (const std::exception& e) { recordException(e.what(), typeid(e).name()); }
    catch (...) { recordException("bilinmeyen C++ istisnası", "bilinmeyen"); }
    return nullptr;
}
NrFrameReceipt DanielNrBackend::LastReceipt() const
{
    std::unique_lock guard(impl->mutex,std::try_to_lock);if(!guard)return {};
    impl->Poll(); return impl->last;
}
bool DanielNrBackend::MustDiscard(ID3D12CommandList* list) const
{
    if(impl->watched.load()!=list)return false;
    std::lock_guard guard(impl->mutex); return impl->OwnsList(list) && impl->Current()->pending.mustDiscard;
}
void DanielNrBackend::DiscardRecorded(ID3D12CommandList* list)
{
    if(!list || impl->watched.load()!=list)return;
    std::lock_guard guard(impl->mutex);
    auto* job=impl->Current();
    if (impl->OwnsList(list) && !job->pending.queueSubmitted && !job->submissionStarted)
    {
        DanielRuntime::Gpu::CancelNrList(job->recording.Get());
        // The vendor may have advanced CPU-side resource/history state even
        // though none of its GPU commands were executed. Recreate after discard.
        if (job->pending.mustDiscard)
        {
            impl->retryAfter = std::chrono::steady_clock::now() + std::chrono::seconds(1);
            impl->status = "Daniel NR: eksik kayıt atıldı; bağlam yeniden kurulacak";
        }
        impl->recreate = true;
        impl->ReleaseInputs(*job); impl->last = {}; impl->reset = true;
    }
}
int DanielNrBackend::PendingListIndex(UINT n, ID3D12CommandList* const* lists) const
{
    if(FindList(impl->watched.load(),n,lists)<0)return -1;
    std::lock_guard guard(impl->mutex);
    const auto* job=impl->Current();
    if (!job || job->pending.queueSubmitted || job->pending.mustDiscard) return -1;
    return FindList(job->recording.Get(), n, lists);
}
void DanielNrBackend::Submitting(ID3D12CommandQueue*, UINT n, ID3D12CommandList* const* lists)
{
    auto& s=*impl;if(FindList(s.watched.load(),n,lists)<0)return;std::lock_guard guard(s.mutex);
    auto* job=s.Current();
    if (job && FindList(job->recording.Get(),n,lists)>=0) job->submissionStarted=true;
}
void DanielNrBackend::SubmissionDeclined(ID3D12CommandList* list)
{
    if(!list || impl->watched.load()!=list)return;
    std::lock_guard guard(impl->mutex);
    if (impl->OwnsList(list) && !impl->Current()->pending.queueSubmitted) impl->Current()->submissionStarted=false;
}
void DanielNrBackend::Submitted(ID3D12CommandQueue* queue, UINT n, ID3D12CommandList* const* lists)
{
    auto& s = *impl;if(FindList(s.watched.load(),n,lists)<0)return; std::lock_guard guard(s.mutex);
    auto* job=s.Current();
    if (!job || job->pending.queueSubmitted || FindList(job->recording.Get(), n, lists) < 0) return;
    auto& pending=job->pending;
    LmvEvidence::Context jobEvidence(job->evidence);
    LmvEvidence::Milestone(LmvEvidence::Site::DanielSubmitted,LmvEvidence::EventKind::Submitted,LmvEvidence::Object(queue));
    pending.queueSubmitted = true;
    if (pending.mustDiscard || !SameObject(queue, s.queue.Get()) || s.nextFence >= UINT64_MAX - 1 ||
        FAILED(LmvEvidence::Signal(LmvEvidence::Site::DanielSignal,queue,s.fence.Get(),++s.nextFence)))
    {
        s.broken = true;
        s.status = "Daniel NR: gönderim/fence doğrulanamadı; kaynaklar tutuluyor";
    }
    else {
        pending.fenceValue = s.nextFence;
        pending.output.producerQueue=reinterpret_cast<std::uintptr_t>(queue);
        pending.output.completionFence=reinterpret_cast<std::uintptr_t>(s.fence.Get());
        pending.output.completionValue=s.nextFence;
        pending.output.submitted=true;
        // Completion releases the slot, not this CPU boundary. Clear only the
        // unsubmitted-record watch so another free workspace can be recorded.
        s.watched.store(nullptr,std::memory_order_release);
        s.activeSlot=Impl::SlotCount;
    }
    if (s.last.cookie == pending.cookie) s.Publish(*job);
}
void DanielNrBackend::TraceBoundary(const std::string&) {}
bool DanielNrBackend::Shutdown()
{
    auto& s = *impl;
    if (s.exiting.load(std::memory_order_acquire) || s.background.load()) return false;
    std::lock_guard guard(s.mutex);
    s.Poll();
    if (s.HasWork()) return false; // Caller may retry after all jobs drain.
    std::unique_lock api(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!api.owns_lock() || !s.DestroyContext()) return false;
    s.stopped = true; // A refused migration leaves the original queue usable.
    void* expected = &s;
    contextOwner.compare_exchange_strong(expected, nullptr);
    // Deferred application callbacks may still reference this stopped facade.
    // Once its covering fence and context teardown succeeded they need no GPU objects.
    s.inactive.Trim(0);s.RestoreWorkspaces({});s.fence.Reset();s.queue.Reset();s.device.Reset();
    return true;
}
void DanielNrBackend::OnProcessExit()
{
    // Do not enter the host or release resources from a process-detach hook.
    impl->exiting.store(true, std::memory_order_release);
}
void DanielNrBackend::InvalidateHistory() { impl->resetRequested.store(true,std::memory_order_release); }
std::string DanielNrBackend::Status() const { return RuntimeStatus(); }
std::string DanielNrBackend::RuntimeStatus() const
{
    std::unique_lock guard(impl->mutex,std::try_to_lock);
    if(!guard)return "Daniel NR: başka bir işlem sürüyor";
    if(impl->background)return "Daniel NR: çalışma alanı hazırlığı sürüyor";
    return DanielRuntime::NrReady() ? impl->status : DanielRuntime::NrStatus();
}
bool DanielNrBackend::GraphicsRestartNeeded(UINT) const { return DanielRuntime::NrSettingsRestartNeeded(); }
} // namespace DlssNr::Backend
