"""Compile/execute production admission and Reno control policy, without a GPU.

The Vulkan runtime cannot be constructed headlessly. Extract its side-effect-free
preflight verbatim and supply resource metadata only. Extract the existing Reno
per-pass control block too: a fallback must keep each pass's actual controls and
feature/history identity. Missing extraction boundaries are harness errors.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / 'third_party/mochizuki/windows/src/core'


def function(text, signature):
    start = text.index(signature)
    pos = text.index('{', start)
    depth = 1
    end = pos + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


class Admission(unittest.TestCase):
    def test_actual_preflight_and_fallback_controls(self):
        runtime = (ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiComposition110.hpp').read_text()
        host = (ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
        preflight = function(runtime, 'bool fast_available(').replace('bool fast_available', 'bool Fixture::fast_available')
        callback = host[host.index('            nr::EngineFrame e = frame;'):host.index('            calls += r.frame.network_dispatches;', host.index('            nr::EngineFrame e = frame;'))]
        warm_loop = runtime[runtime.index('        const bool cold ='):runtime.index('        if (result.frame.applied && e.motion.image)')]
        code = r'''
#include "nr_runtime.hpp"
#include "nr_renodx.hpp"
#include "nr_fast_frame_plan.hpp"
#include <cstdio>
#include <algorithm>
#include <set>
using namespace nr;
struct Fixture {
    struct FastResource { bool built = true, detail_built = true;
        bool available(uint32_t method) const { return built && (method != 4 || detail_built); } } resource;
    FastResource* fast = &resource;
    struct { VkFormat colour_format = VK_FORMAT_R16G16B16A16_SFLOAT;
             uint32_t width = 2560, height = 1440; } networkConfig;
    bool stale_ = false;
    bool stale() const { return stale_; }
    bool fast_available(const ColourFrame&, const Controls&, uint32_t method = 0) const;
};
''' + preflight + r'''
// The GPU construction/Stage boundary is modeled; the extracted per-pass policy below is verbatim.
// ProductRuntime in the host derives from Runtime and exposes reno->network_motion().
namespace nr {
struct Runtime::Impl {};
Runtime::Runtime(const HostDevice&, const RuntimeConfig&) {}
Runtime::~Runtime() = default;
void Runtime::set_style_grade(bool) {}
EngineResult Runtime::record_engine(VkCommandBuffer,const EngineFrame&,const Controls&) {
    EngineResult r{};r.frame.applied=true;r.frame.network_dispatches=1;return r;
}
RecordResult Runtime::record(VkCommandBuffer,const ColourFrame&,const Controls&,bool) {
    RecordResult r{};r.applied=true;r.network_dispatches=1;return r;
}
}
namespace mochi110 {void copy(VkCommandBuffer,const ColourFrame&,const ColourFrame&) {}}
struct StageBoundary {
    renodx::Stage::Facts observed;
    renodx::Stage::Facts facts() const { return observed; }
    renodx::Stage::NetworkMotion network_motion() const { return {}; }
};
struct ProductRuntime : Runtime {
    StageBoundary stage;
    StageBoundary* reno = &stage;
    std::set<uint64_t> warmedFeatures;
    EngineResult RecordNetwork(VkCommandBuffer cmd,EngineFrame e,Controls c,const lemmy_fast::FramePlan&,int warmup,uint32_t) {
''' + warm_loop + r'''
        return result;
    }
    ProductRuntime() : Runtime(HostDevice{}, RuntimeConfig{}) {}
};
struct Job { int warmup=3; Controls controls; lemmy_fast::FramePlan fastPlan; bool styleGrade = true; float history = 1.f; };
struct Pass { uint64_t feature; Controls controls; bool reset; const lemmy_fast::FramePlan* plan; unsigned calls; };
Pass select(const renodx::Settings& rs, uint32_t pass, const Job& job, bool reset, bool interleaved=false) {
    VkCommandBuffer c{};
    auto runtime = std::make_unique<ProductRuntime>();
    runtime->stage.observed.interleaved=interleaved;
    EngineFrame frame;frame.motion.image=reinterpret_cast<VkImage>(1);
    ColourFrame proxy, neural;
''' + callback + r'''
    return {e.feature, ck, e.reset, &job.fastPlan,r.frame.network_dispatches};
}
int failures = 0;
void check(bool ok, const char* name) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", name); failures += !ok;
}
int main() {
    Fixture f;
    ColourFrame colour;
    colour.format = VK_FORMAT_R16G16B16A16_SFLOAT;
    colour.width = 2560; colour.height = 1440;
    colour.usage = VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_SAMPLED_BIT;
    Controls controls;
    controls.passes = 1; controls.enabled = controls.apply_model = true;
    check(f.fast_available(colour, controls), "ready runtime accepts stage proxy");
    check(f.fast_available(colour, controls, 4), "owned Method4 kernels admit current runtime");
    f.resource.detail_built = false;
    check(!f.fast_available(colour, controls, 4) && f.fast_available(colour, controls, 0), "optional failure isolates Method0 and rejects Method4");
    f.resource.detail_built = true;
    f.resource.built = false;
    check(!f.fast_available(colour, controls), "missing shader or caught create failure rejects Fast");
    f.resource.built = true;
    f.stale_ = true;
    check(!f.fast_available(colour, controls), "stale runtime rejects admission");
    f.stale_ = false;
    f.fast = nullptr;
    check(!f.fast_available(colour, controls), "non-Reno runtime has no custom Fast resources");
    f.fast = &f.resource;
    controls.preprocess.enabled = true;
    check(!f.fast_available(colour, controls), "preprocessed input is not admitted outside the stage encoding");
    controls.preprocess.enabled = false;
    colour.width = 1920;
    check(!f.fast_available(colour, controls), "mismatched rebuild extent rejects Fast");
    colour.width = 2560; colour.height = 1080;
    check(!f.fast_available(colour, controls), "mismatched rebuild height rejects Fast");
    colour.height = 1440; colour.format = VK_FORMAT_R8G8B8A8_UNORM;
    check(!f.fast_available(colour, controls), "mismatched proxy format rejects Fast");
    colour.format = VK_FORMAT_R16G16B16A16_SFLOAT; colour.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
    check(!f.fast_available(colour, controls), "uncopyable input rejects Fast");
    colour.usage |= VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
    controls.apply_model = false;
    check(!f.fast_available(colour, controls), "unapplied model rejects Fast");
    controls.apply_model = true; controls.enabled = false;
    check(!f.fast_available(colour, controls), "disabled model rejects Fast");
    controls.enabled = true; controls.passes = 2;
    check(!f.fast_available(colour, controls), "multiple internal passes reject Fast");
    controls.passes = 1;
    Job job;
    job.controls = controls;
    lemmy_fast::Settings request;
    request.on = true; request.passes = 2.f;
    renodx::Settings rs;
    rs.intensity = .25f; rs.style = 0; rs.skin_independent = false;
    rs.pass_follow[0] = rs.pass_follow[1] = rs.pass_follow[2] = false;
    for (unsigned k = 0; k < 3; ++k) {
        rs.pass_intensity[k] = .5f + .25f * k;
        rs.pass_style[k] = k % 3;
        rs.pass_local_tone[k] = .2f + .2f * k;
        rs.pass_local_structure[k] = .3f + .2f * k;
        rs.pass_skin_structure[k] = .4f + .2f * k;
        rs.pass_auto_mask[k] = true;
    }
    check(select(rs,1,job,true,true).calls==1,"Interleaved reset seeds once with positive warmup");
    check(select(rs,1,job,true,false).calls==4,"normal reset retains three requested warmup repeats");
    for (unsigned n : {2u, 4u}) {
        f.resource.built = true;
        const auto ready = lemmy_fast::plan(request, n, &f, f.fast_available(colour, controls));
        f.resource.built = false;
        check(!ready.valid_for(&f, f.fast_available(colour, controls)), "availability loss invalidates admitted frame");
        job.fastPlan = lemmy_fast::plan(request, n, &f, f.fast_available(colour, controls));
        rs.passes = job.fastPlan.real_passes();
        check(renodx::stack_passes(rs) == n, "fallback stage retains requested real pass count");
        const auto first = select(rs, 0, job, true);
        check(first.feature == 1 && first.controls.intensity == .25f && first.reset && first.plan == &job.fastPlan,
              "fallback first pass retains controls reset and snapshot");
        const auto second = select(rs, 1, job, false);
        check(second.feature == 2 && second.controls.intensity == .5f && second.controls.local_tone == .2f &&
              second.controls.local_structure == .3f && second.controls.skin_structure == .4f &&
              second.controls.automatic_mask && !second.reset && second.controls.passes == 1,
              "fallback second pass retains independent controls and history identity");
        if (n == 4) {
            const auto fourth = select(rs, 3, job, false);
            check(fourth.feature == 4 && fourth.controls.intensity == 1.f && fourth.controls.style == 2 &&
                  fourth.controls.local_tone == .6f && fourth.controls.passes == 1,
                  "four-pass fallback retains fourth controls and separate history identity");
        }
    }
    return failures ? 1 : 0;
}
'''
        output = os.environ.get('H024_FAST_TEST_OUT')
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(output) if output else Path(temp)
            folder.mkdir(parents=True, exist_ok=True)
            source = folder / 'admission-production-excerpts.cpp'
            exe = folder / 'admission-production-excerpts'
            source.write_text(code)
            compile_result = subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
                '-I' + str(CORE), '-I' + str(ROOT / 'external/vulkan/include'), str(source), '-o', str(exe)],
                capture_output=True, text=True)
            (folder / 'admission-compile.log').write_text(compile_result.stdout + compile_result.stderr)
            self.assertEqual(compile_result.returncode, 0, 'HARNESS COMPILE ERROR: ' + compile_result.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            (folder / 'admission-run.log').write_text(result.stdout + result.stderr)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

if __name__ == '__main__':
    unittest.main()
