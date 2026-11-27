#include "../third_party/mochizuki/windows/src/core/nr_wilsjo2_flow.hpp"
#include <cassert>
#include <cmath>
#include <iostream>
#include <memory>

namespace w = nr::wilsjo2;
struct Surface { float value = 0; w::Fmt format = w::Fmt::kFrame; uint32_t width = 32, height = 32; };
struct SoftwareBoundary final : w::Stage::Backend {
    uint32_t copies = 0, resolves = 0;
    static Surface& surface(const w::Image& im) { return *reinterpret_cast<Surface*>(im.image); }
    bool has(w::Mode) const override { return true; }
    void record(const w::Dispatch& d) override {
        const auto mode = w::Mode(d.constants.mode);
        if (mode == w::kHalfCopy || mode == w::kCopy || mode == w::kClamp) {
            surface(d.u0).value = surface(d.t0).value; ++copies;
        } else if (mode == w::kResolve) {
            surface(d.u0).value = surface(d.t1).value; ++resolves;
        } else throw std::runtime_error("unexpected modeled shader mode " + std::to_string(d.constants.mode));
    }
};
struct Route final : w::FlowIo {
    w::Stage stage{std::make_unique<SoftwareBoundary>()};
    std::vector<std::unique_ptr<Surface>> images;
    std::vector<w::NetCall> calls;
    int fail_pass = -1;
    bool fail_f32 = false;
    static w::Image image_of(w::Surf s) {
        if (!s) return {};
        auto* im = static_cast<Surface*>(s.h);
        return {reinterpret_cast<VkImage>(im), VK_FORMAT_R32G32B32A32_SFLOAT, im->width, im->height};
    }
    w::Surf make(w::Fmt fmt, uint32_t width, uint32_t height, bool) override {
        if (fail_f32 && fmt == w::Fmt::kF32) return {};
        auto im = std::make_unique<Surface>(); im->format = fmt; im->width = width; im->height = height;
        w::Surf result{im.get()}; images.push_back(std::move(im)); return result;
    }
    void retire(w::Surf& s) override {
        for (auto i = images.begin(); i != images.end(); ++i) if (i->get() == s.h) { images.erase(i); break; }
        s = {};
    }
    void use(w::Surf, w::Access) override {}
    bool record(const Recorder& r) override { return r({}, stage, image_of); }
    bool has(w::Mode mode) const override { return stage.has(mode); }
    bool has_fast() const override { return false; }
    bool stage_failed() const override { return false; }
    w::PassReady pass(uint32_t, const w::PassControls&, uint32_t, uint32_t) override { return w::PassReady::kReady; }
    void release_passes(size_t) override {}
    int network(const w::NetCall& c) override {
        calls.push_back(c);
        if (int(c.pass) == fail_pass) return -1;
        static_cast<Surface*>(c.output.h)->value = static_cast<Surface*>(c.input.h)->value + .1f;
        return 0;
    }
    void say(const char*) override {}
};
bool near(float a, float b) { return std::fabs(a - b) < 1e-6f; }
int main() {
    Route io;
    w::FlowState state;
    w::Settings settings;
    settings.run_before_sr = true; settings.unlock_passes = true; settings.passes = 3;
    settings.white_point_source = 0; settings.working_scale = 1; settings.colour_limit = false;
    Surface target, first; target.value = .1f;
    bool written = false;
    w::FlowFrame frame;
    frame.target = {&target}; frame.first_target = {&first}; frame.first_written = &written;
    frame.width = frame.height = 32; frame.unorm = frame.direct_ok = frame.before_upscale = true;
    assert(w::flow_run(io, state, frame, settings, 1));
    assert(written && near(first.value, .2f) && near(target.value, .4f));
    assert(io.calls.size() == 3 && io.calls[0].pass == 0 && io.calls[2].last);
    assert(state.first_answer && static_cast<Surface*>(state.first_answer.h)->format == w::Fmt::kF32);
    assert(io.calls[1].controls.local_tone == 0 && io.calls[2].controls.local_tone == 0);
    io.calls.clear();
    assert(w::flow_run(io, state, frame, settings, 1));
    assert(written && near(first.value, .5f) && near(target.value, .7f));
    assert(io.calls.size() == 3 && !io.calls[0].reset);
    target.value = .1f; first.value = -1; io.fail_pass = 1; io.calls.clear();
    assert(!w::flow_run(io, state, frame, settings, 1));
    assert(!written && near(first.value, -1) && near(target.value, .1f));
    assert(state.latch && io.calls.size() == 2);
    io.fail_pass = -1; frame.reset = true; io.calls.clear();
    assert(w::flow_run(io, state, frame, settings, 1));
    assert(written && io.calls[0].reset && io.calls[1].reset && io.calls[2].reset);
    w::flow_release(io, state);
    assert(io.images.empty());
    Route failed_copy; failed_copy.fail_f32 = true; w::FlowState empty;
    assert(!w::flow_run(failed_copy, empty, frame, settings, 1));
    assert(!written); // do not publish a first-pass result if its immutable surface could not be made
    w::flow_release(failed_copy, empty);
    assert(failed_copy.images.empty());
    std::cout << "PASS actual 0.1.0 flow: immutable first output, three real model calls, failure/reset and surface retirement\n";
}
