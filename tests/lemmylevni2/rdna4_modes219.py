"""CPU only. Exercise the menu, completed network replacement and the graph history gate.
No GPU, model weights, shader execution or displayed pixels. Empty file markers and a
successful program lookup stand in for the installation and the device.
"""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
back = root / 'OptiScaler/dlssnr/backend'
runtime = back / 'mochizuki_runtime'
core = root / 'third_party/mochizuki/windows/src/core'
host = (runtime / 'MochizukiNrRuntime.cpp').read_text()
backend = (back / 'MochizukiBackend.cpp').read_text()
menu = (back.parent / 'DlssNr_Menu.cpp').read_text()
stage = (core / 'nr_renodx.cpp').read_text()
graph = (core / 'nr_runtime.cpp').read_text()


def part(source, start, end='\n'):
    i = source.index(start)
    return source[i:source.index(end, i)] + '\n'


# Reuse the existing fake allocator and queues but use the complete product network key.
suite = runpy.run_path(str(here / 'run.py'))
fixture = (here / 'network_switch.cpp.in').read_text().split('int main() {')[0]
for tag, (path, start, end) in suite['EXTRACTS']['network_switch.cpp.in'].items():
    assert path == suite['MOCHI']
    fixture = fixture.replace(tag, suite['cut'](host, start, end))
fixture = (fixture[:fixture.index('namespace nr { void logf')] + r"""
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdlib>
#include <filesystem>
#include "MochizukiNrControls.h"
#include "nr_fast_passes.hpp"
static std::string logText;
namespace nr {
void logf(const char* fmt, ...) {
    char buf[512];
    va_list args;
    va_start(args, fmt);
    std::vsnprintf(buf, sizeof buf, fmt, args);
    va_end(args);
    logText += buf;
    logText += '\n';
}
}
using VkFormat = int;
constexpr VkFormat VK_FORMAT_UNDEFINED = 0;
""" + part(host, 'struct NetworkKey\n', '// Track the actual inputs accepted')
           + fixture[fixture.index('struct Geometry'):])
fixture = (fixture.replace('bool resetPending=false;', 'std::atomic<bool> resetPending{false};')
           .replace('bool optimized() { return false; }', 'int network=1; bool optimized() { return network == 3; }')
           .replace('bool small_fp8_optimized() { return false; }', 'bool small_fp8_optimized() { return network == 2; }'))
flags = ''.join(line for line in (runtime / 'MochizukiNrApi.h').read_text().splitlines(True)
                if line.startswith('#define MZ_NR_FRAME_FLAG_'))

