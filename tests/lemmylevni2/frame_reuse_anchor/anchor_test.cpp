// Does the network's history and the motion it is given start from the same frame, with Mochizuki's Frame Reuse?
//
// BeliyG3's Optimizer FPS 2026.10.2 fixed this in its own temporal modes: after its motion chain restarted (a mode
// switch, a failed frame, a rebuilt job) NR kept a history from an older frame but got motion that reached only to
// a newer one, and for a few frames the picture drifted (a brightness shift, dark halos around lamps). Their rule:
// a network resets its history exactly when the motion it gets does not reach back to the frame it last ran on.
//
// This runs the REAL Frame Reuse stage (third_party/mochizuki/windows/src/core/nr_frame_reuse.cpp, unchanged) on a
// Vulkan stub (vk_stub.cpp: no GPU, only the order of the recordings), in the four modes our host builds
// (MochizukiNrRuntime.cpp, SelectFrameReuse) and the way it drives the stage (one record per frame, reset on the
// stage's first frame and when the host's job says so). A fake network notes where its last part is recorded; a
// network counts as run when that part is executed. At every network call:
//
//   reset            -> fine (the history starts again)
//   no reset         -> the frame its history holds must be (this frame - stage.gap()), the frame the motion reaches
//
// Scenarios: steady play; a host reset (scene cut, a job the host retires, a skipped frame: the host's continuity
// test); the stage's own restarts (a network part that cannot run on a compute-only list, a network that reports
// failure). The last two are not reachable from our host today (it never records on a compute-only list and its
// network never reports failure); they are run to show what the stage does if they ever become reachable.
//
// Mochizuki's wait recovery (OpenNR 0.7.2 5bcde34) zeroes the network's working memory between recordings and keeps
// the history images; it changes nothing the stage sees (the network call succeeds), so it has no scenario of its
// own: it is the steady scenario as far as these anchors go.
//
// Output: one line per mode x scenario, and exit 1 when a reachable path mismatches or the control (a skipped frame
// nobody resets for) does not. The unreachable restarts are reported (LATENT where they mismatch), not asserted.
#include "nr_frame_pair.hpp"
#include "nr_frame_reuse.hpp"
#include "nr_frame_reuse_policy.hpp"
#include "nrvk.hpp"
#include "vk_stub.h"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <set>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using nr::frame_reuse::Stage;
using nr::renodx::StageFrame;

