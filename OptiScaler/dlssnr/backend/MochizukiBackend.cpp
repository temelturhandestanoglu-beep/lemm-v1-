#include "pch.h"
#include "MochizukiBackend.h"
#include "../Status222.h"
#include <misc/Benchmark222.h>
#include "MochizukiQueueDrain.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_frame_reuse_policy.hpp"
#include <cstring>
#include "../submission/SubmissionTls.h"
#include "mochizuki_runtime/MochizukiNrApi.h"
#include "mochizuki_runtime/MochizukiNrControls.h"
#include "MochizukiGuides.h"
#include "Profile221.h"
#include "../amd/AmdBridge.h"
#include <State.h>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <string>

namespace DlssNr::Backend
{
struct MochizukiBackend::Api
{
    MochizukiNrApi table {};
    // mochizuki's own exports (MochizukiNrControls.h); resolved independently at startup.
    PFN_MochizukiNrGetFeatures getFeatures = nullptr;
    PFN_MochizukiNrSetControls setControls = nullptr;
    PFN_MochizukiNrGetInfo getInfo = nullptr;
    PFN_MochizukiNrGetFrameOrigin getFrameOrigin = nullptr;
    PFN_MochizukiNrGetControlDefaults getControlDefaults = nullptr;
    PFN_MochizukiNrSetExposure setExposure = nullptr;
    int32_t (*canKeep)(void*) = nullptr;
    int32_t (*retireOnQueue)(void*, void*, ID3D12CommandQueue*) = nullptr;
    int32_t (*holdGridFrame)(void*, UINT, UINT, UINT, UINT, UINT64, DXGI_FORMAT, ID3D12Resource*, UINT,
                             DXGI_FORMAT) = nullptr;
    int32_t (*holdGridTyped)(void*, UINT, UINT, UINT, UINT, UINT64, DXGI_FORMAT) = nullptr;
    int32_t (*holdPresentGrid)(void*, UINT, UINT, UINT, UINT, UINT64) = nullptr;
    PFN_MochizukiNrDestroyAtExit destroyAtExit = nullptr;
    // The render thread owns the ring. Resetting the valid mask never releases an in-flight slot.
    static constexpr uint32_t kExposureSlots = 8;
    static constexpr UINT64 kExposureSlotBytes = D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT;
    ID3D12Resource* exposureRing = nullptr;
    const uint8_t* exposureMapped = nullptr;
    DXGI_FORMAT exposureFormat[kExposureSlots] {};
    float exposureScale[kExposureSlots] {};
    std::shared_ptr<DlssNr::Submission::ReadbackTicket> exposureTickets[kExposureSlots];
    std::atomic<bool> discardExposure { false };
    uint32_t exposureWrite = 0, exposureMask = 0;
    DXGI_FORMAT captureFormat = DXGI_FORMAT_UNKNOWN;
    void CaptureExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame);
    // MOCHIZUKI_NR_FEATURE_ANY_QUEUE: the runtime follows whichever queue executes the list, so a queue change
    // needs no new session.
    bool anyQueue = false;
    bool reserve = false; // MOCHIZUKI_NR_FEATURE_RESERVE
    // The runtime's defaults, which every frame's controls start from, and what the session last took: SetControls
    // runs only when the controls change or the session is new. Render thread only.
    MochizukiNrControls controlDefaults {};
    MochizukiNrControls controlsSent {};
    bool controlsSentValid = false;
    bool dualHaloAccepted = false;
    // Present has zero camera jitter, but its optional conversion changes
    // the actual motion texture from RG16F to RG32F.
    DXGI_FORMAT presentMotion = DXGI_FORMAT_UNKNOWN;
    UINT presentWidth = 0, presentHeight = 0;
    bool lastDualHalo = false; // Last frame sent to PrepareFrame, excluding Reserve.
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

// A mochizuki setting as its runtime accepts it: NaN or infinity is the default, anything else is clamped. The
// runtime sanitises again; doing it here keeps what the log shows equal to what runs.
float MzSetting(float v, float lo, float hi, float def) { return std::isfinite(v) ? std::clamp(v, lo, hi) : def; }

// What mochizuki takes with each frame in MochizukiNrFrameInfo: the RenoDX stage's pass count (which the runtime takes
// from the stage's settings; here for person protection's first pass) and the network's flags.
struct MochizukiFrameSettings
{
    uint32_t passes;
    uint32_t flags; // MZ_NR_FRAME_FLAG_INT4, ORIGINAL_MODEL, ...
};

// steps (the bridge's Settings::modelScale), since every distinct scale or pass count rebuilds the network.
MochizukiFrameSettings MochizukiFrame(const Config& cfg)
{
    MochizukiFrameSettings s {};
    s.passes = std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,
                          cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u);
    // Keep the request, including the base family, until the builder can check the live device.
    const bool int4 = cfg.MochizukiInt4.value_or_default();
    const bool original = int4 || cfg.MochizukiOriginalModel.value_or_default();
    const bool experimental = !original && cfg.MochizukiExperimental.value_or_default();
    // Cascade detail, anti-halo and the pass 3 estimate do nothing in the RenoDX stage; they go as before.
    s.flags = (int4 ? MZ_NR_FRAME_FLAG_INT4 : 0) | (original ? MZ_NR_FRAME_FLAG_ORIGINAL_MODEL : 0) |
              (experimental ? MZ_NR_FRAME_FLAG_EXPERIMENTAL : 0) |
              (cfg.MochizukiCascadeDetail.value_or_default() ? MZ_NR_FRAME_FLAG_CASCADE_DETAIL : 0) |
              (cfg.MochizukiAntiHalo.value_or_default() ? MZ_NR_FRAME_FLAG_ANTI_HALO : 0) |
              (cfg.MochizukiPassEstimate.value_or_default() ? MZ_NR_FRAME_FLAG_PASS3_ESTIMATE : 0);
    return s;
}

// mochizuki's controls from its Mochizuki* keys, into c (the runtime's defaults, for every field not set here). The
// network always runs in the RenoDX stage: the model, pass, resolution and composition controls are its reno_* ones,
// and the native route's fields keep the runtime's defaults.
void FillMochizukiControls(const Config& cfg, MochizukiNrControls& c)
{
    c.history_strength = MzSetting(cfg.MochizukiHistoryStrength.value_or_default(), 0.f, 1.f, 1.f);
    c.apply_model = cfg.MochizukiApplyModel.value_or_default() ? 1u : 0u;
    // Dynamic resolution: 0 exact, 1 auto (the key's default, and anything the key does not name), 2 always. The
    // runtime's own default is exact, for hosts that do not ask.
    const std::string drs = cfg.MochizukiDynamicResolution.value_or_default();
    c.drs_mode = drs == "exact" ? 0u : drs == "always" ? 2u : 1u;
    c.preprocess = cfg.MochizukiPreprocess.value_or_default() ? 1u : 0u;
    c.preprocess_exposure = std::min(cfg.MochizukiPreprocessExposure.value_or_default(), 2u);
    c.preprocess_bias_ev = MzSetting(cfg.MochizukiPreprocessBias.value_or_default(), -8.f, 8.f, 0.f);
    c.preprocess_curve = std::min(cfg.MochizukiPreprocessCurve.value_or_default(), 6u);
    c.preprocess_contrast = MzSetting(cfg.MochizukiPreprocessContrast.value_or_default(), .5f, 2.f, 1.f);
    c.preprocess_saturation = MzSetting(cfg.MochizukiPreprocessSaturation.value_or_default(), .05f, 2.f, 1.f);
    // Strength 0..1: 1 holds a pixel to the first pass's range, 0 lets a quarter past it (no effect in the stage).
    c.anti_halo_margin = .25f * (1.f - MzSetting(cfg.MochizukiAntiHaloStrength.value_or_default(), 0.f, 1.f, .8f));
    c.noise_every_frame = cfg.MochizukiNoiseEveryFrame.value_or_default() ? 1u : 0u;
    c.style_grade = cfg.MochizukiStyleGrade.value_or_default() ? 1u : 0u;
    c.history_precision = cfg.MochizukiHistoryPrecision.value_or_default() == 32 ? 32u : 16u;
    c.optimized_layers = std::min(cfg.MochizukiOptimizedLayers.value_or_default(), 3u);
    c.small_optimized_layers = std::min(cfg.MochizukiSmallOptimizedLayers.value_or_default(), 3u);
    c.style_grade_accel = cfg.MochizukiStyleGradeAcceleration.value_or_default() ? 1u : 0u;
    c.preprocess_inverse = cfg.MochizukiPreprocessInverse.value_or_default() ? 1u : 0u;
    c.renodx = 1u;
    // RenoDX's NeuralUplift switch: Enable NR already turns the stage off, so it has no key of its own
    c.reno_nr_enabled = 1u;
#define MZR_F(name, def, lo, hi, group, label, member, help)                                                           \
    c.member = MzSetting(cfg.name.value_or_default(), lo, hi, def);
#define MZR_U(name, def, lo, hi, group, label, member, help)                                                           \
    c.member = std::clamp(cfg.name.value_or_default(), uint32_t(lo), uint32_t(hi));
#define MZR_B(name, def, lo, hi, group, label, member, help) c.member = cfg.name.value_or_default() ? 1u : 0u;
#define MZR_RUNTIME_FIELDS_ONLY
#include "MochizukiRenoKeys.inc"
#undef MZR_RUNTIME_FIELDS_ONLY
#undef MZR_F
#undef MZR_U
#undef MZR_B
    // Legacy numeric -1 reached the network as zero. A separate, explicit opt-in selects the
    // engine sentinel without rewriting either legacy -1 or the user's stored manual amount.
    if (cfg.MochizukiRenoSkinStructureEngineAuto.value_or_default())
        c.reno_skin_structure = -1.f;
    if (cfg.MochizukiRenoPass2SkinEngineAuto.value_or_default())
        c.reno_pass_skin_structure_0 = -1.f;
    if (cfg.MochizukiRenoPass3SkinEngineAuto.value_or_default())
        c.reno_pass_skin_structure_1 = -1.f;
    if (cfg.MochizukiRenoPass4SkinEngineAuto.value_or_default())
        c.reno_pass_skin_structure_2 = -1.f;
    // An explicit choice wins over dormant legacy preferences. The Extrapolation switch
    // retains priority on hand-edited profiles. Out-of-range variants follow the old route.
    if (c.reno_passes_mode == 1u)
    {
        const auto variant = cfg.MochizukiRenoFastVariant.value_or_default();
        if (!cfg.MochizukiRenoFastUseExtrapolation.value_or_default() && variant >= 1u && variant <= 4u)
        {
            c.reno_fast_method = variant; // API 1 Feedback, 2 Hybrid, 3 Edit strength, 4 Interleaved.
            c.reno_fast_strength = 2.f;   // Each of these has its own legacy strength / count.
            c.reno_fast_sade = 0u;
            c.reno_frame_reuse = 0u;
            if (variant == 4u)
                c.reno_fast_interleaved_preset = 1u; // Never select the shared two-slot preset.
            return;
        }
        c.reno_fast_method = 4u; // API Interleaved -> RenoDX method 0
        c.reno_fast_interleaved_passes = 2u;
        c.reno_fast_interleaved_preset = 2u;
        c.reno_fast_interleaved_depth = 1u;
        c.reno_fast_sade = 3u; // Fixed ABI code of the tested Sade renderer, including profiles without a Sade key.
        if (cfg.MochizukiRenoFastUseExtrapolation.value_or_default())
        {
            // API 0 selects RenoDX method 1. No change to the runtime ABI or saved legacy values.
            c.reno_fast_method = 0u;
            c.reno_fast_passes_0 = c.reno_fast_strength;
            c.reno_frame_reuse = 0u; // Fast choices keep the current frame cadence.
            c.reno_fast_sade = 0u;   // The display rule belongs to the two-slot pair.
        }
    }
    else
    {
        c.reno_fast_strength = 2.f;
        c.reno_fast_sade = 0u;
    }
}

