#pragma once
#include <cstdint>
#include <string>
#include "nr_fast.hpp"
namespace nr {
struct NativePlan {
    uint32_t width{}, height{}, reductions_x{}, reductions_y{};
    std::string text, model;
};
// Source and returned working dimensions are raster dimensions. Plan scalars
// preserve the recovered host order (height, width); pixels are never rotated.
// The network the plan walks: the 310.8 model (also preset 1 of the 310.9 DLL) or the
// 310.9 small model (preset 2, CC_SMALL_FP8): same layer shapes and kernels, fewer blocks.
enum class NetworkModel { Original, Small };
NativePlan make_native_plan(uint32_t source_width, uint32_t source_height,
                            NetworkModel model = NetworkModel::Original);

// Passes (fast) (nr_fast.hpp; Lemmylevni Edition): the network's answer strengthened after it, set by the host
// (MochizukiNrRuntime.cpp, dlssnr-amd.ini [Network] Fast *, re-read while the game runs). fast_applied(): what the last
// recording did - 0 off, 1 applied, 2 asked for but not on this route.
void set_fast_settings(const fast::Settings& s);
fast::Settings fast_settings();
void note_fast_applied(int state);
int fast_applied();
// The halo and glow guards on a later pass: 0 not asked for / not a later pass, 1 applied, 2 not on this route.
void note_guard_applied(int state);
int guard_applied();

// Reset warm-up (Lemmylevni Edition; dlssnr-amd.ini [Network] Reset Warm-up, read while the game runs;
// Runtime::record_engine / record_temporal): on a frame whose history starts again - the game's reset at a camera
// cut, a feature's first frame, a frame-size change - the network runs `runs` more times on that same frame, each
// with the run before's answer as its history and no motion, and the last answer is the one shown. The tone the
// network otherwise reaches over the next frames (the colour that shifts after every cut) is there from the cut's
// first frame. 0: off, NVIDIA's DLL's behaviour. Costs `runs` network runs on that one frame. warmups_taken(): how
// many frames were warmed since the last call.
constexpr int kResetWarmupDefault = 0;   // also when the ini does not have the key
void set_reset_warmup(int runs);
int reset_warmup();
void note_warmup();
uint64_t warmups_taken();
}
