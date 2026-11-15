#include "nr_runtime.hpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <stdexcept>
#include <string_view>
struct Step;
#include "graph_push_types.inc"
#include "record_seed_constants.inc"

using nr::Controls;
using nr::PassControls;
#include "performance_140_legacy.inc"

struct FrameFlags {
    bool cascade_detail, post_alpha, round_u8, style_grade, style_grade_on;
};

void legacy_update(LegacyControlPushes& old, const Controls& controls, FrameFlags f) {
    old.cascade_detail = f.cascade_detail;
    old.post_alpha = f.post_alpha;
    old.round_u8 = f.round_u8;
    old.style_grade = f.style_grade;
    old.style_grade_on = f.style_grade_on;
    old.controls(controls);
}

#if __has_include("nr_control_pushes.hpp")
#include "nr_control_pushes.hpp"
using Current = nr::ControlPushes;
void update(Current& current, std::vector<Disp>& disp, const Controls& controls, FrameFlags f) {
    current.update(disp, controls, f.cascade_detail, f.post_alpha, f.round_u8,
                   f.style_grade && f.style_grade_on);
}
#else
// Lets the tests run against the original preparation during the RED step.
struct Current {
    uint32_t passes = 0;
    std::vector<std::vector<std::vector<uint8_t>>> blobs;
    void rebuild(const std::vector<Disp>&, uint32_t count) { passes = count; }
    const void* push(uint32_t pass, size_t index, const void* base) const {
        if (pass > 0 && pass < blobs.size() && index < blobs[pass].size() && !blobs[pass][index].empty())
            return blobs[pass][index].data();
        return base;
    }
};
void update(Current& current, std::vector<Disp>& disp, const Controls& controls, FrameFlags f) {
    LegacyControlPushes old{{disp}, std::move(current.blobs), current.passes};
    legacy_update(old, controls, f);
    current.blobs = std::move(old.pass_push);
}
#endif

// Only count allocations within the measured scope. This also lets us fail each
// rebuilding allocation before it can publish partially initialized storage.
size_t allocations = 0, fail_after = std::numeric_limits<size_t>::max();
bool counting = false;
void* operator new(size_t size) {
    if (counting && allocations++ == fail_after) throw std::bad_alloc{};
    if (void* p = std::malloc(size ? size : 1)) return p;
    throw std::bad_alloc{};
}
void* operator new[](size_t size) { return ::operator new(size); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t) noexcept { std::free(p); }

void start_counting(size_t fail = std::numeric_limits<size_t>::max()) {
    allocations = 0;
    fail_after = fail;
    counting = true;
}

size_t stop_counting() {
    counting = false;
    return allocations;
}

template<class T>
T read_at(const void* data, size_t offset) {
    T result;
    std::memcpy(&result, static_cast<const uint8_t*>(data) + offset, sizeof result);
    return result;
}

void write_seed(Disp& dispatch, uint32_t seed) {
    std::memcpy(dispatch.push.data() + kPreSeedAt, &seed, sizeof seed);
}

std::vector<Disp> graph(size_t dispatches, bool reversed = false, bool fused_only = false) {
    std::vector<Disp> result(dispatches);
    for (size_t i = 0; i < result.size(); ++i) {
        result[i].kern = "gemmproj";
        result[i].push.resize(96);
    }
    if (!result.empty()) {
        result.at(0).kern = "fswinimagepreds32_temporal";
        result.at(0).push.resize(kPrePushBytes);
        result.at(dispatches - 2).kern = "fswinimagepost32";
        result.at(dispatches - 2).push.resize(sizeof(PushFSwin) + sizeof(PushUps) + sizeof(PushImageTail));
        if (!fused_only) {
            result.at(1).kern = "imgin_legacy";
            result.at(1).push.resize(sizeof(PushImgIn));
            result.at(dispatches - 1).kern = "imgout_legacy";
            result.at(dispatches - 1).push.resize(sizeof(PushImgOut));
        }
        if (reversed) std::reverse(result.begin(), result.end());
    }
    for (size_t i = 0; i < result.size(); ++i) {
        auto& blob = result[i].push;
        for (size_t b = 0; b < blob.size(); ++b)
            blob[b] = uint8_t((i * 17 + b * 29) & 0xff);
    }
    return result;
}

Controls settings() {
    Controls c;
    c.style = 2;
    c.intensity = 1.75f;
    c.local_tone = 0.375f;
    c.local_structure = 1.5f;
    c.skin_structure = -1;
    c.per_pass = {{true, 1, 1.875f, 0.75f, 0.25f, 0.625f, true},
                  {false, 0, 2.f, 2.f, 2.f, 2.f, false},
                  {true, 0, 1.625f, 0.25f, 1.25f, 0.f, false}};
    return c;
}

