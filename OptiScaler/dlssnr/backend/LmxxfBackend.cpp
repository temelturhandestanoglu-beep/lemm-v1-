#include "pch.h"
#include "LmxxfBackend.h"
#include "../amd/PreSrSubmissionState.h"
#include "../capture/NrCaptureDx12.h"
#include "LmxxfQueueDrain.h"
#include <cstring>
#include "../submission/SubmissionTls.h"
#include "lmxxf_runtime/LmxxfNrApi.h"
#include "mochizuki_runtime/MochizukiNrControls.h"
#include "mochizuki_runtime/MochizukiMemoryStatus.h"
#include "LemmylevniFastStatus.h"
#include "LemmylevniControls.h"
#include "MochizukiFastHost.h"
#include "MochizukiGuides.h"
#include "../amd/AmdBridge.h"
#include <diagnostics/HostProgress.h>
#include <State.h>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <string>

namespace DlssNr::Backend
{
struct IdleResources {
    void* retainedSession = nullptr;
    void* retainedModule = nullptr;
    std::array<ID3D12CommandQueue*,8> retainedQueues{};
};
struct LmxxfBackend::Api : IdleResources
{
    // Preallocated ownership record if registering the normal idle node failed.
    inline static std::atomic<Api*> parked{nullptr};
    Api* parkedNext = nullptr;
    LmxxfNrApi table {};
    // mochizuki's own exports (MochizukiNrControls.h); null for lmxxf and older runtimes.
    PFN_MochizukiNrReleaseIdle releaseIdle = nullptr;
    PFN_MochizukiNrPrepareModel prepareModel = nullptr;
    PFN_MochizukiNrGetFeatures getFeatures = nullptr;
    PFN_MochizukiNrSetControls setControls = nullptr;
    PFN_MochizukiNrGetInfo getInfo = nullptr;
    PFN_MochizukiNrGetControlDefaults getControlDefaults = nullptr;
    PFN_MochizukiNrSetExposure setExposure = nullptr;
    // The game's exposure texture, copied on each frame's list into one slot of a readback ring and read
    // kExposureSlots - 1 frames later, long after the GPU wrote it. Render thread only.
    static constexpr uint32_t kExposureSlots = 8;
    static constexpr UINT64 kExposureSlotBytes = D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT;
    ID3D12Resource* exposureRing = nullptr;
    const uint8_t* exposureMapped = nullptr;
    DXGI_FORMAT exposureFormat[kExposureSlots] {};
    float exposureScale[kExposureSlots] {};
    uint64_t exposureFrames = 0;
    // MOCHIZUKI_NR_FEATURE_ANY_QUEUE: the runtime follows whichever queue executes the list, so a queue change
    // needs no new session.
    bool anyQueue = false;
    uint32_t features = 0;
    // The runtime's defaults, which every frame's controls start from, and what the session last took: SetControls
    // runs only when the controls change or the session is new. Render thread only.
    MochizukiNrControls controlDefaults {};
    MochizukiNrControls controlsSent {};
    bool controlsSentValid = false;
    uint32_t createFlags = 0;
};

namespace
{
std::wstring WidenPath(const std::filesystem::path& p) { return p.wstring(); }

// COM identity: proxies (FG, Streamline) can hand out different pointers for one queue.
bool SameObject(IUnknown* a, IUnknown* b)
{
    if (a == b)
        return true;
    if (!a || !b)
        return false;
    IUnknown* id1 = nullptr;
    IUnknown* id2 = nullptr;
    a->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id1));
    b->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id2));
    const bool same = id1 && id2 && id1 == id2;
    if (id1)
        id1->Release();
    if (id2)
        id2->Release();
    return same;
}

std::filesystem::path ResolveModulesDir(const std::filesystem::path& directory)
{
    wchar_t env[MAX_PATH] {};
    if (GetEnvironmentVariableW(L"LMXXF_MODULES_DIR", env, MAX_PATH) && env[0])
        return env;
    const auto nextToDll = directory / L"lmxxf-modules";
    if (std::filesystem::exists(nextToDll))
        return nextToDll;
    // Dev layout: repo exports/lmxxf-modules-68dc099 relative to OptiScaler.dll parent is uncommon;
    // prefer env. Fall back to directory itself so Create can still run and fail loudly.
    return directory;
}

bool RuntimeModuleMatches(HMODULE module, const std::filesystem::path& expected)
{
    const auto path = mochi::storage::ModuleFileName([module](wchar_t* buffer, uint32_t capacity) {
        return GetModuleFileNameW(module, buffer, capacity);
    });
    return mochi::storage::SamePath(path, expected);
}

bool ConfigureMochizukiDataRoot(const mochi::storage::Roots& roots, uint32_t features,
                              std::wstring& assets, LmxxfNrCreateInfo& info)
{
    if (!mochi::storage::Usable(roots)) return false;
    if (features & MOCHIZUKI_NR_FEATURE_DATA_ROOT) {
        assets = roots.data.wstring();
        info.assets_directory = assets.c_str();
        info.flags |= LMXXF_NR_CREATE_FLAG_DATA_ROOT;
        return true;
    }
    // An old runtime ignores assets_directory. It is safe only when its local
    // data is still present and agrees with the host's frozen root.
    return mochi::storage::SamePath(roots.module, roots.data) &&
        mochi::storage::DirectoryEntry(roots.module / L"dlssnr-amd") == mochi::storage::Entry::Directory;
}

// A mochizuki setting as its runtime accepts it: NaN or infinity is the default, anything else is clamped. The
// runtime sanitises again; doing it here keeps what the log shows equal to what runs.
float MzSetting(float v, float lo, float hi, float def) { return std::isfinite(v) ? std::clamp(v, lo, hi) : def; }

// What mochizuki takes with each frame in LmxxfNrFrameInfo: the RenoDX stage's pass count (which the runtime takes
// from the stage's settings; here for person protection's first pass) and the network's flags.
struct MochizukiFrameSettings
{
    uint32_t passes;
    uint32_t flags; // LMXXF_NR_FRAME_FLAG_INT4, ORIGINAL_MODEL, ...
    uint32_t requestedPasses{};
    bool unlockPasses{};
};

// steps (the bridge's Settings::modelScale), since every distinct scale or pass count rebuilds the network.
MochizukiFrameSettings MochizukiFrame(const Config& cfg)
{
    MochizukiFrameSettings s {};
    s.requestedPasses = std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u, 30u);
    s.unlockPasses = cfg.MochizukiRenoUnlockPasses.value_or_default();
    s.passes = std::min(s.requestedPasses, s.unlockPasses ? 30u : 4u);
    const bool original = cfg.AssetModelFlags().original;
    // Cascade detail, anti-halo and the pass 3 estimate do nothing in the RenoDX stage; they go as before.
    s.flags = (original ? LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL : 0) |
              (cfg.MochizukiCascadeDetail.value_or_default() ? LMXXF_NR_FRAME_FLAG_CASCADE_DETAIL : 0) |
              (cfg.MochizukiAntiHalo.value_or_default() ? LMXXF_NR_FRAME_FLAG_ANTI_HALO : 0) |
              (cfg.MochizukiPassEstimate.value_or_default() ? LMXXF_NR_FRAME_FLAG_PASS3_ESTIMATE : 0);
    return s;
}

// mochizuki's controls from its Mochizuki* keys, into c (the runtime's defaults, for every field not set here). The
// network always runs in the RenoDX stage: the model, pass, resolution and composition controls are its reno_* ones,
// and the native route's fields keep the runtime's defaults.
bool MochizukiTemporalEnabled(const Config& cfg)
{
    return cfg.MochizukiTemporal.has_value() ? cfg.MochizukiTemporal.value() : cfg.LmxxfTemporal.value_or_default();
}

uint32_t MochizukiDrs(const std::string& mode)
{
    return mode == "exact" ? 0u : mode == "always" ? 2u : 1u;
}
void FillMochizukiControls(const Config& cfg, MochizukiNrControls& c)
{
#define MZ_OVERRIDE(member, expression) c.member = (expression);
#include "MochizukiControlOverrides.inc"
#undef MZ_OVERRIDE
}

void ApplyMochizukiControls(const MochizukiNrControls& captured, MochizukiNrControls& c)
{
#define MZ_OVERRIDE(member, expression) c.member = captured.member;
#include "MochizukiControlOverrides.inc"
#undef MZ_OVERRIDE
}

// The live mochizuki session's last MochizukiNrGetInfo, for the menu (LmxxfBackend::MochizukiInfo). The product
// runs one backend, so one slot; the render thread fills it with the runtime status and clears it with the session.
struct InfoSlot
{
    std::mutex mutex;
    MochizukiNrInfo info {};
    ULONGLONG published=0;
    bool finalImage=false;
    bool valid = false;
    const LmxxfBackend* owner = nullptr;
};

InfoSlot& LastInfo()
{
    static InfoSlot slot;
    return slot;
}

// The backend LmxxfBackend::OnListRecycled routes to. The product constructs one and never destroys it.
std::atomic<LmxxfBackend*> g_recycleTarget { nullptr };

} // namespace

// Host declines can happen before the runtime sees PrepareFrame. Hide any cached
// success immediately; keep the unrelated network statistics and ABI size intact.
void LmxxfBackend::InvalidateFastInfo(uint32_t reason)
{
    auto& slot = LastInfo();
    std::lock_guard lock(slot.mutex);
    if (!slot.valid || slot.owner!=this || !LemmylevniFastStatus::HasTelemetry(slot.info)) return;
    slot.info.fast_state = MOCHIZUKI_NR_FAST_UNAVAILABLE;
    slot.info.fast_reason = reason;
    slot.info.fast_settings_key = 0;
    slot.info.fast_real_passes = 0;
    slot.info.fast_observed_tick = GetTickCount64();
}

// Stable notification nodes outlive a normal host teardown. A worker owns a host
// DLL reference and borrows the backend only under lifetime, never across detach.
// The number of nodes is the number of backend owners, not the number of toggles.
struct IdleRegistration : IdleResources {
    inline static std::atomic<IdleRegistration*> head{nullptr};
    inline static std::atomic<uint64_t> policy{3};
    IdleRegistration* next = nullptr;
    std::mutex lifetime;
    LmxxfBackend* host = nullptr;
    std::atomic<bool> attached{true}, scheduled{false}, retireRequested{false};
    std::atomic<uint64_t> ownerPolicy{3};
    std::atomic<bool> scopedPolicy{false};
    bool supported = false;
    Idle::Route route;
    // Publish state/reason/time as one word. Nothing on the worker or hotkey
    // path waits for a menu reader; the count is an independent lifetime total.
    std::atomic<uint64_t> observation{0}, releaseCount{0};
    IdleRegistration(LmxxfBackend& owner, bool canRelease, bool own)
        : host(&owner), supported(canRelease), route(own ? Idle::Route::FinalImage : Idle::Route::PreSr) {
        Report(canRelease ? Idle::State::Warm : Idle::State::Unsupported,
               canRelease ? Idle::Reason::None : Idle::Reason::Runtime, GetTickCount64());
    }
    uint64_t PolicyWord()const {
        return scopedPolicy.load() ? ownerPolicy.load() : policy.load();
    }
    void RefreshPolicy(){
        if(!host || host->liveDemand.load()<0)return;
        auto previous=ownerPolicy.load();Idle::Policy next;
        do{next.word=previous;next.Set(host->liveDemand.load()>0,Idle::Policy{policy.load()}.AutoRelease(),GetTickCount64());}
        while(!ownerPolicy.compare_exchange_weak(previous,next.word));
        scopedPolicy=true;
        if(!next.Enabled() && next.AutoRelease())Arm();
    }
    void Report(Idle::State state, Idle::Reason reason, uint64_t since, bool released = false) {
        static_assert(uint64_t(Idle::State::OptedOut) < 16 && uint64_t(Idle::Reason::Runtime) < 16);
        if (released) ++releaseCount;
        observation.store((since << 8) | (uint64_t(reason) << 4) | uint64_t(state));
    }
    void Ready() {
        auto word = observation.load();
        if ((word & 15) == uint64_t(Idle::State::Reloading))
            observation.compare_exchange_strong(word,(word & ~uint64_t(15)) | uint64_t(Idle::State::Warm));
    }
    Idle::Snapshot Read() const {
        const auto word = observation.load();
        return {Idle::State(word & 15),Idle::Reason((word >> 4) & 15),word >> 8,
                releaseCount.load(),reinterpret_cast<uintptr_t>(this)};
    }
    struct Task { IdleRegistration& node; HMODULE module; };
    static DWORD WINAPI Run(void* opaque) {
        const auto task = static_cast<Task*>(opaque);
        auto& node = task->node;
        HMODULE module = task->module;
        delete task;
        for (;;) {
            const Idle::Policy p{node.PolicyWord()};
            bool retry = false;
            if (!Idle::processTerminating && node.attached && (node.retireRequested || (!p.Enabled() && p.AutoRelease()))) {
                std::lock_guard borrow(node.lifetime);
                if (node.host && !node.host->exiting) retry = node.host->IdleTick(p.word);
                node.RefreshPolicy();
            }
            if (retry) { Sleep(100); continue; }
            node.scheduled = false;
            // Set while we were finishing: the current thread or its successor
            // must service the new disabled epoch, but never both.
            const Idle::Policy now{node.PolicyWord()};
            if (!Idle::processTerminating && node.attached && now.word != p.word && !now.Enabled() && now.AutoRelease() &&
                !node.scheduled.exchange(true)) continue;
            break;
        }
        FreeLibraryAndExitThread(module, 0);
    }
    void Arm() {
        if (Idle::processTerminating || !supported || !attached || scheduled.exchange(true)) return;
        HMODULE module = nullptr;
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&Run), &module)) {
            auto* task = new(std::nothrow) Task{*this,module};
            HANDLE thread = task ? CreateThread(nullptr,0,Run,task,0,nullptr) : nullptr;
            if (thread) { CloseHandle(thread); return; }
            delete task;
            FreeLibrary(module);
        }
        scheduled = false;
        Report(Idle::State::Unsupported,Idle::Reason::Worker,GetTickCount64());
    }
};

