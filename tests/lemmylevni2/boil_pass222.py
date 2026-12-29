"""Exercise production BoilPass and both insertion sites with a CPU-only, failure-injecting GPU stub."""
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
amd = root / 'OptiScaler/dlssnr/amd'
bridge = (amd / 'AmdBridge.cpp').read_text(encoding='utf-8')
present = (amd / 'PresentExperimental.h').read_text(encoding='utf-8')


def block(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


assert bridge.count('boil->Record(') == present.count('boil.Record(') == 1
assert bridge.index('person->Record(') < bridge.index('boil->Record(') < bridge.index('stabilizer->Record(')
assert bridge.index('boil->Submitted(') < bridge.index('b->Submitted(')
assert bridge.index('std::make_unique<AmdPreSr::BoilPass>(device, true)') < bridge.index('backend.store(b);')
assert present.index('runtimeAnswer = result;') < present.index('foveation->Unwarp(') < present.index(
    'boil.Record(') < present.index('stabilizer->Record(') < present.index('koruma->Record(')
assert 'comparison.Record(device.Get(), cmd.Get(), width, height, input.Get(), runtimeAnswer, back,' in present
assert 'f.fastMotionAvailable = flowValid;' in present
assert 'boil.Active() || (gridWatch.pending' in present
assert 'context->boil.Invalidate();' in present
parts = {
    '@BRIDGE@': block(bridge, '    const float boilStrength =', '    const float stabilizerStrength ='),
    '@POWER@': block(present, '        const float boilStrength =', '        bool refusedConsumer ='),
    '@TERMINAL@': block(present, '            in.terminalImage =', '            DlssNr::Perf212::Scope record212'),
    '@PRESENT@': block(present, '            const bool continuous = stableLast', '            // 0.8 here'),
    '@CONFIRM@': block(present, '            if (boil.Active() &&', '            // Only after the runtime'),
}

stub = r'''
#include <atomic>
#include <cassert>
#include <cstdio>
#include <limits>
#include <stdexcept>
#include <thread>
using UINT = unsigned;
struct ID3D12Device {} device;
struct ID3D12CommandList {};
struct ID3D12GraphicsCommandList : ID3D12CommandList {
    auto* Get() { return this; }
} list;
struct ID3D12CommandQueue {} queue;
struct ID3D12Resource {} input, motion, output, filtered;
namespace AmdPreSr {
struct Frame {
    ID3D12Resource *colour=&input, *motion=&::motion, *depth=&input;
    bool* ghost503Ready=nullptr;
    bool terminalFallback503=false;
    bool fastMotionAvailable=true, reset=false, terminalImage=false, frameReuseEligible=true, postMotionConfirmed=true;
};
int constructed=0, destroyed=0, calls=0, forwarded=0, warnings=0, error=0;
bool history=false;
unsigned messages=0, observed=0, eligible=0, silver=0, recorded=0, reused=0, together=0, depth=0;
void report(const char*, const char*, unsigned n, unsigned ready, unsigned confirmed,
            unsigned submitted, unsigned kept, unsigned both, unsigned real, unsigned blocked, unsigned unconfirmed,
            unsigned declined, unsigned cut, unsigned gap, unsigned setting, unsigned rebuild) {
    assert(n==kept+blocked+unconfirmed+declined+cut+gap+setting+rebuild);
    ++messages; observed=n; eligible=ready; silver=confirmed;
    recorded=submitted; reused=kept; together=both; depth=real;
}
struct BoilFilter {
    bool tracked, usedGhost=false, initialized=false;
    bool GhostActive() const {return usedGhost;}
    bool GhostHistory() const {return usedGhost && history && initialized;}
    uint64_t LastCompleted() const { return 0; }
    uint64_t GhostTicket() const { return 0; }
    bool broken=false;
    bool GhostFailed() const {return broken;}
    std::atomic<bool> invalid{};
    BoilFilter(ID3D12Device* d, bool sr): tracked(sr) {
        assert(d==&device);
        if(error==1) throw std::bad_alloc();
        ++constructed;
    }
    ~BoilFilter() {++destroyed;}
    void Idle() {Invalidate();}
    void DiscardRecording(ID3D12CommandList*) {Invalidate();}
    void Invalidate() {invalid=true;}
    void Submitted(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c) {
        assert(tracked && q==&queue && n==1 && c && *c==&list);
        ++forwarded;
    }
    ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd, const Frame&, ID3D12Resource* answer,
                           bool keep, float strength, bool ghost) {
        if (ghost && error==5) broken=true; // one setup failure, local to this context
        initialized=usedGhost;
        usedGhost=ghost && !broken;
        if (ghost && broken && !strength) return answer;
        assert(cmd==&list && answer==&output && (strength>0 || ghost) && strength<=1);
        ++calls;
        history = !invalid.exchange(false) && keep;
        if(error==2) throw std::runtime_error("texture failed");
        if(error==3) return answer;
        if(error==4) return nullptr;
        return &filtered;
    }
};
}
'''

program = r'''
#include "BoilPass.h"
using namespace AmdPreSr;
template<class T> struct Option {
    T value;
    T value_or_default() const {return value;}
};
struct Config {
    Option<float> MochizukiBoilFilter{.5f};
    Option<bool> MochizukiApplyModel{true};
    Option<bool> MochizukiGhost503{false},MochizukiUseDepth{true},MochizukiInt4{true},MochizukiTemporal{true};
    static Config* Instance(){static Config c;return &c;}
};
struct Stable {int breaks=0;void Invalidate(){++breaks;}} anchor;
struct Motion {
    bool ghost503Ready=false;
    bool scaleXKnown=true, scaleYKnown=true, haveFlags=true, displayMotionDeclared=false;
    UINT flags=1;
    Frame f;
    BoilPass pass{&device,true};
    unsigned runSerial=0, lastBoilSerial=0, lastBoilTick=0, now=0;
    ID3D12Resource* sr(bool afterUpscale=false, ID3D12Resource* replacement=&output) {
        constexpr int NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=1;
        ++runSerial;
        now+=16;
        const auto& cfg=*Config::Instance();
        auto *cmd=&list;
        bool mochizuki=true;
        auto *boil=&pass;
        auto *stabilizer=&anchor;
        Frame in;
        const bool ghost503Enabled=cfg.MochizukiGhost503.value;
        if(ghost503Enabled && f.depth) in.ghost503Ready=&ghost503Ready;
        @BRIDGE@
        return replacement;
    }
};
struct Present {
    BoilPass boil{&device,false};
    bool flowValid=true, gridChanged=false, flowJustValid=false, restarted220=false, stableLast=true;
    bool current=true, cut=false, realDepth=true, foveated=false, actualSilver=true;
    float strength=0;
    bool frame(float setting, float edit, bool expectedTerminal) {
        Config::Instance()->MochizukiBoilFilter.value=setting;
        bool record=true,terminal=true; [[maybe_unused]] bool depthDirectionKnown=true;
        Frame f,in;
        f.reset=cut;
        f.fastMotionAvailable=flowValid;
        in.frameReuseEligible=flowValid;
        @POWER@
        @TERMINAL@
        assert(in.terminalImage==expectedTerminal);
        if (in.ghost503Ready) *in.ghost503Ready=actualSilver;
        Config::Instance()->MochizukiBoilFilter.value=edit;
        auto& cmd=list;
        auto* result=&output;
        auto* stabilizer=&anchor;
        unsigned now=1000, lastModifiedTick=980;
        [[maybe_unused]] Frame filterFrame=f;
        @PRESENT@
        bool* ran=&current;
        @CONFIRM@
        return result==&filtered;
    }
};
int main() {
    BoilPass pass{&device,true};
    auto* cmd=&list;
    ID3D12CommandList* batch[]={cmd};
    Frame f;
    for (int i=0; i<100000; ++i) {
        assert(pass.Record(cmd,f,&output,true,0)==&output);
        pass.Submitted(&queue,1,batch);
    }
    using limits=std::numeric_limits<float>;
    for (float v : {-.1f,1.01f,limits::quiet_NaN(),limits::infinity(),-limits::infinity()})
        assert(pass.Record(cmd,f,&output,true,v)==&output);
    f.terminalImage=true;
    assert(pass.Record(cmd,f,&output,true,.5f)==&output);
    f.terminalImage=false;
    f.motion=nullptr;
    assert(pass.Record(cmd,f,&output,true,.5f)==&output);
    f.motion=&motion;
    assert(constructed==0 && calls==0 && forwarded==0);
    Motion m;
    assert(m.sr()==&filtered && !history);
    assert(m.sr()==&filtered && history && !m.pass.Changed());
    std::thread submit([&]{m.pass.Submitted(&queue,1,batch);m.pass.Invalidate();});
    submit.join();
    assert(forwarded==1 && m.sr()==&filtered && !history);
    m.runSerial++;
    assert(m.sr()==&filtered && !history);
    m.now+=234;
    assert(m.sr()==&filtered && !history);
    m.scaleXKnown=false;
    assert(m.sr()==&output && m.pass.Changed());
    m.scaleXKnown=true;
    m.f.postMotionConfirmed=false;
    assert(m.sr(true)==&output);
    m.f.postMotionConfirmed=true;
    assert(m.sr(true)==&filtered && !history);
    assert(!m.sr(true,nullptr));
    assert(m.sr(true)==&filtered && !history);
    m.pass.Release();
    assert(!destroyed);
    for(int cause:{3,4}) {
        error=cause;
        assert(m.sr()==&output && !m.pass.Active());
        error=0;
        assert(m.sr()==&filtered && !history);
    }
    Present p;
    assert(!p.frame(0,.5f,true)); // A delayed consumer cannot acquire a filter after Record.
    assert(p.frame(.5f,0,false) && !history); // The reverse edit also waits for the next frame.
    assert(p.frame(.5f,.5f,false) && history);
    assert(p.frame(1,1,false) && !history && p.boil.Changed());
    p.cut=true;
    assert(p.frame(1,1,false) && !history);
    p.cut=false;
    p.flowValid=false;
    assert(!p.frame(1,1,false));
    p.flowValid=true;
    assert(p.frame(1,1,false) && !history);
    for(auto* flag : {&p.gridChanged,&p.flowJustValid,&p.restarted220}) {
        *flag=true;
        assert(p.frame(1,1,false) && !history);
        *flag=false;
    }
    p.current=false;
    assert(p.frame(1,1,false));
    p.current=true;
    assert(p.frame(1,1,false) && !history);
    p.strength=.2f;
    assert(!p.frame(0,0,false));
    p.strength=0;
    p.boil.Submitted(&queue,1,batch);
    assert(forwarded==1);
    p.boil.Release();
    assert(destroyed==1);
    for(int cause:{1,2}) {
        error=cause;
        assert(!p.frame(1,1,false));
        error=0;
        assert(!p.frame(1,1,true)); // Failed context cannot keep restricting reuse.
        assert(warnings==cause);
        p.boil.Release();
    }
    assert(p.frame(1,1,false) && !history);
    Config::Instance()->MochizukiGhost503.value=true;
    assert(p.frame(0,0,false) && p.boil.Changed() && !history);
    assert(p.frame(0,0,false) && !p.boil.Changed() && history);
    m.ghost503Ready=true;
    assert(m.sr()==&filtered && m.pass.Changed());
    m.ghost503Ready=false;
    assert(m.sr()==&output && m.pass.Changed());
    p.actualSilver=false;
    assert(!p.frame(0,0,false) && p.boil.Changed());
    assert(p.frame(.2f,.2f,false) && !history);
    p.actualSilver=true;
    assert(p.frame(.2f,.2f,false) && p.boil.Changed() && history);
    assert(p.frame(.2f,.2f,false) && !p.boil.Changed() && history);
    Config::Instance()->MochizukiGhost503.value=false;
    assert(p.frame(.2f,.2f,false) && p.boil.Changed() && history);
    Config::Instance()->MochizukiGhost503.value=true;
    p.realDepth=false;
    assert(!p.frame(0,0,true));
    p.realDepth=true;
    p.foveated=true;
    assert(!p.frame(0,0,true));
    p.foveated=false;
    assert(p.frame(.2f,.2f,false) && !history);
    Config::Instance()->MochizukiApplyModel.value=false;
    assert(!p.frame(1,1,true) && m.sr()==&output);
    assert(messages==1 && observed==1 && recorded==1 && together==0);
    Motion check;
    auto& cfg=*Config::Instance();
    cfg.MochizukiApplyModel.value=true;
    cfg.MochizukiBoilFilter.value=.5f;
    check.f.depth=nullptr;
    check.sr();
    assert(messages==2 && observed==1 && !depth && !recorded && !eligible && !silver);
    check.f.depth=&output;
    check.ghost503Ready=true;
    check.now=500;
    check.sr();
    assert(messages==3 && observed==2 && recorded==1 && !reused && together==1);
    for(int k=2;k<4096;++k) check.sr();
    assert(messages==6 && observed==4096 && eligible==4095 && silver==4095 && recorded==4095);
    assert(reused==4094 && together==4095 && depth==4095);
    assert(check.pass.GhostActive() && check.pass.GhostHistory() && !check.pass.GhostFailed());
    assert(check.pass.GetStats503().blocked==1 && check.pass.GetStats503().gap==1);
    cfg.MochizukiGhost503.value=false;
    check.ghost503Ready=false;
    for(int k=0;k<4096;++k) check.sr();
    assert(messages==6 && !check.pass.GhostActive() && !check.pass.GhostHistory());
    assert(check.pass.GetStats503().calls==0);
    cfg.MochizukiGhost503.value=true;
    check.sr();
    assert(messages==7 && observed==1 && eligible==1 && !silver && !reused && !recorded);
    assert(check.pass.GetStats503().unconfirmed==1);
    check.ghost503Ready=true;
    check.pass.Invalidate();
    check.sr();
    cfg.MochizukiBoilFilter.value=.2f;
    check.sr();
    check.pass.Idle();
    check.pass.Observe503(true,false,false,true,true);
    check.pass.Observe503(true,true,true,true);
    const auto stats=check.pass.GetStats503();
    assert(stats.calls==5 && stats.cut==1 && stats.changed==1 && stats.rebuild==1 && stats.declined==1);
    {
        Present live;
        cfg.MochizukiGhost503.value=true;
        auto before=warnings;
        assert(live.frame(0,0,false) && live.boil.GhostActive());
        assert(live.frame(0,0,false) && live.boil.GhostHistory());
        error=3; // temporary busy slot must not latch failure
        assert(!live.frame(0,0,false) && !live.boil.GhostFailed());
        error=0;
        assert(live.frame(0,0,false));
        error=5;
        assert(!live.frame(0,0,false) && live.boil.GhostFailed());
        error=0;
        const int frozen=calls;
        for (int i=0;i<1024;++i) assert(!live.frame(0,0,true));
        assert(calls==frozen && !live.boil.GhostActive() && !live.boil.GhostHistory());
        live.strength=.2f;
        assert(!live.frame(0,0,false)); // another consumer still owns the current frame
        live.strength=0;
        assert(live.frame(.2f,.2f,false) && !live.boil.GhostActive());
        assert(warnings==before+1 && cfg.MochizukiGhost503.value);
        live.boil.Release();
        assert(live.frame(0,0,false) && live.boil.GhostActive() && !live.boil.GhostHistory());
        assert(live.frame(0,0,false) && live.boil.GhostHistory());
        std::puts("PASS #503 one failure, 1024 terminal frames, independent Boiling, new context");
    }
    std::puts("PASS #503 counters: first, recorded, history, combined, 2048 period, off and reset");
    std::puts("PASS BoilPass: 100000 disabled calls, SR/Present history, setting edits, submission, teardown, errors");
}
'''
for name, body in parts.items():
    program = program.replace(name, body)
with tempfile.TemporaryDirectory() as name:
    tmp = Path(name)
    shutil.copy(amd/'BoilPass.h', tmp)
    (tmp/'BoilFilter.h').write_text(stub)
    (tmp/'Logger.h').write_text('#define LOG_WARN(...) (++AmdPreSr::warnings)\n#define LOG_INFO(...) AmdPreSr::report(__VA_ARGS__)\n')
    exe = tmp/'test'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-ffast-math', '-pthread',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie', '-I', str(tmp),
                    '-x', 'c++', '-', '-o', str(exe)], input=program, text=True, check=True)
    subprocess.run([exe], check=True)