// The live mochizuki session's last MochizukiNrGetInfo, for the menu (MochizukiBackend::MochizukiInfo). The product
// runs one backend, so one slot; the render thread fills it with the runtime status and clears it with the session.
struct InfoSlot
{
    std::mutex mutex;
    MochizukiNrInfo info {};
    bool valid = false;
};

InfoSlot& LastInfo()
{
    static InfoSlot slot;
    return slot;
}

// The backend MochizukiBackend::OnListRecycled routes to. The product constructs one and never destroys it.
std::atomic<MochizukiBackend*> g_recycleTarget { nullptr };

} // namespace

// mochizuki takes the FrameInfo sizes it knows, which end before the depth fields; mochizuki takes all of it.
uint32_t MochizukiBackend::FrameInfoSize() const { return uint32_t(sizeof(MochizukiNrFrameInfo)); }

void MochizukiBackend::SetStatus(const char* s)
{
    if (!s)
        return;
    {
        std::lock_guard lock(statusMutex);
        if (status == s)
            return;
        status.assign(s);
    }
    // Surface to OptiScaler.log with progressive rate-limiting on status changes.
    static std::atomic<uint32_t> s_statusLogCount { 0 };
    const uint32_t c = s_statusLogCount.fetch_add(1, std::memory_order_relaxed) + 1;
    if (c <= 10 || (c <= 100 && (c % 20 == 0)) || (c <= 1000 && (c % 100 == 0)) || (c % 1000 == 0))
    {
        LOG_INFO("mochizuki status: {} (status change #{})", s, c);
    }
}

void MochizukiBackend::RefreshRuntimeStatus()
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
    if (api->getInfo)
    {
        const auto epoch = DlssNr::Status222::monitor.Ticket();
        // Zeroed first, so a field past the struct_size the runtime fills reads 0.
        MochizukiNrInfo info {};
        info.struct_size = sizeof info;
        const bool ok = api->getInfo(session, &info) == MZ_NR_OK;
        info.last_error[sizeof info.last_error - 1] = 0;
        if (ok && info.struct_size >= offsetof(MochizukiNrInfo, pass_path) + sizeof(info.pass_path))
            DlssNr::Status222::monitor.Observe({ epoch, now, info.frames, info.optimized, info.experimental,
                info.pass_path, info.network, info.build_stage, info.building != 0, info.failed != 0,
                info.model_w, info.model_h, info.motion_refused_dxgi, info.gpu_ms_median, info.gpu_ms_p95 });
        else
            DlssNr::Status222::monitor.Observe({ epoch, 0, 0, 0, 0, 0, 0, 0, false, true });
        auto& slot = LastInfo();
        std::lock_guard lock(slot.mutex);
        slot.info = info;
        slot.valid = ok;
    }
}

void MochizukiBackend::ClearRuntimeStatus()
{
    DlssNr::Status222::monitor.Clear();
    runtimeStatusTick = 0;
    {
        auto& slot = LastInfo();
        std::lock_guard lock(slot.mutex);
        slot.valid = false;
    }
    std::lock_guard lock(statusMutex);
    runtimeStatus.clear();
}

bool MochizukiBackend::MochizukiInfo(MochizukiNrInfo& out)
{
    auto& slot = LastInfo();
    std::lock_guard lock(slot.mutex);
    if (!slot.valid)
        return false;
    out = slot.info;
    return true;
}

// Render thread, under recordMutex, with a session. The runtime applies the controls from the next PrepareFrame and
// never fails the session over them. They go only when they change or the session is new: each call sanitises them
// again, and pass overrides allocate.
bool MochizukiBackend::CanKeepNetwork(ID3D12CommandQueue* q)
{
    std::unique_lock record(recordMutex, std::try_to_lock);
    if (!record || !sessionReady || !session || !api || !api->canKeep || !api->controlsSentValid || !q ||
        !SameObject(q, queue) || exiting.load(std::memory_order_acquire))
        return false;
    std::unique_lock pending(jobMutex, std::try_to_lock);
    if (!pending || pendingJobInfo.job || cancelling || migrateTo)
        return false;
    MochizukiNrControls requested = api->controlDefaults;
    FillMochizukiControls(*Config::Instance(), requested);
    Profile221::Apply(requested, *Config::Instance());
    return std::memcmp(&requested, &api->controlsSent, sizeof requested) == 0 && api->canKeep(session) == 1;
}

bool MochizukiBackend::HoldPresentGrid(UINT oldWidth, UINT oldHeight, UINT width, UINT height, UINT64 extraBytes,
                                        DXGI_FORMAT targetColour, ID3D12Resource* outer, bool firstPass,
                                        AmdPreSr::Frame::GridSettings& snapshot)
{
    std::unique_lock record(recordMutex, std::try_to_lock);
    if (!record)
        return true;
    if (!ownLists || !sessionReady || !session || !api || exiting.load())
        return false;
    // v1 hosts can still use both old exports. Only the frame-aware export can
    // prove a live transition on the final frame. An older DLL keeps serving
    // the current grid until an ordinary resize or session restart.
    const bool cancel = oldWidth == width && oldHeight == height;
    if (!api->holdGridFrame)
    {
        if (cancel)
            return false;
        static std::atomic<bool> warned { false };
        if (!warned.exchange(true))
            LOG_WARN("NR Present: live grid deferred, runtime has no frame-aware grid API");
        return true;
    }
    if (!SendControls())
        return true;
    const auto& cfg = *Config::Instance();
    const auto mz = MochizukiFrame(cfg);
    snapshot = { mz.passes, mz.flags, cfg.MochizukiTemporal.value_or_default(),
                 cfg.MochizukiJitterHistory.value_or_default() };
    const UINT flags = snapshot.flags | (firstPass && mz.passes > 1 && !firstPassRefused
                                             ? MZ_NR_FRAME_FLAG_FIRST_PASS : 0u);
    // Both Present motion sources are RG16F. Only the existing jitter
    // correction writes RG32F, even on a frame whose jitter step is zero.
    const DXGI_FORMAT vectors = !snapshot.temporal ? DXGI_FORMAT_UNKNOWN :
                                snapshot.jitter ? DXGI_FORMAT_R32G32_FLOAT : DXGI_FORMAT_R16G16_FLOAT;
    const auto choice = api->holdGridFrame(session, oldWidth, oldHeight, width, height, extraBytes, targetColour,
                                            outer, flags, vectors);
    snapshot.pending = choice != 2;
    if (cancel)
        return choice == 1; // cancellation never needs new guide allocations
    if (choice != 0)
        return true; // building, deferred, or an unrecognised answer
    if (vectors == DXGI_FORMAT_R32G32_FLOAT)
    {
        try
        {
            if (!guides)
                guides = std::make_unique<MochizukiGuides>(device);
            guides->PrepareGridMotion(width, height);
        }
        catch (const std::exception& e)
        {
            // The old frame is still recordable. The runtime sees the old
            // dimensions and puts the unused speculative build on backoff.
            LOG_WARN("NR Present: grid deferred, motion guide unavailable: {}", e.what());
            return true;
        }
    }
    return false;
}

bool MochizukiBackend::SendControls()
{
    if (!session || !api->setControls)
        return false;
    MochizukiNrControls c = api->controlDefaults;
    FillMochizukiControls(*Config::Instance(), c);
    const bool dualHalo = Profile221::Apply(c, *Config::Instance());
    if (api->controlsSentValid && std::memcmp(&c, &api->controlsSent, sizeof c) == 0)
    {
        // A manual look can already have both gains set. The switch can change without changing the ABI bytes.
        api->dualHaloAccepted = dualHalo;
        return true;
    }
    const int32_t rc = api->setControls(session, &c);
    if (rc != MZ_NR_OK)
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
    api->dualHaloAccepted = dualHalo;
    api->controlsSentValid = true;
    // A slider moves them every frame; the log keeps the first few and then every hundredth.
    static std::atomic<uint32_t> sends { 0 };
    const uint32_t n = sends.fetch_add(1, std::memory_order_relaxed) + 1;
    static constexpr const char* names[] = { "Extrapolation", "Feedback", "Hybrid", "Edit strength", "Interleaved" };
    if (n <= 10 || n % 100 == 0)
        LOG_INFO("mochizuki: controls intensity={:.2f} style={} tone={:.2f} structure={:.2f} skin={:.2f} mask={} "
                 "guard={:.2f} history={:.2f} white={:.2f} apply={} linear={} drs={} pass2={} pass3={} "
                 "fast={} strength={:.2f} method={} mode={} (#{})",
                 c.intensity, c.style, c.local_tone, c.local_structure, c.skin_structure, c.automatic_mask, c.max_ratio,
                 c.history_strength, c.white_point, c.apply_model, c.linear_input, c.drs_mode, c.pass[0].used,
                 c.pass[1].used, c.reno_passes_mode, c.reno_fast_strength, c.reno_fast_method,
                 !c.reno_passes_mode ? "Real passes" : c.reno_fast_sade ? "Sade" : names[c.reno_fast_method], n);
    return true;
}