void LmxxfBackend::TrackIdleQueue(ID3D12CommandQueue* q) {
    if (!api || Lmxxf()) return;
    for (unsigned i = 0; i < idleQueueCount; ++i) if (idleQueues[i] == q) return;
    if (!q || idleQueueCount == idleQueues.size()) { idleUntracked = true; return; }
    q->AddRef();
    idleQueues[idleQueueCount++] = q;
}
void LmxxfBackend::ClearIdleQueues() {
    while (idleQueueCount) idleQueues[--idleQueueCount]->Release();
}
void LmxxfBackend::RegisterIdle() {
    if (!idleNode) {
        idleNode = new(std::nothrow) IdleRegistration(*this, Idle::Supported(api->features,api->releaseIdle != nullptr), ownLists);
        if (!idleNode) return;
        auto& head = IdleRegistration::head;
        idleNode->next = head.load();
        while (!head.compare_exchange_weak(idleNode->next, idleNode)) {}
    } else {
        if (idleNode->supported) idleNode->Report(Idle::State::Reloading,Idle::Reason::None,GetTickCount64());
    }
    idleNode->RefreshPolicy();
    const Idle::Policy p{idleNode->PolicyWord()};
    if (!p.Enabled() && p.AutoRelease()) idleNode->Arm();
}
void LmxxfBackend::StopIdle() {
    if (!idleNode) return;
    idleNode->attached = false;
    std::lock_guard borrow(idleNode->lifetime);
    idleNode->host = nullptr;
    idleNode = nullptr;
}
// A failed normal shutdown has the same ownership obligation as an unproven
// idle attempt. No release callback, module unload or queue Release is allowed.
void LmxxfBackend::RetainIdle(IdleRegistration* node, void* lease) {
    firstPass = nullptr;
    sessionReady = false;
    idleQuarantined = true;
    IdleResources& owner = node ? static_cast<IdleResources&>(*node) : static_cast<IdleResources&>(*api);
    owner.retainedSession = lease;
    owner.retainedModule = std::exchange(runtimeDll,nullptr);
    for (unsigned i=0;i<idleQueueCount;++i) owner.retainedQueues[i]=std::exchange(idleQueues[i],nullptr);
    if (!node) {
        api->parkedNext = Api::parked.load();
        while (!Api::parked.compare_exchange_weak(api->parkedNext,api)) {}
    }
    idleQueueCount = 0;
}
bool LmxxfBackend::IdleTick(uint64_t policyWord) {
    const Idle::Policy p{policyWord};
    std::unique_lock record(recordMutex,std::try_to_lock);
    if (!record || !idleNode || idleNode->PolicyWord() != p.word) return true;
    std::unique_lock job(jobMutex,std::try_to_lock);
    if (!job) return true;
    if (!session || idleQuarantined || exiting) return false;
    if (!idleNode->retireRequested && !p.Due(GetTickCount64())) {
        idleNode->Report(Idle::State::Grace,Idle::Reason::None,p.Since());
        return true;
    }
    if (pendingJobInfo.job || cancelling || migrateTo || (capture && capture->Active())) {
        idleNode->Report(Idle::State::Pending,Idle::Reason::Job,p.Since());
        return true;
    }
    if (idleNode->PolicyWord() != p.word) return true;
    idleLeased = true;
    firstPass = nullptr; // no borrowed pointer may escape while the worker owns the session
    void* lease = std::exchange(session,nullptr);
    auto release = api->releaseIdle;
    std::array<void*,8> queues{};
    for (unsigned i=0;i<idleQueueCount;++i) queues[i]=idleQueues[i];
    const auto count = idleQueueCount;
    const bool tracked = !idleUntracked;
    job.unlock();
    record.unlock();
    idleNode->Report(Idle::State::Pending,Idle::Reason::None,p.Since());
    // StopIdle holds off destruction of both the API module and the queue refs.
    const auto result = tracked ? [&]{
        LmvEvidence::Scope span(LmvEvidence::Site::MochiIdleRelease,LmvEvidence::EvidenceClass::ExternalSdk,{},LmvEvidence::Target(lease,count));
        const auto rc=static_cast<Idle::Reason>(release(lease,queues.data(),count));
        const auto detail=LmvEvidence::Value(static_cast<unsigned>(rc));
        span.Finish(rc==Idle::Reason::None?LmvEvidence::Outcome::Returned:rc==Idle::Reason::Builder?
            LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::None,0,&detail);
        return rc;
    }() : Idle::Reason::Untracked;
    // The lease remains exclusive while clearing caches. A delayed menu reader
    // may delay this worker, but cannot make it hold a frame/submit lock.
    if (result != Idle::Reason::Builder)
        ClearRuntimeStatus();
    std::lock(record,job); // avoid holding recordMutex while waiting for a submit callback
    idleLeased = false;
    if (result == Idle::Reason::Builder) {
        session = lease;
        idleNode->Report(Idle::State::Pending,result,p.Since());
        return true;
    }
    if (result != Idle::Reason::None) {
        RetainIdle(idleNode,lease);
        idleNode->Report(Idle::State::Retained,result,p.Since());
        return false;
    }
    sessionReady = false;
    idleNode->retireRequested=false;
    api->controlsSentValid = false;
    firstPass = nullptr;
    haveJitter = false;
    lastFrame = {};
    auto completedQueues = idleQueues;
    idleQueueCount = 0;
    idleQueues = {};
    const Idle::Policy current{idleNode->PolicyWord()};
    idleNode->Report(current.Enabled() ? Idle::State::Reloading : Idle::State::Released,Idle::Reason::None,
                     GetTickCount64(),true);
    job.unlock();
    record.unlock();
    for (unsigned i=0;i<count;++i) completedQueues[i]->Release();
    return false;
}

// lmxxf takes the FrameInfo sizes it knows, which end before the depth fields; mochizuki takes all of it.
uint32_t LmxxfBackend::FrameInfoSize() const
{
    return Lmxxf() ? uint32_t(offsetof(LmxxfNrFrameInfo, depth)) : uint32_t(sizeof(LmxxfNrFrameInfo));
}

void LmxxfBackend::SetStatus(const char* s)
{
    if (!s)
        return;
    std::string next = s;
    if (!Lmxxf() && next.rfind("lmxxf", 0) == 0)
        next.replace(0, 5, "mochizuki");
    {
        std::lock_guard lock(statusMutex);
        if (status == next)
            return;
        status = next;
    }
    // Surface to OptiScaler.log with progressive rate-limiting on status changes.
    static std::atomic<uint32_t> s_statusLogCount { 0 };
    const uint32_t c = s_statusLogCount.fetch_add(1, std::memory_order_relaxed) + 1;
    if (c <= 10 || (c <= 100 && (c % 20 == 0)) || (c <= 1000 && (c % 100 == 0)) || (c % 1000 == 0))
    {
        LOG_INFO("lmxxf status: {} (status change #{})", next, c);
    }
}

void LmxxfBackend::RefreshRuntimeStatus()
{
    const ULONGLONG now = GetTickCount64();
    if (!session || !api->table.GetStatus || (runtimeStatusTick && now - runtimeStatusTick < 500))
        return;
    runtimeStatusTick = now;
    char st[256] {};
    api->table.GetStatus(session, st, sizeof st);
    st[sizeof st - 1] = 0;
    {
        std::lock_guard lock(statusMutex);
        runtimeStatus = st;
    }
    if (!Lmxxf() && api->getInfo)
    {
        // Zeroed first, so a field past the struct_size the runtime fills reads 0.
        MochizukiNrInfo info {};
        info.struct_size = sizeof info;
        const bool ok = Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrInfo,
            [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiGetInfo, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->getInfo(session, &info); }); }) == LMXXF_NR_OK;
        info.last_error[sizeof info.last_error - 1] = 0;
        if (ok && idleNode && !info.building && !info.failed && info.model_generation) {
            idleNode->Ready();
        }
        auto& slot = LastInfo();
        std::lock_guard lock(slot.mutex);
        slot.published=now;
        slot.finalImage=ownLists;
        slot.owner = this;
        slot.info = info;
        slot.valid = ok;
    }
}

void LmxxfBackend::ClearRuntimeStatus()
{
    runtimeStatusTick = 0;
    {
        auto& slot = LastInfo();
        std::lock_guard lock(slot.mutex);
        if (slot.owner == this) slot.valid = false;
    }
    std::lock_guard lock(statusMutex);
    // The worker and the destructor can run under memory pressure. The cached
    // text must not allocate; the idle snapshot carries the result and reason.
    status.clear();
    runtimeStatus.clear();
}

bool LmxxfBackend::MochizukiInfo(MochizukiNrInfo& out)
{
    auto& slot = LastInfo();
    std::lock_guard lock(slot.mutex);
    if (!slot.valid)
        return false;
    out = slot.info;
    return true;
}

bool LmxxfBackend::TryMochizukiInfo(MochizukiNrInfo& out, uint64_t& published, bool& finalImage, uintptr_t& owner)
{
    auto& slot=LastInfo();
    std::unique_lock lock(slot.mutex,std::try_to_lock);
    if (!lock || !slot.valid) return false;
    const Idle::Policy policy{slot.owner && slot.owner->idleNode ? slot.owner->idleNode->PolicyWord() : IdleRegistration::policy.load()};
    if (!policy.Enabled() || slot.published <= policy.Since()) return false;
    out=slot.info;
    // GetInfo can publish the same runtime job again. Only its own observation
    // tick orders that receipt after re-enable; equal ticks are ambiguous.
    if (LemmylevniFastStatus::HasTelemetry(out) && out.fast_observed_tick <= policy.Since())
        out.fast_observed_tick=0;
    published=slot.published;
    finalImage=slot.finalImage;
    owner=reinterpret_cast<uintptr_t>(static_cast<const Host*>(slot.owner));
    return true;
}

bool LmxxfBackend::ReadMochizukiInfo(MochizukiNrInfo& out) const
{
    const auto lock = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrInfoLock,
        [&] { return std::lock_guard(recordMutex); });
    out = {};
    if (exiting.load(std::memory_order_acquire) || !session || !api || !api->getInfo || Lmxxf()) return false;
    out.struct_size = sizeof out;
    return Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrInfo,
        [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiGetInfo, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->getInfo(session, &out); }); }) == LMXXF_NR_OK;
}

// Render thread, under recordMutex, with a session. The runtime applies the controls from the next PrepareFrame and
// never fails the session over them. They go only when they change or the session is new: each call sanitises them
// again, and pass overrides allocate.
bool LmxxfBackend::SendControls(const MochizukiNrControls* captured)
{
    if (!session || !api->setControls)
        return false;
    MochizukiNrControls c = api->controlDefaults;
    if (captured) ApplyMochizukiControls(*captured, c);
    else FillMochizukiControls(*Config::Instance(), c);
    if (api->controlsSentValid && std::memcmp(&c, &api->controlsSent, sizeof c) == 0)
        return true;
    const int32_t rc = LmvEvidence::ExactStatus(LmvEvidence::Site::MochiSetControls,
        LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK, [&] { return api->setControls(session, &c); });
    if (rc != LMXXF_NR_OK)
    {
        static std::atomic<uint32_t> failures { 0 };
        const uint32_t n = failures.fetch_add(1, std::memory_order_relaxed) + 1;
        if (n <= 3 || n % 120 == 0)
        {
            char err[256] {};
            if (api->table.GetLastError)
                api->table.GetLastError(err, sizeof err);
            LOG_ERROR("mochizuki: SetControls rc={} err={} (fail#{})", rc, err, n);
        }
        return false;
    }
    api->controlsSent = c;
    api->controlsSentValid = true;
    // A slider moves them every frame; the log keeps the first few and then every hundredth.
    static std::atomic<uint32_t> sends { 0 };
    const uint32_t n = sends.fetch_add(1, std::memory_order_relaxed) + 1;
    if (n <= 10 || n % 100 == 0)
        LOG_INFO("mochizuki: controls intensity={:.2f} style={} tone={:.2f} structure={:.2f} skin={:.2f} mask={} "
                 "guard={:.2f} history={:.2f} white={:.2f} apply={} linear={} drs={} pass2={} pass3={} (#{})",
                 c.intensity, c.style, c.local_tone, c.local_structure, c.skin_structure, c.automatic_mask, c.max_ratio,
                 c.history_strength, c.white_point, c.apply_model, c.linear_input, c.drs_mode, c.pass[0].used,
                 c.pass[1].used, n);
    return true;
}

LmxxfBackend::LmxxfBackend(ID3D12Device* dev, ID3D12CommandQueue* q, const std::filesystem::path& dir,
                           const wchar_t* runtime, bool ownLists)
    : device(dev), queue(q), directory(dir), runtimeFile(runtime), ownLists(ownLists)
{
    if (device)
        device->AddRef();
    if (queue)
        queue->AddRef();
    api = new Api();
    diagnostic = LmxxfProbe::ParseMode(Config::Instance()->LmxxfDiagnostic.value_or_default());
    LOG_INFO("lmxxf diagnostic: mode={} (restart to change; "
             "off/original/copy-current/staging-current/staging-previous/proxy-original/split-original)",
             Config::Instance()->LmxxfDiagnostic.value_or_default());
    {
        const bool fit = Config::Instance()->LmxxfFitLarge.value_or_default();
        _putenv(fit ? "DLSS5_FIT_LARGE=1" : "DLSS5_FIT_LARGE=0");
        LOG_INFO("lmxxf FitLarge={} (DLSS5_FIT_LARGE; restart if changed mid-session)", fit);
    }
    SetStatus("lmxxf: constructed (session not ready)");
    if (!Lmxxf()) mochiRouteRegistration=MochizukiRegisterCompatibility(this);
    // A backend with its own lists never sees a game list recycled; the upscaler path's keeps the callback.
    if (ownLists)
        return;
    g_recycleTarget.store(this, std::memory_order_release);
    DlssNr::Submission::Hooks::g_onListRecycled.store(&LmxxfBackend::OnListRecycled, std::memory_order_release);
}

// Like Shutdown, only once no other thread can be inside the backend: a ListRecycled already running is not waited
// for. The product never destroys its backend.
LmxxfBackend::~LmxxfBackend()
{
    MochizukiBeginCompatibilityDetach(mochiRouteRegistration);
    if(!Idle::processTerminating){
        std::unique_lock lock(modelMutex);
        closingModels=true;
        modelDone.wait(lock,[&]{return !preparingModel.load();});
    }
    UnregisterListRecycled();
    const bool drained=Shutdown();
    MochizukiDetachCompatibility(mochiRouteRegistration,drained);
    if (api && !api->retainedSession) delete api; // an unregistered quarantine is process-owned
    api = nullptr;
    if (queue)
    {
        queue->Release();
        queue = nullptr;
    }
    if (device)
    {
        device->Release();
        device = nullptr;
    }
}

bool LmxxfBackend::EnsureRuntime()
{
    if (runtimeFile != L"MochizukiNrRuntime.dll")
    {
        SetStatus("Desteklenmeyen sinir ağı motoru; yalnız Mochizuki kullanılabilir");
        return false;
    }

    const auto roots = LemmylevniControls::StorageRoots();
    if (!directory.is_absolute() || !mochi::storage::Usable(roots) ||
        !mochi::storage::SamePath(roots.module, directory))
    {
        SessionStartFailed("runtime directory", "Runtime directory differs from the host module root or its data root is unsafe");
        SetStatus("Mochizuki runtime directory differs from the host module root, or its data root is unsafe (retry delayed)");
        return false;
    }

    if (runtimeDll && api && api->table.EnqueueHip)
        return true;
    const auto dllPath = directory / runtimeFile;
    // No "Bad Image" box over the game when Windows refuses the file: the status says why.
    DWORD oldMode = 0;
    SetThreadErrorMode(SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX, &oldMode);
    runtimeDll = reinterpret_cast<void*>(LoadLibraryW(dllPath.c_str()));
    const DWORD error = runtimeDll ? 0 : GetLastError();
    SetThreadErrorMode(oldMode, nullptr);
    if (!runtimeDll)
    {
        const std::string name = dllPath.filename().string();
        if (error == ERROR_FILE_NOT_FOUND || error == ERROR_MOD_NOT_FOUND)
            SetStatus(("lmxxf: " + name + " missing next to OptiScaler").c_str());
        else if (error == ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION || error == ERROR_INVALID_IMAGE_HASH ||
                 error == ERROR_ACCESS_DISABLED_BY_POLICY)
            SetStatus(("lmxxf: Windows blocked " + name + " (error " + std::to_string(error) +
                      ": Smart App Control or a code integrity policy); allow it or turn Smart App Control off")
                          .c_str());
        else
            SetStatus(("lmxxf: " + name + " did not load (error " + std::to_string(error) + ")").c_str());
        return false;
    }
    if (!RuntimeModuleMatches(reinterpret_cast<HMODULE>(runtimeDll), dllPath))
    {
        FreeLibrary(reinterpret_cast<HMODULE>(runtimeDll));
        runtimeDll = nullptr;
        SetStatus("Mochizuki runtime loaded from a different module path; data-root binding refused");
        return false;
    }
    auto getApi = reinterpret_cast<int32_t (*)(uint32_t, LmxxfNrApi*)>(
        GetProcAddress(reinterpret_cast<HMODULE>(runtimeDll), "LmxxfNrGetApi"));
    if (!getApi)
    {
        SetStatus("lmxxf: LmxxfNrGetApi missing");
        return false;
    }
    api->table.struct_size = sizeof(LmxxfNrApi);
    if (getApi(LMXXF_NR_ABI_VERSION, &api->table) != LMXXF_NR_OK)
    {
        SetStatus("lmxxf: GetApi failed");
        return false;
    }
    if (!Lmxxf())
    {
        const auto dll = reinterpret_cast<HMODULE>(runtimeDll);
        api->getFeatures = reinterpret_cast<PFN_MochizukiNrGetFeatures>(GetProcAddress(dll, "MochizukiNrGetFeatures"));
        api->setControls = reinterpret_cast<PFN_MochizukiNrSetControls>(GetProcAddress(dll, "MochizukiNrSetControls"));
        api->getInfo = reinterpret_cast<PFN_MochizukiNrGetInfo>(GetProcAddress(dll, "MochizukiNrGetInfo"));
        api->setExposure = reinterpret_cast<PFN_MochizukiNrSetExposure>(GetProcAddress(dll, "MochizukiNrSetExposure"));
        api->getControlDefaults =
            reinterpret_cast<PFN_MochizukiNrGetControlDefaults>(GetProcAddress(dll, "MochizukiNrGetControlDefaults"));
        const uint32_t features = api->getFeatures ? api->getFeatures() : 0u;
        if(features&MOCHIZUKI_NR_FEATURE_STRICT_PREPARE)
            api->prepareModel=reinterpret_cast<PFN_MochizukiNrPrepareModel>(GetProcAddress(dll,"MochizukiNrPrepareModel"));
        api->features = features;
        if (features & MOCHIZUKI_NR_FEATURE_IDLE_RELEASE)
            api->releaseIdle = reinterpret_cast<PFN_MochizukiNrReleaseIdle>(GetProcAddress(dll, "MochizukiNrReleaseIdle"));
        MochizukiFastHost::features.store(features);
        MochizukiFastHost::known.store(true);
        api->anyQueue = (features & MOCHIZUKI_NR_FEATURE_ANY_QUEUE) != 0;
        // The runtime's own defaults under the fields the keys fill, so a field this host does not know stays at
        // what the runtime would use without it.
        api->controlDefaults = {};
        api->controlDefaults.struct_size = sizeof(MochizukiNrControls);
        if (api->getControlDefaults && api->getControlDefaults(&api->controlDefaults) != LMXXF_NR_OK)
        {
            api->controlDefaults = {};
            api->controlDefaults.struct_size = sizeof(MochizukiNrControls);
        }
        api->controlsSentValid = false;
        LOG_INFO("mochizuki: runtime features=0x{:X} (export {}); controls {}; info {}", features,
                 api->getFeatures ? "present" : "absent", api->setControls ? "present" : "absent (defaults only)",
                 api->getInfo ? "present" : "absent");
    }
    return true;
}

