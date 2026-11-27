#pragma once

/* MochizukiNrRuntime.dll's own C exports, beside LmxxfNrGetApi (LmxxfNrApi.h, which this header leaves untouched, so
 * the lmxxf runtime and hosts that know only that ABI are unaffected). A host resolves each export with
 * GetProcAddress; a missing one means an older runtime.
 *
 * Versioning: every struct starts with struct_size, which the caller sets to the size of the struct it knows. A
 * reader uses a field only when struct_size >= offsetof(field) + sizeof(field), so a shorter struct (an older caller)
 * leaves the later fields at their defaults and a longer one (a newer caller) is accepted. Fields are only ever
 * appended, and no struct has implicit padding before its last field (explicit reserved fields fill any gap). A
 * function that fills a struct writes the whole fields that fit into the caller's struct_size, leaves anything past
 * them untouched (zero-initialise it) and sets struct_size to the end of the last field it wrote, never to its own
 * sizeof: tail padding (MochizukiNrInfo has 4 bytes after network_dispatches) is where the next field goes, so a
 * newer host must not take it for a field an older runtime wrote.
 *
 * LMXXF_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK, for this runtime: when the network fails on a frame, the frame's
 * original colour is passed through to Super Resolution; the output is never zeros. */

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C"
{
#endif

/* MochizukiNrGetFeatures bits. ANY_QUEUE: the runtime follows whichever queue executes the list, so a queue change
 * needs no new session. */
#define MOCHIZUKI_NR_FEATURE_FAST_SINGLE 8u /* supports Method4 single-result request; admission remains per runtime */
#define MOCHIZUKI_NR_FEATURE_IDLE_RELEASE 32u
#define MOCHIZUKI_NR_FEATURE_STRICT_PREPARE 64u /* actual requested model key, no command recording or frame job */
#define MOCHIZUKI_NR_SETTINGS_SEMANTICS_010 110u
/* These are versioned ABI meanings, not nr::RuntimeConfig.network or NetworkChoice values. */
enum MochizukiNrNetworkChoice010 {
    MOCHIZUKI_NR_NETWORK_INHERIT = 0,
    MOCHIZUKI_NR_NETWORK_SILVER = 1,
    MOCHIZUKI_NR_NETWORK_SMALL = 2,
    MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED = 3,
    MOCHIZUKI_NR_NETWORK_SILVER_OPTIMIZED = 4,
    MOCHIZUKI_NR_NETWORK_EXPERIMENTAL = 5, /* retired input: canonical Small FP8 */
    MOCHIZUKI_NR_NETWORK_LEGACY_INT4 = 6 /* retired input: canonical Silver Aardwold */
};
static inline uint32_t MochizukiNrCanonicalNetwork010(uint32_t value)
{
    return value==5u?2u:value==6u?1u:value<=4u?value:0u;
}
#define MOCHIZUKI_NR_LAYERS_INHERIT UINT32_MAX
/* ReleaseIdle consumes context only on RELEASED. BUSY leaves the original healthy session
 * intact. Any other nonzero return requires quarantine with no retry or Destroy.
 * Invoke only under exclusive ownership on a worker, after every consumer/continuation
 * has been submitted. Supply strongly held actual ID3D12CommandQueue pointers,
 * including the creation queue. Keep the DLL loaded until the call returns and keep
 * it loaded with a quarantined session. The legacy function table is unchanged. */
#define MOCHIZUKI_NR_IDLE_RELEASED 0
#define MOCHIZUKI_NR_IDLE_BUSY 2
#define MOCHIZUKI_NR_FEATURE_DATA_ROOT 16u /* Create flag DATA_ROOT binds assets_directory for this runtime process */
#define MOCHIZUKI_NR_FEATURE_STAGE_TIMING 4u /* optional completed whole-Stage/bridge timing fields */
#define MOCHIZUKI_NR_INFO_COLOUR_BYTES 624u /* published prefix before completed timing */
#define MOCHIZUKI_NR_INFO_TIMING_BYTES 728u
#define MOCHIZUKI_NR_INFO_COMPLETION_BYTES 840u
#define MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES 856u
#define MOCHIZUKI_NR_DIAGNOSTIC_PREPARED 1u
#define MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED 2u
#define MOCHIZUKI_NR_DIAGNOSTIC_MODEL_APPLIED 4u
#define MOCHIZUKI_NR_DIAGNOSTIC_PREPARED_RESET 8u
#define MOCHIZUKI_NR_TIMING_STAGE_VALID 1u
#define MOCHIZUKI_NR_TIMING_BRIDGE_VALID 2u
#define MOCHIZUKI_NR_FEATURE_ANY_QUEUE 1u
#define MOCHIZUKI_NR_FEATURE_OBSERVED_WORK 2u /* fast_real_passes counts observed applied model passes after actual submit */

    /* One later pass's model controls (MochizukiNrControls::pass[0] is pass 2, pass[1] is pass 3). */
    typedef struct MochizukiNrPassControls
    {
        uint32_t used;           /* 0: the pass inherits pass 1's controls with local_tone 0 (the default) */
        uint32_t style;          /* as MochizukiNrControls::style */
        float intensity;         /* 0..2, default 1 */
        float local_tone;        /* 0..2, default 0: tone re-applied on every pass compounds */
        float local_structure;   /* 0..2, default 1 */
        float skin_structure;    /* -1..2, default -1 */
        uint32_t automatic_mask; /* default 1 */
        uint32_t reserved;
    } MochizukiNrPassControls;

    /* The model's controls. Every value is sanitised by the runtime: NaN or infinity becomes the default, anything
     * else is clamped to the range given. Detail strength, colour strength, model scale and passes come with each
     * frame in LmxxfNrFrameInfo. */
    typedef struct MochizukiNrControls
    {
        uint32_t struct_size;
        uint32_t flags;          /* none defined yet: 0 */
        float intensity;         /* 0..2, default 1; above 1 raises the luminance ratio */
        uint32_t style;          /* 0 standard (default), 1 natural, 2 cinematic */
        float local_tone;        /* 0..2, default 1 */
        float local_structure;   /* 0..2, default 1 */
        float skin_structure;    /* -1..2, default -1 (follows local_structure); needs automatic_mask */
        uint32_t automatic_mask; /* default 1 */
        float max_ratio;         /* highlight guard, 1..8, default 2 */
        float history_strength;  /* 0..1, default 1; with motion vectors only */
        float white_point;       /* 0.01..100, default 1; linear input only */
        uint32_t apply_model;    /* default 1; 0 runs the network at full cost and shows the original */
        uint32_t linear_input;   /* 0 auto (float formats are linear, default), 1 on, 2 off; rebuilds the network */
        uint32_t max_passes;     /* 0 (default): the frame's passes; else 1..30, at least the frame's; rebuilds */
        /* Dynamic resolution. 0 exact (the default here and in a zeroed struct): the network is built for the
         * frame's render subrect, so every change of it rebuilds. 1 auto (the host's default, through
         * MochizukiDynamicResolution): as exact until a subrect smaller than the colour texture comes, then a
         * bucket (per axis the largest subrect seen rounded up to 64, within the texture) that only grows, except
         * after 30 s of frames of one colour texture whose subrects all stay at least 128 px inside it on both
         * axes. 2 always: the bucket for every frame, within the largest texture seen. Above 2 runs as 0, and so do
         * 1 and 2 while the motion vectors' format cannot be blitted. */
        uint32_t drs_mode;
        uint32_t reserved[3];
        MochizukiNrPassControls pass[2]; /* passes 2 and 3 */
        /* Preprocess (mochizuki0323's 729a05d): the picture the network is shown is changed before it runs and every
         * change is taken back out of its answer, so it changes how the network edits the frame. 0 (the default)
         * records nothing; the first frame with it on rebuilds the network once, able to run it. */
        uint32_t preprocess;
        uint32_t preprocess_exposure; /* 0 off, 1 auto (default: histogram auto exposure), 2 fixed: bias alone */
        float preprocess_bias_ev;     /* -8..8, default 0 */
        uint32_t preprocess_curve;    /* 0 none, 1 neutral, 2 reinhard, 3 filmic (default), 4 gt, 5 aces, 6 agx */
        float preprocess_contrast;    /* about mid grey, 0.5..2, default 1 */
        float preprocess_saturation;  /* 0.05..2, default 1 */
        /* With LMXXF_NR_FRAME_FLAG_ANTI_HALO: how far past the first pass's local range a pixel may go, as a
         * fraction of it: 0..0.5, default 0.05 (also for a host whose struct ends before it). */
        float anti_halo_margin;
        /* Below 100% model scale, how the model's result is enlarged to the frame: 0 matched residual (default),
         * 1 edge-aware, 2 classic. Per frame, no rebuild. */
        uint32_t enlarge_mode;
        uint32_t classic_scaler;    /* with enlarge_mode 2: 0 bilinear, 1 Catmull-Rom (default), 2 Lanczos3, 3 FSR1 */
        uint32_t noise_every_frame; /* frames without motion vectors: the noise seed moves every frame; default 0 */
        /* Upstream's RenoDX stage: the network inside RenoDX's encode and composition, with the reno_* controls
         * below in place of the model controls above, whose passes, detail and colour strength, model scale, highlight
         * guard, white point, enlargement and pass extras it does not use. Default 1 (OptiScaler always sends 1);
         * 0 runs the network on its own, as before the stage. A change rebuilds the network. */
        uint32_t renodx;
        /* MochizukiRenoOptions.inc, in this order: RenoDX's own settings, sanitised to its ranges. Passes past 4
         * take pass 4's controls (reno_pass_*_2). */
        uint32_t reno_nr_enabled;
        float reno_intensity;
        uint32_t reno_style;
        float reno_local_tone;
        float reno_local_structure;
        float reno_skin_structure;
        uint32_t reno_auto_mask;
        uint32_t reno_skin_independent;
        uint32_t reno_passes;
        uint32_t reno_unlock_passes;
        uint32_t reno_chained_history;
        float reno_pass_transfer_0;
        float reno_pass_color_0;
        float reno_pass_intensity_0;
        uint32_t reno_pass_follow_0;
        uint32_t reno_pass_style_0;
        float reno_pass_local_tone_0;
        float reno_pass_local_structure_0;
        float reno_pass_skin_structure_0;
        uint32_t reno_pass_auto_mask_0;
        float reno_pass_transfer_1;
        float reno_pass_color_1;
        float reno_pass_intensity_1;
        uint32_t reno_pass_follow_1;
        uint32_t reno_pass_style_1;
        float reno_pass_local_tone_1;
        float reno_pass_local_structure_1;
        float reno_pass_skin_structure_1;
        uint32_t reno_pass_auto_mask_1;
        float reno_pass_transfer_2;
        float reno_pass_color_2;
        float reno_pass_intensity_2;
        uint32_t reno_pass_follow_2;
        uint32_t reno_pass_style_2;
        float reno_pass_local_tone_2;
        float reno_pass_local_structure_2;
        float reno_pass_skin_structure_2;
        uint32_t reno_pass_auto_mask_2;
        float reno_color_strength;
        float reno_transfer_strength;
        float reno_chroma_clamp_stops;
        uint32_t reno_transfer_mode;
        float reno_style_highlight_guard;
        uint32_t reno_detail_stability;
        float reno_resolution_scale;
        uint32_t reno_follow_input_res;
        uint32_t reno_look_upsample;
        uint32_t reno_look_mode;
        float reno_look_strength;
        float reno_look_brighten;
        float reno_look_darken;
        float reno_look_colour;
        float reno_look_hue;
        float reno_look_shadows;
        float reno_look_midtones;
        float reno_look_highlights;
        float reno_look_max_brighten;
        float reno_look_max_darken;
        float reno_look_max_colour;
        float reno_look_tone;
        float reno_look_detail;
        float reno_look_detail_radius;
        float reno_look_halo;
        float reno_look_halo_bright;
        uint32_t reno_look_stabilize;
        float reno_look_stabilize_ms;
        uint32_t reno_look_stabilize_detail;
        uint32_t reno_sdr_black_restore;
        uint32_t reno_display_pedestal;
        uint32_t reno_codec_mode;
        uint32_t reno_neural_floor_guard;
        uint32_t reno_source_encoding;
        float reno_linear_unit_nits;
        float reno_proxy_anchor_nits;
        float reno_paper_white_scale;
        float reno_diffuse_white_nits;
        float reno_pq_calibration;
        uint32_t reno_feed_mode;
        uint32_t reno_norm_governor;
        uint32_t reno_norm_cut_aware;
        float reno_norm_attack_stops;
        float reno_norm_release_stops;
        float reno_norm_slew_stops;
        float reno_mvec_scale_x;
        float reno_mvec_scale_y;
        /* Natural and Cinematic graded after the network, as NVIDIA's DLL does (upstream 0.0.7's Style Grade):
         * 1 (default, also for a host whose struct ends before it), 0 the picture these styles had before. Per
         * frame, no rebuild. */
        uint32_t style_grade;
        /* 1.1: all fields below are read only when the complete tail fits and settings_semantics is 110.
         * A zero/absent discriminator preserves the legacy caller's defaults; it does not mean a different model.
         * Retired Experimental/legacy INT4 wire inputs migrate to official Small/Silver respectively;
         * they never select private weights, shaders or graph extensions. */
        uint32_t settings_semantics;
        uint32_t network_choice;             /* MochizukiNrNetworkChoice010; default INHERIT */
        uint32_t optimized_layers;           /* 0 Quality, 1 Balanced, 2 Performance, 3 Ultra; UINT32_MAX inherit */
        uint32_t history_f16;                 /* 1: 16-bit history (default), 0: 32-bit */
        uint32_t style_grade_acceleration;    /* default 1 */
        uint32_t pre_history;                 /* default 1; motion availability still governs actual history */
        uint32_t seed_fixed;                  /* default 0; explicit seed policy for the new core */
    } MochizukiNrControls;
#define MOCHIZUKI_NR_CONTROLS_010_BYTES (offsetof(MochizukiNrControls, seed_fixed) + sizeof(uint32_t))

    /* What the session is doing, for a menu. Safe to ask from any thread, at any rate. */
    /* Append-only Fast telemetry. SUBMITTED means this frame recorded Fast
       commands and its real Vulkan queue submit succeeded; it is not a pixel
       quality assertion or a GPU-completion fence. UNKNOWN is not "off". */
    enum MochizukiNrFastState {
        MOCHIZUKI_NR_FAST_UNKNOWN = 0, MOCHIZUKI_NR_FAST_DISABLED = 1,
        MOCHIZUKI_NR_FAST_NEUTRAL = 2, MOCHIZUKI_NR_FAST_WAITING = 3,
        MOCHIZUKI_NR_FAST_UNAVAILABLE = 4, MOCHIZUKI_NR_FAST_SUBMITTED = 5
    };
    enum MochizukiNrFastReason {
        MOCHIZUKI_NR_FAST_NONE = 0, MOCHIZUKI_NR_FAST_PREPARING = 1,
        MOCHIZUKI_NR_FAST_NETWORK_BUILDING = 2, MOCHIZUKI_NR_FAST_INVALID_INPUT = 3,
        MOCHIZUKI_NR_FAST_UNSUPPORTED_INPUT = 4, MOCHIZUKI_NR_FAST_SESSION_NOT_READY = 5,
        MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE = 6, MOCHIZUKI_NR_FAST_NOT_RECORDED = 7,
        MOCHIZUKI_NR_FAST_NOT_SUBMITTED = 8, MOCHIZUKI_NR_FAST_RECORD_FAILED = 9,
        MOCHIZUKI_NR_FAST_CANCELLED = 10, MOCHIZUKI_NR_FAST_SESSION_FAILED = 11,
        MOCHIZUKI_NR_FAST_HOST_BYPASS = 12, MOCHIZUKI_NR_FAST_STALE = 13,
        MOCHIZUKI_NR_FAST_SETTINGS_CHANGED = 14, MOCHIZUKI_NR_FAST_MODEL_BYPASSED = 15,
        MOCHIZUKI_NR_FAST_WAITING_FRAME = 16, MOCHIZUKI_NR_FAST_BUFFERS_UNAVAILABLE = 17
    };
    enum MochizukiNrInterleavedState {
        MOCHIZUKI_NR_IL_UNKNOWN=0, MOCHIZUKI_NR_IL_OFF=1, MOCHIZUKI_NR_IL_WAITING=2,
        MOCHIZUKI_NR_IL_SUBMITTED=3, MOCHIZUKI_NR_IL_UNAVAILABLE=4
    };
    enum MochizukiNrInterleavedFlags {
        MOCHIZUKI_NR_IL_ACTIVE=1, MOCHIZUKI_NR_IL_MOTION=2,
        MOCHIZUKI_NR_IL_DEPTH=4, MOCHIZUKI_NR_IL_RESET=8
    };
    enum MochizukiNrModelKind
    {
        MOCHIZUKI_NR_MODEL_UNKNOWN = 0, MOCHIZUKI_NR_MODEL_SMALL = 1,
        MOCHIZUKI_NR_MODEL_CLASSIC = 2, MOCHIZUKI_NR_MODEL_EXPERIMENTAL = 3,
        MOCHIZUKI_NR_MODEL_INT4 = 4
    };
    enum MochizukiNrModelIdentityFlags
    {
        MOCHIZUKI_NR_MODEL_RESOLVED = 1, MOCHIZUKI_NR_MODEL_BASE_PINNED = 2,
        MOCHIZUKI_NR_MODEL_AUX_PINNED = 4
    };
    typedef struct MochizukiNrInfo
    {
        uint32_t struct_size;
        uint32_t building;            /* 1 while a network is being built */
        uint32_t frame_w, frame_h;    /* the network's frame extent; 0 before the first network */
        uint32_t model_w, model_h;    /* the extent the network runs at (model scale applied) */
        uint32_t max_passes;          /* the passes the current network was built for */
        uint32_t motion_refused_dxgi; /* DXGI format of motion vectors that were refused (running without history) */
        float gpu_ms_median;          /* legacy network callback GPU time; zero means unavailable (not whole Stage) */
        float gpu_ms_p95;
        float build_seconds;           /* the last network build */
        uint32_t reserved0;            /* 0; keeps frames 8-aligned without implicit padding */
        uint64_t frames;               /* frames run in this session */
        uint32_t history_consumed_pct; /* of the last 64 frames, those that used the history */
        uint32_t failed;               /* 1: the session failed; last_error says why */
        char last_error[256];
        uint32_t network_dispatches; /* the network's dispatches in the last frame (all passes) */
        float preprocess_ev;         /* the preprocess's auto exposure in EV, bias included; NaN when not metering */
        float white_point; /* the white point the last frame used, the game's exposure applied (linear colour) */
        /* While building: 1 planning, 2 reading the weights, 3 uploading them, 4 making the pipelines (build_done of
           build_total), 5 finishing, 6 the RX 7000's pipeline check (once per driver); 0 otherwise. */
        uint32_t build_stage;
        uint32_t build_done, build_total;
        uint32_t renodx_effective; /* 1: the network the frames run on is the RenoDX stage's */
        /* The session's network: 0 the FP8 one (RX 9000), 1 the RDNA3 one on FP16 matrices, compiled by the driver
           (RX 7000, experimental), 2 the RDNA3 one from ACO's gfx11 machine code. */
        uint32_t network;
        /* H025: older runtimes end at 352. A reader must require the whole
           extension through fast_observed_tick before interpreting Fast status. */
        uint32_t fast_state, fast_reason;
        uint32_t fast_requested_passes;
        uint32_t fast_real_passes; /* OBSERVED_WORK: applied output passes after submit; never warmup/estimates */
        uint64_t fast_settings_key; /* exact requested controls, never an admission flag */
        uint64_t fast_frame_id;     /* latest PrepareFrame attempt, including refused frames */
        uint64_t fast_observed_tick; /* GetTickCount64; zero means no observation */
        /* 1.1 extension; previous runtimes end at byte 392. Identity belongs to
           the installed runtime, never to the requested model setting. PINNED
           means the file was SHA-256 hashed under a write/delete-denying handle
           held throughout weight loading. No hash means unknown, not a match. */
        uint32_t active_model, model_identity_flags;
        uint64_t model_generation;
        uint64_t model_bytes, auxiliary_bytes;
        char model_sha256[68], auxiliary_sha256[68]; /* 64 lowercase hex + NUL; explicit alignment */
        /* Last VRAM admission snapshot, not continuously sampled current usage.
           flags: 1 real D3DKMT usage/budget, 2 synthetic test-hook budget.
           reason: 0 no refusal, 1 budget refusal, 2 allocation failure (zero retry tick means stopped),
                   3 exhausted allocation retries, waiting for sustained real budget headroom. */
        uint32_t memory_flags, memory_reason;
        uint64_t memory_usage_bytes, memory_budget_bytes, memory_required_bytes;
        uint64_t memory_observed_tick, memory_retry_tick;
        uint64_t model_settings_generation; /* PrepareFrame settings snapshot; pending requests do not relabel current work */
        /* 1.3.7: exact prepared-job controls; bit 0 means the applied route has
           nonzero colour strength. No inference from the other route's slider. */
        uint32_t prepared_colour_flags;
        uint32_t reserved_colour;
        /* 1.4.0: append-only completed GPU timings. Flags describe the latest
           matching completed job. Counts/median/p95 cover up to 120 unique
           valid completions of ONE identity/class. Zero with flags clear is
           unknown, not a measured 0 ms. Legacy network fields stay separate. */
        uint32_t timing_flags, stage_samples, bridge_samples, timing_passes;
        uint32_t timing_dispatches, timing_class; /* class bit0: reset, bit1: RenoDX Stage */
        float stage_ms_median, stage_ms_p95, bridge_ms_median, bridge_ms_p95;
        uint64_t timing_session, timing_job, timing_frame;
        uint64_t timing_model_generation, timing_settings_generation;
        uint32_t timing_width, timing_height;
        uint64_t timing_completed_serial; /* successful submit serial, never an accessor-read counter */
        float timing_stage_ms, timing_bridge_ms; /* latest completed job; require respective flag */
        /* The timing prefix ends at byte 728. Append-only 1.5.5 diagnostics:
           completion is a successful existing Vulkan slot-fence observation,
           independent of timestamp-query support. It is not display evidence.
           completed_observed_tick is CPU observation time, not GPU elapsed time.
           prepared_* identifies the latest successful PrepareFrame; match its
           prepared_frame to fast_frame_id before labeling the current attempt. */
        uint32_t completion_flags, prepared_reset_mask;
        uint64_t prepared_session, prepared_job, prepared_frame;
        uint64_t prepared_model_generation, prepared_settings_generation;
        uint64_t completed_session, completed_job, completed_frame, completed_serial;
        uint64_t completed_observed_tick, completed_model_generation, completed_settings_generation;
        uint32_t completed_reset_mask, reserved_completion;
        /* Complete extension ends at byte 840. Controls/API table unchanged. */
        /* 1.5.5 live diagnostics: same atomic attempt as fast_frame_id,
           fast_observed_tick and fast_real_passes. SUBMITTED confirms commands,
           not GPU completion. flags describe the actual Stage record branch;
           real passes include Interleaved slot initialization, not reset warm-up
           dispatches. Older 840-byte readers remain supported. */
        uint32_t interleaved_state, interleaved_requested_passes;
        uint32_t interleaved_preset, interleaved_flags;
    } MochizukiNrInfo;

    /* All but GetFeatures return an LmxxfNrStatus. SetControls takes effect on the next PrepareFrame; call it on the
     * thread that calls PrepareFrame. It never fails the session. */
    typedef int32_t (*PFN_MochizukiNrSetControls)(void* context, const MochizukiNrControls* controls);
    typedef int32_t (*PFN_MochizukiNrGetInfo)(void* context, MochizukiNrInfo* info);
    typedef int32_t (*PFN_MochizukiNrGetControlDefaults)(MochizukiNrControls* controls);
    typedef int32_t (*PFN_MochizukiNrReleaseIdle)(void*, void* const*, uint32_t);
    typedef int32_t (*PFN_MochizukiNrPrepareModel)(void*, const void* frame_info);
    typedef uint32_t (*PFN_MochizukiNrGetFeatures)(void);
    /* The game's exposure for the frames that follow: what the frame's linear colour is multiplied by to be shown
     * (the upscaler's exposure texture, times its scale, over the pre-exposure). The white point becomes
     * MochizukiNrControls::white_point divided by it, so the network sees the frame at the brightness the game shows
     * it. 0, or a value that is not finite and positive, goes back to white_point alone. Call it before PrepareFrame
     * on the thread that calls it; it never fails the session. */
    typedef int32_t (*PFN_MochizukiNrSetExposure)(void* context, float exposure);

#ifdef _WIN32
#ifdef MOCHIZUKI_NR_RUNTIME_EXPORTS
#define MOCHIZUKI_NR_EXPORT __declspec(dllexport)
#else
#define MOCHIZUKI_NR_EXPORT __declspec(dllimport)
#endif
#else
#define MOCHIZUKI_NR_EXPORT
#endif

    MOCHIZUKI_NR_EXPORT int32_t MochizukiNrSetControls(void* context, const MochizukiNrControls* controls);
    MOCHIZUKI_NR_EXPORT int32_t MochizukiNrGetInfo(void* context, MochizukiNrInfo* info);
    MOCHIZUKI_NR_EXPORT int32_t MochizukiNrGetControlDefaults(MochizukiNrControls* controls);
    MOCHIZUKI_NR_EXPORT int32_t MochizukiNrReleaseIdle(void* context, void* const* queues, uint32_t count);
    MOCHIZUKI_NR_EXPORT uint32_t MochizukiNrGetFeatures(void);

#ifdef __cplusplus
}
#endif
