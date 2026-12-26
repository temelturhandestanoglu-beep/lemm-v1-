"""CPU replay for the x86 NR late start, with and without a delayed host reply.

Run the bridge's LetGo/Began + Latency219 and OpenFG's queue checks on virtual clocks.
Only the nominal no-drop spacing is used. The same reply delay is fed to the XeFG
control. No driver, generated pixels, live input, measured FPS or display latency.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
pacer = (root / "OptiScaler/framegen/openfg/OpenFG_Pacer.cpp").read_text(encoding="utf-8-sig")
xe = (root / "OptiScaler/menu/menu_overlay_dx.cpp").read_text(encoding="utf-8-sig")
bridge = (root / "tools/dx9-x86/bridge.h").read_text(encoding="utf-8-sig")


def part(s, start, stop="\n"):
    i = s.index(start)
    return s[i:s.index(stop, i)] + "\n"


cpp = r"""
#include "tools/dx9-x86/Latency219.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <mutex>
#include <utility>

namespace OpenFG {
@max@
@loose@
std::atomic<bool> s_brakeOff{false}, s_dynamic{false}, s_installed{true}, s_fed{true};
std::atomic<uint32_t> s_gameFrames{1};
uint32_t SlOwnFrom() { return 3; }
@own@
@dynamic@
struct Pacer {
    using Tick = std::chrono::microseconds;
    struct Clock { static inline Tick t; static Tick now() { return t; } };
    static double Ms(Tick t) { return t.count() / 1000.; }
    struct Job { uint32_t set, token; };
    Job _jobs[4] = {{0,1}, {1,2}, {LooseSet,3}, {1,0}}; // previous, current, loose, no token
    uint32_t marks[2] = {};
    void* _marksMapped = marks;
    std::mutex _jobMutex;
    struct { double throttleMs=0; } _stats;
    static inline int mode=0;
    static int BrakeMode() { return mode; }
    Tick done {};
    void WaitUntil(Tick t) {
        Clock::t = t;
        if (t >= done) marks[0] = 1;
    }
    @pending@
    @throttle@
    @wanted@
    int64_t replyDelay(int64_t budget) {
        Clock::t = Tick{0};
        done = Tick{budget};
        marks[0] = budget ? 0u : 1u;
        assert(PendingOnGpu() == (budget ? 2u : 1u));
        ThrottleToGpu();
        assert(PendingOnGpu() == 1);
        return Clock::now().count();
    }
};
}

static int64_t now;
static int64_t Clock() { return now; }
struct Rest {
    bool Able() const { return true; }
    void For(int64_t us) { now += std::max<int64_t>(us, 0); }
};
struct Host {
    int64_t beat = 0;
    bool Tells() const { return true; }
    bool Answered() const { return now >= beat + 1500; }
    uint32_t Began(uint64_t) const { return now >= beat ? std::max(1u, uint32_t(beat)) : 0; }
};
void Log(const char*, ...) {}
constexpr unsigned StateHold = 8;
struct Bridge {
    Host host;
    uint64_t frame=0;
    struct { unsigned state=0; } status;
    @fields@
    @letgo@
};

// Last slot relative to the start of a regular burst. No backlog compression, no dropped frames.
double lastSpot(bool open, double period, unsigned count) {
    if (open) {
        struct { double interval; } job{period};
        unsigned gens=OpenFG::PacerOwnFrames();
        @interval@
        @step@
        return gens * step;
    }
    const double burstStart=0;
    unsigned burstIndex=count-1;
    @until@
    return until;
}

