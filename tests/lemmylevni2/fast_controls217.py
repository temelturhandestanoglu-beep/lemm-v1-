"""Compile the control mapping and exported info size negotiation, including old INI combinations."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
backend = root / "OptiScaler/dlssnr/backend"
host = (backend / "MochizukiBackend.cpp").read_text()
runtime = (backend / "mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
snippet = host[host.index("#define MZR_F", host.index("void FillMochizukiControls(")):host.index("// The live mochizuki session")]
# 2.1.19's option reaches a session whose frames come from the game's upscaler, and no other: both senders go through this.
session = host[host.index("MochizukiNrControls SessionControls("):]
session = session[:session.index("\n}") + 2]
assert host.count("SessionControls(api->controlDefaults, ownLists)") == 2
assert host.count("FillMochizukiControls(") == 2, "a sender goes past SessionControls"
info = runtime[runtime.index("static_assert(alignof(MochizukiNrControls)"):runtime.index("// Never fails the session:")]
assert "info.pass_path = s->infoPassPath;" in runtime
assert "runtime->reno->pass_path()" in runtime
present = (backend.parent / "amd/PresentExperimental.h").read_text()
assert "in.fastMotionAvailable = flowValid;" in present
assert "next.fastMotionAvailable = (info->flags & MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION) == 0;" in runtime
assert "sf.fast_motion_available = job.fastMotionAvailable;" in runtime
# Sade: reported only for the temporal pair, and only when the stage really ran the rule.
assert "infoSade.store(path == 2 ? runtime->reno->sade_active() : 0u" in runtime
assert "if (const uint32_t sade = s->infoSade; info.pass_path == 2 && sade)\n            info.pass_path = 4u + sade;" in runtime
assert "prepare_fast(abandon, styled, fast || replacing)" in runtime
# The ABI is unchanged. The host sends code 3 for Sade, and 4 for it with 2.1.19's option, which is off.
options = (backend / "mochizuki_runtime/MochizukiRenoOptions.inc").read_text()
assert "RDX_U(reno_fast_sade, fast_sade, 0u, 0, 4)" in options and "out.reno.field = std::clamp(c.member, uint32_t(low), uint32_t(high));" in runtime
guard = (backend.parent / 'amd/GoruntuKoruma.h').read_text()
predicate = guard[guard.index('template <class Options> static bool SadeRuns'):guard.index('// Separate instance from Present.')]
assert "guard.sade = guard.halo && mochizuki && AmdPreSr::GoruntuKoruma::SadeRuns(cfg);" in present
assert 'AmdPreSr::GoruntuKoruma::SadeRuns(cfg)' in (backend.parent / 'amd/AmdBridge.cpp').read_text()
assert 's.halo && s.sade ? 2048u : 0u' in guard and '(sade ? 2u : 0u)' in guard
config = (root/'OptiScaler/Config.cpp').read_text()
start = config.index('#define MZR_F', config.index('MochizukiPreprocessInverse.set_from_config'))
load = config[start:config.index('#undef MZR_B', start)+len('#undef MZR_B')].replace('dlssnr/backend/', '')
code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstring>
#include <initializer_list>
#include "mochizuki_runtime/MochizukiNrControls.h"
#include <map>
#include <string>
#include <optional>
template<class T> struct Option {
    T v;
    T value_or_default() const { return v; }
    template<class U> void set_from_config(std::optional<U> x) { if(x) v=T(*x); }
};
using Profile = std::map<std::string,float>;
""" + predicate + r"""
struct Config {
#define MZR_F(name, def, lo, hi, group, label, member, help) Option<float> name{def};
#define MZR_U(name, def, lo, hi, group, label, member, help) Option<uint32_t> name{def};
#define MZR_B(name, def, lo, hi, group, label, member, help) Option<bool> name{def};
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    inline static const Config* now = nullptr;
    static const Config* Instance() { return now; }
    void read(const Profile& profile) {
        auto readFloat = [&](const std::string& section, const std::string& key)->std::optional<float> {
            assert(section=="DlssNr" && !key.starts_with("MochizukiRenoFastSade"));
            if (profile.contains(key)) return profile.at(key);
            return {};
        };
        auto readUInt = readFloat;
        auto readBool = readFloat;
""" + load + r"""
    }
};
""" + host[host.index("float MzSetting("):host.index("// What mochizuki takes with each frame")] + info + r"""
void fill(const Config& cfg, MochizukiNrControls& c) {
""" + snippet + r"""
enum class MochizukiPlace { BeforeSr, AfterSr, Present };
MochizukiPlace place = MochizukiPlace::BeforeSr;
MochizukiPlace MochizukiPlacementNow() { return place; }
#define FillMochizukiControls fill
""" + session + r"""
int main() {
    for (size_t n=0; n<=4096; ++n) {
        const auto written=InfoBytes(n);
        assert(written<=n && written<=sizeof(MochizukiNrInfo));
        assert((written >= 368)==(n >= 368));
        assert((written >= 372)==(n >= 372));
        assert((written >= 376)==(n >= 376));
        if (n>=364 && n<368) assert(written==364);
    }
    // Compile the production Config table, host mapping and edge rule together. Missing keys, old versions, an
    // old FastMethod without an explicit choice, and even conflicting manual edits must all pick one method.
    static_assert(offsetof(MochizukiNrControls,reno_fast_sade)==620 && sizeof(MochizukiNrControls)==624);
    unsigned checked = 0;
    for (int mode : {-1,0,1})
    for (int extrap : {-1,0,1})
    for (int oldSade : {-1,0,1})
    for (int version : {-1,0,1,2,3,4,99})
    for (int method : {-1,0,1,2,3,4,5,99})
    for (float strength : {1.f,1.37f,2.f,2.45f,3.f}) {
        Profile profile{{"MochizukiRenoFastStrength",strength}};
        if (mode>=0) profile["MochizukiRenoPassesMode"]=float(mode);
        if (extrap>=0) profile["MochizukiRenoFastUseExtrapolation"]=float(extrap);
        if (method>=0) profile["MochizukiRenoFastMethod"]=float(method);
        Config ref{};
        ref.read(profile);
        MochizukiNrControls expected{};
        fill(ref,expected);
        if (oldSade>=0) profile["MochizukiRenoFastSade"]=float(oldSade);
        if (version>=0) profile["MochizukiRenoFastSadeVersion"]=float(version);
        Config cfg{};
        cfg.read(profile);
        MochizukiNrControls c{};
        fill(cfg,c);
        assert(!std::memcmp(&expected,&c,sizeof c));
        const bool sade=mode==1 && extrap!=1;
        assert(c.reno_passes_mode==unsigned(mode==1) && c.reno_fast_sade==(sade ? 3u : 0u));
        assert(SadeRuns(cfg)==sade);
        assert(cfg.MochizukiRenoFastStrength.v==strength && c.reno_fast_strength==(mode==1 ? strength : 2.f));
        if (sade) assert(c.reno_fast_method==4 && c.reno_fast_interleaved_preset==2 && c.reno_fast_interleaved_passes==2);
        if (mode==1 && !sade) assert(!c.reno_fast_method && c.reno_fast_passes_0==strength && !c.reno_frame_reuse);
        // The option changes Sade's code and nothing else, whatever else the profile holds.
        profile["MochizukiRenoFastLessGhost"]=1.f;
        Config less{};
        less.read(profile);
        MochizukiNrControls lc{};
        fill(less,lc);
        assert(lc.reno_fast_sade==(sade ? 4u : 0u) && SadeRuns(less)==sade);
        // Frames without the upscaler's sub-pixel shift keep plain Sade (ownLists: NR without upscaling, NR at Present).
        for (const Config* asked : {&cfg,&less}) for (bool own : {false,true})
        for (MochizukiPlace at : {MochizukiPlace::BeforeSr,MochizukiPlace::AfterSr,MochizukiPlace::Present}) {
            Config::now=asked;
            place=at;
            const MochizukiNrControls sent=SessionControls(MochizukiNrControls{},own);
            const bool takes=asked==&less && !own && at!=MochizukiPlace::AfterSr;
            assert(!std::memcmp(&sent,takes ? &lc : &c,sizeof sent));
        }
        lc.reno_fast_sade=c.reno_fast_sade;
        assert(!std::memcmp(&lc,&c,sizeof c));
        ++checked;
    }
    assert(checked==7560);
    // Verify the out-of-range rows in the WARP probe against the actual host converter, too.
    for (unsigned mode : {2u, 99u, 0xffffffffu}) for (bool extrap : {false,true}) {
        Config cfg{};
        cfg.MochizukiRenoPassesMode.v=mode;
        cfg.MochizukiRenoFastUseExtrapolation.v=extrap;
        MochizukiNrControls c{};
        fill(cfg,c);
        assert(c.reno_passes_mode==1u && c.reno_fast_sade==(extrap ? 0u : 3u));
        assert(SadeRuns(cfg)==!extrap);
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
print("PASS 7560 saved profiles and halo routes, 2240 real/Fast/real round trips, 67200 strength edits, 63 explicit extrapolation round trips, 616-byte prefix and 4097 info sizes")

subprocess.run(['python3', '-I', '-B', Path(__file__).with_name('stage217.py')], check=True)
