#pragma once
// Resident v0.1.0 module ABI. No STL objects or ownership crosses this boundary.
#include <stdint.h>
#include <stddef.h>

#if defined(_WIN32)
#define MOCHI_NATIVE_CALL __cdecl
#else
#define MOCHI_NATIVE_CALL
#endif

#define MOCHI_NATIVE_ABI_VERSION 1u
enum MochizukiNativeResult {
    MOCHI_NATIVE_OK = 0, MOCHI_NATIVE_PENDING = 1, MOCHI_NATIVE_UNSUPPORTED = 2,
    MOCHI_NATIVE_QUARANTINED = 3, MOCHI_NATIVE_INVALID = 4, MOCHI_NATIVE_FAILED = 5
};
enum MochizukiNativeState {
    MOCHI_NATIVE_UNINITIALIZED = 0, MOCHI_NATIVE_IDLE = 1, MOCHI_NATIVE_ACTIVE = 2,
    MOCHI_NATIVE_DRAINING = 3, MOCHI_NATIVE_DRAINED = 4,
    MOCHI_NATIVE_STATE_QUARANTINED = 5, MOCHI_NATIVE_STATE_FAILED = 6
};
enum MochizukiNativeReason {
    MOCHI_NATIVE_REASON_NONE = 0, MOCHI_NATIVE_REASON_NOT_INITIALIZED = 1,
    MOCHI_NATIVE_REASON_CALLBACKS = 2, MOCHI_NATIVE_REASON_GPU_TICKETS = 3,
    MOCHI_NATIVE_REASON_PENDING_TAILS = 4, MOCHI_NATIVE_REASON_BUILD_WORKERS = 5,
    MOCHI_NATIVE_REASON_GPU_COMPLETION_UNKNOWN = 6, MOCHI_NATIVE_REASON_HOOKS = 7,
    MOCHI_NATIVE_REASON_STATE_CONTRACT = 8, MOCHI_NATIVE_REASON_STALE_EPOCH = 9,
    MOCHI_NATIVE_REASON_INTERNAL = 10, MOCHI_NATIVE_REASON_PROVIDER_LIFETIME = 11
};
enum MochizukiNativeHooks {
    MOCHI_NATIVE_HOOK_D3D12_EVALUATE = 1u, MOCHI_NATIVE_HOOK_VULKAN_EVALUATE = 2u,
    MOCHI_NATIVE_HOOK_D3D11_EVALUATE = 4u, MOCHI_NATIVE_HOOK_PRESENT = 8u
};

struct MochizukiNativeInit {
    uint32_t size;
    uint32_t version;
    uintptr_t host_module;
    // Resolved host data directory (module directory or the accepted executable
    // fallback). Initialize copies it synchronously; no borrowed string survives.
    const wchar_t* data_root;
    // The exact UTF-8 document used by the host's route/model/asset validation.
    // Copied synchronously; readers keep this immutable revision until a drained notification.
    const char* config_text;
    size_t config_size;
    void* user;
    // The exported NGX boundary's actual input states, in color/depth/motion/exposure/output order.
    // Return zero if the host cannot establish this contract; that evaluate bypasses NR visibly.
    int (MOCHI_NATIVE_CALL* query_d3d12_states)(void* user, const void* params, uint32_t states[5]);
    // Called under the native admission mutex for each NEW callback (never nested work or completion observers).
    // The host verifies its published route, request identity, settings revision and epoch atomically.
    int (MOCHI_NATIVE_CALL* admit)(void* user, uint64_t epoch);
    // Native controls published a changed INI atomically. Called after the settings-file mutex is released;
    // close admission and advance the shared host revision before any following recording.
    void (MOCHI_NATIVE_CALL* settings_changed)(void* user);
};
struct MochizukiNativeSnapshot {
    uint32_t size;
    uint32_t version;
    uint32_t state;
    uint32_t reason;
    uint64_t epoch;
    uint64_t admitted;
    uint64_t inflight;
    uint64_t pending_tails;
    uint64_t pending_gpu_tickets;
    uint64_t pending_workers;
    uint64_t config_revision;
    uint32_t hooks;
    uint32_t reserved;
    char detail[256];
    uint64_t submitted_outputs;
};
struct MochizukiNativeApi {
    uint32_t size;
    uint32_t version;
    int (MOCHI_NATIVE_CALL* Initialize)(const MochizukiNativeInit*);
    int (MOCHI_NATIVE_CALL* Resume)(uint64_t epoch);
    int (MOCHI_NATIVE_CALL* StopAdmission)(uint64_t epoch);
    int (MOCHI_NATIVE_CALL* PollDrain)(MochizukiNativeSnapshot*);
    int (MOCHI_NATIVE_CALL* GetSnapshot)(MochizukiNativeSnapshot*);
    int (MOCHI_NATIVE_CALL* SetControlsVisible)(int visible);
    // Call after the host atomically persists dlssnr-amd.ini, while drained.
    int (MOCHI_NATIVE_CALL* NotifyConfigChanged)(uint64_t revision, const char* text, size_t size);
};
typedef int (MOCHI_NATIVE_CALL* MochizukiNativeGetApiFn)(uint32_t, MochizukiNativeApi*);