namespace {

struct Mode
{
    uint32_t mode;      // [Mochizuki] Frame Reuse mode as SelectFrameReuse reads it
    uint32_t frames;    // frame_reuse_frames (unidirectional: period = frames + 1)
    const char* name;
};

enum class Event { None, HostReset, HostSkip, HostSkipNoReset, ComputeOnlyPart, NetworkFails };

struct Outcome
{
    int networks = 0, resets = 0, mismatches = 0;
    std::string first;
};

// Every event in `cb` and the secondaries it executes, in execution order.
void walk(VkCommandBuffer cb, const std::function<void(long long)>& note, int depth = 0)
{
    if (depth > 8)
        return;
    for (const auto& e : vkstub::events()[cb])
        if (e.kind == vkstub::Event::Execute)
            walk(e.secondary, note, depth + 1);
        else
            note(e.tag);
}

VkCommandBuffer new_list()
{
    VkCommandBufferAllocateInfo ai { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO };
    ai.commandBufferCount = 1;
    VkCommandBuffer cb {};
    vkAllocateCommandBuffers(VkDevice(uintptr_t(1)), &ai, &cb);
    return cb;
}

nr::ColourFrame image(VkFormat f, uint32_t w, uint32_t h)
{
    nr::ColourFrame c;
    VkImageCreateInfo ii { VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
    vkCreateImage(VkDevice(uintptr_t(1)), &ii, nullptr, &c.image);
    c.format = f;
    c.width = w;
    c.height = h;
    c.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT |
              VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    return c;
}

Outcome run(const nr::HostDevice& host, const std::string& shaders, const Mode& m, Event event, int at, int frames)
{
    using namespace nr::frame_reuse;
    const bool uni = mode_uni(m.mode), whole = mode_whole(m.mode);
    const uint32_t W = 320, H = 180;
    Stage::Config config;   // as SelectFrameReuse makes it
    config.width = W;
    config.height = H;
    config.frame_format = VK_FORMAT_R8G8B8A8_UNORM;
    config.guides = { W, H, W, H };
    config.period = uni ? m.frames + 1 : 2;
    config.bidi = !uni;
    config.bidi_whole = !uni && whole;
    config.uni_whole = uni && whole;
    config.delay = !config.bidi_whole;
    config.display_filter = !uni;
    config.context = true;
    config.fwd_check = false;
    config.stay_fixed = 6.f;
    Stage stage(host, config, shaders);

    const auto colour = image(VK_FORMAT_R8G8B8A8_UNORM, W, H);
    const auto motion = image(VK_FORMAT_R16G16_SFLOAT, W, H);
    const auto depth = image(VK_FORMAT_R32_SFLOAT, W, H);

    long long history = -1;   // the frame whose network last finished (its last part executed)
    Outcome out;
    bool hostResetNext = true;   // the stage's first frame: SelectFrameReuse sets frame.reset
    for (int f = 0; f < frames; ++f)
    {
        if (event == Event::HostSkipNoReset && f == at)
            continue;   // the control: a frame the stage never sees, and nobody tells it
        if (event == Event::HostSkip && f == at)
        {
            // The host's job for this frame never reaches the stage (declined, retired): its continuity test
            // (frame_id, 250 ms) resets the next one.
            hostResetNext = true;
            continue;
        }
        StageFrame sf;
        sf.colour = sf.output = colour;
        sf.motion = motion;
        sf.motion_scale_x = sf.motion_scale_y = 1.f;
        sf.depth = depth;
        sf.after_upscale = false;
        sf.reset = hostResetNext || (event == Event::HostReset && f == at);
        hostResetNext = false;
        const VkCommandBuffer head = new_list();
        const bool computeOnly = event == Event::ComputeOnlyPart && f == at;
        nrvk::ComputeOnly scope(computeOnly);
        const Stage::Complete complete = [&](VkCommandBuffer cmd, const StageFrame& in) -> uint32_t
        {
            // What has run before this network: earlier lists, then this list so far.
            long long now = history;
            walk(head, [&](long long tag) { now = tag; });
            ++out.networks;
            if (in.reset)
                ++out.resets;
            else if (now != f - (long long) stage.gap())
            {
                ++out.mismatches;
                if (out.first.empty())
                    out.first = "frame " + std::to_string(f) + ": history from frame " + std::to_string(now) +
                                ", motion reaches frame " + std::to_string(f - (long long) stage.gap()) + " (gap " +
                                std::to_string(stage.gap()) + "), no reset";
            }
            if (event == Event::NetworkFails && f == at)
                return nr::frame_pair::failed_calls;
            // The network's last part: where the host's record_engine_split puts it.
            const auto split = stage.split();
            VkCommandBuffer last = split.rest_count ? split.rest[split.rest_count - 1] : split.tail ? split.tail : cmd;
            if (std::getenv("ANCHOR_DEBUG"))
                std::fprintf(stderr, "  f%d net reset=%d gap=%u head=%p cmd=%p tail=%p rest=%u -> note in %p\n", f, in.reset, stage.gap(),
                             (void*) head, (void*) cmd, (void*) split.tail, split.rest_count, (void*) last);
            vkstub::events()[last].push_back({ vkstub::Event::Note, VK_NULL_HANDLE, f });
            return 1;
        };
        const auto result = stage.record(head, sf, complete, {});
        // The host: a recording that is not ok resets the next job (MochizukiNrRuntime: resetPending).
        if (!result.ok)
            hostResetNext = true;
        walk(head, [&](long long tag) { history = tag; });   // submitted
        if (std::getenv("ANCHOR_DEBUG"))
        {
            std::fprintf(stderr, "f%d head %p events:", f, (void*) head);
            for (const auto& e : vkstub::events()[head])
                std::fprintf(stderr, " %s%p/%lld", e.kind == vkstub::Event::Execute ? "X" : "N", (void*) e.secondary, e.tag);
            std::fprintf(stderr, " -> history %lld\n", history);
        }
    }
    return out;
}

} // namespace

int main(int argc, char** argv)
{
    // Dummy SPIR-V for every module the stage may open (the stub compiles nothing).
    const fs::path shaders = fs::temp_directory_path() / "frame-reuse-anchor-shaders";
    fs::create_directories(shaders);
    {
        const std::vector<std::string> base = { "compose", "context", "decide", "display", "frame_copy", "guides",
                                                "history_copy", "history_weight", "scrgb_decode", "scrgb_encode",
                                                "speed", "uni_carry", "uni_context", "uni_display", "uni_edit",
                                                "uni_field", "uni_fill", "uni_join", "uni_quant", "uni_screen",
                                                "uni_shown" };
        const uint32_t words[5] = { 0x07230203u, 0x00010000u, 0, 1, 0 };
        for (const auto& b : base)
            for (const char* suffix : { "", "10", "11f", "16f", "16u" })
                std::ofstream(shaders / (b + suffix + ".spv"), std::ios::binary)
                    .write(reinterpret_cast<const char*>(words), sizeof words);
    }
    nr::HostDevice host;
    host.instance = VkInstance(uintptr_t(0x10));
    host.physical = VkPhysicalDevice(uintptr_t(0x20));
    host.device = VkDevice(uintptr_t(0x30));
    host.queue = VkQueue(uintptr_t(0x40));
    host.queue_family = 0;
    host.arch = nr::Arch::rdna4;

    const std::vector<Mode> modes = {
        { 0, 1, "two-sided, split (mode 0)" },
        { 3, 1, "two-sided, whole (mode 3)" },
        { 1, 1, "one-sided, split, NR 1 of 2 (mode 1)" },
        { 1, 3, "one-sided, split, NR 1 of 4 (mode 1)" },
        { 2, 1, "one-sided, whole, NR 1 of 2 (mode 2)" },
        { 2, 3, "one-sided, whole, NR 1 of 4 (mode 2)" },
    };
    // Reachable: must never mismatch. Control: must mismatch (the check can see the bug). Latent: not reachable
    // from our host; reported, not asserted.
    enum class Kind { Reachable, Control, Latent };
    struct Scenario
    {
        Event event;
        const char* name;
        Kind kind;
    };
    const std::vector<Scenario> scenarios = {
        { Event::None, "steady play (also: Mochizuki's wait recovery)", Kind::Reachable },
        { Event::HostReset, "host reset (scene cut / NR back on)", Kind::Reachable },
        { Event::HostSkip, "a frame the host declines or retires", Kind::Reachable },
        { Event::NetworkFails, "the network reports failure", Kind::Reachable },
        { Event::HostSkipNoReset, "CONTROL: a skipped frame, no reset", Kind::Control },
        { Event::ComputeOnlyPart, "a waiting part on a compute-only list", Kind::Latent },
    };
    int controls = 0;
    int bad = 0;
    for (const auto& m : modes)
        for (const auto& s : scenarios)
        {
            int worst = 0;
            std::string first;
            Outcome sum;
            // The event on each frame of the cycle, so every phase of the schedule is hit.
            for (int at = 9; at < 9 + 8; ++at)
            {
                Outcome o;
                try
                {
                    o = run(host, shaders.string(), m, s.event, at, 40);
                }
                catch (const std::exception& e)
                {
                    std::printf("ERROR   %-38s | %-46s | %s\n", m.name, s.name, e.what());
                    return 2;
                }
                sum.networks += o.networks;
                sum.resets += o.resets;
                sum.mismatches += o.mismatches;
                if (o.mismatches > worst)
                {
                    worst = o.mismatches;
                    first = o.first;
                }
            }
            const bool ok = s.kind == Kind::Reachable ? sum.mismatches == 0
                            : s.kind == Kind::Control ? sum.mismatches > 0
                                                      : true;
            if (!ok)
                ++bad;
            if (s.kind == Kind::Control && ok)
                ++controls;
            const char* tag = !ok                                         ? "FAIL"
                              : s.kind == Kind::Control                   ? "seen"
                              : s.kind == Kind::Latent && sum.mismatches ? "LATENT"
                                                                          : "ok";
            std::printf("%-7s %-38s | %-46s | networks %4d, resets %3d, mismatched %3d%s%s\n", tag, m.name, s.name,
                        sum.networks, sum.resets, sum.mismatches, first.empty() ? "" : "  first: ",
                        first.c_str());
        }
    std::printf("%s\n", bad ? "FAIL: a reachable path gives the network history and motion of different frames, "
                                  "or the control was not seen"
                            : "PASS: on every path our host can take, history and motion start from the same frame "
                              "(the control mismatched in every mode, so the check sees the bug)");
    (void) argc;
    (void) argv;
    return bad ? 1 : 0;
}
