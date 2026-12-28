#pragma once

/* Versioned C ABI for MochizukiNrRuntime.dll.
 * The host and runtime use a C ABI. No STL, exceptions, or
 * CRT-allocated objects cross this boundary. x64 stdcall is the Windows default. */

#include <stdint.h>
#include <stddef.h> /* wchar_t in C hosts */

#ifdef __cplusplus
extern "C"
{
#endif

#define MZ_NR_ABI_VERSION 1u

/* Optional recovery when Vulkan enqueue or the session queue contract fails.
 * On recovery, EnqueueNetwork returns OK only after the private neural output was fully zeroed;
 * GetLastError then contains a recovery diagnostic. The caller must submit its
 * consumer before Retire, Drain, or Destroy. The runtime drains a changed
 * consumer queue before output reuse or destruction. A failed/uncertain clear
 * returns FAILED and the session must be rebuilt. */
#define MZ_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK (1u << 0)
/* Mochizuki: run the network as ACO's machine code from dlssnr-amd\aco\ (upstream's
   [Network] ACO Mode), where the driver offers VK_KHR_pipeline_binary; else, or without that folder, as before.
   Decided once a process, by the first session that starts. */
#define MZ_NR_CREATE_FLAG_ACO (1u << 1)

    enum MochizukiNrStatus
    {
        MZ_NR_OK = 0,
        MZ_NR_UNSUPPORTED_ABI = 1,
        MZ_NR_INVALID_ARGUMENT = 2,
        MZ_NR_NOT_IMPLEMENTED = 3,
        MZ_NR_UNAVAILABLE = 4,
        MZ_NR_FAILED = 5
    };

    enum MochizukiNrJobState
    {
        MZ_NR_JOB_NONE = 0,
        MZ_NR_JOB_PREPARED = 1,           /* Set by PrepareFrame; ready for RecordInputs */
        MZ_NR_JOB_PRODUCER_SUBMITTED = 2, /* Set by RecordInputs; producer recorded/submitted */
        MZ_NR_JOB_NR_ENQUEUED = 3,        /* EnqueueNetwork scheduled on queue */
        MZ_NR_JOB_NR_COMPLETE = 4,        /* EnqueueNetwork executed or completed */
        MZ_NR_JOB_CONSUMER_COMPLETE = 5,  /* Set by RecordOutputs; consumer recorded */
        MZ_NR_JOB_RETIRED = 6             /* Set by Retire or CancelUnsubmitted */
    };

    typedef struct MochizukiNrCapabilities
    {
        uint32_t struct_size;
        uint32_t abi_version;
        uint32_t max_input_width;
        uint32_t max_input_height;
        uint32_t history_supported; /* first product version: 0 */
        uint32_t overlap_supported; /* first product version: 0 */
        uint32_t graph_supported;   /* first product version: 0; EnqueueNetwork must not graph-wait */
        uint32_t hip_ready;         /* 1 once host+hsaco are loaded */
        uint32_t gfx1201_target;    /* 1 = this binary is for gfx1201 */
    } MochizukiNrCapabilities;

    typedef struct MochizukiNrCreateInfo
    {
        uint32_t struct_size;
        void* device; /* ID3D12Device* */
        void* queue;  /* ID3D12CommandQueue*; must match device */
        const wchar_t* assets_directory;
        uint32_t flags; /* MZ_NR_CREATE_FLAG_*; unknown bits are rejected */
    } MochizukiNrCreateInfo;

#define MZ_NR_FRAME_FLAG_STRENGTH (1u << 0)
#define MZ_NR_FRAME_FLAG_DEBUG_VIEW (1u << 1)
#define MZ_NR_FRAME_FLAG_CODEC_PASSTHROUGH (1u << 2)
/* Each pass reads its own output from the previous frame, warped by the motion fields below. */
#define MZ_NR_FRAME_FLAG_TEMPORAL (1u << 3)
/* With TEMPORAL: the smoothing below acts on the network's change to the frame, not on its whole output. */
#define MZ_NR_FRAME_FLAG_SMOOTH_RESIDUAL (1u << 4)
/* The model's NGX Style is in `style`. Without it mochizuki keeps Style 1, the one its kernels have built in. */
#define MZ_NR_FRAME_FLAG_STYLE (1u << 5)
/* Reuse the ViT part of the network where the picture has not changed (upstream's DLSS5_VIT_ADAPTIVE=1): faster on a
   still scene, recomputed in motion, slightly lossy. One pass only; with more it stays off. */
#define MZ_NR_FRAME_FLAG_VIT_REUSE (1u << 6)
/* The 1080 tier on 1920x1088 instead of NVIDIA's 1920x1152 (DLSS5_NETWORK_1080_ROWS=1088): about 4% faster, slightly
   lossy at the bottom rows. A change rebuilds the network. */
#define MZ_NR_FRAME_FLAG_COMPACT_1080 (1u << 7)
/* mochizuki only: upstream's CC_SILVER_AARDWOLD_OPTIMIZED (int4 mixed until 0.0.8.3), the 310.8 model made faster, at
   MochizukiNrControls::optimized_layers. Needs RDNA4, the session's ACO and dlssnr-amd\aco\optimized (with int4 layers
   also int4*\); its weights are made from dlssnr.bin on first use. Else CC_SILVER_AARDWOLD or the Quality level, and
   the log says why. A change rebuilds the network, the frames keeping the current one meanwhile while VRAM allows. */
#define MZ_NR_FRAME_FLAG_INT4 (1u << 8)
/* mochizuki, three passes: run two and extrapolate the third from them (upstream's DLSS5_MULTI_PASS_PREDICT): about a
   third less time, close to a real third pass. */
#define MZ_NR_FRAME_FLAG_PASS3_ESTIMATE (1u << 9)
/* mochizuki, two or three passes: where the frame looks like skin, the result goes back toward pass 1's (upstream's
   DLSS5_MULTI_PASS_SKIN_PROTECT), so faces do not take the extra passes. */
#define MZ_NR_FRAME_FLAG_SKIN_PROTECT (1u << 10)
/* mochizuki, two or three passes: a later pass sees the first pass's input with only the previous pass's local
   structure (upstream's cascade_detail_only), so passes add detail and do not stack the network's tone and colour
   shift. A change rebuilds the network. */
#define MZ_NR_FRAME_FLAG_CASCADE_DETAIL (1u << 11)
/* mochizuki, two or three passes: after the last, each pixel's luminance is held inside the range the first pass's
   answer has around it, so thin edges do not gain a rim that grows every pass. Per frame, no rebuild. */
#define MZ_NR_FRAME_FLAG_ANTI_HALO (1u << 12)
/* mochizuki: the 310.8 model (dlssnr-amd\dlssnr.bin) instead of 310.9's new one (dlssnr-small.bin, about a third
   faster, the default when it is there). int4 mixed exists for the 310.8 model only. A change rebuilds the network.
   mochizuki: the 71-block model instead of 310.9's 31-block Small one (upstream 0.44's 0.5x, in <weights>\small), which
   runs by default at any pass count when it is there. A change rebuilds the network. */
#define MZ_NR_FRAME_FLAG_ORIGINAL_MODEL (1u << 13)
/* Two or more passes: the first pass's answer as well, in MochizukiNrJob::first_pass_output, for person protection. A
   texture of the frame's size, readable after RecordOutputs as private_output is. Needs the job's full size; a runtime
   that has none this frame leaves it null. */
#define MZ_NR_FRAME_FLAG_FIRST_PASS (1u << 14)
/* mochizuki: the codec's white point measured from the frame's mean luminance (auto_white) instead of a fixed 1.0, on
   the encode and every decode, for games that hand very dark linear colour. Per frame, no rebuild. */
#define MZ_NR_FRAME_FLAG_AUTO_WHITE (1u << 15)
/* mochizuki, RDNA4 with the session's ACO: upstream's CC_SMALL_FP8_OPTIMIZED (CC_SMALL_FP8_EXPERIMENTAL until 0.1.0),
   310.9's new model made faster, the picture somewhat different, at MochizukiNrControls::small_optimized_layers (needs
   dlssnr-amd\aco\small-optimized*; its weights are made from dlssnr-small.bin on first use). Anything missing: the new
   model, and the log says why. A change rebuilds the network, as INT4. */
#define MZ_NR_FRAME_FLAG_EXPERIMENTAL (1u << 16)
/* mochizuki only: no job. The network for this frame, and its buffers, are built now under the usual VRAM check, so
   that a later frame like it runs at once. Only the colour's format and size are read (no command list, nothing
   recorded); the dynamic-resolution bucket and the float-format switch do not count it. OK once it is ready or its
   build has started; UNAVAILABLE when refused, which, unlike a frame's refusal, holds nothing back from the next
   frame. */
#define MZ_NR_FRAME_FLAG_RESERVE (1u << 17)
/* Mochizuki extension (Lemmylevni; after OpenNR 0.7.2's RESERVE took bit 17). The image goes straight to Present
   without later SR or FG. */
#define MOCHIZUKI_NR_FRAME_FLAG_TERMINAL_IMAGE (1u << 18)
#define MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID (1u << 19)
#define MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY (1u << 20)
/* A guide may be bound while optical flow is warming up. Older callers leave this bit clear. */
#define MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION (1u << 21)
/* Opt in to automatic detail stability on a post-SR frame with usable game vectors. */
#define MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL (1u << 22)
/* Only with MOCHIZUKI_NR_FEATURE_CURRENT_SILVER. Request a job-local verdict for the optional #503 pass. */
#define MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER (1u << 23)
/* Only when the runtime advertises TERMINAL_FALLBACK. Never valid for SR. */
#define MOCHIZUKI_NR_FRAME_FLAG_TERMINAL_FALLBACK (1u << 24)

    typedef struct MochizukiNrFrameInfo
    {
        uint32_t struct_size;
        uint64_t session_id;
        uint64_t frame_id;
        uint64_t list_generation;
        void* command_list; /* ID3D12GraphicsCommandList*; Record* do not Execute */
        uint32_t color_width;
        uint32_t color_height;
        void* color;             /* ID3D12Resource*; required for RecordInputs */
        uint32_t color_state;    /* D3D12_RESOURCE_STATES at RecordInputs */
        uint32_t flags;          /* MZ_NR_FRAME_FLAG_* (0 in legacy ABI v1) */
        float transfer_strength; /* Detail strength: 0..2, default 1.0; above 1 extrapolates */
        float color_strength;  /* Colour strength: mochizuki 0..2, mochizuki 0..4, default 1.0; above 1 extrapolates */
        uint32_t debug_view;   /* 0=normal, 1=proxy, 2=neural solo, 3=diff 20x, 4=tint */
        float model_scale;     /* 0.25..1.0, default 1.0 */
        uint32_t passes;       /* network runs per frame, each on the previous output: 1..3 (mochizuki 1..30), 0 = 1 */
        void* motion;          /* ID3D12Resource*, the game's motion vectors; required for TEMPORAL */
        uint32_t motion_state; /* D3D12_RESOURCE_STATES at RecordInputs */
        uint32_t motion_width; /* extent the vectors cover; 0 = color_width x color_height */
        uint32_t motion_height;
        float motion_scale_x; /* value * scale = pixels of that extent (the NGX and FFX convention) */
        float motion_scale_y;
        uint32_t reset; /* nonzero drops every pass's history this frame */
        /* TEMPORAL: where the last pass's output differs from its warped history by less than the threshold
           (colour units, 0..1), it is pulled toward the history, by the strength at no difference. 0 = off.
           SMOOTH_RESIDUAL applies the same rule to the output minus the frame's input, against that difference
           from the previous frame, and adds the result back to the input. */
        float smooth_threshold;
        float smooth_strength;
        /* With STYLE: NGX Style 0 Standard (NVIDIA's default), 1 Natural, 2 Cinematic. It is written into the
           kernels as they load, so a change rebuilds the network (a hitch of a second or two). */
        uint32_t style;
        /* mochizuki, TEMPORAL: the game's depth at the colour's extent. The history reads the motion vector at the
           nearest of five depth taps, so a silhouette takes the foreground's vector. Null: read at the pixel. A host
           talking to mochizuki sends struct_size without these (offsetof depth), as mochizuki takes only the sizes it
           knows. */
        void* depth;             /* ID3D12Resource*: D32, D32S8, R32 or D16 formats; others are left unread */
        uint32_t depth_state;    /* D3D12_RESOURCE_STATES at RecordInputs */
        uint32_t depth_inverted; /* nonzero: 1 is near (NGX DepthInverted) */
    } MochizukiNrFrameInfo;

    typedef struct MochizukiNrJob
    {
        uint32_t struct_size;
#if UINTPTR_MAX == UINT64_MAX
        /* Former x64 padding, only written for CHECK_SILVER and valid after successful PrepareFrame.
           1 means a current Silver Optimized job with continuous motion history. */
        uint32_t current_silver;
#endif
        void* handle;
        void* private_output; /* ID3D12Resource* for SR; null until PrepareFrame succeeds */
        /* ID3D12Resource*, with MZ_NR_FRAME_FLAG_FIRST_PASS. A host without it sends the struct_size up to here. */
        void* first_pass_output;
    } MochizukiNrJob;

    typedef struct MochizukiNrApi
    {
        uint32_t struct_size;
        uint32_t abi_version;
        int32_t (*QueryCapabilities)(MochizukiNrCapabilities* out);
        int32_t (*Create)(const MochizukiNrCreateInfo* info, void** context);
        int32_t (*Destroy)(void* context);
        int32_t (*PrepareSession)(void* context);
        int32_t (*PrepareFrame)(void* context, const MochizukiNrFrameInfo* info, MochizukiNrJob* job);
        int32_t (*RecordInputs)(void* context, void* job, void* command_list);
        int32_t (*EnqueueNetwork)(void* context, void* job, void* command_queue);
        int32_t (*RecordOutputs)(void* context, void* job, void* command_list);
        int32_t (*ExecuteAfterProducer)(void* context, void* job, void* command_queue);
        int32_t (*CancelUnsubmitted)(void* context, void* job);
        int32_t (*Poll)(void* context, void* job, uint32_t* state);
        int32_t (*Retire)(void* context, void* job);
        int32_t (*ResetHistory)(void* context);
        int32_t (*Drain)(void* context);
        int32_t (*GetStatus)(void* context, char* buf, uint32_t buf_chars);
        int32_t (*GetLastError)(char* buf, uint32_t buf_chars);
    } MochizukiNrApi;

#ifdef _WIN32
#ifdef MZ_NR_RUNTIME_EXPORTS
#define MZ_NR_EXPORT __declspec(dllexport)
#else
#define MZ_NR_EXPORT __declspec(dllimport)
#endif
#else
#define MZ_NR_EXPORT
#endif

    /* Sole export. Caller sets out->struct_size = sizeof(MochizukiNrApi) before the call. */
    MZ_NR_EXPORT int32_t MochizukiNrGetApi(uint32_t abi_version, MochizukiNrApi* out);

#ifdef __cplusplus
}
#endif
