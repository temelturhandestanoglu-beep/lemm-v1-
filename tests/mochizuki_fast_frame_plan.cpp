// CPU policy regression: no Vulkan execution. This exercises the same frame plan
// used by PrepareFrame and validated by Runtime::record_all.
#include "../third_party/mochizuki/windows/src/core/nr_fast_frame_plan.hpp"
#include <cstdio>

static int failures = 0;
static void check(bool ok, const char* name) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", name);
    failures += !ok;
}
template<class Plan> void recording_observation(Plan ready, Plan other) {
    if constexpr (requires(Plan p) { p.reset_recording(); p.note_recorded(true); p.recorded(); p.observed(); }) {
        check(!ready.recorded() && !ready.observed(), "admission alone is not an observed Fast recording");
        ready.note_recorded(false);
        check(ready.observed() && !ready.recorded(), "bypassed recording is observed without claiming Fast");
        ready.note_recorded(true);
        check(ready.recorded() && !other.recorded(), "actual Fast recording belongs to this frame only");
        ready.reset_recording();
        check(!ready.recorded() && !ready.observed(), "retry resets prior recording evidence");
        other.note_recorded(true);
        check(!ready.recorded(), "another frame cannot turn a pending frame active");
    } else {
        check(false, "frame-local actual recording evidence is required; admission and global status are insufficient");
    }
}
int main() {
    namespace fp = nr::lemmy_fast;
    int runtime_a{}, runtime_b{};
    fp::Settings request;
    request.on = true;
    request.passes = 2.f;
    request.halo_guard = .5f;
    auto off = request;
    off.on = false;
    check(fp::plan(off, 2, &runtime_a, true).real_passes() == 2, "off preserves two real passes");
    auto ready = fp::plan(request, 2, &runtime_a, true);
    recording_observation(ready, fp::plan(request, 2, &runtime_b, true));
    check(ready.real_passes() == 1 && fp::active(ready.recording_settings()), "ready admits one real pass plus Fast");
    for (unsigned n : {2u, 4u}) {
        const auto lost = fp::plan(request, n, &runtime_a, false);
        check(lost.applied_status(false) == 2, "requested unavailable Fast reports bypass, not off");
        check(lost.real_passes() == n && !fp::active(lost.recording_settings()), "unavailable preserves requested stack without Fast");
        check(fp::reserve_first(n, true), "fallback reserves first-pass/person output before admission");
        check(lost.recording_settings().halo_guard == .5f, "fallback preserves real-pass guard settings");
        check(lost.valid_for(&runtime_a, false), "fallback remains recordable while Fast unavailable");
        const auto rebuilt = fp::plan(request, n, &runtime_b, true);
        check(rebuilt.real_passes() == 1 && !rebuilt.valid_for(&runtime_a, true), "rebuild admission belongs only to selected runtime");
        check(!rebuilt.valid_for(&runtime_b, false), "lost capacity rejects reduced plan before recording");
        check(!lost.valid_for(&runtime_b, true), "fallback snapshot also rejects replacement runtime");
        check(lost.real_passes() == n, "later successful rebuild cannot alter prior fallback snapshot");
    }
    request.on = false;
    request.passes = 8.f;
    check(ready.real_passes() == 1 && ready.recording_settings().passes == 2.f, "settings mutation cannot alter current-frame snapshot");
    check(!fp::reserve_first(1, true) && !fp::reserve_first(4, false), "first-pass reservation respects count and caller flag");
    check(!fp::plan(ready.requested, 4, nullptr, true).admitted, "absent runtime never admits Fast");
    check(ready.applied_status(true) == 1 && ready.applied_status(false) == 2, "admitted Fast reports actual application");
    check(fp::plan(off, 2, &runtime_a, true).applied_status(false) == 0, "disabled Fast reports off");
    check(!ready.valid_for(nullptr, true), "absent runtime cannot record previous admission");
    std::printf("failures=%d CPU_POLICY_ONLY_NO_GPU\n", failures);
    return failures ? 1 : 0;
}
