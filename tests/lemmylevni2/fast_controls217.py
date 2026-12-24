"""Compile the control mapping and exported info size negotiation, including old INI combinations."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
backend = root / "OptiScaler/dlssnr/backend"
host = (backend / "MochizukiBackend.cpp").read_text()
runtime = (backend / "mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
snippet = host[host.index("#define MZR_F", host.index("void FillMochizukiControls(")):host.index("// The live mochizuki session")]
info = runtime[runtime.index("static_assert(alignof(MochizukiNrControls)"):runtime.index("// Never fails the session:")]
assert "info.pass_path = s->infoPassPath;" in runtime
assert "runtime->reno->pass_path()" in runtime
present = (backend.parent / "amd/PresentExperimental.h").read_text()
assert "in.fastMotionAvailable = flowValid;" in present
assert "next.fastMotionAvailable = (info->flags & MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION) == 0;" in runtime
assert "sf.fast_motion_available = job.fastMotionAvailable;" in runtime
# 2.1.17 Sade test: reported only for the temporal pair, and only when the stage really ran the rule.
assert "infoSade.store(path == 2 ? runtime->reno->sade_active() : 0u" in runtime
assert "if (const uint32_t sade = s->infoSade; info.pass_path == 2 && sade)\n            info.pass_path = 4u + sade;" in runtime
assert "prepare_fast(abandon, styled, fast || replacing, sade)" in runtime and "sade = fast ? rs.fast_sade : 0u;" in runtime
# Every version reaches the stage: the control is a number there, cut to the ones it knows.
options = (backend / "mochizuki_runtime/MochizukiRenoOptions.inc").read_text()
assert "RDX_U(reno_fast_sade, fast_sade, 0u, 0, 3)" in options and "out.reno.field = std::clamp(c.member, uint32_t(low), uint32_t(high));" in runtime
code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstring>
#include <initializer_list>
#include "mochizuki_runtime/MochizukiNrControls.h"
template<class T> struct Option { T v; T value_or_default() const { return v; } };
struct Config {
#define MZR_F(name, def, lo, hi, group, label, member, help) Option<float> name{def};
#define MZR_U(name, def, lo, hi, group, label, member, help) Option<uint32_t> name{def};
#define MZR_B(name, def, lo, hi, group, label, member, help) Option<bool> name{def};
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
};
""" + host[host.index("float MzSetting("):host.index("// What mochizuki takes with each frame")] + info + r"""
void fill(const Config& cfg, MochizukiNrControls& c) {
""" + snippet + r"""
int main() {
    for (size_t n=0; n<=4096; ++n) {
        const auto written=InfoBytes(n);
        assert(written<=n && written<=sizeof(MochizukiNrInfo));
        assert((written >= 368)==(n >= 368));
        assert((written >= 372)==(n >= 372));
        assert((written >= 376)==(n >= 376));
        if (n>=364 && n<368) assert(written==364);
    }
    // The Sade test's field is a suffix. Every byte a 2.1.17 runtime reads stays, and only the shared pair gets it.
    static_assert(offsetof(MochizukiNrControls,reno_fast_sade)==620 && sizeof(MochizukiNrControls)==624);
    for (bool real : {false,true}) for (bool extrapolate : {false,true}) for (float strength : {1.f,2.f,3.f}) {
        Config cfg{};
        assert(!cfg.MochizukiRenoFastSade.v);
        cfg.MochizukiRenoPassesMode.v=real?0u:1u;
        cfg.MochizukiRenoFastUseExtrapolation.v=extrapolate;
        cfg.MochizukiRenoFastStrength.v=strength;
        cfg.MochizukiFrameReuse.v=true;
        MochizukiNrControls off{}, on{};
        fill(cfg,off);
        cfg.MochizukiRenoFastSade.v=true;   // (a profile of an earlier test build has no version: the first fast one)
        fill(cfg,on);
        assert(!std::memcmp(&off,&on,offsetof(MochizukiNrControls,reno_fast_sade)) && !off.reno_fast_sade);
        assert(on.reno_fast_sade==(!real && !extrapolate ? 2u : 0u));
        for (unsigned version : {0u,1u,2u,3u,4u,99u}) {
            MochizukiNrControls c{}, alone{};
            cfg.MochizukiRenoFastSadeVersion.v=version;
            cfg.MochizukiRenoFastSade.v=true;
            fill(cfg,c);
            assert(!std::memcmp(&off,&c,offsetof(MochizukiNrControls,reno_fast_sade)));
            assert(c.reno_fast_sade==(!real && !extrapolate ? std::clamp(version,1u,3u) : 0u));
            cfg.MochizukiRenoFastSade.v=false;   // (a version without Sade is the shared pair)
            fill(cfg,alone);
            assert(!std::memcmp(&off,&alone,sizeof(off)));
        }
    }
    // Only a new explicit opt-in may override the pair, never a historic Fast method.
    for (unsigned saved : {0u,1u,2u,3u,4u,5u,99u}) {
        Config cfg{};
        cfg.MochizukiRenoPassesMode.v=1u;
        cfg.MochizukiRenoFastMethod.v=saved;
        cfg.MochizukiRenoFastExtrapolationPasses.v=6.f;
        cfg.MochizukiRenoFastExtrapolationHaloLimit.v=true;
        cfg.MochizukiRenoFastExtrapolationFine.v=1.75f;
        cfg.MochizukiFrameReuse.v=true;
        assert(!cfg.MochizukiRenoFastUseExtrapolation.v);
        for (float raw : {-4.f,1.f,1.75f,2.f,2.77f,3.f,8.f,NAN,INFINITY}) {
            cfg.MochizukiRenoFastStrength.v=raw;
            MochizukiNrControls orig{}, alt{}, restored{}, real{};
            fill(cfg,orig);
            assert(orig.reno_fast_method==4u && orig.reno_frame_reuse);
            cfg.MochizukiRenoFastUseExtrapolation.v=true;
            fill(cfg,alt);
            assert(alt.reno_fast_method==0u && alt.reno_passes_mode==1u && !alt.reno_frame_reuse);
            assert(alt.reno_fast_passes_0==(std::isfinite(raw)?std::clamp(raw,1.f,3.f):2.f));
            assert(alt.reno_fast_halo_limit_0==1 && alt.reno_fast_fine_0==1.75f);
            cfg.MochizukiRenoPassesMode.v=0u;
            fill(cfg,real);
            assert(!real.reno_passes_mode && real.reno_frame_reuse && real.reno_fast_passes_0==6.f);
            cfg.MochizukiRenoPassesMode.v=1u;
            cfg.MochizukiRenoFastUseExtrapolation.v=false;
            fill(cfg,restored);
            assert(!std::memcmp(&orig,&restored,sizeof(orig)));
            assert(cfg.MochizukiRenoFastMethod.v==saved && cfg.MochizukiRenoFastExtrapolationPasses.v==6.f);
        }
    }
    for (unsigned method=0; method<5; ++method)
    for (unsigned real : {1u, 2u, 4u, 30u})
    for (unsigned slots=2; slots<=8; ++slots)
    for (unsigned preset : {1u, 2u})
    for (bool depth : {false, true})
    for (unsigned reuse=0; reuse<4; ++reuse) {
        Config cfg{};
        cfg.MochizukiRenoPasses.v=real;
        cfg.MochizukiRenoFastMethod.v=method;
        cfg.MochizukiRenoFastInterleavedPasses.v=slots;
        cfg.MochizukiRenoFastInterleavedPreset.v=preset;
        cfg.MochizukiRenoFastInterleavedDepth.v=depth;
        cfg.MochizukiFrameReuse.v=true;
        cfg.MochizukiFrameReuseMode.v=reuse;
        for (unsigned mode : {0u, 1u, 0u}) {
            cfg.MochizukiRenoPassesMode.v=mode;
            MochizukiNrControls c{};
            fill(cfg,c);
            assert(c.reno_fast_strength==2.f);
            for (float raw : {-4.f,1.f,1.37f,2.f,2.51f,3.f,9.f,NAN,INFINITY,-INFINITY}) {
                cfg.MochizukiRenoFastStrength.v=raw;
                MochizukiNrControls edited{};
                fill(cfg,edited);
                assert(edited.reno_fast_strength==(mode && std::isfinite(raw) ? std::clamp(raw,1.f,3.f) : 2.f));
                // Every byte consumed by the previous runtime must remain unchanged.
                assert(!std::memcmp(&edited,&c,offsetof(MochizukiNrControls,reno_fast_strength)));
            }
            cfg.MochizukiRenoFastStrength.v=2.f;
            assert(c.reno_passes_mode==mode && c.reno_passes==real);
            assert(c.reno_frame_reuse==1 && c.reno_frame_reuse_mode==reuse);
            assert(c.reno_fast_method==(mode ? 4u : method));
            assert(c.reno_fast_interleaved_passes==(mode ? 2u : slots));
            assert(c.reno_fast_interleaved_preset==(mode ? 2u : preset));
            assert(c.reno_fast_interleaved_depth==(mode ? 1u : unsigned(depth)));
        }
    }
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/"fast_controls"
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-I', backend,
                    '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    subprocess.run([exe], check=True)
print("PASS 2240 real/Fast/real round trips, 67200 strength edits, 63 explicit extrapolation round trips, 616-byte prefix and 4097 info sizes")

subprocess.run(['python3', '-I', '-B', Path(__file__).with_name('stage217.py')], check=True)