MochizukiBackend::MochizukiBackend(ID3D12Device* dev, ID3D12CommandQueue* q, const std::filesystem::path& dir,
                                   bool ownLists)
    : device(dev), queue(q), directory(dir), ownLists(ownLists)
{
    if (device)
        device->AddRef();
    if (queue)
        queue->AddRef();
    api = new Api();
    SetStatus("mochizuki: constructed (session not ready)");
    // A backend with its own lists never sees a game list recycled; the upscaler path's keeps the callback.
    if (ownLists)
        return;
    g_recycleTarget.store(this, std::memory_order_release);
    DlssNr::Submission::Hooks::g_onListRecycled.store(&MochizukiBackend::OnListRecycled, std::memory_order_release);
}

// Like Shutdown, only once no other thread can be inside the backend: a ListRecycled already running is not waited
// for. The upscaler path never destroys its backend; NR without upscaling destroys its own when the upscaler path
// takes NR over (AmdPresentExperimental::ReleaseForUpscaler).
MochizukiBackend::~MochizukiBackend()
{
    UnregisterListRecycled();
    Shutdown();
    delete api;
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

bool MochizukiBackend::EnsureRuntime()
{
    if (runtimeDll && api && api->table.EnqueueNetwork)
        return true;
    const auto dllPath = directory / L"MochizukiNrRuntime.dll";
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
            SetStatus(("mochizuki: " + name + " missing next to OptiScaler").c_str());
        else if (error == ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION || error == ERROR_INVALID_IMAGE_HASH ||
                 error == ERROR_ACCESS_DISABLED_BY_POLICY)
            SetStatus(("mochizuki: Windows blocked " + name + " (error " + std::to_string(error) +
                       ": Smart App Control or a code integrity policy); allow it or turn Smart App Control off")
                          .c_str());
        else
            SetStatus(("mochizuki: " + name + " did not load (error " + std::to_string(error) + ")").c_str());
        return false;
    }
    auto getApi = reinterpret_cast<int32_t (*)(uint32_t, MochizukiNrApi*)>(
        GetProcAddress(reinterpret_cast<HMODULE>(runtimeDll), "MochizukiNrGetApi"));
    if (!getApi)
    {
        SetStatus("mochizuki: MochizukiNrGetApi missing");
        return false;
    }
    api->table.struct_size = sizeof(MochizukiNrApi);
    if (getApi(MZ_NR_ABI_VERSION, &api->table) != MZ_NR_OK)
    {
        SetStatus("mochizuki: GetApi failed");
        return false;
    }
    {
        const auto dll = reinterpret_cast<HMODULE>(runtimeDll);
        api->canKeep = reinterpret_cast<decltype(api->canKeep)>(GetProcAddress(dll, "MochizukiNrCanKeep"));
        api->retireOnQueue =
            reinterpret_cast<decltype(api->retireOnQueue)>(GetProcAddress(dll, "MochizukiNrRetireOnQueue"));
        api->holdGridFrame =
            reinterpret_cast<decltype(api->holdGridFrame)>(GetProcAddress(dll, "MochizukiNrHoldGridFrame"));
        api->holdGridTyped =
            reinterpret_cast<decltype(api->holdGridTyped)>(GetProcAddress(dll, "MochizukiNrHoldGridTyped"));
        api->holdPresentGrid =
            reinterpret_cast<decltype(api->holdPresentGrid)>(GetProcAddress(dll, "MochizukiNrHoldPresentGrid"));
        api->getFeatures = reinterpret_cast<PFN_MochizukiNrGetFeatures>(GetProcAddress(dll, "MochizukiNrGetFeatures"));
        api->setControls = reinterpret_cast<PFN_MochizukiNrSetControls>(GetProcAddress(dll, "MochizukiNrSetControls"));
        api->getFrameOrigin =
            reinterpret_cast<PFN_MochizukiNrGetFrameOrigin>(GetProcAddress(dll, "MochizukiNrGetFrameOrigin"));
        api->getInfo = reinterpret_cast<PFN_MochizukiNrGetInfo>(GetProcAddress(dll, "MochizukiNrGetInfo"));
        api->setExposure = reinterpret_cast<PFN_MochizukiNrSetExposure>(GetProcAddress(dll, "MochizukiNrSetExposure"));
        api->destroyAtExit =
            reinterpret_cast<PFN_MochizukiNrDestroyAtExit>(GetProcAddress(dll, "MochizukiNrDestroyAtExit"));
        api->getControlDefaults =
            reinterpret_cast<PFN_MochizukiNrGetControlDefaults>(GetProcAddress(dll, "MochizukiNrGetControlDefaults"));
        const uint32_t features = api->getFeatures ? api->getFeatures() : 0u;
        api->anyQueue = (features & MOCHIZUKI_NR_FEATURE_ANY_QUEUE) != 0;
        api->reserve = (features & MOCHIZUKI_NR_FEATURE_RESERVE) != 0;
        // The runtime's own defaults under the fields the keys fill, so a field this host does not know stays at
        // what the runtime would use without it.
        api->controlDefaults = {};
        api->controlDefaults.struct_size = sizeof(MochizukiNrControls);
        if (api->getControlDefaults && api->getControlDefaults(&api->controlDefaults) != MZ_NR_OK)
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
bool MochizukiBackend::SessionStartFailed(const char* step, const char* err)
{
    if (std::strncmp(err, "[unsupported]", 13) == 0)
    {
        sessionUnavailable = true;
        LOG_ERROR("mochizuki: {} reports this GPU or driver unsupported; NR stays off for this process: {}", step, err);
        SetStatus((std::string("mochizuki: ") + err + " (NO NR)").c_str());
        return false;
    }
    ++sessionFailures;
    const ULONGLONG delay = std::min<ULONGLONG>(2000ull << std::min<uint32_t>(sessionFailures - 1, 5u), 60000ull);
    nextSessionRetry = GetTickCount64() + delay;
    char text[128] {};
    std::snprintf(text, sizeof text, "mochizuki: %s failed (attempt %u; retrying in %llu s)", step, sessionFailures,
                  static_cast<unsigned long long>(delay / 1000));
    SetStatus(text);
    return false;
}

bool MochizukiBackend::EnsureSession()
{
    if (sessionReady && session)
        return true;
    // Before anything else, the weights scan and the QueryInterface calls included.
    if ((sessionUnavailable || (sessionFailures && GetTickCount64() < nextSessionRetry)))
        return false;
    if (!EnsureRuntime() || !device || !queue)
        return false;
    const uint32_t attempt = sessionFailures + 1;
    const bool verbose = attempt == 1 || attempt % 10 == 0;

    const std::wstring modulesW = WidenPath(directory);
    if (verbose)
    {
        LOG_INFO("mochizuki: runtime directory={}", directory.string());

        static constexpr GUID kStreamlineRiid = {
            0xADEC44E2, 0x61F0, 0x45C3, { 0xAD, 0x9F, 0x1B, 0x37, 0x37, 0x92, 0x84, 0xFF }
        };
        IUnknown* qId = nullptr;
        if (queue)
            queue->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&qId));
        IUnknown* slQueue = nullptr;
        if (queue)
            queue->QueryInterface(kStreamlineRiid, reinterpret_cast<void**>(&slQueue));
        LOG_INFO("mochizuki: session queue={:p} (type {}) id={:p} sl={:p}", reinterpret_cast<void*>(queue),
                 queue ? static_cast<int>(queue->GetDesc().Type) : -1, reinterpret_cast<void*>(qId),
                 reinterpret_cast<void*>(slQueue));
        if (qId)
            qId->Release();
        if (slQueue)
            slQueue->Release();
    }

    MochizukiNrCreateInfo info {};
    info.struct_size = sizeof(info);
    info.device = device;
    info.queue = queue;
    info.assets_directory = modulesW.c_str();
    info.flags = MZ_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK;
    if (Config::Instance()->MochizukiAco.value_or_default())
        info.flags |= MZ_NR_CREATE_FLAG_ACO;
    // mochizuki's RX 6000 network in its INT8 form: read by the runtime (and its pipeline check's child process) when
    // it picks the RDNA2 network.
    if (Config::Instance()->MochizukiRdna2Int8.value_or_default())
        SetEnvironmentVariableA("MZ_RDNA2_INT8", "1");
    void* ctx = nullptr;
    int32_t createRc = api->table.Create(&info, &ctx);
    // A runtime from before ACO refuses the flag: it runs without it.
    if (createRc == MZ_NR_INVALID_ARGUMENT && (info.flags & MZ_NR_CREATE_FLAG_ACO))
    {
        LOG_WARN("mochizuki: this MochizukiNrRuntime.dll has no ACO; MochizukiAco is ignored");
        info.flags &= ~uint32_t(MZ_NR_CREATE_FLAG_ACO);
        createRc = api->table.Create(&info, &ctx);
    }
    if (createRc != MZ_NR_OK || !ctx)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if (std::strncmp(err, "[unsupported]", 13) != 0)
            LOG_ERROR("mochizuki: Create rc={} err={}", createRc, err);
        return SessionStartFailed("Create", err);
    }
    if (verbose && api->table.GetStatus)
    {
        char st[256] {};
        api->table.GetStatus(ctx, st, sizeof st);
        LOG_INFO("mochizuki: after Create status={}", st);
    }
    int32_t prepRc;
    {
        // mochizuki's runtime creates its Vulkan instance and device here. They are not the game's, so the
        // Vulkan hooks leave them alone, as they do for the devices DXVK and vkd3d create.
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedCreatingD3DDevice creatingDevice {};
        prepRc = api->table.PrepareSession(ctx);
    }
    if (prepRc != MZ_NR_OK)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        if ((verbose && std::strncmp(err, "[unsupported]", 13) != 0))
            LOG_ERROR("mochizuki: PrepareSession rc={} err={} (attempt {})", prepRc, err, attempt);
        api->table.Destroy(ctx);
        return SessionStartFailed("PrepareSession", err);
    }
    session = ctx;
    sessionReady = true;
    lastReuseGrid = {};
    haveJitter = false;
    sessionFailures = 0;
    api->presentMotion = DXGI_FORMAT_UNKNOWN;
    api->controlsSentValid = false; // a new session starts from the runtime's defaults
    SetStatus("mochizuki: session ready");
    return true;
}