constexpr int warm=600, measured=3600;
struct Result {
    unsigned held=0, early=0;
    int64_t lay=0, waited=0, paced=0, startToBeat=0;
};
Result run(bool open, int64_t period, int64_t budget, bool on) {
    Bridge b;
    OpenFG::Pacer pacer;
    b.status.state = on ? StateHold : 0;
    now = (int64_t(1)<<32) - period * 20 - 123;  // cross wrap of the shared 32-bit stamp
    int64_t reply=0, lay=0;
    Result out;
    for (int i=0; i<warm+measured; ++i) {
        ++b.frame;
        const int64_t begin=now;
        const int64_t arrived=begin+2000;                  // game
        const int64_t answered=std::max(arrived,reply);    // previous host frame
        now=answered+600;                                 // DX9 read and copy
        const int64_t ready=now+800;                      // host upload
        const int64_t beat=std::max(ready, b.host.beat+period);
        if (i > warm) assert(beat-b.host.beat == period);
        b.told=std::max(uint32_t(b.host.beat), 1u);
        b.ready=uint32_t(lay);
        b.host.beat=beat;
        lay=beat-ready;
        // OpenFG polls the synthetic previous token. The XeFG control gets an equally
        // late reply without claiming XeFG uses the same queue or throttle.
        const int64_t delay=open ? pacer.replyDelay(budget) : budget;
        assert(delay == budget);
        reply=beat+1500+delay;
        b.LetGo(arrived,answered,std::exchange(b.heldFor,0));
        if (i>=warm) {
            out.held += b.start.Held();
            out.early += b.start.Early() != 0;
            out.lay += lay;
            out.waited += answered-arrived;
            out.paced += delay;
            out.startToBeat += beat-begin;
        }
    }
    if (open) assert(std::abs(pacer._stats.throttleMs*1000 - (warm+measured)*budget)<0.1);
    return out;
}
// The gate uses the second-lowest spare in the last 64 frames. A good mean
// alone cannot distinguish never starting from a sustained hold.
unsigned shortWindows(int spacing, int readyUs) {
    latency219::Start gate;
    unsigned holds=0;
    for (int i=0; i<warm+measured; ++i) {
        gate.Frame(12000, (i%spacing) ? 4200 : readyUs, 600, 16667, gate.Held()?gate.After():-1);
        if (i>=warm) holds += gate.Held();
    }
    return holds;
}
int main() {
    assert(shortWindows(64,299) == measured);
    assert(shortWindows(32,299) == 0);
    assert(shortWindows(32,300) == measured);
    std::puts("PASS short windows: 1/64 below 300 us holds, 2/64 never starts, 300 us is inclusive");
    struct Case { unsigned fps, multiplier; };
    int runs=0;
    for (Case c : {Case{30,2}, {45,2}, {60,2}, {45,3}, {45,4}}) {
        const int64_t period=std::llround(1e6/c.fps);
        OpenFG::s_gameFrames=c.multiplier-1;
        for (int mode : {0,1,2}) {
            OpenFG::Pacer::mode=mode;
            assert(OpenFG::Pacer::BrakeWanted() == (mode!=0 && c.multiplier>=4));
        }
        OpenFG::Pacer::mode=0;
        // The long reply leaves 0.1 to 0.299 ms before the NR beat. This is a
        // boundary test for Start::Empty, not a measured OpenFG queue depth.
        const int64_t longest=(period-1500-600-800-100)/200*200;
        for (int64_t budget : {int64_t{0}, period/400*200, longest}) {
            Result xe;
            for (bool open : {false,true}) {
                const double slot=lastSpot(open, period/1000., c.multiplier-1);
                assert(slot>0 && slot<period/1000.);
                const Result off=run(open,period,budget,false), on=run(open,period,budget,true);
                runs+=2;
                assert(!off.early && !off.held && !on.early && off.paced == on.paced);
                if (budget==longest) {
                    assert(on.lay < measured*latency219::Start::Empty);
                    assert(!on.held && on.startToBeat==off.startToBeat);
                } else {
                    assert(on.held == measured && on.startToBeat < off.startToBeat);
                }
                if (!open) xe=on;
                else assert(xe.held==on.held && xe.lay==on.lay && xe.waited==on.waited);
                std::printf("%s real_target=%u display_target=%u x%u last_slot_ms=%.3f "
                            "reply_delay_us=%lld held=%u/%d ready_us=%lld waited_us=%lld\n",
                            open?"OpenFG":"XeFG-control", c.fps, c.fps*c.multiplier, c.multiplier,
                            slot, (long long)budget, on.held, measured, (long long)on.lay/measured,
                            (long long)on.waited/measured);
            }
        }
    }
    std::printf("PASS pacing220: %d CPU replays, %d input frames, no game or hardware timings\n",
                runs,runs*(warm+measured));
}
"""
for token, code in {
    'max': part(pacer, 'constexpr uint32_t MaxGen'),
    'loose': part(pacer, 'constexpr uint32_t LooseSet'),
    'own': part(pacer, 'uint32_t PacerOwnFrames()', 'void PacerSetDynamic'),
    'dynamic': part(pacer, 'bool PacerDynamic()'),
    'pending': part(pacer, 'uint32_t PendingOnGpu()', '// ----'),
    'throttle': part(pacer, 'void ThrottleToGpu()', '// CPU waits'),
    'wanted': part(pacer, 'static bool BrakeWanted()', 'static double Median'),
    'fields': part(bridge, 'latency219::Start start;', '// The host starts'),
    'letgo': part(bridge, 'void LetGo(', '// Collects the answer'),
    'interval': part(pacer, 'double interval = (job.interval'),
    'step': part(pacer, 'const double step = interval / (gens + 1);'),
    'until': part(xe, 'const double until = burstStart'),
}.items():
    cpp = cpp.replace('@'+token+'@', code)

with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'pacing220'
    subprocess.run(['g++', '-I', root, '-std=c++20', '-Wall', '-Wextra', '-Werror', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-O2',
                    '-x', 'c++', '-', '-o', exe], input=cpp, text=True, check=True)
    subprocess.run([exe], check=True)