// mochizuki: every start creates a Vulkan instance, so a failed one is retried after 2 s, doubling up to a minute,
// and one the runtime reports unsupported ("[unsupported] ...") is never retried. Returns false.
bool LmxxfBackend::SessionStartFailed(const char* step, const char* err)
{
    if (Lmxxf())
    {
        SetStatus((std::string("lmxxf: ") + step + " failed").c_str());
        return false;
    }
    if (std::strncmp(err, "[unsupported]", 13) == 0)
    {
        sessionUnavailable = true;
        LOG_ERROR("mochizuki: {} reports this GPU or driver unsupported; NR stays off for this process: {}", step, err);
        SetStatus((std::string("lmxxf: ") + err + " (NO NR)").c_str());
        return false;
    }
    ++sessionFailures;
    const ULONGLONG delay = std::min<ULONGLONG>(2000ull << std::min<uint32_t>(sessionFailures - 1, 5u), 60000ull);
    nextSessionRetry = GetTickCount64() + delay;
    char text[128] {};
    std::snprintf(text, sizeof text, "lmxxf: %s failed (attempt %u; retrying in %llu s)", step, sessionFailures,
                  static_cast<unsigned long long>(delay / 1000));
    SetStatus(text);
    return false;
}

bool LmxxfBackend::EnsureSession()
{
    if (idleLeased || idleQuarantined) return false;
    if (sessionReady && session)
        return true;
    // Before anything else, the weights scan and the QueryInterface calls included.
    if (!Lmxxf() && (sessionUnavailable || (sessionFailures && GetTickCount64() < nextSessionRetry)))
        return false;
    if (!EnsureRuntime() || !device || !queue)
        return false;
    // mochizuki logs its first attempt and every tenth; lmxxf logs them all.
    const uint32_t attempt = sessionFailures + 1;
    const bool verbose = Lmxxf() || attempt == 1 || attempt % 10 == 0;

    // Upstream 0.21+: auto picks 720/900/1080 from Color size. Unset defaults to 1080 and blacks 720p Color.
    if (Lmxxf() && !std::getenv("DLSS5_NETWORK_HEIGHT"))
    {
        _putenv("DLSS5_NETWORK_HEIGHT=auto");
        SetEnvironmentVariableA("DLSS5_NETWORK_HEIGHT", "auto");
        LOG_INFO("lmxxf: DLSS5_NETWORK_HEIGHT defaulted to auto");
    }
    // Weights directory detection:
    // 1. Prioritize local folder next to OptiScaler / game (native-game-tiled-assets or lmxxf-weights).
    // 2. Sibling hint file (lmxxf-weights-dir.txt).
    // 3. Fallback to LMXXF_WEIGHTS_DIR environment variable (for development/benchmarks).
    // mochizuki's runtime reads its model from the dlssnr-amd folder beside it.
    if (Lmxxf())
    {
        const auto localWeights = directory / L"native-game-tiled-assets";
        const auto altWeights = directory / L"lmxxf-weights";
        const auto hint = directory / L"lmxxf-weights-dir.txt";

        if (std::filesystem::exists(localWeights) && std::filesystem::is_directory(localWeights))
        {
            SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", localWeights.c_str());
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR prioritized local dir: {}", localWeights.string());
        }
        else if (std::filesystem::exists(altWeights) && std::filesystem::is_directory(altWeights))
        {
            SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", altWeights.c_str());
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR prioritized local dir: {}", altWeights.string());
        }
        else if (std::filesystem::exists(hint))
        {
            std::wifstream in(hint);
            std::wstring line;
            if (in && std::getline(in, line) && !line.empty())
            {
                while (!line.empty() && (line.back() == L'\r' || line.back() == L' '))
                    line.pop_back();
                if (std::filesystem::exists(line) && std::filesystem::is_directory(line))
                {
                    SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", line.c_str());
                    LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR from hint file: {}", std::filesystem::path(line).string());
                }
            }
        }
        else
        {
            // Fallback: check environment variable for development, but validate that it exists!
            wchar_t env[MAX_PATH] {};
            if (GetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", env, MAX_PATH) && env[0])
            {
                if (std::filesystem::exists(env) && std::filesystem::is_directory(env))
                {
                    LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR from environment: {}", std::filesystem::path(env).string());
                }
                else
                {
                    LOG_WARN("lmxxf: LMXXF_WEIGHTS_DIR in environment points to non-existent path '{}', ignoring",
                             std::filesystem::path(env).string());
                    SetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", nullptr);
                }
            }
        }

        wchar_t now[MAX_PATH] {};
        if (GetEnvironmentVariableW(L"LMXXF_WEIGHTS_DIR", now, MAX_PATH) && now[0])
            LOG_INFO("lmxxf: LMXXF_WEIGHTS_DIR={}", std::filesystem::path(now).string());
        else
            LOG_WARN("lmxxf: LMXXF_WEIGHTS_DIR unset (PrepareSession may fail without tiled weights)");
    }

    const auto modules = ResolveModulesDir(directory);
    std::wstring modulesW = WidenPath(modules);
    LmxxfNrCreateInfo info {};
    info.struct_size = sizeof(info);
    info.device = device;
    info.queue = queue;
    info.assets_directory = modulesW.c_str();
    info.flags = LMXXF_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK;
    if (!Lmxxf() && Config::Instance()->MochizukiAco.value_or_default())
        info.flags |= LMXXF_NR_CREATE_FLAG_ACO;
    if (!Lmxxf())
    {
        const auto roots = LemmylevniControls::StorageRoots();
        if (!mochi::storage::SamePath(roots.module, directory) ||
            !ConfigureMochizukiDataRoot(roots, api->features, modulesW, info))
        {
            SessionStartFailed("data-root binding", "Selected data root is unsafe or runtime binding is unavailable");
            SetStatus("Mochizuki data root is unsafe or this runtime cannot bind it (retry delayed)");
            return false;
        }
    }
    if (verbose)
    {
        LOG_INFO("lmxxf: assets/modules dir={}", modules.string());

        static constexpr GUID kStreamlineRiid = {
            0xADEC44E2, 0x61F0, 0x45C3, { 0xAD, 0x9F, 0x1B, 0x37, 0x37, 0x92, 0x84, 0xFF }
        };
        IUnknown* qId = nullptr;
        if (queue)
            queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&qId));
        IUnknown* slQueue = nullptr;
        if (queue)
            queue->QueryInterface(kStreamlineRiid, reinterpret_cast<void**>(&slQueue));
        LOG_INFO("lmxxf: session queue={:p} (type {}) id={:p} sl={:p}", reinterpret_cast<void*>(queue),
                 queue ? static_cast<int>(queue->GetDesc().Type) : -1, reinterpret_cast<void*>(qId),
                 reinterpret_cast<void*>(slQueue));
        if (qId)
            qId->Release();
        if (slQueue)
            slQueue->Release();
    }

    void* ctx = nullptr;
    int32_t createRc = LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCreate, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.Create(&info, &ctx); });
    // A runtime from before ACO refuses the flag: it runs without it.
    if (createRc == LMXXF_NR_INVALID_ARGUMENT && (info.flags & LMXXF_NR_CREATE_FLAG_ACO))
    {
        LOG_WARN("mochizuki: this MochizukiNrRuntime.dll has no ACO; MochizukiAco is ignored");
        info.flags &= ~uint32_t(LMXXF_NR_CREATE_FLAG_ACO);
        createRc = LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCreate, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.Create(&info, &ctx); });
    }
    if (createRc != LMXXF_NR_OK || !ctx)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if (Lmxxf() || std::strncmp(err, "[unsupported]", 13) != 0)
            LOG_ERROR("lmxxf: Create rc={} err={}", createRc, err);
        return SessionStartFailed("Create", err);
    }
    if (verbose && api->table.GetStatus)
    {
        char st[256] {};
        api->table.GetStatus(ctx, st, sizeof st);
        LOG_INFO("lmxxf: after Create status={}", st);
    }
    int32_t prepRc;
    {
        // mochizuki's runtime creates its Vulkan instance and device here. They are not the game's, so the
        // Vulkan hooks leave them alone, as they do for the devices DXVK and vkd3d create.
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedCreatingD3DDevice creatingDevice {};
        prepRc = LmvEvidence::ExactStatus(LmvEvidence::Site::MochiPrepareSession, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.PrepareSession(ctx); });
    }
    if (prepRc != LMXXF_NR_OK)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if (Lmxxf() || (verbose && std::strncmp(err, "[unsupported]", 13) != 0))
            LOG_ERROR("lmxxf: PrepareSession rc={} err={} (attempt {})", prepRc, err, attempt);
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiDestroyFailedSession,LmvEvidence::ResultDomain::Lmxxf,
            LMXXF_NR_OK,[&]{return api->table.Destroy(ctx);},LmvEvidence::Object(ctx));
        return SessionStartFailed("PrepareSession", err);
    }
    session = ctx;
    api->createFlags = info.flags;
    sessionReady = true;
    sessionFailures = 0;
    api->controlsSentValid = false; // a new session starts from the runtime's defaults
    if (!Lmxxf()) { TrackIdleQueue(queue); RegisterIdle(); }
    SetStatus("lmxxf: session ready");
    return true;
}