# Both forms of the Sade log (with or without the optional test mode).
sade_log = stage.rindex('\n            if (', 0, stage.index('Fast 2 display rule:'))
engine = graph[graph.index('EngineResult Runtime::record_engine('):]
code = fixture + flags + part((core / 'nr_runtime.hpp').read_text(), 'struct TemporalFrame {', 'struct RecordResult {') + r"""
int writes = 0;
template<class T> struct Option {
    T v;
    T value_or_default() const { return v; }
    void operator=(T x) { v = x; ++writes; }
};
struct Config {
    Option<bool> MochizukiAco{true}, MochizukiExperimental{}, MochizukiInt4{}, MochizukiOriginalModel{},
                 MochizukiCascadeDetail{}, MochizukiAntiHalo{}, MochizukiPassEstimate{};
#define MZR_F(name, def, ...) Option<float> name{def};
#define MZR_U(name, def, ...) Option<uint32_t> name{def};
#define MZR_B(name, def, ...) Option<bool> name{def};
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
};
namespace Util { std::filesystem::path DllPath() { return "OptiScaler.dll"; } }
int MochizukiNetwork(std::string&, const char*&) { return 0; } // RX 9000
constexpr int ImGuiSelectableFlags_Disabled=1, ImGuiSelectableFlags_None=0, ImGuiHoveredFlags_AllowWhenDisabled=2;
void HelpMarker(const char*) {}
namespace ImGui {
    std::string click, preview;
    bool BeginCombo(const char*, const char* current) { preview = current; return true; }
    bool Selectable(const char* name, bool, int disabled) { return click == name && !disabled; }
    bool IsItemHovered(int) { return false; }
    void SetTooltip(const char*, const char*) {}
    void EndCombo() {}
}
""" + part(menu, 'static void MochizukiNetworkControls(', '    static const char* const profiles[] =') + '}\n' + part(
    backend, 'float MzSetting(', "// mochizuki's controls from its Mochizuki*") + r"""
void fill(const Config& cfg, MochizukiNrControls& c) {
""" + part(backend[backend.index('void FillMochizukiControls('):], '#define MZR_F', '// The live mochizuki session') + r"""
namespace nr::renodx {
""" + part((core / 'nr_renodx.hpp').read_text(), 'inline constexpr uint32_t kMaxUnlockedPasses',
           "// RenoDX's ComputeNrWorkingResolution") + part(stage, 'void working_resolution(const', 'uint32_t Stage::record(') + r"""
}
using nr::renodx::Settings;
namespace fast = nr::fast;
Settings settings(const MochizukiNrControls& c) {
    struct { Settings reno; } out;
    auto San = MzSetting;
""" + part(host, '#define RDX_F(member, field, def, low, high) out.reno.field', "// The stage's 0.0.8.3 numbering") + r"""
    return out.reno;
}
""" + part(host, '    static NetworkKey RenoKey(', '    struct GridTarget').replace('const Geometry& g', 'const auto& g') + r"""
NetworkKey make_key(const MochizukiFrameSettings* info, const Settings& reno, int expected) {
    struct { bool prepWanted = false; } session, *s = &session;
    struct { unsigned width=3840, height=2160; bool firstPass=false; } g;
    const bool fullJob=true, renodx=true, linear=false, historyF16=true;
    const float scale=1.f;
    const VkFormat netVk=1;
    const unsigned passes=info->passes, maxPasses=passes, motionW=g.width, motionH=g.height;
""" + part(host, 'const bool int4 = (info->flags & MZ_NR_FRAME_FLAG_INT4)', 'if (keep && (!(key == s->net)').replace('Session::RenoKey(', 'RenoKey(') + r"""
    struct { int network=-1, layers=-1; } config;
""" + part(host, 'config.network = key.original ? 0 : 1;', 'config.cascade_detail_only') + r"""
    assert(config.network == expected && config.layers == 0 && key.layers == 0 && key.renodx);
    assert(key.original == (expected == 3));
    return key;
}

// Both graph features and host data start with valid, stale history.
// The graph must reject it because of the reset bit, not a cold latch or generation mismatch.
struct State {
    bool latch=true, pingpong=false;
    uint32_t prep_gen=5, prep_gen_single=5, seed=91, parity=0, hcur=0;
};
struct Impl {
    static constexpr uint32_t kIlSlots=8, kIl=1, kIl0=2, kIlGa=3;
    static int sade_program(bool, bool=false) { return 4; }
    bool ensure_sade(bool, std::nullptr_t=nullptr, bool=false) { return true; }
    bool history_reset=false, recreate=false, st_valid=true, il_valid=true, il_lf_valid=true, il_depth_const=true;
    bool fb_missing_logged=false, il_missing_logged=false;
    int sade_said=-1;
    uint32_t il_frame=6, il_last[8]{};
    struct {
        bool motion, fast_fallback, interleaved;
        uint32_t sade, il_missing;
        float fast_passes;
    } facts{};
};
enum Mode { Sade, Real2, Real3, Extrapolation };
void record(Session* s, const Settings& settings, Mode mode, bool first, Impl& m, State* states) {
    struct { bool reset=false, fast_motion_available=true; } extra, next, sf;
    auto* info=&extra;
    const bool continuous=true;
""" + part(host, 'next.reset = s->resetPending.exchange(false)') + r"""
    const auto& job=next;
""" + part(host, 'sf.reset = job.reset;') + r"""
    assert(!s->resetPending && sf.reset == first);
    unsigned calls=0, used=0;
    auto network = [&](unsigned pass, int, int, bool reset) {
        struct { bool reset; unsigned feature; } e;
""" + part(host, 'e.reset = reset;', 'nr::Controls ck =') + r"""
        assert(e.feature == pass+1 && e.feature <= 3 && !(used & (1u << pass)));
        used |= 1u << pass;
        ++calls;
        const auto& frame=e;
""" + part(engine, 'TemporalFrame temporal{') + r"""
        assert(temporal.feature == pass+1);
        State t, impl, *impl_=&impl, *fs=&states[temporal.feature];
        bool consumed=first, *history_consumed=&consumed;
        auto record_all = [&](TemporalFrame* temporal) {
""" + part(graph, 'bool gate = false;\n    uint32_t pre_seed = 0;', '// diagnostics (wrong picture)') + part(
    graph, 'if (fs) { fs->latch = true;', '\n    }') + r"""
            }
            assert(consumed == !first && pre_seed == (first ? 0u : 1u));
        };
        record_all(&temporal);
    };
    using ColourFrame = int;
""" + part(stage, 'const auto invoke_network =', 'if (continuation) {') + r"""
    };
    {
        const auto& fr=sf;
        const auto& s=settings;
        const bool have_motion=true, mv_view=true;
""" + part(stage, 'const bool fast_motion = have_motion', 'const bool motion_wanted =') + part(
    stage, 'const bool reset_all = fr.reset', '// Sade keeps the frame') + r"""
        assert(!m.facts.fast_fallback && il_on == (mode == Sade));
        assert(fast == (mode == Extrapolation));
        if (mode == Extrapolation) assert(s.fast_method == 1 && m.facts.fast_passes == 2.f);
        int p=0, n=0, in=0, raw=0, ran=0;
        auto il=[](unsigned,unsigned,bool){};
        auto il_input=[](){ return 0; };
        auto after_network=[](){};
        for (unsigned k=0; k<stack_passes(s); ++k) {
""" + part(stage, 'const bool reset = reset_all') + part(stage, 'if (il_on && mv_view) {') + part(
    stage, 'const bool stable = il_preset == 2u;', '// each slot') + part(
    stage, '// Sade uses the same network inputs.', "// (the first pass's input") + part(
    stage[sade_log:], 'if (', 'if (il_styled && m.il_grade_form') + r"""
                assert(sade && m.facts.sade == 3u);
""" + part(stage, 'if (reset || !m.il_valid) {') + part(stage, 'm.il_lf_valid = false;') + part(
    stage, 'for (uint32_t j = 0; j < il_n; ++j) {\n                    il(3u', 'm.network_motion = {};') + part(
    stage, 'm.il_valid = true; m.il_frame = 1;', 'if (!il_fresh_history) vectors(1u, age);') + part(
    stage, 'invoke_network(slot, in, raw, false);') + part(stage, 'm.il_last[slot] = m.il_frame++;') + r"""
                }
            } else {
""" + part(stage, 'invoke_network(k, p, n, reset);') + r"""
            }
        }
    }
    unsigned expected=mode == Real3 ? 3 : mode == Real2 || (mode == Sade && first) ? 2 : 1;
    assert(calls == expected);
    assert(used == (mode == Sade && !first ? 2u : (1u << expected)-1u));
    assert((logText.find("Fast 2 display rule: Sade\n") != std::string::npos) == (mode == Sade));
    assert(logText.find("fallback") == std::string::npos);
}

int main() {
    for (Mode mode : {Sade, Real2, Real3, Extrapolation}) {
        Config cfg;
        cfg.MochizukiRenoPassesMode.v = mode == Sade || mode == Extrapolation;
        cfg.MochizukiRenoFastUseExtrapolation.v = mode == Extrapolation;
        cfg.MochizukiRenoPasses.v = mode == Real3 ? 3 : 2;
        Session session;
        session.vram.usage=2000;
        for (int i=0; i<100; ++i) {
            const int network = 2 + i % 2;
            logText.clear();
            const char* name = network == 2 ? "CC_SMALL_FP8_OPTIMIZED" : "CC_SILVER_AARDWOLD_OPTIMIZED";
            ImGui::click=name;
            MochizukiNetworkControls(&cfg);
            ImGui::click.clear();
            writes=0;
            MochizukiNetworkControls(&cfg);
            assert(!writes && ImGui::preview == name);
            auto frame=MochizukiFrame(cfg);
            MochizukiNrControls c{};
            fill(cfg,c);
            Settings reno=settings(c);
            auto key=make_key(&frame, reno, network);
            assert(key.maxPasses == (mode == Real3 ? 3u : mode == Real2 ? 2u : 1u));
            assert(!(session.net == key) && !session.resetPending);
            session.historyBits=3;
            session.historyCount=2;
            session.building=session.buildDone=true;
            session.buildKey=key;
            session.built=std::make_unique<ProductRuntime>();
            session.built->network=network;
            auto* old=session.runtime.get();
            std::string why;
            assert(session.EnsureNetwork(key, {}, nullptr, why));
            assert(session.net == key && session.retired.get() == old);
            assert(session.resetPending && !session.historyBits && !session.historyCount);
            assert(session.infoExperimental == (network == 2) && session.infoOptimized == (network == 3));
            assert(live == 2);
            session.retired.reset();
            assert(live == 1);
            State states[4];
            Impl stage;
            record(&session, reno, mode, true, stage, states);
            record(&session, reno, mode, false, stage, states);
        }
    }
    assert(!live);
    puts("CPU menu, replacement, Sade/Real 2/Real 3/Extrapolation, graph history gate: 400 switches, 800 frames OK");
}
"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    markers = tmp / 'dlssnr-amd'
    for net in ('r4-small', 'r4-silver'):
        path = markers / 'aco' / net / 'shaders'
        path.mkdir(parents=True)
        (path / 'block-routes.txt').touch()
    (markers / 'dlssnr-small.bin').touch()
    subprocess.run(['g++', '-std=c++20', '-I', back, '-I', runtime, '-I', core,
                    '-x', 'c++', '-', '-o', tmp / 'test'], text=True, input=code, check=True)
    subprocess.run([tmp / 'test'], check=True, cwd=tmp, env={k: v for k, v in os.environ.items() if k != 'NR_IL_PRESET'})