ID3D12Resource* MochizukiBackend::FinishRecord(ID3D12GraphicsCommandList* recordCmd, void* jobHandle,
                                               void* privateOutput)
{
    if (api->table.RecordInputs(session, jobHandle, recordCmd) != MZ_NR_OK)
    {
        api->table.CancelUnsubmitted(session, jobHandle);
        SetStatus("mochizuki: RecordInputs failed");
        return nullptr;
    }
    const HRESULT splitHr = MochizukiCut::TrySplitAtEvaluate(recordCmd);
    if (FAILED(splitHr) || splitHr == S_FALSE)
    {
        api->table.CancelUnsubmitted(session, jobHandle);
        SetStatus(FAILED(splitHr) ? "mochizuki: Split failed" : "mochizuki: Split returned S_FALSE");
        return nullptr;
    }
    if (api->table.RecordOutputs(session, jobHandle, recordCmd) != MZ_NR_OK)
    {
        api->table.CancelUnsubmitted(session, jobHandle);
        SetStatus("mochizuki: RecordOutputs failed");
        return nullptr;
    }
    const auto reservation = MochizukiCut::SetPendingEnqueue(session, jobHandle, api->table.EnqueueNetwork, api->table.GetLastError, recordCmd,
                                    queue);
    MochizukiCut::ArmBetweenSlot();
    {
        std::lock_guard lock(jobMutex);
        pendingJobInfo.job = jobHandle;
        pendingJobInfo.cmd = recordCmd;
        pendingJobInfo.reservation = reservation;
        pendingJobInfo.inputId = frameId;
        pendingJobInfo.modelEnabled = api->controlsSentValid && api->controlsSent.apply_model;
        pendingList.store(recordCmd, std::memory_order_release);
    }
    SetStatus("mochizuki: Record ok (pending EnqueueNetwork)");
    return reinterpret_cast<ID3D12Resource*>(privateOutput);
}

// Own lists (NR without upscaling): the producer list gets the inputs now, the consumer list the outputs later
// (RecordConsumer), and SubmitOwnLists runs the network between them on the queue.
ID3D12Resource* MochizukiBackend::RecordProducer(ID3D12GraphicsCommandList* producer, void* jobHandle,
                                                 void* privateOutput)
{
    if (api->table.RecordInputs(session, jobHandle, producer) != MZ_NR_OK)
    {
        api->table.CancelUnsubmitted(session, jobHandle);
        SetStatus("mochizuki: RecordInputs failed");
        return nullptr;
    }
    std::lock_guard lock(jobMutex);
    pendingJobInfo.job = jobHandle;
    pendingJobInfo.cmd = producer;
    pendingJobInfo.inputId = frameId;
    // SendControls keeps the last accepted values if a change fails. Snapshot them with this job,
    // under recordMutex, so neither the menu nor another reservation can change the pairing decision.
    const auto& accepted = api->controlsSent;
    const bool interleaved = accepted.reno_passes_mode == 1 && accepted.reno_fast_method == 4;
    pendingJobInfo.mayShowDelayed =
        !api->controlsSentValid || (accepted.reno_frame_reuse && !interleaved && accepted.reno_frame_reuse_mode != 1 &&
                                    accepted.reno_frame_reuse_mode != 2);
    pendingJobInfo.modelEnabled = api->controlsSentValid && accepted.apply_model;
    SetStatus("mochizuki: running");
    return reinterpret_cast<ID3D12Resource*>(privateOutput);
}

bool MochizukiBackend::MayShowDelayed() const
{
    std::unique_lock lock(jobMutex, std::try_to_lock);
    return !lock || !pendingJobInfo.job || pendingJobInfo.mayShowDelayed;
}

bool MochizukiBackend::RecordConsumer(ID3D12GraphicsCommandList* consumer)
{
    std::lock_guard lock(jobMutex);
    if (!pendingJobInfo.job)
        return false;
    if (api->table.RecordOutputs(session, pendingJobInfo.job, consumer) == MZ_NR_OK)
    {
        pendingJobInfo.cmd = consumer;
        return true;
    }
    api->table.CancelUnsubmitted(session, pendingJobInfo.job);
    pendingJobInfo = {};
    SetStatus("mochizuki: RecordOutputs failed");
    return false;
}

MochizukiBackend::FrameOrigin MochizukiBackend::ReadOrigin() const
{
    FrameOrigin origin;
    if (api->getFrameOrigin)
    {
        MochizukiNrFrameOrigin out {};
        out.struct_size = sizeof(out);
        if (api->getFrameOrigin(session, pendingJobInfo.job, &out) == MZ_NR_OK &&
            out.struct_size >= sizeof(out) && out.current_id && out.current_id == pendingJobInfo.inputId &&
            out.age <= 2 && out.current_id > out.age &&
            (!out.source_id || out.source_id == out.current_id - out.age))
            origin = { out.current_id, out.source_id, out.age, out.source_id != 0 };
    }
    origin.inputId = pendingJobInfo.inputId;
    return origin;
}

void MochizukiBackend::SubmitOwnLists(ID3D12CommandQueue* q, ID3D12CommandList* producer, ID3D12CommandList* consumer,
                                      ExecFn exec, bool* networkRan, BindOrigin bind, void* opaque,
                                      FrameOrigin* reported)
{
    std::lock_guard lock(jobMutex);
    if (networkRan)
        *networkRan = false;
    const auto run = [&](ID3D12CommandList* list)
    {
        if (exec)
            exec(q, 1, &list);
        else
            q->ExecuteCommandLists(1, &list);
    };
    run(producer);
    FrameOrigin origin;
    if (pendingJobInfo.job)
    {
        // ZERO_OUTPUT_FALLBACK can pass the source through and return OK with a thread-local diagnostic.
        // A disabled model also returns the source, without a diagnostic. Check the last accepted controls
        // and read the diagnostic before another runtime call overwrites it. Only a capture needs these checks.
        if (api->table.EnqueueNetwork(session, pendingJobInfo.job, q) != MZ_NR_OK)
        {
            char err[256] {};
            if (api->table.GetLastError)
                api->table.GetLastError(err, sizeof err);
            SetStatus((std::string("mochizuki: EnqueueNetwork failed: ") + err).c_str());
        }
        else
        {
            bool known = false, clean = false;
            if ((networkRan || reported) && pendingJobInfo.modelEnabled && api->table.GetLastError)
            {
                char diagnostic[2] {};
                known = api->table.GetLastError(diagnostic, sizeof diagnostic) == MZ_NR_OK;
                clean = known && !diagnostic[0];
                if (networkRan)
                    *networkRan = clean;
            }
            if (bind || networkRan || reported)
                origin = ReadOrigin();
            origin.submitted = true;
            origin.clean = clean;
            origin.bypass = !pendingJobInfo.modelEnabled || (known && !clean);
        }
    }
    // Capture always reads this frame's input. On an older DLL retain the existing aligned-only
    // capture path, but never guess a delayed reference from a setting or a previous submission.
    if (networkRan && (api->getFrameOrigin || bind) && (!origin.valid || origin.age != 0))
        *networkRan = false;
    if (reported)
        *reported = origin;
    if (bind)
        bind(opaque, origin);
    run(consumer);
    if (pendingJobInfo.job)
        api->table.Retire(session, pendingJobInfo.job);
    pendingJobInfo = {};
}