namespace { struct SessionPreparation {LmxxfBackend* host;HMODULE module;LmvEvidence::Correlation key;}; }
DWORD WINAPI LmxxfBackend::PrepareSessionWorker(void* opaque)
{
    const auto task=static_cast<SessionPreparation*>(opaque);
    auto* host=task->host;const auto module=task->module;
    { LmvEvidence::Context context(task->key);delete task;
    try{std::lock_guard lock(host->recordMutex);if(!host->exiting)host->EnsureSession();}
    catch(...){std::lock_guard lock(host->recordMutex);host->sessionUnavailable=true;}
    }
    host->preparingSession.store(false,std::memory_order_release);
    FreeLibraryAndExitThread(module,0);
}
void LmxxfBackend::SetLiveDemand(bool enabled)
{
    liveDemand.store(enabled?1:0,std::memory_order_release);
    std::unique_lock lock(recordMutex,std::try_to_lock);
    if(lock && idleNode)idleNode->RefreshPolicy();
}
bool LmxxfBackend::Quiescent()
{
    std::unique_lock record(recordMutex,std::try_to_lock);if(!record)return false;
    std::unique_lock job(jobMutex,std::try_to_lock);if(!job)return false;
    return !preparingModel.load() && !preparingSession.load() && !pendingJobInfo.job && !cancelling && !migrateTo && !idleLeased && !idleQuarantined;
}
bool LmxxfBackend::RetireGeneration()
{
    std::unique_lock record(recordMutex,std::try_to_lock);
    if(!record || preparingModel || preparingSession || idleLeased || idleQuarantined)return false;
    std::unique_lock job(jobMutex,std::try_to_lock);
    if(!job || pendingJobInfo.job || cancelling || migrateTo)return false;
    if(!session)return true;
    if(!idleNode || !idleNode->supported)return false;
    if(!idleNode->retireRequested)
        LmvEvidence::Observe(LmvEvidence::Site::MochiIdleRetireRequest,LmvEvidence::EventKind::Request,{},LmvEvidence::Object(session));
    idleNode->retireRequested=true;
    idleNode->Arm(); // real queue + Vulkan completion and SDK release on its worker
    return false;
}
struct LmxxfBackend::ModelPreparation {
    LmxxfBackend* host;
    HMODULE module;
    LmvEvidence::Correlation evidence;
    ModelLayout layout;
    MochizukiNrControls controls;
    AmdPreSr::Frame frame;
    AmdPreSr::Settings settings;
    Microsoft::WRL::ComPtr<ID3D12Resource> colour,motion,depth;
};
DWORD WINAPI LmxxfBackend::PrepareModelWorker(void* opaque)
{
    auto task=std::unique_ptr<ModelPreparation>(static_cast<ModelPreparation*>(opaque));
    auto& host=*task->host;
    const auto module=task->module;
    {
    LmvEvidence::Context context(task->evidence);
    LmvEvidence::Scope work(LmvEvidence::Site::MochiModelWorker,LmvEvidence::EvidenceClass::ApplicationWork,task->evidence);
    LmvEvidence::Milestone(LmvEvidence::Site::MochiModelWorker,LmvEvidence::EventKind::Started);
    auto result=Live::Preparation::Deferred;
    bool ready=false;
    bool confirmedPending=false;
    try{
        bool usable=false;
        {
            std::lock_guard lock(host.recordMutex);
            usable=!host.exiting && !host.idleLeased && !host.idleQuarantined && host.EnsureSession();
        }
        if(usable){result=host.Prepare(task->frame,task->settings,&task->layout,&task->controls,&confirmedPending);ready=result==Live::Preparation::Ready;}
    }catch(...){result=Live::Preparation::Failed;confirmedPending=false;}
    const bool deferred=result==Live::Preparation::Deferred || confirmedPending;
    const auto outcome=ready?LmvEvidence::Outcome::Returned:deferred?LmvEvidence::Outcome::Deferred:LmvEvidence::Outcome::Failed;
    work.Finish(outcome);
    LmvEvidence::Milestone(LmvEvidence::Site::MochiModelWorker,ready?LmvEvidence::EventKind::Prepared:LmvEvidence::EventKind::Transition,{},outcome);
    {
        std::lock_guard lock(host.modelMutex);
        host.readyModel=ready?task->layout:ModelLayout{};
        host.modelRetryAfter=ready?0:GetTickCount64()+100;
        task.reset(); // release all COM references before releasing the module
        host.preparingModel.store(false,std::memory_order_release);
        host.modelDone.notify_all();
    }
    }
    FreeLibraryAndExitThread(module,0);
}
Live::Preparation LmxxfBackend::PrepareAsync(const AmdPreSr::Frame& frame,const AmdPreSr::Settings& settings,
                                               std::uint64_t epoch)
{
    using Result=Live::Preparation;
    MochizukiCompatibilityLease routeAdmission;
    if(!Lmxxf() && !routeAdmission)return Result::Deferred;
    if(!frame.colour || !epoch || exiting)return Result::Failed;
    std::unique_lock lock(modelMutex,std::try_to_lock);
    if(!lock || preparingModel.load())return Result::Deferred;
    if(closingModels)return Result::Failed;
    const auto view=[](ID3D12Resource* image){
        if(!image)return PreparationView{};
        const auto desc=image->GetDesc();
        return PreparationView{desc.Width,desc.Height,static_cast<UINT>(desc.Format),static_cast<UINT>(desc.Flags)};
    };
    const auto& cfg=*Config::Instance();
    const auto model=MochizukiFrame(cfg);
    MochizukiNrControls controls{};
    FillMochizukiControls(cfg,controls);
    controls.reno_passes=model.requestedPasses;
    controls.reno_unlock_passes=model.unlockPasses;
    const bool temporalMotion=frame.motion && MochizukiTemporalEnabled(cfg);
    // Source units and stage geometry live for the native network's lifetime.
    // The runtime decides DRS buckets and whether the device can blit a guide.
    const ModelLayout key{epoch,frame.width,frame.height,frame.motionWidth,frame.motionHeight,
        frame.guideWidth,frame.guideHeight,model.flags,model.passes,settings.firstPass,frame.depthInverted,
        view(frame.colour),view(frame.motion),view(frame.depth),controls.reno_source_encoding,controls.drs_mode,
        controls.reno_linear_unit_nits,controls.reno_resolution_scale,temporalMotion,
        temporalMotion && controls.reno_follow_input_res};
    if(key==readyModel)return Result::Ready;
    if(GetTickCount64()<modelRetryAfter)return Result::Deferred;
    HMODULE module=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
        reinterpret_cast<LPCWSTR>(&PrepareModelWorker),&module))return Result::Failed;
    const auto evidence=LmvEvidence::Owner(LmvEvidence::LocalFrame(frame.identity,LmvEvidence::Current()),epoch);
    auto* task=new(std::nothrow) ModelPreparation{this,module,evidence,key,controls,frame,settings,frame.colour,frame.motion,frame.depth};
    if(task)task->frame.exposure=nullptr; // prepare-only never reads the game exposure
    preparingModel.store(true,std::memory_order_release);
    auto worker=task?CreateThread(nullptr,0,PrepareModelWorker,task,0,nullptr):nullptr;
    if(!worker){
        delete task;FreeLibrary(module);preparingModel=false;return Result::Failed;
    }
    LmvEvidence::Observe(LmvEvidence::Site::MochiModelWorker,LmvEvidence::EventKind::Queued,
        evidence,LmvEvidence::Object(this));
    CloseHandle(worker);return Result::Deferred;
}
Live::Preparation LmxxfBackend::Prepare(const AmdPreSr::Frame& frame,const AmdPreSr::Settings& settings,const ModelLayout* captured,const MochizukiNrControls* controls,bool* confirmedPending)
{
    using Result=Live::Preparation;
    if(confirmedPending)*confirmedPending=false;
    MochizukiCompatibilityLease routeAdmission;
    if(!Lmxxf() && !routeAdmission)return Result::Deferred;
    std::unique_lock record(recordMutex,std::try_to_lock);
    if(!record || idleLeased)return Result::Deferred;
    if(exiting || idleQuarantined || !frame.colour)return Result::Failed;
    if(idleNode)idleNode->RefreshPolicy();
    {std::lock_guard job(jobMutex);if(pendingJobInfo.job || cancelling || migrateTo)return Result::Deferred;}
    if(!sessionReady || !session){
        if(sessionUnavailable || (sessionFailures && GetTickCount64()<nextSessionRetry))return Result::Failed;
        // One bounded outstanding preparation per permanent facade. The old
        // engine never waits for a candidate's Vulkan device/session creation.
        if(!preparingSession.exchange(true)){
            HMODULE module=nullptr;
            if(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                reinterpret_cast<LPCWSTR>(&PrepareSessionWorker),&module)){
                auto* task=new(std::nothrow) SessionPreparation{this,module,LmvEvidence::Current()};
                HANDLE worker=task?CreateThread(nullptr,0,PrepareSessionWorker,task,0,nullptr):nullptr;
                if(worker){CloseHandle(worker);return Result::Deferred;}
                delete task;FreeLibrary(module);
            }
            preparingSession=false;
        }
        return Result::Deferred;
    }
    if(!api->prepareModel || !(api->features&MOCHIZUKI_NR_FEATURE_STRICT_PREPARE))return Result::Failed;
    if(!SendControls(controls) && captured)return Result::Failed;
    const auto desc=frame.colour->GetDesc();
    const auto model=captured ? MochizukiFrameSettings{captured->passes,captured->modelFlags} : MochizukiFrame(*Config::Instance());
    LmxxfNrFrameInfo info{};info.struct_size=sizeof(info);
    info.color=frame.colour;info.color_state=static_cast<uint32_t>(frame.colourState);
    info.color_width=frame.width?frame.width:static_cast<UINT>(desc.Width);
    info.color_height=frame.height?frame.height:desc.Height;
    info.flags=LMXXF_NR_FRAME_FLAG_STRENGTH|LMXXF_NR_FRAME_FLAG_DEBUG_VIEW|model.flags;
    if(settings.firstPass && model.passes>1 && !firstPassRefused)info.flags|=LMXXF_NR_FRAME_FLAG_FIRST_PASS;
    info.transfer_strength=info.color_strength=info.model_scale=1.f;info.passes=model.passes;
    const bool temporalMotion=captured ? captured->temporalMotion : frame.motion && MochizukiTemporalEnabled(*Config::Instance());
    if(temporalMotion){
        info.flags|=LMXXF_NR_FRAME_FLAG_TEMPORAL;info.motion=frame.motion;
        info.motion_state=static_cast<uint32_t>(frame.motionState);
        info.motion_width=frame.motionWidth;
        info.motion_height=frame.motionHeight;
        info.motion_scale_x=frame.motionScaleX;info.motion_scale_y=frame.motionScaleY;
        if(LemmylevniControls::Read().interleaved>=2 && frame.depth){
            const auto dd=frame.depth->GetDesc();
            if((!frame.guideWidth || frame.guideWidth==info.color_width) &&
                (!frame.guideHeight || frame.guideHeight==info.color_height) &&
                dd.Dimension==D3D12_RESOURCE_DIMENSION_TEXTURE2D && dd.SampleDesc.Count==1 &&
                dd.DepthOrArraySize==1 && dd.Width>=info.color_width && dd.Height>=info.color_height &&
                !(dd.Flags&D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL) && MochizukiGuides::RuntimeTakesDepth(dd.Format)){
                info.depth=frame.depth;info.depth_state=static_cast<uint32_t>(frame.depthState);
                info.depth_inverted=frame.depthInverted;
            }
        }
    }
    const bool ready=LmvEvidence::Status(LmvEvidence::Site::MochiPrepareModel, LmvEvidence::ResultDomain::Lmxxf,
        [&] { return api->prepareModel(session,&info); },
        [&](int32_t raw) noexcept {
            using LmvEvidence::Outcome;
            if(raw==LMXXF_NR_OK)return Outcome::Returned;
            if(raw!=LMXXF_NR_UNAVAILABLE || !api->table.GetLastError)return Outcome::Failed;
            // The pinned runtime sets its calling thread's error on every UNAVAILABLE exit.
            // Read it before RefreshRuntimeStatus. A missing terminator is not evidence.
            std::array<char,256> buffer;
            buffer.fill(char(0x7f));
            try {
                if(api->table.GetLastError(buffer.data(),buffer.size())!=LMXXF_NR_OK)return Outcome::Failed;
            } catch(...) { return Outcome::Failed; }
            const std::string_view bytes(buffer.data(),buffer.size());
            const auto end=bytes.find('\0');
            if(end==std::string_view::npos)return Outcome::Failed;
            const auto reason=bytes.substr(0,end);
            if(reason=="building the network (the first time takes about half a minute)" ||
               reason=="another asynchronous network build still owns the build slot" ||
               reason=="Fast fallback: waiting for the requested network/stage resources" ||
               reason=="Live NR: requested model is still building; previous model cannot accept the switch"){
                if(confirmedPending)*confirmedPending=true;
                return Outcome::Deferred;
            }
            return Outcome::Failed;
        }, LmvEvidence::Model(info.flags,info.passes))==LMXXF_NR_OK;
    RefreshRuntimeStatus();return ready?Result::Ready:Result::Failed;
}

ID3D12Resource* LmxxfBackend::FinishRecord(ID3D12GraphicsCommandList* recordCmd, void* jobHandle, void* privateOutput, GameRecording* game)
{
    if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiInputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordInputs(session, jobHandle, recordCmd); }, LmvEvidence::Object(jobHandle)) != LMXXF_NR_OK)
    {
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, jobHandle); }, LmvEvidence::Object(jobHandle));
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        SetStatus("lmxxf: RecordInputs failed");
        return nullptr;
    }
    if (game) {
        if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiOutputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordOutputs(session, jobHandle, game->outputs); }, LmvEvidence::Object(jobHandle)) != LMXXF_NR_OK ||
            FAILED(recordCmd->Close()) || FAILED(game->outputs->Close())) {
            LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, jobHandle); }, LmvEvidence::Object(jobHandle));
            InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
            SetStatus("mochizuki: owned game input/output recording failed");
            return nullptr;
        }
    }
    auto* logicalCmd = game ? game->game : recordCmd;
    const HRESULT splitHr = LmxxfCut::TrySplitAtEvaluate(logicalCmd);
    if (FAILED(splitHr) || splitHr == S_FALSE)
    {
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, jobHandle); }, LmvEvidence::Object(jobHandle));
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        SetStatus(FAILED(splitHr) ? "lmxxf: Split failed" : "lmxxf: Split returned S_FALSE");
        return nullptr;
    }
    if (!game && LmvEvidence::ExactStatus(LmvEvidence::Site::MochiOutputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordOutputs(session, jobHandle, recordCmd); }, LmvEvidence::Object(jobHandle)) != LMXXF_NR_OK)
    {
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, jobHandle); }, LmvEvidence::Object(jobHandle));
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        SetStatus("lmxxf: RecordOutputs failed");
        return nullptr;
    }
    const auto evidence=LmvEvidence::Current();
    LmxxfCut::SetPendingEnqueue(session, jobHandle, api->table.EnqueueHip, api->table.GetLastError, logicalCmd, queue,
                                game ? std::move(game->submit) : std::function<void(ID3D12CommandQueue*)>{},evidence);
    LmxxfCut::ArmBetweenSlot();
    {
        std::lock_guard lock(jobMutex);
        pendingJobInfo.evidence = evidence;
        pendingJobInfo.job = jobHandle;
        pendingJobInfo.cmd = logicalCmd;
        pendingList.store(logicalCmd, std::memory_order_release);
    }
    SetStatus("lmxxf: Record ok (pending EnqueueHip)");
    return reinterpret_cast<ID3D12Resource*>(privateOutput);
}

// Own lists (NR without upscaling): the producer list gets the inputs now, the consumer list the outputs later
// (RecordConsumer), and SubmitOwnLists runs the network between them on the queue.
ID3D12Resource* LmxxfBackend::RecordProducer(ID3D12GraphicsCommandList* producer, void* jobHandle, void* privateOutput)
{
    if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiInputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordInputs(session, jobHandle, producer); }, LmvEvidence::Object(jobHandle)) != LMXXF_NR_OK)
    {
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, jobHandle); }, LmvEvidence::Object(jobHandle));
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        SetStatus("lmxxf: RecordInputs failed");
        return nullptr;
    }
    std::lock_guard lock(jobMutex);
    pendingJobInfo.evidence = LmvEvidence::Current();
    pendingJobInfo.job = jobHandle;
    pendingJobInfo.cmd = producer;
    SetStatus("lmxxf: running");
    return reinterpret_cast<ID3D12Resource*>(privateOutput);
}

bool LmxxfBackend::RecordConsumer(ID3D12GraphicsCommandList* consumer)
{
    std::lock_guard lock(jobMutex);
    LmvEvidence::Context jobEvidence(pendingJobInfo.evidence);
    if (!pendingJobInfo.job)
        return false;
    if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiOutputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordOutputs(session, pendingJobInfo.job, consumer); }, LmvEvidence::Object(pendingJobInfo.job)) == LMXXF_NR_OK)
    {
        pendingJobInfo.cmd = consumer;
        if(capture)capture->Attempt([&]{capture->Outputs(consumer);});
        return true;
    }
    LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job));
    InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
    pendingJobInfo = {};
    SetStatus("lmxxf: RecordOutputs failed");
    if(capture)capture->Fail("NR çıktı kaydı başarısız; karşılaştırma kaydı iptal edildi.");
    return false;
}

bool LmxxfBackend::SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                                BeforeOwnConsumer beforeConsumer,void* consumerContext,
                                const FinishOwnConsumer& finishConsumer,OwnSubmission* outcome,
                                ID3D12Fence* producerFence,std::uint64_t producerValue)
{
    if(outcome)*outcome={};
    const auto lock = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrSubmitLock,
        [&] { return std::lock_guard(jobMutex); });
    LmvEvidence::Context jobEvidence(pendingJobInfo.job?pendingJobInfo.evidence:LmvEvidence::Correlation{});
    if (!q || !producer || !consumer ||
        (pendingJobInfo.job && (!session || !api || !api->table.EnqueueHip || !api->table.Retire)))
    {
        // Nothing has reached a queue: cancel the unsubmitted job instead of
        // leaving it pending forever or trying to retire GPU work that never ran.
        if (pendingJobInfo.job && session && api && api->table.CancelUnsubmitted)
            LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job));
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        if(capture)capture->Fail("NR gönderimi başarısız; karşılaştırma kaydı iptal edildi.");
        SetStatus("lmxxf: own-list submission has invalid queue, lists or pending session");
        return false;
    }
    if (pendingJobInfo.job) TrackIdleQueue(q);
    bool enqueueAccepted = false;
    // Retire must run even when recording/closing the deferred consumer throws
    // after the producer or Vulkan work has escaped. Runtime Retire preserves its
    // own queue completion obligations; the host quarantines its affected lists.
    const auto retire = [&] {
        if (pendingJobInfo.job) Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrRetire,
            [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiRetire, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.Retire(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job)); });
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
    };
    try {
        if (guides) guides->Submitting(1, &producer);
        Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::QueueExecute,
            [&] { LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{q->ExecuteCommandLists(1, &producer);}); });
        const bool signaled=producerFence && producerValue && producerValue!=UINT64_MAX &&
            SUCCEEDED(Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::GuideSignal,
                [&] { return LmvEvidence::Signal(LmvEvidence::Site::MochiProducerSignal,q,producerFence,producerValue); }));
        if(outcome)outcome->producerSignaled=signaled;
        if (guides) guides->Submitted(q, 1, &producer);
        if(outcome)outcome->producerExecuted=true;
        if (pendingJobInfo.job)
        {
            enqueueAccepted = Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::NrEnqueue,
                [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiEnqueue, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.EnqueueHip(session, pendingJobInfo.job, q); }, LmvEvidence::Object(pendingJobInfo.job)); }) == LMXXF_NR_OK;
            if (!enqueueAccepted)
            {
                InvalidateFastInfo(MOCHIZUKI_NR_FAST_RECORD_FAILED);
                char err[256] {};
                if (api->table.GetLastError) api->table.GetLastError(err, sizeof err);
                SetStatus((std::string("lmxxf: EnqueueHip failed: ") + err).c_str());
            }
        }
        MochizukiNrInfo proof{};proof.struct_size=sizeof proof;
        const bool observed=enqueueAccepted&&api&&api->getFeatures&&
            (api->getFeatures()&MOCHIZUKI_NR_FEATURE_OBSERVED_WORK)&&api->getInfo&&session&&
            Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::NrInfo,
                [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::MochiGetInfo, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->getInfo(session,&proof); }); })==LMXXF_NR_OK&&proof.struct_size>=MOCHIZUKI_NR_INFO_COLOUR_BYTES&&
            !proof.building&&!proof.failed;
        if(enqueueAccepted&&!observed)SetStatus("mochizuki: observed model work unsupported/unknown; original frame retained");
        const bool acceptedWork=finishConsumer ? Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrFinishConsumer,
            Lemmylevni::Diagnostics::HostProgress::CoreGuideDetail::ConsumerFinalize,
            [&] { return finishConsumer(observed?&proof:nullptr); }) :
            observed&&proof.fast_real_passes>0;
        if(beforeConsumer)beforeConsumer(consumerContext,consumer,observed?&proof:nullptr);
        Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrConsumerExecute,
            [&] { LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{q->ExecuteCommandLists(1, &consumer);}); });
        if(outcome)outcome->consumerExecuted=true;
        if(capture && capture->Active())capture->Attempt([&]{
            // Submitted signals its output-copy fence even when acceptance is
            // false. Never turn a legacy planned counter into capture evidence.
            capture->Submitted(q,proof,observed&&acceptedWork);
        });
    } catch (...) {
        idleUntracked = true;
        if(capture)capture->Fail("NR tüketici kaydı başarısız; uçuş halindeki kaynaklar korunuyor.");
        retire();
        throw;
    }
    retire();
    return enqueueAccepted;
}

