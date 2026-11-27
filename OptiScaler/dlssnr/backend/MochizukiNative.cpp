#include "MochizukiNativeApi.h"
#include "MochizukiNativeRetention.h"
#include "MochizukiNativeProvider.h"
#include "MochizukiNativeOutput.h"
#include "MochizukiNativeNetwork.h"
#include "MochizukiNativeConfig.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "nr_config_input.hpp"
#include "nr_embedded_owner.hpp"
#include "nr_pe_menu.hpp"
#include "nr_pe_config.hpp"
#include "nr_pe_log.hpp"
#include "nr_asi_hudcap.hpp"
#include <windows.h>
#include <d3d11_4.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <mutex>
#include <vector>

namespace nr::embedded {
namespace {
std::mutex init_mutex, ticket_mutex;
MochizukiNativeInit host{};
std::wstring data_root;
std::wstring config_path;
std::string initial_config;
bool environment_requested = false;
std::atomic<uint32_t> installed_hooks{0};
std::atomic<bool> initialized{false};
bool initialization_attempted = false;
int initialize_result = MOCHI_NATIVE_FAILED;
std::atomic<uint64_t> revision{0};
// Resident owners intentionally outlive C++ static destruction during process detach, after graphics drivers unload.
std::vector<nr::gpu::Ticket>& tickets = *new std::vector<nr::gpu::Ticket>;
mochi::native::RetentionLedger& resources = *new mochi::native::RetentionLedger;
mochi::native::ProviderHandoffs& provider_handoffs = *new mochi::native::ProviderHandoffs;
mochi::native::OutputEvidence& outputs = *new mochi::native::OutputEvidence;
mochi::native::AcceptedConfig& accepted_config = *new mochi::native::AcceptedConfig;
nr::config_input::Result config_input(const std::string& path, std::string& text) {
    using R = nr::config_input::Result;
    const auto requested = std::filesystem::absolute(lemmy::store::Utf8Path(path)).lexically_normal().make_preferred();
    const auto name = requested.filename().wstring();
    if (CompareStringOrdinal(name.c_str(), -1, L"dlssnr-amd.ini", -1, TRUE) != CSTR_EQUAL) return R::unhandled;
    // A config-looking path outside the accepted data root never reads another document.
    if (CompareStringOrdinal(requested.c_str(), -1, config_path.c_str(), -1, TRUE) != CSTR_EQUAL) return R::unavailable;
    const auto snapshot = accepted_config.capture();
    if (!snapshot) return R::unavailable;
    text = *snapshot;
    return R::ready;
}
const char* reason_text(mochi::native::Reason r) {
    using R = mochi::native::Reason;
    switch (r) {
    case R::None: return "Mochi 0.1.0 native owner ready";
    case R::NotInitialized: return "Native module has not been initialized";
    case R::Callbacks: return "An admitted native callback is still recording or handing over its GPU ownership";
    case R::GpuTickets: return "Recorded native work is not sealed or its real GPU completion receipt is pending";
    case R::PendingTails: return "A Frame Reuse continuation is still owned; its inputs and runtime remain resident";
    case R::BuildWorkers: return "A native network build or transfer worker still owns resources";
    case R::GpuCompletionUnknown: return "GPU completion cannot be proved; native owners are quarantined and remain resident";
    case R::Hooks: return "The host exported NGX/Present hook boundary could not be installed";
    case R::StateContract: return "The host did not provide the D3D12 input resource-state contract; this evaluate bypassed NR";
    case R::StaleEpoch: return "The owner transition used an obsolete epoch";
    case R::ProviderLifetime: return "A retained frame-generation input awaits its exact provider dispatch/copy and GPU receipt; ownership has not been released";
    default: return "Native owner encountered an internal error and retained its resources";
    }
}
int state_result(mochi::native::State state) {
    using S = mochi::native::State;
    if (state == S::Quarantined) return MOCHI_NATIVE_QUARANTINED;
    if (state == S::Failed) return MOCHI_NATIVE_FAILED;
    if (state == S::Draining) return MOCHI_NATIVE_PENDING;
    return MOCHI_NATIVE_OK;
}
int snapshot(MochizukiNativeSnapshot* out) {
    if (!out || out->size < sizeof(*out)) return MOCHI_NATIVE_INVALID;
    auto s = owner().snapshot();
    MochizukiNativeSnapshot value{};
    value.size = sizeof(value); value.version = MOCHI_NATIVE_ABI_VERSION;
    value.state = uint32_t(s.state); value.reason = uint32_t(s.reason); value.epoch = s.epoch;
    value.admitted = s.admitted; value.inflight = s.inflight; value.pending_tails = s.tails;
    value.pending_gpu_tickets = s.tickets; value.pending_workers = s.workers;
    value.config_revision = revision.load(); value.hooks = installed_hooks;
    value.submitted_outputs = outputs.submitted(s.epoch);
    const char* why = reason_text(s.reason);
    std::strncpy(value.detail, why, sizeof(value.detail) - 1);
    *out = value;
    return state_result(s.state);
}
int initialize(const MochizukiNativeInit* in) {
    if (!in || in->size < sizeof(*in) || in->version != MOCHI_NATIVE_ABI_VERSION || !in->host_module || !in->data_root || !in->data_root[0] || !in->config_text || !in->config_size || !in->admit || !in->settings_changed)
        return MOCHI_NATIVE_INVALID;
    std::lock_guard<std::mutex> lock(init_mutex);
    if (initialization_attempted) return host.host_module == in->host_module && data_root == in->data_root && host.user == in->user &&
        host.admit == in->admit && host.query_d3d12_states == in->query_d3d12_states && host.settings_changed == in->settings_changed &&
        initial_config.size() == in->config_size && initial_config.compare(0, initial_config.size(), in->config_text, in->config_size) == 0
        ? initialize_result : MOCHI_NATIVE_INVALID;
    std::string error;
    if (!accepted_config.accept(in->config_text, in->config_size, error)) return MOCHI_NATIVE_INVALID;
    initialization_attempted = true;
    host = *in;
    data_root = in->data_root;
    initial_config.assign(in->config_text, in->config_size);
    host.data_root = data_root.c_str();
    host.config_text = initial_config.data();
    host.config_size = initial_config.size();
    config_path = std::filesystem::absolute(std::filesystem::path(data_root) / L"dlssnr-amd.ini").lexically_normal().make_preferred().wstring();
    if (!nr::pe::set_data_root(host.data_root)) return initialize_result;
    // Install the immutable read boundary before install() parses any official settings.
    nr::config_input::reader.store(&config_input, std::memory_order_release);
    owner().configure(host.admit, host.user);
    // A resident hook must never point into an unloaded image, including failed/partial initialization.
    HMODULE pin = nullptr, host_pin = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                           reinterpret_cast<LPCWSTR>(&initialize), &pin) ||
        !GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                           reinterpret_cast<LPCWSTR>(host.host_module), &host_pin)) {
        owner().quarantine(mochi::native::Reason::Hooks); return initialize_result;
    }
    nr::gpu::recording_observer = &observe;
    try {
        uint32_t hooks = 0;
        const bool okay = install(host, &hooks);
        installed_hooks.store(hooks, std::memory_order_release);
        if (!okay) { owner().quarantine(mochi::native::Reason::Hooks); return initialize_result; }
        owner().initialize(); initialized = true; initialize_result = MOCHI_NATIVE_OK; return initialize_result;
    } catch (...) { owner().quarantine(mochi::native::Reason::Internal); return MOCHI_NATIVE_FAILED; }
}
int resume(uint64_t epoch) {
    return owner().resume(epoch) ? MOCHI_NATIVE_OK : state_result(owner().snapshot().state) == MOCHI_NATIVE_QUARANTINED
        ? MOCHI_NATIVE_QUARANTINED : MOCHI_NATIVE_INVALID;
}
int stop(uint64_t epoch) {
    if (!owner().stop(epoch)) return MOCHI_NATIVE_INVALID;
    nr::pe::menu::set_visible(false);
    return MOCHI_NATIVE_OK;
}
int poll(MochizukiNativeSnapshot* out) {
    {
      auto drain = owner().lock_drain();
      if (drain) try {
        Pending p = poll_native_owners();
        const auto held = resources.poll();
        p.tickets += held.pending;
        std::unique_lock<std::mutex> lock(ticket_mutex, std::try_to_lock);
        if (!lock.owns_lock()) { ++p.workers; }
        else {
            tickets.erase(std::remove_if(tickets.begin(), tickets.end(), [](const nr::gpu::Ticket& t) {
                return t->strict_ready();
            }), tickets.end());
            p.tickets += tickets.size();
            for (const auto& t : tickets) {
                std::lock_guard<std::mutex> ticket_lock(t->mutex);
                p.unknown = p.unknown || t->unknown_submit;
            }
        }
        drain.finish(p.tails, p.tickets, p.workers);
        if (held.unknown) drain.quarantine(mochi::native::Reason::ProviderLifetime);
        else if (p.unknown) drain.quarantine(mochi::native::Reason::GpuCompletionUnknown);
        else if (provider_handoffs.pending()) drain.reason(mochi::native::Reason::ProviderLifetime);
      } catch (...) { drain.quarantine(mochi::native::Reason::Internal); }
    }
    return snapshot(out);
}
int controls(int visible) {
    if (!initialized) return MOCHI_NATIVE_INVALID;
    if (visible && owner().snapshot().state != mochi::native::State::Active) return MOCHI_NATIVE_UNSUPPORTED;
    nr::pe::menu::set_visible(visible != 0); return MOCHI_NATIVE_OK;
}
int config_changed(uint64_t value, const char* text, size_t size) {
    const auto s = owner().snapshot();
    if (s.state != mochi::native::State::Idle && s.state != mochi::native::State::Drained) return MOCHI_NATIVE_PENDING;
    std::string error;
    if (!accepted_config.accept(text, size, error)) return MOCHI_NATIVE_INVALID;
    if (!environment_requested) {
        char env[128]{};
        const DWORD length = GetEnvironmentVariableA("DLSSNR_MODEL", env, sizeof env);
        const auto document = accepted_config.capture();
        const int selected = length && length < sizeof env ? mochi::native::document_network(*document, env) : -1;
        if (selected >= 0 && selected != mochi::native::document_network(*document)) {
            lemmy::store::WindowsOps ops{std::filesystem::path(config_path)};
            bool changed = false;
            if (!mochi::native::publish_network(ops, selected, error, changed)) {
                nr::pe::log("[nr] DLSSNR_MODEL request could not be published: %s", error.c_str());
                return MOCHI_NATIVE_FAILED;
            }
            environment_requested = true;
            // Even a concurrent identical publication needs the host to validate its
            // model dependencies before Resume; it is not this accepted document.
            settings_changed();
            nr::pe::log("[nr] DLSSNR_MODEL requested %s; awaiting host asset validation", nr::network_label(selected));
            return MOCHI_NATIVE_PENDING;
        }
        environment_requested = true;
        if (length && selected < 0) nr::pe::log("[nr] DLSSNR_MODEL is not a supported network codename; the accepted INI is used");
    }
    nr::pe::touch_config(); revision.store(value); return MOCHI_NATIVE_OK;
}
} // namespace
mochi::native::AdmissionGate& owner() { static auto* gate = new mochi::native::AdmissionGate; return *gate; }
void observe(const nr::gpu::Ticket& t) {
    if (!t || !owner().owns_thread()) return;
    { std::lock_guard<std::mutex> guard(t->mutex); t->allow_fallback = false; }
    std::lock_guard<std::mutex> guard(ticket_mutex);
    tickets.erase(std::remove_if(tickets.begin(), tickets.end(), [](const auto& old) { return old->strict_ready(); }), tickets.end());
    if (std::find(tickets.begin(), tickets.end(), t) == tickets.end()) tickets.push_back(t);
}
void fault(mochi::native::Reason reason) { owner().set_reason(reason); }
void produced(const nr::gpu::Ticket& ticket) {
    if (ticket && owner().owns_thread()) outputs.record(owner().snapshot().epoch, ticket);
}
void settings_changed() { if (host.settings_changed) host.settings_changed(host.user); }
bool query_states(const void* p, uint32_t states[5]) {
    if (host.query_d3d12_states && host.query_d3d12_states(host.user, p, states)) return true;
    fault(mochi::native::Reason::StateContract); return false;
}
void hold_resource(IUnknown* resource, const nr::gpu::Ticket& ticket) {
    if (!resource) return;
    resource->AddRef();
    resources.record(resource, std::shared_ptr<void>(resource, [](void* p) { static_cast<IUnknown*>(p)->Release(); }), ticket);
    observe(ticket);
}
bool writable_resource(IUnknown* resource) { return !resource || resources.can_write(resource); }
void hold_ffx_dispatch(const void* context, uint64_t frame, ID3D12Resource* resource) {
    hold_resource(resource, provider_handoffs.prepare(mochi::native::ProviderUse::FfxDispatch, context, frame, resource));
}
void observe_ffx_dispatch(const void* context, uint64_t frame, ID3D12GraphicsCommandList* list) {
    if (list && provider_handoffs.pending()) provider_handoffs.dispatch(context, frame, nr::asi::hudcap::d3d12_recording(list));
}
void hold_ffx_ui(const void* context, uint64_t frame, ID3D12Resource* resource) {
    hold_resource(resource, provider_handoffs.prepare(mochi::native::ProviderUse::FfxUiCopy, context, frame, resource));
}
void observe_provider_copy(ID3D12GraphicsCommandList* list, ID3D12Resource* source) {
    if (list && source && provider_handoffs.pending()) provider_handoffs.copied(source, nr::asi::hudcap::d3d12_recording(list));
}
void record_d3d11(ID3D11DeviceContext* context, IUnknown* a, IUnknown* b) {
    nr::gpu::Ticket ticket;
    ID3D11Device* device = nullptr;
    ID3D11Device5* device5 = nullptr;
    ID3D11DeviceContext4* context4 = nullptr;
    ID3D11Fence* fence = nullptr;
    if (context) context->GetDevice(&device);
    if (device && SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&device5))) &&
        SUCCEEDED(context->QueryInterface(IID_PPV_ARGS(&context4))) &&
        SUCCEEDED(device5->CreateFence(0, D3D11_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))) &&
        SUCCEEDED(context4->Signal(fence, 1))) {
        ticket = std::make_shared<nr::gpu::Recording>();
        auto kept = std::shared_ptr<ID3D11Fence>(fence, [](auto* f) { f->Release(); });
        fence = nullptr;
        ticket->submitted([kept] { const auto done = kept->GetCompletedValue(); return done != UINT64_MAX && done >= 1; });
        ticket->seal(); // immediate-context submission is not an executable command list exposed to the game
        observe(ticket);
    } else fault(mochi::native::Reason::ProviderLifetime);
    if (fence) fence->Release();
    if (context4) context4->Release();
    if (device5) device5->Release();
    if (device) device->Release();
    hold_resource(a, ticket); hold_resource(b, ticket);
}
} // namespace nr::embedded

extern "C" __declspec(dllexport) int MOCHI_NATIVE_CALL MochizukiNativeGetApi(uint32_t version, MochizukiNativeApi* out) {
    if (!out || out->size < sizeof(*out) || version != MOCHI_NATIVE_ABI_VERSION) return MOCHI_NATIVE_INVALID;
    *out = {sizeof(*out), MOCHI_NATIVE_ABI_VERSION, &nr::embedded::initialize, &nr::embedded::resume,
        &nr::embedded::stop, &nr::embedded::poll, &nr::embedded::snapshot, &nr::embedded::controls,
        &nr::embedded::config_changed};
    return MOCHI_NATIVE_OK;
}