void MochizukiBackend::CancelOwnLists()
{
    std::lock_guard lock(jobMutex);
    if (pendingJobInfo.job && session)
        api->table.CancelUnsubmitted(session, pendingJobInfo.job);
    pendingJobInfo = {};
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
float MochizukiBackend::GameExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame)
{
    Api& a = *api;
    a.captureFormat = DXGI_FORMAT_UNKNOWN;
    if (a.discardExposure.exchange(false, std::memory_order_relaxed) || (frame.reset && !frame.subrectOnly))
        a.exposureMask = 0;
    const auto ed = frame.exposure ? frame.exposure->GetDesc() : D3D12_RESOURCE_DESC {};
    const DXGI_FORMAT format = ExposureFloat(ed.Format);
    if (!frame.exposure || ed.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || ed.SampleDesc.Count != 1 ||
        !ExposureFormat(format))
    {
        a.exposureMask = 0;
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
    a.captureFormat = format;
    const uint32_t old = (a.exposureWrite + 1) % Api::kExposureSlots;
    if (!(a.exposureMask & (1u << old)) || !a.exposureTickets[old]->Ready(true))
        return 0.f;
    const float e =
        ExposureTexel(a.exposureMapped + old * Api::kExposureSlotBytes, a.exposureFormat[old]) * a.exposureScale[old];
    return std::isfinite(e) && e > 0.f ? e : 0.f;
}

// Only after a successful split. Never leave an untracked copy on an unsplit list when PrepareFrame or the cut fails.
void MochizukiBackend::Api::CaptureExposure(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame)
{
    if (captureFormat == DXGI_FORMAT_UNKNOWN)
        return;
    const uint32_t slot = exposureWrite;
    exposureWrite = (exposureWrite + 1) % kExposureSlots;
    exposureMask &= ~(1u << slot);
    auto& ticket = exposureTickets[slot];
    if (!ticket)
    {
        try
        {
            ticket = std::make_shared<DlssNr::Submission::ReadbackTicket>();
        }
        catch (const std::bad_alloc&)
        {
            return;
        }
    }
    DlssNr::Submission::IReadbackList* list = nullptr;
    if (FAILED(cmd->QueryInterface(__uuidof(DlssNr::Submission::IReadbackList), reinterpret_cast<void**>(&list))) ||
        !list)
        return;
    const bool tracked = list->TrackReadback(ticket, exposureRing);
    list->Release();
    if (!tracked)
        return;
    const DXGI_FORMAT format = captureFormat;
    D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
    src.pResource = frame.exposure;
    src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    dst.pResource = exposureRing;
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
    exposureFormat[slot] = format;
    exposureScale[slot] = scale / pre;
    exposureMask |= 1u << slot;
}

ID3D12Resource* MochizukiBackend::Record(ID3D12GraphicsCommandList* cmd, const AmdPreSr::Frame& frame,
                                         const AmdPreSr::Settings& settings)
{
    std::lock_guard recordLock(recordMutex);
    firstPass = nullptr;
    waitingForBuild = false;
    if (exiting.load(std::memory_order_acquire))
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
    bool previousPending = false;
    bool sameList = false;
    ID3D12CommandList* pendingCmd = nullptr;
    {
        std::lock_guard lock(jobMutex);
        previousPending = pendingJobInfo.job != nullptr;
        pendingCmd = pendingJobInfo.cmd;
        sameList = previousPending && pendingCmd == cmd;
    }
    // Read after jobMutex: a recycled list may have published the reset just as Record started.
    if (historyResetPending.exchange(false, std::memory_order_acq_rel))
        ResetHistoryNow();
    if (sameList)
    {
        // A second Evaluate on the list that already carries this frame's job (DlssNrPreUpscale, DualFeature).
        // The frame keeps its NR, so neither the frame id nor the history moves.
        if (frame.duplicateEvaluation)
            *frame.duplicateEvaluation = true;
        return nullptr;
    }
    // Every other decline before PrepareFrame is a frame without NR. frameId does not advance for it, so the history
    // is reset instead: the next frame would otherwise pass the runtime's continuity test and blend history two
    // frames old with one frame of motion.
    const auto declineFrame = [this](const char* why) -> ID3D12Resource*
    {
        lastReuseGrid = {};
        haveJitter = false;
        if (api)
            api->exposureMask = 0;
        if (session && api->table.ResetHistory)
            api->table.ResetHistory(session);
        SetStatus(why);
        return nullptr;
    };
    if (!cmd || !frame.colour)
        return declineFrame("mochizuki: Record missing cmd/colour");
    if (previousPending)
    {
        // The previous Evaluate already returned its output to SR. Cancelling its
        // job here would leave that recorded continuation consuming invalid data.
        // It clears when its list is executed (Submitted), or Reset or released unexecuted (ListRecycled).
        // A second Evaluate of that same frame on another list (NBA 2K27, ~5 ms later) keeps the history: the next
        // frame follows the pending one. Same colour, extent and jitter, and, when the game hands no jitter, well
        // inside one frame interval; anything else may be a new frame and resets as before.
        const ULONGLONG elapsed = GetTickCount64() - lastFrame.tick;
        const bool sameFrame = pendingCmd && lastFrame.Matches(frame.evaluationInput ? *frame.evaluationInput : frame,
                                                              elapsed);
        if (sameFrame)
        {
            if (frame.duplicateEvaluation)
                *frame.duplicateEvaluation = true;
            if (!repeatLogged)
            {
                repeatLogged = true;
                LOG_INFO("mochizuki: second Evaluate of the pending frame on cmd {:X} (pending cmd {:X}, {} ms later); "
                         "declined, history kept (logged once)",
                         (size_t) cmd, (size_t) pendingCmd, elapsed);
            }
            SetStatus("mochizuki: previous frame not submitted (original Color; NO NR)");
            return nullptr;
        }
        // A submission on another thread can finish between the snapshot above and this decision,
        // e.g. as XeFG starts receiving frames again. Recheck once for a distinct game frame only.
        // recordMutex excludes a new producer. A null pendingList alone would also describe a
        // cancellation in progress. Only the final job state under jobMutex proves that it is safe.
        bool completed = false;
        if (!ownLists && pendingCmd)
        {
            std::unique_lock lock(jobMutex, std::try_to_lock);
            completed = lock.owns_lock() && !pendingJobInfo.job && !cancelling && !migrateTo &&
                        !exiting.load(std::memory_order_acquire);
        }
        if (!completed)
            return declineFrame("mochizuki: previous frame not submitted (original Color; NO NR)");
        // A retire error or a completed list reset may have published a reset after the first read.
        if (historyResetPending.exchange(false, std::memory_order_acq_rel))
            ResetHistoryNow();
    }
    // Crucially before EnsureSession: controls do not load the runtime, prepare Vulkan,
    // or submit Vulkan. split-original only cuts the game list for boundary validation.
    // Never substitute Color from an earlier Evaluate to work around an unsubmitted producer.
    // With its own lists (UseOwnLists) the host submits the two halves itself: no game list to split.
    DlssNr::Submission::ILogicalCommandList* logical = nullptr;
    if (!ownLists && (FAILED(cmd->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                                 reinterpret_cast<void**>(&logical))) ||
                      !logical))
    {
        if (!boundaryLogged)
        {
            boundaryLogged = true;
            // Whose list it is: the module its methods come from (the driver's for a native list).
            HMODULE owner = nullptr;
            char name[MAX_PATH] {};
            if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                                       GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                                   *reinterpret_cast<LPCSTR*>(cmd), &owner))
                GetModuleFileNameA(owner, name, MAX_PATH);
            LOG_WARN("mochizuki: Evaluate on cmd {:X}, which is no proxy (methods from {}), likely made before the "
                     "swapchain by a module not taken for the game's; frames on it get no NR (logged once)",
                     (size_t) cmd, name);
        }
        return declineFrame("mochizuki: same-frame boundary unavailable (original Color; NO NR)");
    }
    const bool ineligible = logical && logical->IsSplitIneligible();
    char status[160] {};
    if (ineligible)
    {
        const char* reason = logical->SplitRejectionReason();
        std::snprintf(status, sizeof(status), "%s: split ineligible: %s (NO NR)", "mochizuki",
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
        return nullptr;
    RefreshRuntimeStatus();
    {
        if (!frame.grid.passes)
            SendControls();
        if (frame.dualHaloApplied)
            *frame.dualHaloApplied = api->controlsSentValid && api->dualHaloAccepted;
        if (api->setExposure)
            api->setExposure(session, GameExposure(cmd, frame));
    }

    D3D12_RESOURCE_DESC desc = frame.colour->GetDesc();
    MochizukiNrFrameInfo fi {};
    fi.struct_size = FrameInfoSize();
    // Only frames that reach PrepareFrame count, so a duplicate Evaluate cannot break the history's continuity.
    fi.frame_id = ++frameId;
    {
        const ULONGLONG now = GetTickCount64();
        const auto& input = frame.evaluationInput ? *frame.evaluationInput : frame;
        lastFrame = { input.colour,
                      input.width,
                      input.height,
                      input.jitterX,
                      input.jitterY,
                      now,
                      lastFrame.tick ? now - lastFrame.tick : 0 };
    }
    fi.command_list = cmd;
    fi.color_width = frame.width ? frame.width : static_cast<uint32_t>(desc.Width);
    fi.color_height = frame.height ? frame.height : static_cast<uint32_t>(desc.Height);
    fi.color = frame.colour;
    fi.color_state = static_cast<uint32_t>(frame.colourState);
    fi.flags = MZ_NR_FRAME_FLAG_STRENGTH | MZ_NR_FRAME_FLAG_DEBUG_VIEW;
    if (frame.continuityCrop)
        fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY;
    if (!frame.fastMotionAvailable)
        fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION;
    const uint32_t features = frame.frameReuseEligible && api->getFeatures ? api->getFeatures() : 0u;
    if (features & MOCHIZUKI_NR_FEATURE_FRAME_REUSE)
    {
        fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID;
        if (frame.terminalImage)
            fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_TERMINAL_IMAGE;
    }
    {
        // mochizuki's own keys; its network has no debug view, so debug_view stays 0. The RenoDX stage composes with
        // its own strengths and scale: these fields keep the runtime's defaults.
        const MochizukiFrameSettings mz = frame.grid.passes
            ? MochizukiFrameSettings { frame.grid.passes, frame.grid.flags }
            : MochizukiFrame(*Config::Instance());
        fi.transfer_strength = fi.color_strength = fi.model_scale = 1.0f;
        fi.passes = mz.passes;
        fi.flags |= mz.flags;
    }
    // mochizuki has a switch of its own. An INI without MochizukiTemporal keeps what MochizukiTemporal gave it before.
    const bool temporalOn = frame.grid.passes ? frame.grid.temporal :
                                               Config::Instance()->MochizukiTemporal.value_or_default();
    // A model started without any vectors cannot introduce its first
    // motion allocation halfway through a speculative grid build.
    const bool deferMotion = frame.grid.retained && frame.grid.pending && api->presentMotion == DXGI_FORMAT_UNKNOWN;
    const bool temporal = temporalOn && !deferMotion && frame.motion;
    // Unidirectional Frame Reuse can carry a split network across several frames. On the first frame of
    // a different active grid, keep the stage but have it finish the old work off-screen and run a fresh
    // anchor now. Clearing REUSE_GUIDES_VALID instead would destroy the stage and change its cadence.
    ReuseGrid reuseGrid;
    const auto& accepted = api->controlsSent;
    const bool fast = accepted.reno_passes_mode == 1;
    // The fast pair uses a current-frame history even when Frame Reuse is off.
    // A guide-grid change on the same colour extent must also rebuild both slots.
    const bool pair = fast && accepted.reno_fast_method == 4 && accepted.reno_fast_interleaved_passes == 2 &&
                      accepted.reno_fast_interleaved_preset == 2;
    if (!ownLists && !frame.afterUpscale && !frame.terminalImage && temporal &&
        (fi.flags & MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID) && api->controlsSentValid && accepted.reno_nr_enabled &&
        accepted.apply_model &&
        (pair || (accepted.reno_frame_reuse && ::nr::frame_reuse::bridge_allows(accepted.reno_frame_reuse_mode, false,
                                                                                fast ? 1u : accepted.reno_passes,
                                                                                fast && accepted.reno_fast_method == 4,
                                                                                settings.firstPass && fi.passes > 1))))
        reuseGrid = { fi.color_width,
                      fi.color_height,
                      frame.motionWidth ? frame.motionWidth : fi.color_width,
                      frame.motionHeight ? frame.motionHeight : fi.color_height,
                      frame.continuityCrop,
                      pair };
    // Frame Reuse can show a previous answer between model calls. On a change of guard, request a fresh
    // anchor so the old two-sided correction cannot be followed by the new bright-edge pass on that answer.
    const bool guardChanged = api->lastDualHalo != api->dualHaloAccepted && api->controlsSentValid && temporal &&
                              (fi.flags & MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID) && accepted.reno_nr_enabled &&
                              accepted.apply_model && accepted.reno_frame_reuse &&
                              ::nr::frame_reuse::bridge_allows(accepted.reno_frame_reuse_mode, frame.terminalImage,
                                                               fast ? 1u : accepted.reno_passes,
                                                               fast && accepted.reno_fast_method == 4,
                                                               settings.firstPass && fi.passes > 1);
    api->lastDualHalo = api->dualHaloAccepted;
    const bool reset = frame.reset || reuseGrid != lastReuseGrid || guardChanged;
    lastReuseGrid = {}; // PrepareFrame, input, split or output failure breaks the chain.
    if (reset || !temporal)
        haveJitter = false;
    if (temporal)
    {
        // mochizuki: the vectors with the jitter's step added (MochizukiJitterHistory), on this list
        // (MochizukiGuides).
        ID3D12Resource* motion = frame.motion;
        D3D12_RESOURCE_STATES motionState = frame.motionState;
        {
            // The step from this frame's jitter to the last one's, in render pixels, as the stabilizer takes it; in
            // the vectors' own units it is that over their extent's share of the render grid and their scale.
            // A retained grid needs the current game's vectors in its own
            // format. Change conversion only with the admitted new buffers.
            const bool jitterOn = frame.grid.retained && api->presentMotion != DXGI_FORMAT_UNKNOWN
                                      ? api->presentMotion == DXGI_FORMAT_R32G32_FLOAT
                                      : frame.grid.passes ? frame.grid.jitter
                                                          : Config::Instance()->MochizukiJitterHistory.value_or_default();
            // Every frame goes through the shift while it is on, a zero step included: the vectors change format
            // there, and a frame that skipped it would make the runtime rebuild its buffers and drop the history.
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
                if (!guides)
                    guides = std::make_unique<MochizukiGuides>(device);
                // The network reads vectors at the pixel. A real display-only boost guide, if
                // eligible, is passed separately and never modifies the motion conversion.
                AmdPreSr::Frame in = frame;
                in.depth = nullptr;
                const MochizukiGuides::Out g = guides->Prepare(cmd, in, shift, offsetX, offsetY);
                motion = g.motion;
                motionState = g.motionState;
            }
            catch (const std::exception& e)
            {
                static bool logged = false;
                if (!std::exchange(logged, true))
                    LOG_WARN("mochizuki: guides left as the game gave them: {}", e.what());
            }
        }
        fi.flags |= MZ_NR_FRAME_FLAG_TEMPORAL;
        fi.motion = motion;
        fi.motion_state = static_cast<uint32_t>(motionState);
        fi.motion_width = frame.motionWidth;
        fi.motion_height = frame.motionHeight;
        fi.motion_scale_x = frame.motionScaleX;
        fi.motion_scale_y = frame.motionScaleY;
        if (frame.afterUpscale && frame.fastMotionAvailable && !frame.terminalImage && frame.postMotionConfirmed &&
            Config::Instance()->LemmyAutoPostDetail.value_or_default())
            fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL;
        if (pair && !ownLists && !frame.afterUpscale && !frame.terminalImage && !frame.continuityCrop && frame.depth &&
            frame.fastMotionAvailable && frame.frameReuseEligible && api->controlsSentValid && accepted.apply_model &&
            accepted.reno_nr_enabled && accepted.reno_fast_strength > 2.f && accepted.reno_fast_strength <= 3.f &&
            Config::Instance()->MochizukiUseDepth.value_or_default())
        {
            fi.depth = frame.depth;
            fi.depth_state = static_cast<uint32_t>(frame.depthState);
            fi.depth_inverted = frame.depthInverted;
        }
        fi.reset = reset ? 1u : 0u;
    }

    // Reuse the feature read above. Older runtimes leave job padding unspecified.
    if (frame.ghost503Ready && (features & MOCHIZUKI_NR_FEATURE_CURRENT_SILVER) && temporal &&
        !frame.terminalImage && !frame.continuityCrop && !fi.reset && frame.fastMotionAvailable &&
        (fi.flags & MZ_NR_FRAME_FLAG_INT4) && api->controlsSentValid && accepted.apply_model && accepted.reno_nr_enabled)
        fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER;
    if (frame.terminalFallback503 && (features & MOCHIZUKI_NR_FEATURE_FRAME_REUSE))
    {
        if (!(fi.flags & MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER))
            fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_TERMINAL_IMAGE;
        else if (features & MOCHIZUKI_NR_FEATURE_TERMINAL_FALLBACK)
            fi.flags |= MOCHIZUKI_NR_FRAME_FLAG_TERMINAL_FALLBACK;
    }

    // Person protection's first pass. A runtime from before it refuses the flag; the frame then goes again without.
    const bool wantFirst = settings.firstPass && fi.passes > 1 && !firstPassRefused;
    if (wantFirst)
        fi.flags |= MZ_NR_FRAME_FLAG_FIRST_PASS;
    MochizukiNrJob job {};
    job.struct_size = wantFirst ? uint32_t(sizeof(job)) : uint32_t(offsetof(MochizukiNrJob, first_pass_output));
    int32_t frameRc = api->table.PrepareFrame(session, &fi, &job);
    // Preflight is advisory. Only this refusal follows input validation and precedes job creation.
    // Reuse the same frame id and guides on the ordinary DRS path. Never retry a partially prepared job.
    if (frameRc == MZ_NR_UNAVAILABLE && (fi.flags & MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY) && !job.handle &&
        !job.private_output && !job.first_pass_output && !wantFirst && api->table.GetLastError)
    {
        char reason[128] {};
        if (api->table.GetLastError(reason, sizeof reason) == MZ_NR_OK &&
            std::strcmp(reason, DlssNr::Continuity::RetryNormal) == 0)
        {
            // Only the pre-SR bridge requests a crop, under frameMutex. An ordinary answer must
            // not re-arm the rejected crop on the next frame.
            LOG_WARN("NR continuity: preflight expired, retrying normal path at {}x{}", fi.color_width,
                     fi.color_height);
            continuity = {};
            fi.flags &= ~MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY;
            fi.reset = 1;
            reuseGrid.crop = false;
            job = {};
            job.struct_size = uint32_t(offsetof(MochizukiNrJob, first_pass_output));
            frameRc = api->table.PrepareFrame(session, &fi, &job);
        }
    }
    if (wantFirst && frameRc == MZ_NR_INVALID_ARGUMENT)
    {
        firstPassRefused = true;
        LOG_WARN("{}: the runtime gives no first pass (older than this OptiScaler); person protection stays off with "
                 "more than one pass",
                 "mochizuki");
        fi.flags &= ~MZ_NR_FRAME_FLAG_FIRST_PASS;
        job = {};
        job.struct_size = uint32_t(offsetof(MochizukiNrJob, first_pass_output));
        frameRc = api->table.PrepareFrame(session, &fi, &job);
    }
    if (frameRc != MZ_NR_OK || !job.handle || !job.private_output)
        api->exposureMask = 0;
    if (frameRc == MZ_NR_UNAVAILABLE)
    {
        // Building its network, or declining this frame; the reason goes to the menu, the details to its own log.
        char err[256] {};
        api->table.GetLastError(err, sizeof err);
        if (api->getInfo)
        {
            MochizukiNrInfo state {};
            state.struct_size = sizeof state;
            waitingForBuild =
                api->getInfo(session, &state) == MZ_NR_OK && state.building && !state.failed && !state.frames;
        }
        SetStatus((std::string("mochizuki: ") + err).c_str());
        return nullptr;
    }
    if (frameRc != MZ_NR_OK || !job.handle || !job.private_output)
    {
        char err[256] {};
        if (api->table.GetLastError)
            api->table.GetLastError(err, sizeof err);
        const auto enqueue = MochizukiCut::LastEnqueueDiagnostic();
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
            LOG_ERROR("mochizuki: PrepareFrame rc={} handle={} out={} err={} lastEnqueueRc={:X} lastEnqueueErr={} "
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
            LOG_WARN("mochizuki: PrepareFrame fail -> host session rebuild #{}", ++prepareFrameRebuilds);
            if (session && api && api->table.Destroy)
                api->table.Destroy(session);
            session = nullptr;
            sessionReady = false;
            ClearRuntimeStatus();
            SetStatus("mochizuki: session rebuild after PrepareFrame fail");
        }
        else
        {
            SetStatus("mochizuki: PrepareFrame failed");
        }
        return nullptr;
    }
    {
        // Logged again whenever temporal history or the Style is switched, so its state (or why it failed) reaches
        // the log. A new Style rebuilds the network.
        static int loggedTemporal = -1, loggedStyle = -1;
        const int style = (fi.flags & MZ_NR_FRAME_FLAG_STYLE) ? int(fi.style) : -1;
        if ((loggedTemporal != int(temporal) || loggedStyle != style) && api->table.GetStatus)
        {
            char st[256] {};
            api->table.GetStatus(session, st, sizeof st);
            LOG_INFO("mochizuki: after PrepareFrame network geometry status={} style={}", st, style);
            loggedTemporal = int(temporal);
            loggedStyle = style;
        }
    }

#if UINTPTR_MAX == UINT64_MAX
    if (frame.ghost503Ready)
        *frame.ghost503Ready = (fi.flags & MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER) && job.current_silver == 1u;
#endif
    if (ownLists)
    {
        // Only a successful PrepareFrame proves which guide the runtime
        // accepted. Record the actual conversion, including a fallback to raw.
        // A motionless frame at the same extent retains its buffers,
        // exactly as PrepareFrame's keepMotion does.
        if (fi.motion || api->presentWidth != fi.color_width || api->presentHeight != fi.color_height)
            api->presentMotion = !fi.motion ? DXGI_FORMAT_UNKNOWN :
                                 fi.motion == frame.motion ? DXGI_FORMAT_R16G16_FLOAT : DXGI_FORMAT_R32G32_FLOAT;
        api->presentWidth = fi.color_width;
        api->presentHeight = fi.color_height;
        return RecordProducer(cmd, job.handle, job.private_output);
    }
    ID3D12Resource* result = FinishRecord(cmd, job.handle, job.private_output);
    if (result)
        lastReuseGrid = reuseGrid;
    if (!result)
        api->exposureMask = 0;
    else if (api->setExposure && frame.exposure)
        api->CaptureExposure(cmd, frame);
    if (result && wantFirst)
        firstPass = static_cast<ID3D12Resource*>(job.first_pass_output);
    static uint64_t recordEvalCount = 0;
    const auto rEval = ++recordEvalCount;
    auto& p = MochizukiCut::Pending();
    const auto lastRc = static_cast<unsigned>(p.lastEnqueueRc.load(std::memory_order_relaxed));
    const auto submitFails = DlssNr::Submission::g_submissionFailures.load(std::memory_order_relaxed);

    if (rEval <= 5)
    {
        LOG_INFO("mochizuki nr: eval={} output={} betweenHits={} enqueueCalls={} skippedHits={} lastEnqueueRc={:X} "
                 "transfer={:.2f} color={:.2f} debugView={} scale={:.2f} producerSubmitted={} continuationSubmitted={} "
                 "submitFailures={}",
                 rEval, static_cast<void*>(result), p.betweenHits.load(std::memory_order_relaxed),
                 p.enqueueCalls.load(std::memory_order_relaxed), p.skippedHits.load(std::memory_order_relaxed), lastRc,
                 fi.transfer_strength, fi.color_strength, fi.debug_view, fi.model_scale,
                 DlssNr::Submission::g_splitSubmissions.load(std::memory_order_relaxed),
                 DlssNr::Submission::g_continuationSubmissions.load(std::memory_order_relaxed), submitFails);
    }
    else if ((lastRc != 0 && lastRc != static_cast<unsigned>(MochizukiCut::kEnqueueSkipped) &&
              lastRc != static_cast<unsigned>(MochizukiCut::kEnqueueQueueMismatch)) ||
             submitFails > 0)
    {
        static uint64_t warnCount = 0;
        if (++warnCount <= 5 || (warnCount % 120 == 0))
        {
            LOG_WARN("mochizuki nr anomaly: eval={} lastEnqueueRc={:X} submitFailures={} skippedHits={}", rEval, lastRc,
                     submitFails, p.skippedHits.load(std::memory_order_relaxed));
        }
    }
    else if (rEval % 120 == 0)
    {
        LOG_DEBUG("mochizuki nr: eval={} output={} betweenHits={} enqueueCalls={} skippedHits={} lastEnqueueRc={:X} "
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

// mochizuki: PrepareFrame with MZ_NR_FRAME_FLAG_RESERVE on a stand-in colour (and vectors, with the history on) of
// the guessed size and format, with the flags and controls a frame gets. The runtime reads their descriptions only.
bool MochizukiBackend::Reserve(UINT width, UINT height, DXGI_FORMAT format)
{
    std::lock_guard recordLock(recordMutex);
    if (exiting.load(std::memory_order_acquire) || !width || !height || !EnsureSession())
        return false;
    if (!api->reserve)
    {
        LOG_INFO("mochizuki: the runtime takes no reservation (older than this OptiScaler); NR starts at its first "
                 "frame");
        return false;
    }
    SendControls();
    const auto& cfg = *Config::Instance();
    const auto texture = [&](DXGI_FORMAT f)
    {
        D3D12_HEAP_PROPERTIES hp { D3D12_HEAP_TYPE_DEFAULT };
        D3D12_RESOURCE_DESC rd {};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = width;
        rd.Height = height;
        rd.DepthOrArraySize = 1;
        rd.MipLevels = 1;
        rd.Format = f;
        rd.SampleDesc = { 1, 0 };
        Microsoft::WRL::ComPtr<ID3D12Resource> r;
        device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr,
                                        IID_PPV_ARGS(&r));
        return r;
    };
    const auto colour = texture(format);
    if (!colour)
        return false;
    const MochizukiFrameSettings mz = MochizukiFrame(cfg);
    MochizukiNrFrameInfo fi {};
    fi.struct_size = FrameInfoSize();
    fi.color_width = width;
    fi.color_height = height;
    fi.color = colour.Get();
    fi.flags = MZ_NR_FRAME_FLAG_STRENGTH | MZ_NR_FRAME_FLAG_DEBUG_VIEW | MZ_NR_FRAME_FLAG_RESERVE | mz.flags;
    fi.transfer_strength = fi.color_strength = fi.model_scale = 1.0f;
    fi.passes = mz.passes;
    // The vectors as Record hands them: the game's (most are RG16F at the render size), or the jitter shift's RG32F.
    Microsoft::WRL::ComPtr<ID3D12Resource> motion;
    const bool temporal = cfg.MochizukiTemporal.value_or_default();

    if (temporal && (motion = texture(cfg.MochizukiJitterHistory.value_or_default() ? DXGI_FORMAT_R32G32_FLOAT
                                                                                    : DXGI_FORMAT_R16G16_FLOAT)))
    {
        fi.flags |= MZ_NR_FRAME_FLAG_TEMPORAL;
        fi.motion = motion.Get();
    }
    MochizukiNrJob job {};
    job.struct_size = uint32_t(offsetof(MochizukiNrJob, first_pass_output));
    const int32_t rc = api->table.PrepareFrame(session, &fi, &job);
    if (rc != MZ_NR_OK)
    {
        char err[256] {};
        api->table.GetLastError(err, sizeof err);
        LOG_INFO("mochizuki: reserve at start for {}x{} DXGI {} refused: {}", width, height, UINT(format), err);
        return false;
    }
    LOG_INFO("mochizuki: reserved at start for {}x{} DXGI {}", width, height, UINT(format));
    return true;
}

int MochizukiBackend::PendingListIndex(UINT, ID3D12CommandList* const*) const { return -1; }

void MochizukiBackend::Submitting(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) {}

// The bridge's settle gate (AmdBridge Run): every change that restarts its wait. A game that never settles shows here
// what keeps changing; the first 30, then every 100th.
void MochizukiBackend::TraceBoundary(const std::string& reason)
{
    static std::atomic<uint32_t> count { 0 };
    const uint32_t n = count.fetch_add(1, std::memory_order_relaxed) + 1;
    if (n <= 30 || n % 100 == 0)
        LOG_INFO("{}: {} (#{})", "mochizuki", reason, n);
}

// Observation is optional. Contention never delays recording or authorizes an unverified run.
void MochizukiBackend::ObserveRecord(ID3D12CommandList* list, const Status222::View& view, uint64_t bench) noexcept
{
    std::unique_lock lock(jobMutex, std::try_to_lock);
    if (lock && pendingJobInfo.cmd == list && pendingJobInfo.job && pendingJobInfo.reservation)
        observation = { pendingJobInfo.reservation, bench, view };
    else if (bench)
        LemmyBench222::meter.Reject(bench);
}

void MochizukiBackend::Submitted(ID3D12CommandQueue* q, UINT count, ID3D12CommandList* const* lists)
{
    if (exiting.load(std::memory_order_acquire))
        return;
    int32_t retireRc = MZ_NR_OK;
    char retireErr[256] {};
    ID3D12CommandQueue* sessionQueue = nullptr;
    bool migrate = false;
    bool keptQueue = false;
    {
        // Retire, releasing the pending job and the queue decision are one step: the next Record cannot prepare a
        // job on this session until the runtime has retired this one.
        std::lock_guard lock(jobMutex);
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
            if (session && pendingJobInfo.job && api && api->table.Retire)
            {
                const bool observe = observation.reservation && observation.reservation == pendingJobInfo.reservation;
                if (observe)
                {
                    const auto receipt = MochizukiCut::Pending().receipt.load(std::memory_order_acquire);
                    const unsigned code = (receipt & ~uint64_t(7)) == observation.reservation ? unsigned(receipt & 7) : 0;
                    const auto origin = code == 4 && pendingJobInfo.modelEnabled ? ReadOrigin() : FrameOrigin {};
                    observation.view.frame.Confirm(Status222::Result(code >= 2, code == 4,
                        !pendingJobInfo.modelEnabled || code == 3, pendingJobInfo.inputId, origin.currentId,
                        origin.sourceId, origin.age));
                }
                retireRc = api->retireOnQueue ? api->retireOnQueue(session, pendingJobInfo.job, q)
                                              : api->table.Retire(session, pendingJobInfo.job);
                if (observe)
                {
                    auto& v = observation.view;
                    if (retireRc != MZ_NR_OK)
                        v.frame.Confirm({ Status222::Output::Failed });
                    if (v.generation == Status222::monitor.Ticket())
                    {
                        // Use the record timestamp. A late submission must not refresh a stale frame.
                        const auto now = GetTickCount64();
                        if (now >= v.stamp && now - v.stamp < 1000)
                        {
                            Status222::monitor.Publish(v.generation, [&] { return v; });
                            LemmyBench222::ModelResult(observation.bench, v.frame.receipt.Valid(),
                                v.frame.receipt.output == Status222::Output::Delayed, v.generation, v.frame.width,
                                v.frame.height, unsigned(v.frame.path), v.frame.receipt.input);
                        }
                        else if (observation.bench)
                            LemmyBench222::meter.Reject(observation.bench);
                    }
                    else if (observation.bench)
                        LemmyBench222::meter.Reject(observation.bench);
                    observation.reservation = 0;
                }
                if (retireRc != MZ_NR_OK)
                {
                    api->discardExposure.store(true, std::memory_order_relaxed);
                    historyResetPending.store(true, std::memory_order_release);
                }
                if (retireRc != MZ_NR_OK && api->table.GetLastError)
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
        // Only that list can retire the pending Vulkan slot.
        MochizukiCut::ClearPendingEnqueueIfSubmitted(count, lists);
    }
    if (retireRc != MZ_NR_OK)
        LOG_ERROR("mochizuki: Retire rc={} err={} submitQ={:p} sessQ={:p}", retireRc, retireErr,
                  reinterpret_cast<void*>(q), reinterpret_cast<void*>(sessionQueue));
    if (migrate)
        LOG_WARN("mochizuki: queue transition detected (current={:p}, actual={:p}); the next Record drains both and "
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
void MochizukiBackend::OnListRecycled(ID3D12CommandList* list)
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
void MochizukiBackend::ListRecycled(ID3D12CommandList* list)
{
    if (!list || pendingList.load(std::memory_order_acquire) != list)
        return;
    void* job = nullptr;
    void* jobSession = nullptr;
    int32_t (*cancel)(void*, void*) = nullptr;
    int32_t (*resetHistory)(void*) = nullptr;
    {
        std::lock_guard lock(jobMutex);
        if (exiting.load(std::memory_order_acquire) || !pendingJobInfo.job || pendingJobInfo.cmd != list)
            return;
        // The job stays pending until the runtime has cancelled it: Record keeps declining, so it can neither
        // prepare the next job on this session nor rebuild or migrate the session meanwhile. The session and the
        // table were set before the job was, and stay while it is pending.
        job = pendingJobInfo.job;
        if (observation.reservation && observation.reservation == pendingJobInfo.reservation)
        {
            if (observation.bench)
                LemmyBench222::meter.Reject(observation.bench);
            Status222::monitor.Cancel(observation.view.generation);
            observation.reservation = 0;
        }
        pendingJobInfo.cmd = nullptr;
        pendingList.store(nullptr, std::memory_order_release);
        cancelling = true;
        api->discardExposure.store(true, std::memory_order_relaxed);
        historyResetPending.store(true, std::memory_order_release);
        jobSession = session;
        cancel = api->table.CancelUnsubmitted;
        resetHistory = api->table.ResetHistory;
    }
    if (jobSession && cancel)
        cancel(jobSession, job);
    MochizukiCut::ClearPendingEnqueueIf(list, job);
    DlssNr::AmdBridge::DiscardRecording(list);
    // The cancelled frame took a frame id, so the next frame would otherwise pass as continuous with it.
    if (jobSession && resetHistory)
        resetHistory(jobSession);
    // Set while the job is still pending, so the next Record's status replaces this one and not the reverse.
    SetStatus("mochizuki: frame's command list reset or released without being executed; its NR job was cancelled");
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
        LOG_WARN("mochizuki: command list {:p} was reset or released without being executed; its NR job was cancelled "
                 "and the history reset (event #{})",
                 reinterpret_cast<void*>(list), c);
    }
}

// Stops OnListRecycled reaching this backend. It does not wait for a call already running.
void MochizukiBackend::UnregisterListRecycled()
{
    MochizukiBackend* self = this;
    if (!g_recycleTarget.compare_exchange_strong(self, nullptr, std::memory_order_acq_rel))
        return;
    auto listener = &MochizukiBackend::OnListRecycled;
    DlssNr::Submission::Hooks::g_onListRecycled.compare_exchange_strong(listener, nullptr, std::memory_order_acq_rel);
}

// Render thread, under recordMutex, with no job pending, so nothing else is inside the session. Takes over the
// reference migrateTo held on q.
void MochizukiBackend::MigrateQueue(ID3D12CommandQueue* q)
{
    MochizukiCut::ClearPendingEnqueue();
    // 1. Drain the actual queue q that executed the last producer and continuation:
    const bool actualDrained = DrainQueue(device, q);

    // 2. Drain the old session queue:
    const bool sessionDrained =
        !session || ((api && api->table.Drain) ? (api->table.Drain(session) == MZ_NR_OK) : false);

    if (actualDrained && sessionDrained)
    {
        if (session && api && api->table.Destroy)
            api->table.Destroy(session);
        LOG_INFO("mochizuki: session cleanly destroyed after verified dual queue drain; queue updated to {:p}",
                 reinterpret_cast<void*>(q));
    }
    else
    {
        // CRITICAL SAFETY: If either queue failed to drain, GPU may still be referencing
        // old session resources. We MUST NOT call Destroy(session) to avoid GPU Use-After-Free.
        LOG_ERROR("mochizuki: GPU drain failed during queue transition (actualDrained={}, sessionDrained={}); "
                  "abandoning old session without Destroy to prevent GPU UAF",
                  actualDrained, sessionDrained);
    }
    session = nullptr;
    sessionReady = false;
    if (api)
        api->exposureMask = 0;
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
                  ? "mochizuki: session migrated to new render queue"
                  : "mochizuki: queue migration completed with abandoned undrained session (GPU safety fallback)");
}

bool MochizukiBackend::Shutdown()
{
    // The between slot and the pending enqueue are the upscaler path's: a backend with its own lists never armed them.
    if (!ownLists)
        MochizukiCut::DisarmBetweenSlot();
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
        api->getFeatures = nullptr;
        api->setControls = nullptr;
        api->getInfo = nullptr;
        api->getControlDefaults = nullptr;
        api->setExposure = nullptr;
        api->anyQueue = false;
        api->controlsSentValid = false;
        if (api->exposureRing)
        {
            // Each pending or retired continuation independently retains the buffer until its final write.
            for (auto& ticket : api->exposureTickets)
                ticket.reset();
            api->exposureRing->Release();
            api->exposureRing = nullptr;
            api->exposureMapped = nullptr;
        }
        api->exposureMask = 0;
    }
    SetStatus("mochizuki: shutdown");
    return true;
}

// The exit hook runs while the render and submit threads may still be inside the runtime. The session is destroyed
// only if its recording, submission and job locks come free within 2 s and no job is being cancelled; otherwise it is
// left to the OS. mochizuki ends through MochizukiNrDestroyAtExit, which does not wait out a network build (Destroy
// would, up to a minute) and gives a game queue 2 s to drain: a Vulkan device, its implicit layers and the runtime's
// threads left alive into the DLLs' detach are the suspects in Cyberpunk 2077 2.5's access violation box on every
// exit. A runtime without that export is left to the OS as before. Neither DLL is unloaded: FreeLibrary would unmap
// code a thread still running may be in.
void MochizukiBackend::OnProcessExit()
{
    UnregisterListRecycled();
    MochizukiCut::DisarmBetweenSlot();
    {
        std::lock_guard lock(jobMutex);
        pendingJobInfo = {};
        pendingList.store(nullptr, std::memory_order_release);
        exiting.store(true, std::memory_order_release);
    }
    if (!session)
        return;
    if (!(api && api->destroyAtExit))
    {
        SetStatus("mochizuki: process exit (session left to the OS)");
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
    // SubmitOwnLists holds jobMutex while it executes (which takes g_executeMu): jobMutex is only tried, never waited.
    std::unique_lock recordLock(recordMutex, std::defer_lock);
    std::unique_lock executeLock(DlssNr::Submission::Hooks::g_executeMu, std::defer_lock);
    std::unique_lock jobLock(jobMutex, std::defer_lock);
    if (!acquire(recordLock) || !acquire(executeLock) || !acquire(jobLock))
    {
        LOG_WARN("mochizuki: process exit while the runtime is in use; session left to the OS");
        return;
    }
    if (!session)
        return;
    // ListRecycled starts no cancel once exiting is set; one already started may still be inside the session.
    if (cancelling)
    {
        LOG_WARN("mochizuki: process exit while a job is being cancelled; session left to the OS");
        return;
    }
    {
        if (api->destroyAtExit(session) != MZ_NR_OK)
        {
            SetStatus("mochizuki: process exit during a network build (session left to the OS)");
            return;
        }
    }
    session = nullptr;
    sessionReady = false;
    ClearRuntimeStatus();
    SetStatus("mochizuki: process exit (session ended)");
}

void MochizukiBackend::InvalidateHistory() { RequestReset(false); }

void MochizukiBackend::InvalidateSubrect() { RequestReset(true); }

void MochizukiBackend::RequestReset(bool subrectOnly)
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
    if (subrectOnly)
        ResetTemporalNow();
    else
        ResetHistoryNow();
}

// Caller holds recordMutex. A deferred, potentially mixed reset always takes this full path.
void MochizukiBackend::ResetHistoryNow()
{
    if (api)
        api->exposureMask = 0;
    ResetTemporalNow();
}

void MochizukiBackend::ResetTemporalNow()
{
    lastReuseGrid = {};
    haveJitter = false;
    if (session && api && api->table.ResetHistory)
    {
        const int32_t resetRc = api->table.ResetHistory(session);
        if (resetRc != MZ_NR_OK)
        {
            static std::atomic<uint32_t> resetFailures { 0 };
            const uint32_t n = resetFailures.fetch_add(1, std::memory_order_relaxed) + 1;
            if (n <= 3 || n % 120 == 0)
            {
                char err[256] {};
                if (api->table.GetLastError)
                    api->table.GetLastError(err, sizeof err);
                LOG_ERROR("mochizuki: ResetHistory rc={} err={} (fail#{})", resetRc, err, n);
            }
        }
    }
}

std::string MochizukiBackend::Status() const
{
    std::lock_guard lock(statusMutex);
    return status;
}

void MochizukiBackend::AppendStatus(std::string& line) const
{
    std::lock_guard lock(statusMutex);
    line.append(status);
}

std::string MochizukiBackend::RuntimeStatus() const
{
    std::lock_guard lock(statusMutex);
    return runtimeStatus;
}

bool MochizukiBackend::GraphicsRestartNeeded(UINT) const { return false; }
} // namespace DlssNr::Backend