namespace
{
float HalfToFloat(uint16_t h)
{
    const uint32_t sign = uint32_t(h >> 15) << 31, exp = (h >> 10) & 31, man = h & 1023;
    uint32_t bits;
    if (exp == 0)
        return (sign ? -1.f : 1.f) * std::ldexp(float(man), -24);
    if (exp == 31)
        bits = sign | 0x7F800000u | (man << 13);
    else
        bits = sign | ((exp + 112) << 23) | (man << 13);
    float f;
    std::memcpy(&f, &bits, sizeof f);
    return f;
}

// A typeless exposure as its float format (Dying Light: The Beast's is R32_TYPELESS); any other as it is.
DXGI_FORMAT ExposureFloat(DXGI_FORMAT f)
{
    switch (f)
    {
    case DXGI_FORMAT_R32_TYPELESS:
        return DXGI_FORMAT_R32_FLOAT;
    case DXGI_FORMAT_R32G32_TYPELESS:
        return DXGI_FORMAT_R32G32_FLOAT;
    case DXGI_FORMAT_R32G32B32A32_TYPELESS:
        return DXGI_FORMAT_R32G32B32A32_FLOAT;
    case DXGI_FORMAT_R16_TYPELESS:
        return DXGI_FORMAT_R16_FLOAT;
    case DXGI_FORMAT_R16G16B16A16_TYPELESS:
        return DXGI_FORMAT_R16G16B16A16_FLOAT;
    default:
        return f;
    }
}

bool ExposureFormat(DXGI_FORMAT f)
{
    return f == DXGI_FORMAT_R32_FLOAT || f == DXGI_FORMAT_R32G32_FLOAT || f == DXGI_FORMAT_R32G32B32A32_FLOAT ||
           f == DXGI_FORMAT_R16_FLOAT || f == DXGI_FORMAT_R16G16B16A16_FLOAT;
}

// The first channel of a texel in one of those formats, or NaN for any other.
float ExposureTexel(const uint8_t* p, DXGI_FORMAT format)
{
    switch (format)
    {
    case DXGI_FORMAT_R32_FLOAT:
    case DXGI_FORMAT_R32G32_FLOAT:
    case DXGI_FORMAT_R32G32B32A32_FLOAT:
    {
        float f;
        std::memcpy(&f, p, sizeof f);
        return f;
    }
    case DXGI_FORMAT_R16_FLOAT:
    case DXGI_FORMAT_R16G16B16A16_FLOAT:
    {
        uint16_t h;
        std::memcpy(&h, p, sizeof h);
        return HalfToFloat(h);
    }
    default:
        return NAN;
    }
}
} // namespace

// The game's exposure as mochizuki takes it: what the frame's linear colour is multiplied by to be shown, the texel
// read kExposureSlots - 1 frames late, which an auto exposure that eases over many frames does not notice. It is the
// RenoDX stage's feed (MochizukiRenoFeedMode decides whether the stage takes it). 0 when the game hands no usable
// texture or the ring is not full yet.
float LmxxfBackend::GameExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame)
{
    Api& a = *api;
    if (!frame.exposure)
    {
        a.exposureFrames = 0;
        return 0.f;
    }
    const D3D12_RESOURCE_DESC ed = frame.exposure->GetDesc();
    const DXGI_FORMAT format = ExposureFloat(ed.Format);
    if (ed.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || ed.SampleDesc.Count != 1 || !ExposureFormat(format))
    {
        a.exposureFrames = 0;
        return 0.f;
    }
    if (!a.exposureRing)
    {
        ID3D12Device* dev = nullptr;
        if (FAILED(cmd->GetDevice(IID_PPV_ARGS(&dev))) || !dev)
            return 0.f;
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = Api::kExposureSlots * Api::kExposureSlotBytes;
        rd.Height = rd.DepthOrArraySize = rd.MipLevels = 1;
        rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        const HRESULT hr = dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COPY_DEST,
                                                        nullptr, IID_PPV_ARGS(&a.exposureRing));
        dev->Release();
        void* mapped = nullptr;
        if (FAILED(hr) || FAILED(a.exposureRing->Map(0, nullptr, &mapped)))
        {
            if (a.exposureRing)
                a.exposureRing->Release();
            a.exposureRing = nullptr;
            return 0.f;
        }
        a.exposureMapped = static_cast<const uint8_t*>(mapped);
    }
    const uint32_t slot = uint32_t(a.exposureFrames % Api::kExposureSlots);
    D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
    src.pResource = frame.exposure;
    src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    dst.pResource = a.exposureRing;
    dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    dst.PlacedFootprint.Offset = slot * Api::kExposureSlotBytes;
    dst.PlacedFootprint.Footprint = { format, 1, 1, 1, D3D12_TEXTURE_DATA_PITCH_ALIGNMENT };
    const D3D12_BOX box { 0, 0, 0, 1, 1, 1 };
    const bool move = frame.exposureState != D3D12_RESOURCE_STATE_COPY_SOURCE;
    D3D12_RESOURCE_BARRIER b {};
    b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    b.Transition.pResource = frame.exposure;
    b.Transition.Subresource = 0;
    b.Transition.StateBefore = frame.exposureState;
    b.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
    if (move)
        cmd->ResourceBarrier(1, &b);
    cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
    if (move)
    {
        std::swap(b.Transition.StateBefore, b.Transition.StateAfter);
        cmd->ResourceBarrier(1, &b);
    }
    const float pre = std::isfinite(frame.preExposure) && frame.preExposure > 0 ? frame.preExposure : 1.f;
    const float scale = std::isfinite(frame.exposureScale) && frame.exposureScale > 0 ? frame.exposureScale : 1.f;
    a.exposureFormat[slot] = format;
    a.exposureScale[slot] = scale / pre;
    if (++a.exposureFrames < Api::kExposureSlots)
        return 0.f;
    // The oldest slot: the one the next frame writes.
    const uint32_t old = uint32_t(a.exposureFrames % Api::kExposureSlots);
    const float e =
        ExposureTexel(a.exposureMapped + old * Api::kExposureSlotBytes, a.exposureFormat[old]) * a.exposureScale[old];
    return std::isfinite(e) && e > 0.f ? e : 0.f;
}

ID3D12Resource* LmxxfBackend::Record(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame,
                                     const AmdPreSr::Settings& settings)
{ return RecordImpl(cmd, frame, settings, nullptr); }

ID3D12Resource* LmxxfBackend::RecordGame(ID3D12GraphicsCommandList* game, ID3D12GraphicsCommandList* producer,
    ID3D12GraphicsCommandList* outputs, const AmdPreSr::Frame& frame, const AmdPreSr::Settings& settings,
    std::function<void(ID3D12CommandQueue*)> submit)
{
    GameRecording recording{game, outputs, std::move(submit)};
    return RecordImpl(producer, frame, settings, &recording);
}

bool LmxxfBackend::SubmitGameLists(ID3D12CommandList* game, ID3D12CommandQueue* q,
    ID3D12CommandList* producer, ID3D12CommandList* outputs, bool allow,
    const std::function<bool(const MochizukiNrInfo*)>& finish)
{
    // The bridge already owns frameMutex. Keep the session reserved through
    // proof/effects recording; Submitted retires only after game continuation.
    std::lock_guard lock(jobMutex);
    LmvEvidence::Context jobEvidence(pendingJobInfo.evidence);
    if (pendingJobInfo.cmd != game || !pendingJobInfo.job || !session || !api) return false;
    auto raw = DlssNr::Submission::g_rawExecuteCommandLists;
    if (!allow || !q || !producer || !outputs || !raw) {
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.CancelUnsubmitted(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job));
        pendingJobInfo = {};pendingList.store(nullptr, std::memory_order_release);
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_CANCELLED);
        return false;
    }
    MochizukiNrInfo proof{};proof.struct_size=sizeof proof;
    TrackIdleQueue(q);
    return AmdPreSr::PreSrSubmission::Execute(
        [&]{pendingJobInfo.producerSubmitted=true;
            if (guides) guides->Submitting(1,&game);
            LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{raw(q,1,&producer);});
            if (guides) guides->Submitted(q,1,&game);},
        [&]() -> const MochizukiNrInfo* {
            LmxxfCut::Pending().enqueueCalls.fetch_add(1,std::memory_order_relaxed);
            const bool accepted=LmvEvidence::ExactStatus(LmvEvidence::Site::MochiEnqueue, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.EnqueueHip(session,pendingJobInfo.job,q); }, LmvEvidence::Object(pendingJobInfo.job))==LMXXF_NR_OK;
            const bool observed=accepted && api->getFeatures &&
                (api->getFeatures() & MOCHIZUKI_NR_FEATURE_OBSERVED_WORK) && api->getInfo &&
                LmvEvidence::ExactStatus(LmvEvidence::Site::MochiGetInfo, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->getInfo(session,&proof); })==LMXXF_NR_OK && proof.struct_size>=MOCHIZUKI_NR_INFO_COLOUR_BYTES &&
                !proof.building && !proof.failed;
            return observed ? &proof : nullptr;
        },
        [&]{LmvEvidence::Execute(LmvEvidence::Site::MochiExecute,q,[&]{raw(q,1,&outputs);});},
        [&](const MochizukiNrInfo* current){return finish && finish(current);});
}

