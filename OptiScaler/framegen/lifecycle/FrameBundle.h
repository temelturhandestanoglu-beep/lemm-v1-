#pragma once
// One metadata contract at the actual producer/admission/retirement boundaries.
// Native object retention and querying are in FrameLifecycleDx12.h. This file
// deliberately does not pretend that an integer fence value executes GPU work.
#include <array>
#include <atomic>
#include <cstdint>
#include <functional>
#include <limits>
#include <mutex>
#include <optional>
#include <utility>

namespace FrameLifecycle
{
struct FrameIdentity
{
    std::uint64_t sessionGeneration=0, renderFrameId=0, presentId=0, swapchainGeneration=0;
    std::uint32_t viewportId=0;
    bool operator==(const FrameIdentity&) const = default;
    bool Valid() const { return sessionGeneration && renderFrameId && swapchainGeneration; }
    bool SameRender(const FrameIdentity& other) const
    {
        return Valid() && other.Valid() && sessionGeneration==other.sessionGeneration &&
            renderFrameId==other.renderFrameId && swapchainGeneration==other.swapchainGeneration &&
            viewportId==other.viewportId;
    }
};
// The helper's wire identity and a vendor's token are separate namespaces.
// This explicit same-call import records their correspondence without guessing
// that equal counters identify the same frame. Never outlives the host Present.
inline thread_local std::optional<FrameIdentity> importedFrame;
inline bool BeginImportedFrame(const FrameIdentity& identity)
{
    if(importedFrame || !identity.Valid() || !identity.presentId)return false;
    importedFrame=identity;return true;
}
inline void EndImportedFrame(){importedFrame.reset();}
inline std::optional<FrameIdentity> ImportedFrame(){return importedFrame;}
enum class ResourceRole : unsigned { Color, Depth, Motion, Hudless, Ui, Exposure, Count };
enum class ResourceLifetime : unsigned { BorrowedUntilPresent, Owned, SdkCopy };
enum class MotionSource : unsigned { None, Native, Ffx, F5 };
enum class ResetReason : unsigned
{
    None, SceneCut, SwapchainGenerationChanged, FrameIdentityDiscontinuity,
    ResourceInvalid, ProviderReinit, LowMotionConfidence, UserRequest, DeviceRemoved
};
struct ResourceReceipt
{
    FrameIdentity identity{};
    std::uintptr_t resource=0, producerQueue=0, completionFence=0, commandList=0;
    std::uint64_t completionValue=0, resourceGeneration=0, descriptorGeneration=0;
    std::uint32_t trackedState=0, expectedState=0;
    std::uint64_t tagQpc=0, recordingGeneration=0;
    ResourceLifetime lifetime=ResourceLifetime::BorrowedUntilPresent;
    bool stateKnown=false, submitted=false, nativeGameSource=false;
};
struct ConstantsRecord
{
    FrameIdentity identity{};
    bool valid=false;
    float motionScaleX=0, motionScaleY=0;
};
struct PclRecord { FrameIdentity identity{}; std::uint64_t markerQpc=0; bool marked=false; };
struct ConfidenceMetadata
{
    FrameIdentity identity{};
    std::uint64_t completedFenceValue=0;
    float rejectedFraction=0;
    bool finite=false, available=false;
    // A nonzero sampleSerial identifies explicitly delayed evidence. Never relabel its frame or fence value.
    std::uint64_t sampleSerial=0;
    std::uintptr_t producerQueue=0,completionFence=0,commandList=0;
};
struct MotionEstimate
{
    FrameIdentity previous{}, current{};
    ResourceReceipt motion{};
    MotionSource source=MotionSource::None;
    ConfidenceMetadata confidence{};
    bool sceneCut=false;
};
struct FrameBundle
{
    FrameIdentity identity{};
    FrameIdentity upstreamIdentity{};
    std::array<ResourceReceipt,static_cast<unsigned>(ResourceRole::Count)> resources{};
    ConstantsRecord constants{};
    PclRecord pcl{};
    MotionSource motionSource=MotionSource::None;
    ConfidenceMetadata confidence{};
    ResetReason resetReason=ResetReason::None;
    std::uint64_t presentQpc=0;
    bool consumed=false;
    ResourceReceipt& Get(ResourceRole role) { return resources[static_cast<unsigned>(role)]; }
    const ResourceReceipt& Get(ResourceRole role) const { return resources[static_cast<unsigned>(role)]; }
};
enum class Rejection : unsigned
{
    None, IdentityMissing, FrameMismatch, GenerationMismatch, ResourceMissing,
    ResourceStale, DescriptorStale, StateUnknown, StateMismatch, QueueMissing,
    ProducerUnsubmitted, FenceMissing, ProducerPending, DeviceRemoved, OwnerConflict,
    LedgerFull, DuplicatePresent
};
inline const char* Name(Rejection reason)
{
    constexpr const char* names[]={"ready","identity-missing","frame-mismatch","generation-mismatch",
        "resource-missing","resource-stale","descriptor-stale","state-unknown","state-mismatch",
        "queue-missing","producer-unsubmitted","fence-missing","producer-pending","device-removed",
        "owner-conflict","ledger-full","duplicate-present"};
    const auto n=static_cast<unsigned>(reason);
    return n<std::size(names)?names[n]:"unknown";
}
struct UseContext
{
    std::uintptr_t consumerQueue=0;
    std::uint64_t completedValue=0, resourceGeneration=0, descriptorGeneration=0;
    bool requireCompleted=false;
};
inline Rejection Validate(const FrameIdentity& expected, const ResourceReceipt& r, const UseContext& use)
{
    if(!expected.Valid() || !r.identity.Valid()) return Rejection::IdentityMissing;
    if(expected.sessionGeneration!=r.identity.sessionGeneration ||
       expected.swapchainGeneration!=r.identity.swapchainGeneration) return Rejection::GenerationMismatch;
    if(expected!=r.identity) return Rejection::FrameMismatch;
    if(!r.resource) return Rejection::ResourceMissing;
    if(!r.resourceGeneration || r.resourceGeneration!=use.resourceGeneration) return Rejection::ResourceStale;
    if(!r.descriptorGeneration || r.descriptorGeneration!=use.descriptorGeneration) return Rejection::DescriptorStale;
    if(!r.stateKnown) return Rejection::StateUnknown;
    if(r.trackedState!=r.expectedState) return Rejection::StateMismatch;
    if(!r.producerQueue || !use.consumerQueue) return Rejection::QueueMissing;
    if(!r.submitted) return Rejection::ProducerUnsubmitted;
    if(use.completedValue==UINT64_MAX) return Rejection::DeviceRemoved;
    // ONLY_NOW copies belong to the SDK. The observed original recording must
    // have been submitted to this same queue; the SDK owns its consumption fence.
    if(r.lifetime==ResourceLifetime::SdkCopy && r.producerQueue==use.consumerQueue && !use.requireCompleted)
        return Rejection::None;
    if(!r.completionFence || !r.completionValue) return Rejection::FenceMissing;
    if(use.completedValue>=r.completionValue) return Rejection::None;
    if(r.producerQueue==use.consumerQueue && !use.requireCompleted) return Rejection::None;
    return Rejection::ProducerPending;
}
class TemporalController
{
  public:
    static bool ResetHistory(ResetReason reason)
    { return reason!=ResetReason::None && reason!=ResetReason::LowMotionConfidence; }
};

// Serialized by the owning renderer. Full ledgers reject new work instead of
// evicting a live receipt; the native owner keeps its resources independently.
template<std::size_t Capacity> class Ledger
{
    static_assert(Capacity>0);
    std::array<FrameBundle,Capacity> frames{};
  public:
    FrameBundle* Find(const FrameIdentity& id)
    { for(auto& f:frames) if(f.identity==id && id.Valid())return &f; return nullptr; }
    const FrameBundle* Find(const FrameIdentity& id) const
    { for(const auto& f:frames) if(f.identity==id && id.Valid())return &f; return nullptr; }
    bool Open(const FrameIdentity& id)
    {
        if(!id.Valid() || id.presentId)return false;
        for(auto& f:frames)if(f.identity.SameRender(id))return !f.consumed && f.identity==id;
        for(auto& f:frames)if(!f.identity.Valid() || f.consumed){f={};f.identity=id;return true;}
        return false;
    }
    bool Put(const FrameIdentity& id, ResourceRole role, const ResourceReceipt& receipt)
    {
        auto* f=Find(id);
        if(!f || f->consumed || receipt.identity!=id || static_cast<unsigned>(role)>=f->resources.size())return false;
        auto& old=f->Get(role);
        if(old.resource && (old.resource!=receipt.resource || old.recordingGeneration!=receipt.recordingGeneration))return false;
        old=receipt;return true;
    }
    bool BindPresent(const FrameIdentity& recording, std::uint64_t present)
    {
        auto* f=Find(recording);
        if(!present || !f || f->consumed || f->identity.presentId)return false;
        f->identity.presentId=present;
        for(auto& resource:f->resources)if(resource.resource)resource.identity.presentId=present;
        if(f->constants.valid)f->constants.identity.presentId=present;
        if(f->pcl.marked)f->pcl.identity.presentId=present;
        return true;
    }
    bool Consume(const FrameIdentity& id)
    { auto* f=Find(id);if(!f || !id.presentId || f->consumed)return false;f->consumed=true;return true; }
    void Invalidate(std::uint64_t session, std::uint64_t generation)
    { for(auto& f:frames)if(f.identity.sessionGeneration==session && f.identity.swapchainGeneration!=generation)f={}; }
    void Clear(){frames={};}
};

enum class PresentRole { Physical, SdkTransaction };
struct OwnerSnapshot
{
    std::uintptr_t native=0, owner=0;
    std::uint64_t session=0, generation=0;
    std::uint32_t provider=0;
    bool presenting=false,maintenance=false,retired=false,sdkPresenting=false;
    // Observation only. Admission and maintenance use the two roles separately.
    bool PresentActive()const{return presenting || sdkPresenting;}
};
inline std::uint64_t NewSession()
{
    static std::atomic<std::uint64_t> next{1};
    auto value=next.load(std::memory_order_relaxed);
    while(value && value!=UINT64_MAX)
        if(next.compare_exchange_weak(value,value+1,std::memory_order_relaxed))return value;
    return 0; // exhaustion never aliases an earlier session
}
template<std::size_t Capacity> class OwnerRegistry
{
    std::array<OwnerSnapshot,Capacity> slots{};
    struct Alias {std::uintptr_t alias=0,native=0;};
    std::array<Alias,Capacity*5> aliases{};
    mutable std::mutex mutex;
    OwnerSnapshot* Find(std::uintptr_t native)
    {
        if(!native)return nullptr;
        for(const auto& a:aliases)if(a.alias==native){native=a.native;break;}
        for(auto& s:slots)if(s.native==native)return &s;
        return nullptr;
    }
  public:
    bool AddAlias(std::uintptr_t alias,std::uintptr_t native)
    {
        if(!alias || !native)return false;
        std::lock_guard lock(mutex);
        auto* target=Find(native);if(!target || target->retired)return false;
        if(auto* old=Find(alias))return old==target;
        for(auto& a:aliases)if(!a.alias){a={alias,target->native};return true;}
        return false;
    }
    void RemoveAlias(std::uintptr_t alias,std::uintptr_t native)
    {
        std::lock_guard lock(mutex);
        for(auto& a:aliases)if(a.alias==alias && a.native==native)a={};
    }
    std::optional<OwnerSnapshot> Claim(std::uintptr_t native,std::uintptr_t owner,std::uint32_t provider)
    {
        if(!native || !owner)return {};
        std::lock_guard lock(mutex);
        if(auto* s=Find(native))return !s->retired && s->owner==owner && s->provider==provider?std::optional(*s):std::nullopt;
        for(auto& s:slots)if(!s.native){const auto session=NewSession();if(!session)return {};s={native,owner,session,1,provider,false};return s;}
        return {};
    }
    std::optional<OwnerSnapshot> Snapshot(std::uintptr_t native)
    {std::lock_guard lock(mutex);auto* s=Find(native);return s?std::optional(*s):std::nullopt;}
    std::optional<FrameIdentity> Frame(std::uintptr_t native,std::uint64_t frame,std::uint64_t present=0,std::uint32_t viewport=0)
    {auto s=Snapshot(native);return s && !s->maintenance && !s->retired && frame?std::optional(FrameIdentity{s->session,frame,present,s->generation,viewport}):std::nullopt;}
    bool EnterPresent(std::uintptr_t native,std::uintptr_t owner,PresentRole role=PresentRole::Physical)
    {
        std::lock_guard lock(mutex);auto* s=Find(native);
        if(!s || s->owner!=owner || s->retired || s->maintenance)return false;
        auto& active=role==PresentRole::SdkTransaction?s->sdkPresenting:s->presenting;
        if(active)return false;
        active=true;
        return true;
    }
    void LeavePresent(std::uintptr_t native,std::uintptr_t owner,PresentRole role=PresentRole::Physical)
    {
        std::lock_guard lock(mutex);
        if(auto* s=Find(native);s && s->owner==owner)
            (role==PresentRole::SdkTransaction?s->sdkPresenting:s->presenting)=false;
    }
    // Each permission requires its own same-thread native-forward proof. An
    // SDK transaction must not authorize maintenance over a worker's Present.
    bool EnterMaintenance(std::uintptr_t native,std::uintptr_t owner,bool allowOwnedPresent=false,
                          bool allowOwnedSdkPresent=false)
    {
        std::lock_guard lock(mutex);auto* s=Find(native);
        if(!s || s->owner!=owner || s->retired || s->maintenance ||
           (s->presenting && !allowOwnedPresent) || (s->sdkPresenting && !allowOwnedSdkPresent))return false;
        s->maintenance=true;return true;
    }
    void LeaveMaintenance(std::uintptr_t native,std::uintptr_t owner)
    {std::lock_guard lock(mutex);if(auto* s=Find(native);s && s->owner==owner)s->maintenance=false;}
    bool Renew(std::uintptr_t native,std::uintptr_t owner)
    {std::lock_guard lock(mutex);auto* s=Find(native);if(!s || s->owner!=owner || s->retired || (s->PresentActive() && !s->maintenance) || s->generation==UINT64_MAX)return false;++s->generation;return true;}
    // Stop new work at final public Release, before any GPU wait or COM callback.
    // Keep the identity/aliases as a tombstone until the native owner can safely
    // release its pending work; retaining memory must never revive admission.
    bool Retire(std::uintptr_t native,std::uintptr_t owner)
    {std::lock_guard lock(mutex);auto* s=Find(native);if(!s || s->owner!=owner)return false;s->retired=true;return true;}
    bool Remove(std::uintptr_t native,std::uintptr_t owner)
    {
        std::lock_guard lock(mutex);auto* s=Find(native);
        if(!s || s->owner!=owner || s->PresentActive() || s->maintenance)return false;
        for(auto& a:aliases)if(a.native==s->native)a={};
        *s={};return true;
    }
};
inline OwnerRegistry<128>& Owners(){static auto* value=new OwnerRegistry<128>;return *value;}

// Fences and owned objects are retained by the native adapter's closures.
// Device-removed entries are quarantined until an explicit dead-device release;
// they never enter a live reusable pool, even if a fence address is later reused.
template<std::size_t Capacity> class RetirementQueue
{
    struct Entry {std::uintptr_t fence=0;std::uint64_t value=0;std::function<void()> release;bool removed=false;};
    std::array<Entry,Capacity> entries{};
    bool removed=false;
  public:
    bool Add(std::uintptr_t fence,std::uint64_t value,std::function<void()> release)
    {
        if(!fence || !value || !release)return false;
        for(auto& e:entries)
            if(!e.release){e={fence,value,std::move(release),false};return true;}
        return false;
    }
    template<class Read> void Poll(Read read)
    {
        for(auto& e:entries)if(e.release && !e.removed){const auto completed=read(e.fence);
            if(completed==UINT64_MAX){e.removed=true;removed=true;}
            else if(completed>=e.value){auto release=std::move(e.release);e={};release();}}
    }
    std::size_t Pending()const{std::size_t n=0;for(const auto& e:entries)if(e.release)++n;return n;}
    bool DeviceRemoved()const{return removed;}
    void ReleaseRemoved(){for(auto& e:entries)if(e.release && e.removed){auto release=std::move(e.release);e={};release();}}
};
}