std::array<uint8_t, kPrePushBytes> recorded_seed(const void* push, uint32_t pre_seed, bool table_ready) {
    // Execute the real record-time mutation with a pre step and one noise-table job.
    const bool temporal = true;
    const bool mask = false;
    const struct { int k = 42; uint32_t push_bytes = kPrePushBytes; } step;
    const struct { int original_pre = 42; } t;
    struct {
        int original_pre = 42, plain_pre = 42;
        uint32_t seed0_run = 0;
        bool want_noise = false;
    } state, *impl_ = &state;
    struct Noise { uint32_t off; };
    const struct {
        bool noise_real;
        std::array<Noise, 1> noise_jobs;
    } s{table_ready, {{ {116u} }}};
#include "record_seed.inc"
    std::array<uint8_t, kPrePushBytes> recorded;
    std::memcpy(recorded.data(), push, recorded.size());
    return recorded;
}

void compare(Current& current, const std::vector<Disp>& actual,
             const LegacyControlPushes& old, uint32_t passes) {
    for (uint32_t pass = 0; pass < passes; ++pass) {
        for (size_t i = 0; i < actual.size(); ++i) {
            const auto& dispatch = actual[i];
            const void* a = current.push(pass, i, dispatch.push.data());
            const void* b = old.push(pass, i, old.session.disp[i].push.data());
            assert(std::memcmp(a, b, dispatch.push.size()) == 0);
            if (dispatch.kern == "gemmproj") assert(a == dispatch.push.data());
        }
    }
    const uint8_t diagnostic_base = 0;
    assert(current.push(1, actual.size(), &diagnostic_base) == &diagnostic_base);
}

void equivalence() {
    Current current;
    // Both a same-size reorder and a different-size rebuild must drop old indices.
    for (uint32_t capacity : {1u, 2u, 4u, 30u}) {
        for (const auto [dispatches, reversed] :
             {std::pair{160u, false}, {160u, true}, {12u, false}, {0u, false}}) {
            auto actual = graph(dispatches, reversed);
            auto expected = actual;
            LegacyControlPushes old{{expected}, {}, capacity};
            current.rebuild(actual, capacity);
            Controls c = settings();
            const auto* const first_blob = actual.empty() ? nullptr : actual.front().push.data();
            const size_t pre = reversed ? dispatches - 1 : 0;
            const size_t out = reversed ? 0 : dispatches - 1;
            for (unsigned frame = 0; frame < 32; ++frame) {
                const FrameFlags flags{bool(frame & 1), bool(frame & 2), bool(frame & 4),
                                       bool(frame & 8), bool(frame & 16)};
                const std::array<int, 5> requested{1, 2, 4, 30, 31};
                c.passes = requested[frame % requested.size()];
                c.style = int(frame % 3);
                c.automatic_mask = frame % 3 != 0;
                c.skin_structure = frame % 2 ? -1.f : 0.875f;
                c.local_tone = frame % 4 == 0 ? -0.0f : 0.375f;
                c.per_pass[0].local_tone = frame % 4 == 1 ? -0.0f : frame / 32.f;
                if (!actual.empty()) {
                    write_seed(actual[pre], 0x503000u + frame);
                    write_seed(expected[pre], 0x503000u + frame);
                }
                update(current, actual, c, flags);
                legacy_update(old, c, flags);
                compare(current, actual, old, capacity);
                if (actual.empty()) continue;
                assert(actual.front().push.data() == first_blob);
                const uint32_t last = std::min(uint32_t(c.passes), capacity) - 1;
                for (uint32_t pass = 0; pass < capacity; ++pass) {
                    const auto* pre_bytes = current.push(pass, pre, actual[pre].push.data());
                    const auto* post_bytes = current.push(pass, out, actual[out].push.data());
                    assert(read_at<uint32_t>(pre_bytes, kPreSeedAt) == 0x503000u + frame);
                    const uint32_t seed = frame % 2 ? frame : 0;
                    const auto recorded = recorded_seed(pre_bytes, seed, !seed);
                    assert(recorded == recorded_seed(old.push(pass, pre, expected[pre].push.data()), seed, !seed));
                    assert(read_at<uint32_t>(recorded.data(), kPreSeedAt) == (seed ? seed : 0x503000u + frame));
                    assert(read_at<uint32_t>(recorded.data(), kPreNoiseFieldAt) == (seed ? 0u : 116u));
                    assert(read_at<uint32_t>(pre_bytes, kPreSeedAt) == 0x503000u + frame);
                    const float intensity = pass == 1 ? 1.875f : pass == 3 ? 1.625f : 1.75f;
                    assert(read_at<float>(post_bytes, offsetof(PushImgOut, nr_intensity)) ==
                           (pass == last ? intensity : 1.f));
                }
            }
        }
    }
    std::puts("PASS every dispatch byte, live seed, final intensity and topology rebuild");
}