ID3D12Resource* LmxxfBackend::RecordImpl(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame,
                                     const AmdPreSr::Settings& settings, GameRecording* game)
{
    LmvEvidence::Context recordEvidence(LmvEvidence::Owner(LmvEvidence::LocalFrame(frame.identity,LmvEvidence::Current()),frame.nrEpoch));
    MochizukiCompatibilityLease routeAdmission;
    if(!Lmxxf() && !routeAdmission)return nullptr;
    const auto recordLock = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrRecordLock,
        [&] { return std::lock_guard(recordMutex); });
    firstPass = nullptr;
    if (!ownLists && !game) idleUntracked = true; // diagnostic/direct game lists may be replayed
    if (exiting.load(std::memory_order_acquire) || idleLeased || idleQuarantined)
        return nullptr;
    // A queue change seen by Submitted is acted on here, where no other Record can be inside the session.
    ID3D12CommandQueue* newQueue = nullptr;
    {
        std::lock_guard lock(jobMutex);
        if (migrateTo && !pendingJobInfo.job)
        {
            newQueue = migrateTo;
            migrateTo = nullptr;
        }
    }
    if (newQueue)
        MigrateQueue(newQueue);
    if (historyResetPending.exchange(false, std::memory_order_acq_rel))
        ResetHistoryNow();
    bool previousPending = false;
    bool sameList = false;
    ID3D12CommandList* pendingCmd = nullptr;
    {
        std::lock_guard lock(jobMutex);
        previousPending = pendingJobInfo.job != nullptr;
        pendingCmd = pendingJobInfo.cmd;
        sameList = previousPending && pendingCmd == (game ? game->game : cmd);
    }
    if (sameList)
    {
        // A second Evaluate on the list that already carries this frame's job (DlssNrPreUpscale, DualFeature).
        // The frame keeps its NR, so neither the frame id nor the history moves.
        return nullptr;
    }
    // Every other decline before PrepareFrame is a frame without NR. frameId does not advance for it, so the history
    // is reset instead: the next frame would otherwise pass the runtime's continuity test and blend history two
    // frames old with one frame of motion.
    const auto declineFrame = [this](const char* why) -> ID3D12Resource*
    {
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_HOST_BYPASS);
        if (session && api->table.ResetHistory)
            api->table.ResetHistory(session);
        SetStatus(why);
        return nullptr;
    };
    if (!cmd || !frame.colour)
        return declineFrame("lmxxf: Record missing cmd/colour");
    if (frame.afterUpscale)
        return declineFrame("lmxxf: runs before Super Resolution only; set ApplyAfterRR=false (NO NR)");
    if (previousPending)
    {
        // The previous Evaluate already returned its output to SR. Cancelling its
        // job here would leave that recorded continuation consuming invalid data.
        // It clears when its list is executed (Submitted), or Reset or released unexecuted (ListRecycled).
        // A second Evaluate of that same frame on another list (NBA 2K27, ~5 ms later) keeps the history: the next
        // frame follows the pending one. Same colour, extent and jitter, and, when the game hands no jitter, well
        // inside one frame interval; anything else may be a new frame and resets as before.
        const LastFrame& lf = lastFrame;
        const bool jittered = frame.jitterX != 0.f || frame.jitterY != 0.f;
        const ULONGLONG elapsed = GetTickCount64() - lf.tick;
        const bool sameFrame = !frame.reset && frame.colour == lf.colour && frame.width == lf.width &&
                               frame.height == lf.height && frame.jitterX == lf.jitterX &&
                               frame.jitterY == lf.jitterY && (jittered || (lf.interval && elapsed * 2 < lf.interval));
        if (sameFrame)
        {
            if (!repeatLogged)
            {
                repeatLogged = true;
                LOG_INFO("lmxxf: second Evaluate of the pending frame on cmd {:X} (pending cmd {:X}, {} ms later); "
                         "declined, history kept (logged once)",
                         (size_t) cmd, (size_t) pendingCmd, elapsed);
            }
            SetStatus("lmxxf: previous frame not submitted (original Color; NO NR)");
            return nullptr;
        }
        return declineFrame("lmxxf: previous frame not submitted (original Color; NO NR)");
    }
    // Crucially before EnsureSession: controls do not load the runtime, prepare HIP,
    // or submit HIP. split-original only cuts the game list for boundary validation.
    if (diagnostic != LmxxfProbe::Mode::Off)
        return RecordDiagnostic(cmd, frame);
    // Never substitute Color from an earlier Evaluate to work around an unsubmitted producer.
    // With its own lists (UseOwnLists) the host submits the two halves itself: no game list to split.
    DlssNr::Submission::ILogicalCommandList* logical = nullptr;
    if (!ownLists && (FAILED((game ? game->game : cmd)->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                                 reinterpret_cast<void**>(&logical))) ||
                      !logical))
    {
        if (!boundaryLogged)
        {
            boundaryLogged = true;
            // Whose list it is: the module its methods come from (the driver's for a native list).
            HMODULE owner = nullptr;
            char name[MAX_PATH] {};
            if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                                   *reinterpret_cast<LPCSTR*>(cmd), &owner))
                GetModuleFileNameA(owner, name, MAX_PATH);
            LOG_WARN("lmxxf: Evaluate on cmd {:X}, which is no proxy (methods from {}), likely made before the "
                     "swapchain by a module not taken for the game's; frames on it get no NR (logged once)",
                     (size_t) cmd, name);
        }
        return declineFrame("lmxxf: same-frame boundary unavailable (original Color; NO NR)");
    }
    const bool ineligible = logical && logical->IsSplitIneligible();
    char status[160] {};
    if (ineligible)
    {
        const char* reason = logical->SplitRejectionReason();
        std::snprintf(status, sizeof(status), "%s: split ineligible: %s (NO NR)", Lmxxf() ? "lmxxf" : "mochizuki",
                      reason ? reason : "unknown");
    }
    if (logical)
        logical->Release();
    if (ineligible)
    {
        static std::atomic<uint32_t> s_ineligibleCount { 0 };
        const uint32_t c = s_ineligibleCount.fetch_add(1, std::memory_order_relaxed) + 1;
        if (c <= 10 || (c <= 100 && (c % 20 == 0)) || (c <= 1000 && (c % 100 == 0)) || (c % 1000 == 0))
        {
            LOG_WARN("{} (frame #{})", status, c);
        }
        return declineFrame(status);
    }
    if (!EnsureSession())
    {
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_SESSION_NOT_READY);
        return nullptr;
    }
    RefreshRuntimeStatus();
    // The old DLL polls its own cached INI; appended controls cannot override it.
    // Reject before controls, exposure, frame preparation or list ownership changes.
    if (!Lmxxf() && !(api->features & MOCHIZUKI_NR_FEATURE_FAST_SINGLE) &&
        MochizukiFastHost::Unsupported(LemmylevniControls::Read().fast, api->features))
        return declineFrame("Nöral ayrıntı bu çalışma zamanında desteklenmiyor; çalışma zamanını güncelleyin veya eski Fast yöntemini seçin. Özgün kare korunuyor.");
    float capturedExposure = 1.0f;
    if (!Lmxxf())
    {
        SendControls();
        if (api->setExposure)
            api->setExposure(session, capturedExposure = GameExposure(cmd, frame));
    }

    D3D12_RESOURCE_DESC desc = frame.colour->GetDesc();
    LmxxfNrFrameInfo fi {};
    fi.struct_size = FrameInfoSize();
    // Only frames that reach PrepareFrame count, so a duplicate Evaluate cannot break the history's continuity.
    fi.frame_id = ++frameId;
    {
        const ULONGLONG now = GetTickCount64();
        lastFrame = { frame.colour,
                      frame.width,
                      frame.height,
                      frame.jitterX,
                      frame.jitterY,
                      now,
                      lastFrame.tick ? now - lastFrame.tick : 0 };
    }
    fi.command_list = cmd;
    fi.color_width = frame.width ? frame.width : static_cast<uint32_t>(desc.Width);
    fi.color_height = frame.height ? frame.height : static_cast<uint32_t>(desc.Height);
    fi.color = frame.colour;
    fi.color_state = static_cast<uint32_t>(frame.colourState);
    fi.flags = LMXXF_NR_FRAME_FLAG_STRENGTH | LMXXF_NR_FRAME_FLAG_DEBUG_VIEW;
    if (Lmxxf())
    {
        fi.transfer_strength = std::clamp(Config::Instance()->DlssNrTransferStrength.value_or_default(), 0.0f, 2.0f);
        fi.color_strength = std::clamp(Config::Instance()->DlssNrColourStrength.value_or_default(), 0.0f, 2.0f);
        fi.debug_view = Config::Instance()->DlssNrDebugView.value_or_default();
        fi.model_scale = settings.modelScale;
        fi.passes = settings.passes;
        fi.flags |= LMXXF_NR_FRAME_FLAG_STYLE;
        fi.style = std::min(Config::Instance()->LmxxfStyle.value_or_default(), 2u);
        if (Config::Instance()->LmxxfVitReuse.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_VIT_REUSE;
        if (Config::Instance()->LmxxfCompact1080.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_COMPACT_1080;
        if (Config::Instance()->LmxxfOriginalModel.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL;
        if (Config::Instance()->LmxxfPassEstimate.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_PASS3_ESTIMATE;
        if (Config::Instance()->LmxxfSkinProtect.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_SKIN_PROTECT;
        if (Config::Instance()->LmxxfAutoExposure.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_AUTO_WHITE;
    }
    else
    {
        // mochizuki's own keys; its network has no debug view, so debug_view stays 0. The RenoDX stage composes with
        // its own strengths and scale: these fields keep the runtime's defaults.
        const MochizukiFrameSettings mz = MochizukiFrame(*Config::Instance());
        fi.transfer_strength = fi.color_strength = fi.model_scale = 1.0f;
        fi.passes = mz.passes;
        fi.flags |= mz.flags;
    }
    // mochizuki has a switch of its own. An INI without MochizukiTemporal keeps what LmxxfTemporal gave it before.
    const bool temporalOn = (!Lmxxf() && Config::Instance()->MochizukiTemporal.has_value())
                                ? Config::Instance()->MochizukiTemporal.value()
                                : Config::Instance()->LmxxfTemporal.value_or_default();
    const bool temporal = temporalOn && frame.motion;
    // Interleaved consumes depth only with current temporal motion. The Frame is
    // local to this Evaluate; never cache a previous frame's resource as fallback.
    const bool interleavedDepth = !Lmxxf() && temporal && LemmylevniControls::Read().interleaved >= 2;
    ID3D12Resource* motion = frame.motion;
    D3D12_RESOURCE_STATES motionState = frame.motionState;
    ID3D12Resource* depth = nullptr;
    D3D12_RESOURCE_STATES depthState = frame.depthState;
    if (interleavedDepth && frame.depth)
    {
        const auto dd = frame.depth->GetDesc();
        // The ABI has no independent depth subrect or resampling contract.
        // Reject a render-grid depth accompanying display-grid colour, including
        // a foveated grid, rather than presenting it as full-resolution depth.
        if ((!frame.guideWidth || frame.guideWidth == fi.color_width) &&
            (!frame.guideHeight || frame.guideHeight == fi.color_height) &&
            dd.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && dd.SampleDesc.Count == 1 &&
            dd.DepthOrArraySize == 1 && dd.Width >= fi.color_width && dd.Height >= fi.color_height &&
            (!settings.rawGuidesForActivation ||
                (!(dd.Flags & D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL) && MochizukiGuides::RuntimeTakesDepth(dd.Format))))
            depth = frame.depth;
    }
    if (temporal && !Lmxxf() && !settings.rawGuidesForActivation)
    {
        const bool jitterOn = Config::Instance()->MochizukiJitterHistory.value_or_default();
        const bool shift = jitterOn && !frame.afterUpscale && frame.motionScaleX != 0.f &&
                           frame.motionScaleY != 0.f && frame.width && frame.height;
        float offsetX = 0.f, offsetY = 0.f;
        if (shift && haveJitter)
        {
            const float mw = float(frame.motionWidth ? frame.motionWidth : frame.width);
            const float mh = float(frame.motionHeight ? frame.motionHeight : frame.height);
            offsetX = (lastJitterX - frame.jitterX) * (mw / float(frame.width)) / frame.motionScaleX;
            offsetY = (lastJitterY - frame.jitterY) * (mh / float(frame.height)) / frame.motionScaleY;
        }
        lastJitterX = frame.jitterX;
        lastJitterY = frame.jitterY;
        haveJitter = true;
        try
        {
            {
                // Submitted/ListRecycled inspect this pointer under jobMutex.
                std::lock_guard lock(jobMutex);
                if (!guides)
                    guides = std::make_unique<MochizukiGuides>(device);
            }
            AmdPreSr::Frame in = frame;
            in.depth = depth;
            const MochizukiGuides::Out g = guides->Prepare(cmd, in, shift, offsetX, offsetY,
                                                         game ? game->game : cmd, ownLists || game);
            motion = g.motion;
            motionState = g.motionState;
            depth = g.depth;
            depthState = g.depthState;
        }
        catch (const std::exception& e)
        {
            // A rejected conversion must never hand an unsupported packed depth
            // to the runtime or revive an earlier converted output.
            depth = nullptr;
            static bool logged = false;
            if (!std::exchange(logged, true))
                LOG_WARN("mochizuki: guide conversion unavailable: {}", e.what());
        }
    }
    if (temporal)
    {
        fi.flags |= LMXXF_NR_FRAME_FLAG_TEMPORAL;
        fi.motion = motion;
        fi.motion_state = static_cast<uint32_t>(motionState);
        fi.motion_width = frame.motionWidth;
        fi.motion_height = frame.motionHeight;
        fi.motion_scale_x = frame.motionScaleX;
        fi.motion_scale_y = frame.motionScaleY;
        fi.smooth_threshold =
            std::clamp(Config::Instance()->LmxxfSmoothThreshold.value_or_default(), 0.f, 255.f) / 255.f;
        fi.smooth_strength = std::clamp(Config::Instance()->LmxxfSmoothStrength.value_or_default(), 0.f, 1.f);
        if (Lmxxf() && Config::Instance()->LmxxfSmoothResidual.value_or_default())
            fi.flags |= LMXXF_NR_FRAME_FLAG_SMOOTH_RESIDUAL;
    }
    if (depth)
    {
        fi.depth = depth;
        fi.depth_state = static_cast<uint32_t>(depthState);
        fi.depth_inverted = frame.depthInverted ? 1u : 0u;
    }

    // Reset is a frame contract, even when temporal motion is currently absent.
    // The runtime retains it for its next eligible temporal job.
    fi.reset = frame.reset ? 1u : 0u;

    if(ownLists && !Lmxxf() && api->controlsSentValid){
        if(!capture && Lemmylevni::NrCapture::Requested.load()){
            try{capture=new Lemmylevni::NrCapture::Dx12();}catch(...){Lemmylevni::NrCapture::Requested=false;Lemmylevni::NrCapture::Busy=false;}
        }
        if(capture)capture->Attempt([&]{if(capture->BeforeFrame(device,directory,directory/runtimeFile,api->createFlags))fi.reset=1;});
    }

    // Person protection's first pass. A runtime from before it refuses the flag; the frame then goes again without.
    const bool wantFirst = settings.firstPass && fi.passes > 1 && !firstPassRefused;
    if (wantFirst)
        fi.flags |= LMXXF_NR_FRAME_FLAG_FIRST_PASS;
    LmxxfNrJob job {};
    job.struct_size = wantFirst ? uint32_t(sizeof(job)) : uint32_t(offsetof(LmxxfNrJob, first_pass_output));
    const auto prepareFrame=[&]{
        return LmvEvidence::Status(LmvEvidence::Site::MochiPrepareFrame,LmvEvidence::ResultDomain::Lmxxf,
            [&]{return api->table.PrepareFrame(session,&fi,&job);},[&](auto rc){
                if(rc==LMXXF_NR_OK)return LmvEvidence::Outcome::Returned;
                if(rc==LMXXF_NR_UNAVAILABLE && !Lmxxf())return LmvEvidence::Outcome::Deferred;
                return LmvEvidence::Outcome::Failed;
            },LmvEvidence::Model(fi.flags,fi.passes));
    };
    int32_t frameRc = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::NrPrepare,
        [&] { return prepareFrame(); });
    if (wantFirst && frameRc == LMXXF_NR_INVALID_ARGUMENT)
    {
        firstPassRefused = true;
        LOG_WARN("{}: the runtime gives no first pass (older than this OptiScaler); person protection stays off with "
                 "more than one pass",
                 Lmxxf() ? "lmxxf" : "mochizuki");
        fi.flags &= ~LMXXF_NR_FRAME_FLAG_FIRST_PASS;
        job = {};
        job.struct_size = uint32_t(offsetof(LmxxfNrJob, first_pass_output));
        frameRc = Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::NrPrepare,
            [&] { return prepareFrame(); });
    }
    if (frameRc == LMXXF_NR_UNAVAILABLE && !Lmxxf())
    {
        runtimeStatusTick = 0;
        RefreshRuntimeStatus(); // publish this refused/building frame, not last frame's admission
        // Building its network, or declining this frame; the reason goes to the menu, the details to its own log.
        char err[256] {};
        api->table.GetLastError(err, sizeof err);
        if (Lemmylevni::MochizukiMemoryStatus::IsWarning(err))
            SetStatus(err);
        else
            SetStatus((std::string("lmxxf: ") + err).c_str());
        return nullptr;
    }
    if(frameRc==LMXXF_NR_OK){
        const unsigned receipt=(job.handle?1u:0u)|(job.private_output?2u:0u);
        LmvEvidence::Milestone(LmvEvidence::Site::MochiPrepareReceipt,receipt==3?LmvEvidence::EventKind::Prepared:LmvEvidence::EventKind::Failure,
            LmvEvidence::Value(receipt),receipt==3?LmvEvidence::Outcome::Returned:LmvEvidence::Outcome::Failed);
    }
    if (frameRc != LMXXF_NR_OK || !job.handle || !job.private_output)
    {
        InvalidateFastInfo(MOCHIZUKI_NR_FAST_RECORD_FAILED);
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        const auto enqueue = LmxxfCut::LastEnqueueDiagnostic();
        static unsigned prepareFrameFailLogs = 0;
        static unsigned prepareFrameRebuilds = 0;
        static constexpr GUID kStreamlineRiid = {
            0xADEC44E2, 0x61F0, 0x45C3, { 0xAD, 0x9F, 0x1B, 0x37, 0x37, 0x92, 0x84, 0xFF }
        };
        IUnknown* sessId = nullptr;
        if (queue)
            queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&sessId));
        IUnknown* sessSl = nullptr;
        if (queue)
            queue->QueryInterface(kStreamlineRiid, reinterpret_cast<void**>(&sessSl));

        IUnknown* execId = nullptr;
        if (enqueue.queue)
            enqueue.queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&execId));
        IUnknown* execSl = nullptr;
        if (enqueue.queue)
            enqueue.queue->QueryInterface(kStreamlineRiid, reinterpret_cast<void**>(&execSl));

        if (prepareFrameFailLogs < 3 || (prepareFrameFailLogs % 30) == 0)
            LOG_ERROR("lmxxf: PrepareFrame rc={} handle={} out={} err={} lastEnqueueRc={:X} lastEnqueueErr={} "
                      "sessQ={:p}(t={},id={:p},sl={:p}) execQ={:p}(t={},id={:p},sl={:p}) {}x{} (fail#{})",
                      frameRc, job.handle != nullptr, job.private_output != nullptr, err, enqueue.rc,
                      enqueue.error.data(), reinterpret_cast<void*>(queue),
                      queue ? static_cast<int>(queue->GetDesc().Type) : -1, reinterpret_cast<void*>(sessId),
                      reinterpret_cast<void*>(sessSl), reinterpret_cast<void*>(enqueue.queue),
                      enqueue.queue ? static_cast<int>(enqueue.queue->GetDesc().Type) : -1,
                      reinterpret_cast<void*>(execId), reinterpret_cast<void*>(execSl), fi.color_width, fi.color_height,
                      prepareFrameFailLogs + 1);

        if (sessId)
            sessId->Release();
        if (sessSl)
            sessSl->Release();
        if (execId)
            execId->Release();
        if (execSl)
            execSl->Release();
        ++prepareFrameFailLogs;
        // Menu/resize: runtime drains/rebuilds codec on rebind/geometry; if still failing,
        // drop host session so the next Record EnsureSession starts clean.
        const bool rebindish = (err[0] && (std::strstr(err, "rebind") || std::strstr(err, "geometry")));
        if (rebindish && (prepareFrameFailLogs <= 2 || (prepareFrameFailLogs % 4) == 0))
        {
            LOG_WARN("lmxxf: PrepareFrame fail -> host session rebuild #{}", ++prepareFrameRebuilds);
            if (session && api && api->table.Destroy)
                api->table.Destroy(session);
            session = nullptr;
            sessionReady = false;
            ClearRuntimeStatus();
            SetStatus("lmxxf: session rebuild after PrepareFrame fail");
        }
        else
        {
            SetStatus("lmxxf: PrepareFrame failed");
        }
        return nullptr;
    }
    {
        // Logged again whenever temporal history or the Style is switched, so its state (or why it failed) reaches
        // the log. A new Style rebuilds the network.
        static int loggedTemporal = -1, loggedStyle = -1;
        const int style = (fi.flags & LMXXF_NR_FRAME_FLAG_STYLE) ? int(fi.style) : -1;
        if ((loggedTemporal != int(temporal) || loggedStyle != style) && api->table.GetStatus)
        {
            char st[256] {};
            api->table.GetStatus(session, st, sizeof st);
            LOG_INFO("lmxxf: after PrepareFrame HIP/net geometry status={} style={}", st, style);
            loggedTemporal = int(temporal);
            loggedStyle = style;
        }
    }

    if (ownLists){
        if(capture)capture->Attempt([&]{capture->Inputs(cmd,fi,api->controlsSent,capturedExposure,static_cast<ID3D12Resource*>(job.private_output));});
        auto output=RecordProducer(cmd, job.handle, job.private_output);
        if(!output && capture)capture->Fail("NR girdi kaydı başarısız; karşılaştırma kaydı iptal edildi.");
        return output;
    }
    ID3D12Resource* result = FinishRecord(cmd, job.handle, job.private_output, game);
    if (result && wantFirst)
        firstPass = static_cast<ID3D12Resource*>(job.first_pass_output);
    static uint64_t recordEvalCount = 0;
    const auto rEval = ++recordEvalCount;
    auto& p = LmxxfCut::Pending();
    const auto lastRc = static_cast<unsigned>(p.lastEnqueueRc.load(std::memory_order_relaxed));
    const auto submitFails = DlssNr::Submission::g_submissionFailures.load(std::memory_order_relaxed);

    if (rEval <= 5)
    {
        LOG_INFO("lmxxf nr: eval={} output={} betweenHits={} enqueueCalls={} skippedHits={} lastEnqueueRc={:X} "
                 "transfer={:.2f} color={:.2f} debugView={} scale={:.2f} producerSubmitted={} continuationSubmitted={} "
                 "submitFailures={}",
                 rEval, static_cast<void*>(result), p.betweenHits.load(std::memory_order_relaxed),
                 p.enqueueCalls.load(std::memory_order_relaxed), p.skippedHits.load(std::memory_order_relaxed), lastRc,
                 fi.transfer_strength, fi.color_strength, fi.debug_view, fi.model_scale,
                 DlssNr::Submission::g_splitSubmissions.load(std::memory_order_relaxed),
                 DlssNr::Submission::g_continuationSubmissions.load(std::memory_order_relaxed), submitFails);
    }
    else if ((lastRc != 0 && lastRc != static_cast<unsigned>(LmxxfCut::kEnqueueSkipped) &&
              lastRc != static_cast<unsigned>(LmxxfCut::kEnqueueQueueMismatch)) ||
             submitFails > 0)
    {
        static uint64_t warnCount = 0;
        if (++warnCount <= 5 || (warnCount % 120 == 0))
        {
            LOG_WARN("lmxxf nr anomaly: eval={} lastEnqueueRc={:X} submitFailures={} skippedHits={}", rEval, lastRc,
                     submitFails, p.skippedHits.load(std::memory_order_relaxed));
        }
    }
    else if (rEval % 120 == 0)
    {
        LOG_DEBUG("lmxxf nr: eval={} output={} betweenHits={} enqueueCalls={} skippedHits={} lastEnqueueRc={:X} "
                  "transfer={:.2f} color={:.2f} debugView={} scale={:.2f} producerSubmitted={} "
                  "continuationSubmitted={} submitFailures={}",
                  rEval, static_cast<void*>(result), p.betweenHits.load(std::memory_order_relaxed),
                  p.enqueueCalls.load(std::memory_order_relaxed), p.skippedHits.load(std::memory_order_relaxed), lastRc,
                  fi.transfer_strength, fi.color_strength, fi.debug_view, fi.model_scale,
                  DlssNr::Submission::g_splitSubmissions.load(std::memory_order_relaxed),
                  DlssNr::Submission::g_continuationSubmissions.load(std::memory_order_relaxed), submitFails);
    }
    return result;
}

