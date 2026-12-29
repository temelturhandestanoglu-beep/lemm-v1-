"""#503 CPU admission. Compile both route gates, host handshake and the runtime's installed-model verdict."""
from pathlib import Path
from textwrap import dedent, indent
import subprocess
import tempfile

nr = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr'
api = nr / 'backend/mochizuki_runtime'
runtime = (api / 'MochizukiNrRuntime.cpp').read_text(encoding='utf-8-sig')
host = (nr / 'backend/MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
frame = (nr / 'amd/AmdPreSr.h').read_text(encoding='utf-8-sig')
bridge = (nr / 'amd/AmdBridge.cpp').read_text(encoding='utf-8-sig')
present = (nr / 'amd/PresentExperimental.h').read_text(encoding='utf-8-sig')


def cut(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


assert host.index('api->table.PrepareFrame(') < host.index('*frame.ghost503Ready =') < host.index(
    'return RecordProducer(cmd, job.handle')
assert runtime.index('job->private_output = s->result;') < runtime.index('job->current_silver =')
assert bridge.index('replacement = b->Record(') < bridge.index('    if (duplicate)') < bridge.index(
    'person->Record(') < bridge.index('if (bench || DlssNr::Status222::monitor.Wanted())')
assert bridge.index('in.ghost503Ready =') < bridge.index('replacement = b->Record(') < bridge.index('boil->Record(')
assert present.index('cmd->CopyResource(depth.Get(), realDepth);') < present.index('in.ghost503Ready =') < present.index(
    'result = mochizuki->Record(') < present.index('boil.Record(')

parts = {
    'ABI': cut(runtime, 'static_assert(sizeof(MochizukiNrJob)', '\n#endif'),
    'FEATURES': cut(runtime, '    return MOCHIZUKI_NR_FEATURE_ANY_QUEUE', '\n}'),
    'FRAME': cut(frame, 'struct Frame\n', 'struct LookSettings'),
    'MODEL': cut(runtime, '    int ActiveModel() const', '    // StartBuild snapshots'),
    'RUNTIME': cut(runtime, '            if (info->flags & MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER)', '\n#endif'),
    'FEATURE_READ': cut(host, '    const uint32_t features = frame.', '    {\n        // mochizuki\'s own keys'),
    'REQUEST': cut(host, '    if (frame.ghost503Ready &&', '    // Person protection\'s first pass'),
    'RESULT': cut(host, '    if (frame.ghost503Ready)\n', '\n#endif'),
    'SR': cut(bridge, '    const auto independentDepth =', '    const bool personReady =') +
          cut(bridge, '    bool ghost503Ready = false;', '    if (!continuity.keep || in.continuityCrop)'),
    'PRESENT': cut(present, '        bool ghost503Ready = false;', '        bool refusedConsumer ='),
    'SAMELIST': cut(host, '    if (sameList)\n', '    // Every other decline'),
    'SAMEFRAME': cut(host, '        if (sameFrame)\n', '        // A submission on another thread'),
    'GUIDES': cut(bridge[bridge.index('Sample entry {'):], 'replacement != nullptr,', ', foveated, false, ghost503Enabled'),
    'TERMINAL': cut(present, '            in.frameReuseEligible = flowValid', '            DlssNr::Perf212::Scope record212'),
}

cpp = r'''
#include "MochizukiNrApi.h"
#include "MochizukiNrControls.h"
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <type_traits>
struct OldJob { uint32_t struct_size; void* handle; void* private_output; void* first_pass_output; };
static_assert(MZ_NR_ABI_VERSION == 1 && std::is_standard_layout_v<MochizukiNrJob>);
static_assert(sizeof(OldJob) == sizeof(MochizukiNrJob) && alignof(OldJob) == alignof(MochizukiNrJob));
static_assert(offsetof(OldJob, handle) == offsetof(MochizukiNrJob, handle));
static_assert(offsetof(OldJob, private_output) == offsetof(MochizukiNrJob, private_output));
static_assert(offsetof(OldJob, first_pass_output) == offsetof(MochizukiNrJob, first_pass_output));
@ABI@
using UINT = unsigned;
using D3D12_RESOURCE_STATES = unsigned;
constexpr unsigned D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE = 1;
constexpr unsigned NVSDK_NGX_DLSS_Feature_Flags_MVLowRes = 2;
struct ID3D12Resource {} colour, motion, depth;
@FRAME@
namespace nr { enum class NetworkModel { SmallFp8, Silver }; }
struct Runtime {
    int model = 3;
    bool small_fp8_optimized() const { return model == 2; }
    bool optimized() const { return model == 3; }
    auto network() const { return model == 1 ? nr::NetworkModel::SmallFp8 : nr::NetworkModel::Silver; }
};
struct Key { bool int4 = true, renodx = true; int generation = 1; bool operator==(const Key&) const = default; };
struct Session {
    Runtime installed, *runtime = &installed;
    Key net;
    struct {
        struct { bool nr_enabled = true; } reno;
        struct { bool enabled = true, apply_model = true; } controls;
        bool motion = true, fastMotionAvailable = true, reset = false, terminalImage = false, continuity = false;
    } job;
    @MODEL@
    void prepare(const MochizukiNrFrameInfo* info, MochizukiNrJob* job, Key key) {
        auto* s = this;
        @RUNTIME@
    }
};
uint32_t features() {
    @FEATURES@
}
struct Option { bool on = true; bool value_or_default() const { return on; } };
struct Config {
    Option MochizukiGhost503, MochizukiInt4, MochizukiApplyModel, MochizukiUseDepth, MochizukiTemporal;
    static Config* Instance() { static Config c; return &c; }
};
struct Trial {
    struct Filter { bool failed=false; bool GhostFailed() const {return failed;} } boil;
    bool depthDirectionKnown=true, gridTransition=false;
    bool duplicate = false;
    bool depthOK = false, motionOK = false;
    Session session;
    Key key;
    Frame f{&colour,&motion,&depth};
    struct { bool keep=false; } continuity;
    bool mochizuki=true, haveFlags=true, foveated=false, afterUpscale=false, displayMotionDeclared=false;
    unsigned flags=NVSDK_NGX_DLSS_Feature_Flags_MVLowRes, renderWidth=1920, renderHeight=1080;
    bool scaleXKnown=true, scaleYKnown=true, flowValid=true, realDepth=true, stableLast=true;
    bool record=true, gridChanged=false, restarted220=false, flowJustValid=false;
    bool temporal=true, controlsSentValid=true, old=false;
    struct { bool apply_model=true, reno_nr_enabled=true; } accepted;
    bool allowed(Frame frame) {
        auto* api = this;
        getFeatures = old ? &legacyFeatures : &features;
        MochizukiNrFrameInfo fi{};
        fi.flags = MZ_NR_FRAME_FLAG_INT4;
        @FEATURE_READ@
        @REQUEST@
        MochizukiNrJob job{};
        job.struct_size = offsetof(MochizukiNrJob, first_pass_output);
        job.current_silver = 1; // Deliberately dirty padding in the legacy-DLL test.
        if (old) assert(!(fi.flags & MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER));
        else session.prepare(&fi, &job, key);
        @RESULT@
        return frame.ghost503Ready && *frame.ghost503Ready;
    }
    static uint32_t legacyFeatures() { return MOCHIZUKI_NR_FEATURE_FRAME_REUSE; }
    uint32_t (*getFeatures)() = nullptr;
    void* repeat(bool sameList, bool sameFrame) {
        Frame frame=f;
        frame.duplicateEvaluation=&duplicate;
        [[maybe_unused]] bool repeatLogged=false;
        auto SetStatus=[](const char*){};
#define LOG_INFO(...)
@SAMELIST@
@SAMEFRAME@
#undef LOG_INFO
        return &f;
    }
    bool sr() {
        Frame in=f;
        const auto& cfg=*Config::Instance();
@SR@
        bool* replacement = &ghost503Ready;
        struct {bool result,depth,motion;} reported { @GUIDES@ };
        depthOK=reported.depth;
        motionOK=reported.motion;
        return allowed(in);
    }
    bool present(bool current) {
        Frame in=f;
        const float strength=0, boilStrength=0;
        const bool terminal=true;
        @PRESENT@
        @TERMINAL@
        assert(in.terminalImage == (!current && in.frameReuseEligible));
        return allowed(in);
    }
};
int main() {
    assert(features() & MOCHIZUKI_NR_FEATURE_CURRENT_SILVER);
    MochizukiNrFrameInfo legacy{};
    MochizukiNrJob result{};
    result.current_silver=43;
    Session{}.prepare(&legacy, &result, {});
    assert(result.current_silver == 43); // Old host, new runtime.
    for (int m=0; m<4; ++m) {
        Trial t;
        t.session.installed.model=m;
        assert(t.sr()==(m==3) && t.present(true)==(m==3));
        // Refused Silver on a terminal Present must not change the reuse decision.
        assert(t.session.job.terminalImage == (m!=3));
        t.session.job.terminalImage=false;
        ++t.session.net.generation;
        assert(!t.present(true) && t.session.job.terminalImage);
        t.session.job.terminalImage=false;
        assert(!t.sr() && !t.session.job.terminalImage);
    }
    auto decline=[](auto modify) {
        Trial t;
        modify(t);
        assert(!t.sr() && !t.present(true));
    };
    decline([](Trial& t){ t.old=true; });
    decline([](Trial& t){ t.session.runtime=nullptr; });
    decline([](Trial& t){ ++t.session.net.generation; });
    decline([](Trial& t){ t.session.job.reset=true; });
    decline([](Trial& t){ t.session.job.fastMotionAvailable=false; });
    decline([](Trial& t){ t.session.job.motion=false; });
    decline([](Trial& t){ t.session.job.terminalImage=true; });
    decline([](Trial& t){ t.session.job.continuity=true; });
    decline([](Trial& t){ t.session.job.controls.apply_model=false; });
    decline([](Trial& t){ t.session.job.reno.nr_enabled=false; });
    decline([](Trial& t){ t.controlsSentValid=false; });
    decline([](Trial& t){ t.temporal=false; });
    for (auto opt : { &Config::Instance()->MochizukiGhost503, &Config::Instance()->MochizukiInt4,
                      &Config::Instance()->MochizukiApplyModel, &Config::Instance()->MochizukiUseDepth }) {
        opt->on=false; Trial t; assert(!t.sr() && !t.present(false)); opt->on=true;
    }
    for (auto bad : { &Trial::realDepth, &Trial::depthDirectionKnown, &Trial::stableLast, &Trial::flowValid }) {
        Trial t; t.*bad=false; assert(!t.present(false));
    }
    for (auto cut : { &Trial::gridChanged, &Trial::flowJustValid, &Trial::restarted220, &Trial::foveated }) {
        Trial t; t.*cut=true; assert(!t.present(false));
    }
    {
        Trial fresh;
        fresh.session.installed.model=3;
        assert(fresh.present(true));
        fresh.boil.failed=true;
        for(int n=0;n<256;++n) assert(!fresh.present(false));
        fresh.boil.failed=false;
        assert(fresh.present(true));
    }
    Trial t;
    t.f.reset=true; assert(!t.sr() && !t.present(false)); t.f.reset=false;
    t.f.depth=nullptr; assert(!t.sr()); t.f.depth=t.f.motion; assert(!t.sr()); t.f.depth=&depth;
    t.scaleXKnown=false; assert(!t.sr()); t.scaleXKnown=true;
    t.f.motionScaleX=0; assert(!t.sr()); t.f.motionScaleX=1;
    t.haveFlags=false; assert(!t.sr()); t.haveFlags=true;
    t.foveated=true; assert(!t.sr()); t.foveated=false;
    t.continuity.keep=true; assert(!t.sr()); t.continuity.keep=false;
    t.afterUpscale=true; assert(!t.sr()); t.f.postMotionConfirmed=true; assert(t.sr());
    t.renderWidth=0; assert(!t.sr() && !t.motionOK);
    t.renderWidth=1920; t.f.motionScaleX=0; assert(!t.sr() && !t.motionOK);
    t.f.motionScaleX=1; t.f.depth=t.f.motion; assert(!t.sr() && !t.depthOK);
    t.f.depth=t.f.colour; assert(!t.sr() && !t.depthOK);
    t.f.depth=&depth; assert(t.sr() && t.depthOK && t.motionOK);
    for(int i=0;i<3;i++) {
        Trial repeated;
        assert((repeated.repeat(i==1,i==2)==nullptr)==(i>0));
        assert(repeated.duplicate==(i>0));
    }
    std::puts("PASS #503 x64 old/new jobs, actual model and fallback, temporal history, real depth, SR and Present");
}
'''
for name, code in parts.items():
    cpp = cpp.replace('@' + name + '@', indent(dedent(code), '        ') if name == 'SR' else code)
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp)
    (path / 'admit.cpp').write_text(cpp, encoding='utf-8')
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-pedantic', '-I', str(api),
                    'admit.cpp', '-o', 'admit'], cwd=temp, check=True)
    subprocess.run([str(path / 'admit')], cwd=temp, check=True)