void stable_allocations() {
    for (uint32_t capacity : {1u, 2u, 4u, 30u}) {
        auto actual = graph(160);
        auto expected = actual;
        Current current;
        current.rebuild(actual, capacity);
        LegacyControlPushes old{{expected}, {}, capacity};
        Controls c = settings();
        c.passes = int(capacity);
        const FrameFlags f{false, true, true, true, true};
        update(current, actual, c, f);
        legacy_update(old, c, f);
        start_counting();
        legacy_update(old, c, f);
        const size_t previous = stop_counting();
        start_counting();
        update(current, actual, c, f);
        const size_t present = stop_counting();
        std::printf("capacity=%u legacy=%zu current=%zu allocations/frame\n", capacity, previous, present);
        if (capacity > 1) assert(previous > 0);
        if (present != 0) {
            std::fprintf(stderr, "stable topology allocated %zu blocks at %u passes\n", present, capacity);
            std::exit(1);
        }
    }
}

void failed_rebuild() {
    auto a = graph(160);
    auto b = graph(12, true);
    auto expected = a;
    Current current;
    current.rebuild(a, 4);
    Controls c = settings();
    c.passes = 4;
    const FrameFlags f{false, false, false, true, true};
    LegacyControlPushes old{{expected}, {}, 4};
    update(current, a, c, f);
    legacy_update(old, c, f);
    Current probe;
    start_counting();
    probe.rebuild(b, 30);
    const size_t rebuild_allocations = stop_counting();
    if (!rebuild_allocations) {
        std::fputs("control storage is not allocated during topology rebuild\n", stderr);
        std::exit(1);
    }
    for (size_t i = 0; i < rebuild_allocations; ++i) {
        start_counting(i);
        bool threw = false;
        try {
            current.rebuild(b, 30);
        } catch (const std::bad_alloc&) {
            threw = true;
        }
        stop_counting();
        assert(threw);
        compare(current, a, old, 4);
        update(current, a, c, f);
        compare(current, a, old, 4);
    }
    current.rebuild(b, 30);
    auto expected_b = b;
    LegacyControlPushes rebuilt{{expected_b}, {}, 30};
    update(current, b, c, f);
    legacy_update(rebuilt, c, f);
    compare(current, b, rebuilt, 30);
    std::printf("PASS old topology remained intact through %zu injected allocation failures\n", rebuild_allocations);
}

void benchmark(bool fused_only) {
    constexpr unsigned warmup = 2000, frames = 20000, repetitions = 7;
    std::printf("160 synthetic dispatches, %u control carriers, %u warmup calls, "
                "%u measured calls/sample, %u samples, median host ns/call\n",
                fused_only ? 2u : 4u, warmup, frames, repetitions);
    for (uint32_t capacity : {1u, 2u, 4u, 30u}) {
        auto actual = graph(160, false, fused_only);
        auto expected = actual;
        LegacyControlPushes old{{expected}, {}, capacity};
        Current current;
        current.rebuild(actual, capacity);
        const FrameFlags f{false, true, true, true, true};
        auto measure = [&](auto& storage, auto& disp, auto prepare, unsigned count) {
            Controls c = settings();
            c.passes = int(capacity);
            uint64_t check = 0;
            const auto start = std::chrono::steady_clock::now();
            for (unsigned frame = 0; frame < count; ++frame) {
                c.style = int(frame % 3);
                write_seed(disp[0], frame);
                prepare(storage, disp, c, f);
                check += read_at<uint32_t>(storage.push(capacity - 1, 0, disp[0].push.data()), kPreSeedAt);
            }
            const auto elapsed = std::chrono::steady_clock::now() - start;
            assert(check == uint64_t(count) * (count - 1) / 2);
            return std::chrono::duration<double, std::nano>(elapsed).count() / count;
        };
        auto prepare_old = [](LegacyControlPushes& storage, std::vector<Disp>&, const Controls& c, FrameFlags f) {
            legacy_update(storage, c, f);
        };
        measure(old, expected, prepare_old, warmup);
        measure(current, actual, update, warmup);
        std::array<double, repetitions> baseline{}, changed{};
        for (unsigned i = 0; i < repetitions; ++i) {
            if (i % 2) changed[i] = measure(current, actual, update, frames);
            baseline[i] = measure(old, expected, prepare_old, frames);
            if (i % 2 == 0) changed[i] = measure(current, actual, update, frames);
        }
        std::sort(baseline.begin(), baseline.end());
        std::sort(changed.begin(), changed.end());
        std::printf("capacity=%u legacy=%.1f ns/call current=%.1f ns/call\n",
                    capacity, baseline[repetitions / 2], changed[repetitions / 2]);
    }
}

int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string_view mode(argv[1]);
    if (mode == "all" || mode == "equivalence") equivalence();
    if (mode == "all" || mode == "allocations") stable_allocations();
    if (mode == "all" || mode == "failed-rebuild") failed_rebuild();
    if (mode == "benchmark") {
        benchmark(true);
        benchmark(false);
    }
}