ID3D12Resource* LmxxfBackend::RecordDiagnostic(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame)
{
    const auto seq = ++evaluateSequence_;
    const auto id = ++probeEvaluateId;
    const bool sampled = id <= 3 || id % 120 == 0;
    const auto d = frame.colour->GetDesc();
    const UINT w = frame.width ? frame.width : static_cast<UINT>(d.Width);
    const UINT h = frame.height ? frame.height : d.Height;
    ID3D12Resource* output = nullptr;
    const char* reason = "original_no_nr";
    LmxxfProbe::Evidence ev {};
    ev.evaluateId = id;
    ev.list = cmd;
    ev.sampled = sampled;
    ev.mode = diagnostic;

    if (diagnostic == LmxxfProbe::Mode::CodecPassthrough)
    {
        DlssNr::Submission::ILogicalCommandList* logical = nullptr;
        const bool isProxy = SUCCEEDED(cmd->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                                           reinterpret_cast<void**>(&logical))) &&
                             logical;
        if (!isProxy)
        {
            reason = "boundary_not_proxy";
            ++boundaryRejects;
            SetStatus("lmxxf diagnostic: codec-passthrough REJECTED (not proxy; original Color)");
        }
        else
        {
            ++boundaryProxyHits;
            if (logical->IsSplitIneligible())
            {
                reason = logical->SplitRejectionReason();
                ++boundaryRejects;
                char state[256] {};
                snprintf(state, sizeof state, "lmxxf diagnostic: codec-passthrough REJECTED (%s; original Color)",
                         reason);
                SetStatus(state);
            }
            else if (!EnsureSession())
            {
                reason = "ensure_session_failed";
                ++boundaryRejects;
                SetStatus("lmxxf diagnostic: codec-passthrough REJECTED (session failed; original Color)");
            }
            else
            {
                D3D12_RESOURCE_DESC desc = frame.colour->GetDesc();
                LmxxfNrFrameInfo fi {};
                fi.struct_size = FrameInfoSize();
                fi.frame_id = ++frameId; // Record leaves the increment to whichever path calls PrepareFrame.
                fi.command_list = cmd;
                fi.color_width = frame.width ? frame.width : static_cast<uint32_t>(desc.Width);
                fi.color_height = frame.height ? frame.height : static_cast<uint32_t>(desc.Height);
                fi.color = frame.colour;
                fi.color_state = static_cast<uint32_t>(frame.colourState);
                fi.flags = LMXXF_NR_FRAME_FLAG_STRENGTH | LMXXF_NR_FRAME_FLAG_DEBUG_VIEW |
                           LMXXF_NR_FRAME_FLAG_CODEC_PASSTHROUGH;
                if (Lmxxf())
                {
                    fi.transfer_strength =
                        std::clamp(Config::Instance()->DlssNrTransferStrength.value_or_default(), 0.0f, 2.0f);
                    fi.color_strength =
                        std::clamp(Config::Instance()->DlssNrColourStrength.value_or_default(), 0.0f, 2.0f);
                    fi.debug_view = Config::Instance()->DlssNrDebugView.value_or_default();
                    // The same Style as the frames around it: another would rebuild the network.
                    fi.flags |= LMXXF_NR_FRAME_FLAG_STYLE;
                    fi.style = std::min(Config::Instance()->LmxxfStyle.value_or_default(), 2u);
                    if (Config::Instance()->LmxxfCompact1080.value_or_default())
                        fi.flags |= LMXXF_NR_FRAME_FLAG_COMPACT_1080;
                    if (Config::Instance()->LmxxfOriginalModel.value_or_default())
                        fi.flags |= LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL;
                }
                else
                {
                    fi.transfer_strength = fi.color_strength = 1.0f;
                    fi.flags |= MochizukiFrame(*Config::Instance()).flags; // the same network as the frames around it
                }
                fi.model_scale = 1.0f;

                LmxxfNrJob job {};
                job.struct_size = uint32_t(offsetof(LmxxfNrJob, first_pass_output));
                const int32_t frameRc=LmvEvidence::ExactStatus(LmvEvidence::Site::MochiPrepareFrame,
                    LmvEvidence::ResultDomain::Lmxxf,LMXXF_NR_OK,[&]{return api->table.PrepareFrame(session,&fi,&job);},
                    LmvEvidence::Model(fi.flags,fi.passes));
                if (frameRc != LMXXF_NR_OK || !job.handle || !job.private_output)
                {
                    char err[256] {};
                    if (api->table.GetLastError)
                        api->table.GetLastError(err, sizeof err);
                    static uint64_t diagPrepareFails = 0;
                    if (++diagPrepareFails <= 5 || (diagPrepareFails % 300 == 0))
                    {
                        LOG_ERROR("lmxxf diagnostic: codec-passthrough PrepareFrame rc={} handle={} out={} err='{}' "
                                  "{}x{} (fail#{})",
                                  frameRc, job.handle != nullptr, job.private_output != nullptr, err, fi.color_width,
                                  fi.color_height, diagPrepareFails);
                    }
                    reason = "prepare_frame_failed";
                    ++boundaryRejects;
                    SetStatus((std::string("lmxxf diagnostic: codec-passthrough PrepareFrame failed: ") + err).c_str());
                }
                else if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiInputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordInputs(session, job.handle, cmd); }, LmvEvidence::Object(job.handle)) != LMXXF_NR_OK)
                {
                    char err[256] {};
                    if (api->table.GetLastError)
                        api->table.GetLastError(err, sizeof err);
                    LOG_ERROR("lmxxf diagnostic: codec-passthrough RecordInputs failed: {}", err);
                    reason = "record_inputs_failed";
                    ++boundaryRejects;
                    SetStatus("lmxxf diagnostic: codec-passthrough RecordInputs failed");
                }
                else
                {
                    const HRESULT cutHr = logical->SplitSegments();
                    if (cutHr != S_OK)
                    {
                        char err[256] {};
                        if (api->table.GetLastError)
                            api->table.GetLastError(err, sizeof err);
                        LOG_ERROR("lmxxf diagnostic: codec-passthrough Split failed: hr={:X} err='{}'",
                                  static_cast<unsigned>(cutHr), err);
                        reason = "boundary_split_failed";
                        ++boundaryRejects;
                        SetStatus("lmxxf diagnostic: codec-passthrough Split failed");
                    }
                    else
                    {
                        ++boundaryCuts;
                        if (LmvEvidence::ExactStatus(LmvEvidence::Site::MochiOutputs, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.RecordOutputs(session, job.handle, cmd); }, LmvEvidence::Object(job.handle)) != LMXXF_NR_OK)
                        {
                            char err[256] {};
                            if (api->table.GetLastError)
                                api->table.GetLastError(err, sizeof err);
                            LOG_ERROR("lmxxf diagnostic: codec-passthrough RecordOutputs failed: {}", err);
                            reason = "record_outputs_failed";
                            ++boundaryRejects;
                            SetStatus("lmxxf diagnostic: codec-passthrough RecordOutputs failed");
                        }
                        else
                        {
                            output = reinterpret_cast<ID3D12Resource*>(job.private_output);
                            reason = "codec_passthrough_recorded";
                            SetStatus("lmxxf diagnostic: codec-passthrough (NO HIP; encode->decode passthrough)");
                        }
                    }
                }
            }
        }
        if (logical)
            logical->Release();
        if (sampled)
            LOG_INFO("lmxxf boundary: eval={} proxy={} reason={} proxyHits={} cutsRecorded={} rejected={} output={} "
                     "unsplitSubmitted={} producerSubmitted={} continuationSubmitted={} submitFailures={}",
                     id, isProxy, reason, boundaryProxyHits, boundaryCuts, boundaryRejects, static_cast<void*>(output),
                     DlssNr::Submission::g_unsplitProxySubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_splitSubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_continuationSubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_submissionFailures.load(std::memory_order_relaxed));
    }
    else if (LmxxfProbe::NeedsOpenListProxy(diagnostic))
    {
        DlssNr::Submission::ILogicalCommandList* logical = nullptr;
        HRESULT cutHr = S_FALSE;
        const bool isProxy = SUCCEEDED(cmd->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                                           reinterpret_cast<void**>(&logical))) &&
                             logical;
        if (!isProxy)
            reason = "boundary_not_proxy";
        else
        {
            ++boundaryProxyHits;
            if (diagnostic == LmxxfProbe::Mode::ProxyOriginal)
                reason = "proxy_original_no_nr";
            else if (logical->IsSplitIneligible())
                reason = logical->SplitRejectionReason();
            else
            {
                cutHr = logical->SplitSegments();
                if (cutHr == S_OK)
                {
                    ++boundaryCuts;
                    reason = "split_original_recorded_no_nr";
                }
                else
                    reason = "boundary_split_failed";
            }
        }
        if (logical)
            logical->Release();
        if (!isProxy || (diagnostic == LmxxfProbe::Mode::SplitOriginal && cutHr != S_OK))
            ++boundaryRejects;
        char state[256] {};
        snprintf(state, sizeof state, "lmxxf diagnostic: %s (original Color; NO NR)", reason);
        SetStatus(state);
        if (sampled)
            LOG_INFO("lmxxf boundary: eval={} proxy={} cutHr={:X} proxyHits={} cutsRecorded={} rejected={} "
                     "unsplitSubmitted={} producerSubmitted={} continuationSubmitted={} submitFailures={} (counts are "
                     "NOT GPU completion)",
                     id, isProxy, static_cast<unsigned>(cutHr), boundaryProxyHits, boundaryCuts, boundaryRejects,
                     DlssNr::Submission::g_unsplitProxySubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_splitSubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_continuationSubmissions.load(std::memory_order_relaxed),
                     DlssNr::Submission::g_submissionFailures.load(std::memory_order_relaxed));
    }
    else if (diagnostic == LmxxfProbe::Mode::CopyCurrent)
    {
        output = colorProbe.Record(device, cmd, frame.colour, frame.colourState, w, h);
        reason = colorProbe.Reason();
        SetStatus(output ? "lmxxf diagnostic: copy-current (NO NR; recorded, not GPU-complete)"
                         : "lmxxf diagnostic: copy-current REJECTED (original Color; see log)");
    }
    else if (diagnostic == LmxxfProbe::Mode::StagingCurrent || diagnostic == LmxxfProbe::Mode::StagingPrevious)
    {
        auto r = stagingProbe.Record(diagnostic, device, cmd, frame.colour, frame.colourState, w, h, seq);
        output = r.output;
        reason = r.reason;
        ev.epoch = r.epoch;
        ev.sourceSequence = r.sourceSequence;
        ev.age = r.age;
        ev.priming = r.priming;
        const char* modeName =
            (diagnostic == LmxxfProbe::Mode::StagingCurrent) ? "staging-current" : "staging-previous";
        if (r.priming)
        {
            char buf[256];
            snprintf(buf, sizeof buf, "lmxxf diagnostic: %s PRIMING (no previous; original Color)", modeName);
            SetStatus(buf);
        }
        else if (output)
        {
            char buf[256];
            snprintf(buf, sizeof buf, "lmxxf diagnostic: %s (NO NR; age=%u src=%llu)", modeName, r.age,
                     static_cast<unsigned long long>(r.sourceSequence));
            SetStatus(buf);
        }
        else
        {
            char buf[256];
            snprintf(buf, sizeof buf, "lmxxf diagnostic: %s REJECTED (%s)", modeName, reason);
            SetStatus(buf);
        }
    }
    else if (diagnostic == LmxxfProbe::Mode::Original)
        SetStatus("lmxxf diagnostic: original (NO NR, no replacement)");
    else
    {
        reason = "invalid_diagnostic_option";
        SetStatus("lmxxf diagnostic: INVALID option (original Color; no HIP)");
    }

    ev.expectedColor = output ? output : frame.colour;
    ev.copied = output != nullptr;
    LmxxfProbe::CurrentEvidence() = ev;

    if (sampled)
    {
        const auto st = stagingProbe.GetStats();
        LOG_INFO("lmxxf probe: eval={} seq={} list={} color={} output={} mv={} depth={} valid={}x{} allocation={}x{} "
                 "format={} colorState={} preExposure={} exposureScale={} reset={} reason={} mode={} epoch={} age={} "
                 "srcSeq={} priming={} window={} best={} pins={} bytes={} (CPU record only)",
                 id, seq, static_cast<void*>(cmd), static_cast<void*>(frame.colour), static_cast<void*>(output),
                 static_cast<void*>(frame.motion), static_cast<void*>(frame.depth), w, h, d.Width, d.Height,
                 static_cast<unsigned>(d.Format), static_cast<unsigned>(frame.colourState), frame.preExposure,
                 frame.exposureScale, frame.reset, reason, static_cast<int>(diagnostic), ev.epoch, ev.age,
                 ev.sourceSequence, ev.priming, st.currentWindowLength, st.bestWindowLength,
                 stagingProbe.CaptureCount() + stagingProbe.OutputCount() + colorProbe.EntryCount(),
                 stagingProbe.AllocatedBytes() + colorProbe.AllocatedBytes());
    }
    return output;
}

// lmxxf HIP sits in ExecuteExpanded's between-slot on the game proxy itself, so isolation
// is unnecessary: AmdBridge::ExecuteBatch always calls ExecuteExpanded when ExpandEnabled().
int LmxxfBackend::PendingListIndex(UINT, ID3D12CommandList* const*) const { return -1; }

void LmxxfBackend::Submitting(ID3D12CommandQueue* q, UINT count, ID3D12CommandList* const* lists)
{
    std::lock_guard lock(jobMutex);
    if (pendingJobInfo.job && lists && std::find(lists,lists+count,pendingJobInfo.cmd) != lists+count)
        TrackIdleQueue(q);
    if (guides) guides->Submitting(count, lists);
}

// The bridge's settle gate (AmdBridge Run): every change that restarts its wait. A game that never settles shows here
// what keeps changing; the first 30, then every 100th.
void LmxxfBackend::TraceBoundary(const std::string& reason)
{
    static std::atomic<uint32_t> count { 0 };
    const uint32_t n = count.fetch_add(1, std::memory_order_relaxed) + 1;
    if (n <= 30 || n % 100 == 0)
        LOG_INFO("{}: {} (#{})", Lmxxf() ? "lmxxf" : "mochizuki", reason, n);
}

void LmxxfBackend::Submitted(ID3D12CommandQueue* q, UINT count, ID3D12CommandList* const* lists)
{
    if (exiting.load(std::memory_order_acquire))
        return;
    int32_t retireRc = LMXXF_NR_OK;
    char retireErr[256] {};
    ID3D12CommandQueue* sessionQueue = nullptr;
    bool migrate = false;
    bool keptQueue = false;
    {
        // Retire, releasing the pending job and the queue decision are one step: the next Record cannot prepare a
        // job on this session until the runtime has retired this one.
        std::lock_guard lock(jobMutex);
        if (guides) guides->Submitted(q, count, lists);
        bool containsCmd = false;
        if (lists)
        {
            for (UINT i = 0; i < count; ++i)
            {
                if (pendingJobInfo.cmd && lists[i] == pendingJobInfo.cmd)
                {
                    containsCmd = true;
                    break;
                }
            }
        }
        if (containsCmd)
        {
            LmvEvidence::Context jobEvidence(pendingJobInfo.evidence);
            LmvEvidence::Milestone(LmvEvidence::Site::MochiGameSubmitted,LmvEvidence::EventKind::Submitted,LmvEvidence::Object(q));
            if (session && pendingJobInfo.job && api && api->table.Retire)
            {
                retireRc = LmvEvidence::ExactStatus(LmvEvidence::Site::MochiRetire, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return api->table.Retire(session, pendingJobInfo.job); }, LmvEvidence::Object(pendingJobInfo.job));
                if (retireRc != LMXXF_NR_OK && api->table.GetLastError)
                    api->table.GetLastError(retireErr, sizeof retireErr);
            }
            pendingJobInfo = {};
            pendingList.store(nullptr, std::memory_order_release);
            sessionQueue = queue;
            if (q && !SameObject(q, queue))
            {
                if (api && api->anyQueue)
                    keptQueue = true;
                else
                {
                    // Draining and destroying here would pull the session from under a Record on the render
                    // thread; Record migrates it before its next use instead.
                    q->AddRef();
                    if (migrateTo)
                        migrateTo->Release();
                    migrateTo = q;
                    migrate = true;
                }
            }
        }
        // Other UE/FG lists may submit before the list containing this Evaluate.
        // Only that list can retire the pending HIP slot.
        LmxxfCut::ClearPendingEnqueueIfSubmitted(count, lists);
    }
    if (retireRc != LMXXF_NR_OK)
        LOG_ERROR("lmxxf: Retire rc={} err={} submitQ={:p} sessQ={:p}", retireRc, retireErr, reinterpret_cast<void*>(q),
                  reinterpret_cast<void*>(sessionQueue));
    if (migrate)
        LOG_WARN("lmxxf: queue transition detected (current={:p}, actual={:p}); the next Record drains both and "
                 "migrates the session",
                 reinterpret_cast<void*>(sessionQueue), reinterpret_cast<void*>(q));
    if (keptQueue)
    {
        static std::atomic<bool> logged { false };
        if (!logged.exchange(true, std::memory_order_relaxed))
            LOG_INFO("mochizuki: list executed on queue {:p}, not the session's {:p}; the runtime follows any queue, "
                     "so the session stays",
                     reinterpret_cast<void*>(q), reinterpret_cast<void*>(sessionQueue));
    }
}

// Any thread, from inside a proxy's Reset or final Release (the proxy is deleted only after this returns).
void LmxxfBackend::OnListRecycled(ID3D12CommandList* list)
{
    if (auto* backend = g_recycleTarget.load(std::memory_order_acquire))
        backend->ListRecycled(list);
}

// The game Reset or released the list carrying the pending job without executing it: the job's input and output
// copies went with that recording, and Submitted will never retire it. Without this every later Record would decline
// as "previous frame not submitted" until that list pointer is executed again, which a released list never is. Only
// this event proves the list dead; one that is merely late still holds copies into the session's buffers, so nothing
// ages a job out. Submitted runs inside the game's Execute, before the game can Reset the list, so this never races
// a real submit.
void LmxxfBackend::ListRecycled(ID3D12CommandList* list)
{
    {
        std::lock_guard lock(jobMutex);
        if (guides) guides->Recycled(list);
    }
    if (!list || pendingList.load(std::memory_order_acquire) != list)
        return;
    void* job = nullptr;
    LmvEvidence::Correlation recycledKey{};
    void* jobSession = nullptr;
    int32_t (*cancel)(void*, void*) = nullptr;
    int32_t (*resetHistory)(void*) = nullptr;
    {
        std::lock_guard lock(jobMutex);
        if (exiting.load(std::memory_order_acquire) || !pendingJobInfo.job || pendingJobInfo.cmd != list)
            return;
        // Reset may race the interval after LogicalList releases its lock and
        // before the ordered batch retirement callback. Already submitted owned
        // work remains reserved; Submitted retires it after the continuation.
        if (pendingJobInfo.producerSubmitted) return;
        // The job stays pending until the runtime has cancelled it: Record keeps declining, so it can neither
        // prepare the next job on this session nor rebuild or migrate the session meanwhile. The session and the
        // table were set before the job was, and stay while it is pending.
        job = pendingJobInfo.job;
        pendingJobInfo.cmd = nullptr;
        pendingList.store(nullptr, std::memory_order_release);
        cancelling = true;
        recycledKey=pendingJobInfo.evidence;
        jobSession = session;
        cancel = api->table.CancelUnsubmitted;
        resetHistory = api->table.ResetHistory;
    }
    LmvEvidence::Context recycleEvidence(recycledKey);
    if (jobSession && cancel)
        LmvEvidence::ExactStatus(LmvEvidence::Site::MochiCancel, LmvEvidence::ResultDomain::Lmxxf, LMXXF_NR_OK,
                [&] { return cancel(jobSession, job); }, LmvEvidence::Object(job));
    LmxxfCut::ClearPendingEnqueueIf(list, job);
    // The cancelled frame took a frame id, so the next frame would otherwise pass as continuous with it.
    if (jobSession && resetHistory)
        resetHistory(jobSession);
    // Set while the job is still pending, so the next Record's status replaces this one and not the reverse.
    SetStatus("lmxxf: frame's command list reset or released without being executed; its NR job was cancelled");
    {
        std::lock_guard lock(jobMutex);
        if (pendingJobInfo.job == job && !pendingJobInfo.cmd)
            pendingJobInfo = {};
        cancelling = false;
    }
    static std::atomic<uint32_t> s_cancelCount { 0 };
    const uint32_t c = s_cancelCount.fetch_add(1, std::memory_order_relaxed) + 1;
    if (c <= 10 || (c <= 100 && (c % 20 == 0)) || (c <= 1000 && (c % 100 == 0)) || (c % 1000 == 0))
    {
        LOG_WARN("lmxxf: command list {:p} was reset or released without being executed; its NR job was cancelled "
                 "and the history reset (event #{})",
                 reinterpret_cast<void*>(list), c);
    }
}

// Stops OnListRecycled reaching this backend. It does not wait for a call already running.
void LmxxfBackend::UnregisterListRecycled()
{
    LmxxfBackend* self = this;
    if (!g_recycleTarget.compare_exchange_strong(self, nullptr, std::memory_order_acq_rel))
        return;
    auto listener = &LmxxfBackend::OnListRecycled;
    DlssNr::Submission::Hooks::g_onListRecycled.compare_exchange_strong(listener, nullptr, std::memory_order_acq_rel);
}

// Render thread, under recordMutex, with no job pending, so nothing else is inside the session. Takes over the
// reference migrateTo held on q.
void LmxxfBackend::MigrateQueue(ID3D12CommandQueue* q)
{
    idleUntracked = true; // migration can abandon an undrained previous session
    LmxxfCut::ClearPendingEnqueue();
    // 1. Drain the actual queue q that executed the last producer and continuation:
    const bool actualDrained = DrainQueue(device, q);

    // 2. Drain the old session queue:
    const bool sessionDrained =
        !session || ((api && api->table.Drain) ? (api->table.Drain(session) == LMXXF_NR_OK) : false);

    if (actualDrained && sessionDrained)
    {
        if (session && api && api->table.Destroy)
            api->table.Destroy(session);
        LOG_INFO("lmxxf: session cleanly destroyed after verified dual queue drain; queue updated to {:p}",
                 reinterpret_cast<void*>(q));
    }
    else
    {
        // CRITICAL SAFETY: If either queue failed to drain, GPU may still be referencing
        // old session resources. We MUST NOT call Destroy(session) to avoid GPU Use-After-Free.
        LOG_ERROR("lmxxf: GPU drain failed during queue transition (actualDrained={}, sessionDrained={}); "
                  "abandoning old session without Destroy to prevent GPU UAF",
                  actualDrained, sessionDrained);
    }
    session = nullptr;
    sessionReady = false;
    ClearRuntimeStatus();
    ID3D12CommandQueue* previous = nullptr;
    {
        std::lock_guard lock(jobMutex);
        previous = queue;
        queue = q;
    }
    if (previous)
        previous->Release();
    DlssNr::AmdBridge::UpdateConfirmedRenderQueue(q);
    SetStatus(actualDrained && sessionDrained
                  ? "lmxxf: session migrated to new render queue"
                  : "lmxxf: queue migration completed with abandoned undrained session (GPU safety fallback)");
}

bool LmxxfBackend::Shutdown()
{
    if(preparingModel.load())return false;
    auto* registration = idleNode;
    StopIdle();
    if (idleQuarantined) return false; // retain the session, its module and tracked queue references
    firstPass = nullptr;
    haveJitter = false;
    lastFrame = {};
    const bool capturing = capture && capture->Active();
    if(capturing)capture->Fail("NR oturumu kayıt bitmeden kapandı; eksik kayıt kullanılamaz.");
    if (!ownLists) LmxxfCut::DisarmBetweenSlot();
    if (session && !Lmxxf()) {
        // Normal shutdown is quiescent by contract. A delayed recorded game
        // list or a partially submitted host queue still has GPU ownership.
        // The process-exit hook does not enter this teardown.
        std::array<void*,8> queues{};
        for (unsigned i=0;i<idleQueueCount;++i) queues[i]=idleQueues[i];
        const bool canProve = api && api->releaseIdle && !idleUntracked && !exiting && !capturing &&
            !pendingJobInfo.job && !cancelling && !migrateTo;
        void* lease = std::exchange(session,nullptr);
        const auto result = canProve ? static_cast<Idle::Reason>(api->releaseIdle(lease,queues.data(),idleQueueCount)) :
                                       Idle::Reason::Untracked;
        if (result != Idle::Reason::None) {
            RetainIdle(registration,lease);
            ClearRuntimeStatus();
            return false;
        }
    }
    ClearIdleQueues();
    {
        std::lock_guard lock(jobMutex);
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
        if (migrateTo)
        {
            migrateTo->Release();
            migrateTo = nullptr;
        }
    }
    if (session && api && api->table.Destroy)
    {
        api->table.Destroy(session);
        session = nullptr;
    }
    sessionReady = false;
    ClearRuntimeStatus();
    if (runtimeDll)
    {
        FreeLibrary(reinterpret_cast<HMODULE>(runtimeDll));
        runtimeDll = nullptr;
    }
    if (api)
    {
        api->table = {};
        api->releaseIdle = nullptr;
        api->prepareModel = nullptr;
        api->getFeatures = nullptr;
        api->setControls = nullptr;
        api->getInfo = nullptr;
        api->getControlDefaults = nullptr;
        api->setExposure = nullptr;
        api->anyQueue = false;
        api->controlsSentValid = false;
        if (api->exposureRing)
        {
            api->exposureRing->Release();
            api->exposureRing = nullptr;
            api->exposureMapped = nullptr;
        }
        api->exposureFrames = 0;
    }
    if (Lmxxf()) SetStatus("lmxxf: shutdown");
    return true;
}

// The exit hook runs while the render and submit threads may still be inside the runtime. mochizuki is left to the
// OS: Destroy would wait out a network build (up to a minute) and free what those threads use, and FreeLibrary
// would unmap the code they run. lmxxf is destroyed only if its recording and submission locks come free within
// 2 s and no job is being cancelled. Neither DLL is unloaded.
void LmxxfBackend::OnProcessExit()
{
    UnregisterListRecycled();
    LmxxfCut::DisarmBetweenSlot();
    {
        std::lock_guard lock(jobMutex);
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
        exiting.store(true, std::memory_order_release);
    }
    if (!Lmxxf())
    {
        SetStatus("lmxxf: process exit (session left to the OS)");
        return;
    }
    const ULONGLONG deadline = GetTickCount64() + 2000;
    const auto acquire = [deadline](auto& lock)
    {
        while (!lock.try_lock())
        {
            if (GetTickCount64() >= deadline)
                return false;
            Sleep(1);
        }
        return true;
    };
    std::unique_lock recordLock(recordMutex, std::defer_lock);
    std::unique_lock executeLock(DlssNr::Submission::Hooks::g_executeMu, std::defer_lock);
    if (!acquire(recordLock) || !acquire(executeLock))
    {
        LOG_WARN("lmxxf: process exit while the runtime is in use; session left to the OS");
        return;
    }
    {
        // ListRecycled starts no cancel once exiting is set; one already started may still be inside the session.
        std::lock_guard lock(jobMutex);
        if (cancelling)
        {
            LOG_WARN("lmxxf: process exit while a job is being cancelled; session left to the OS");
            return;
        }
    }
    if (session && api && api->table.Destroy)
        api->table.Destroy(session);
    session = nullptr;
    sessionReady = false;
    ClearRuntimeStatus();
    SetStatus("lmxxf: shutdown");
}

void LmxxfBackend::InvalidateHistory()
{
    if (exiting.load(std::memory_order_acquire))
        return;
    // The menu calls this too and must never wait on a Record: while one runs, the next Record resets instead.
    std::unique_lock recordLock(recordMutex, std::try_to_lock);
    if (!recordLock.owns_lock())
    {
        historyResetPending.store(true, std::memory_order_release);
        return;
    }
    ResetHistoryNow();
}

// Caller holds recordMutex.
void LmxxfBackend::ResetHistoryNow()
{
    if (session && api && api->table.ResetHistory)
    {
        const int32_t resetRc = api->table.ResetHistory(session);
        if (resetRc != LMXXF_NR_OK)
        {
            static std::atomic<uint32_t> resetFailures { 0 };
            const uint32_t n = resetFailures.fetch_add(1, std::memory_order_relaxed) + 1;
            if (n <= 3 || n % 120 == 0)
            {
                char err[256] {};
                if (api->table.GetLastError)
                    api->table.GetLastError(err, sizeof err);
                LOG_ERROR("lmxxf: ResetHistory rc={} err={} (fail#{})", resetRc, err, n);
            }
        }
    }
    stagingProbe.InvalidateEpoch();
}

std::string LmxxfBackend::Status() const
{
    std::lock_guard lock(statusMutex);
    return status;
}

std::string LmxxfBackend::RuntimeStatus() const
{
    std::lock_guard lock(statusMutex);
    return runtimeStatus;
}

bool LmxxfBackend::GraphicsRestartNeeded(UINT) const { return false; }
} // namespace DlssNr::Backend

namespace DlssNr::Idle {
using Registration = DlssNr::Backend::IdleRegistration;
void Publish(bool enabled, bool release) {
    auto previous = Registration::policy.load();
    Policy next;
    do {
        next.word = previous;
        next.Set(enabled,release,GetTickCount64());
        if (previous == next.word) return;
    } while (!Registration::policy.compare_exchange_weak(previous,next.word));
    if (!enabled && release)
        for (auto* node=Registration::head.load();node;node=node->next) node->Arm();
    for(auto* node=Registration::head.load();node;node=node->next){
        std::unique_lock borrow(node->lifetime,std::try_to_lock);if(borrow)node->RefreshPolicy();
    }
}

bool TrySnapshot(Route route, Snapshot& out) {
    for (auto* node=Registration::head.load();node;node=node->next) {
        if (node->route != route || !node->attached) continue;
        out=node->Read();
        const Policy p{node->PolicyWord()};
        if (out.state == State::Warm || out.state == State::Grace ||
            (out.state == State::Pending && out.reason != Reason::None)) {
            if (p.Enabled()) { out.state=State::Warm; out.reason=Reason::None; }
            else if (!p.AutoRelease()) { out.state=State::OptedOut; out.reason=Reason::None; }
            else if (!node->retireRequested && !p.Due(GetTickCount64())) { out.state=State::Grace; out.reason=Reason::None; out.since=p.Since(); }
        } else if (out.state == State::Released && p.Enabled()) out.state=State::Reloading;
        return true;
    }
    return false;
}
}
