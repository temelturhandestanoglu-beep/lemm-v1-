"""Test 3. Same-frame x86 accounting and compatible, session-local log decoding. Synthetic CPU tests."""
from pathlib import Path
import runpy
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
report = runpy.run_path(str(root / "tools/incele220.py"))["report"]


def read(*lines):
    return "\n".join(report("00:00:01.000 " + s for s in lines))


events = ("late start on", "late start: held from frame 1163 (1)", "late start: let go from frame 1231 (2)",
          "late start off", "late start on, but nothing is held: no beat or no timer to begin by",
          "INSERT acknowledged open=0", "late start unavailable: Pipelined=false")
assert len(read(*events).splitlines()) == len(events)
assert "oturum=2" in read("host 1 starting for window ABC", "host 1 starting for window DEF", events[0])
pacer = ("OpenFG pacer: last 5.0 s: 120 presents/s (60 real/s, 300 generated, 300 real shown, 0 real lost, 0 late), "
         "0 straight through, 1 catch-up, GPU wait 1.2 ms, game queue late 2, generated not ready 3, set busy 4, "
         "dropped 12, Streamline's own presents skipped 0, game held for the GPU {} ms, marked 300")
for held in (0, 700):
    row = read(pacer.format(held))
    assert f"GPU_tutma_toplam_ms={held}" in row and "atılan=12" in row and "pencere_s=5.0" in row
suffix = " session=23 model=CC_SILVER_OPTIMIZED model_size=1920x1080 samples=200"
old = "network-only average 9.10 ms"
assert "CC_SILVER_OPTIMIZED" in read("building CC_SMALL at 1280x720, VkFormat 37", old + suffix).splitlines()[-1]
assert "CC_SMALL" not in read("building CC_SMALL at 1280x720, VkFormat 37", old).splitlines()[-1]
assert "örnekler=200" in read("LemmyTiming220 frame=120 input=1 source=1 jobs=120 size=16x16 reset=0 "
                             "dispatches=1 sample=119 network_ema_ms=8.000 total_ema_ms=9.705" + suffix)
assert "CC_SMALL" in read("LemmyModel220 session=2 event=active requested=CC_SMALL building=none "
                          "current=CC_SMALL size=1920x1080 reason=ready")
assert "held" in read("LemmyGrid220 id=1 event=held target=32x32 effective=16x16 calls=2 ms=11 reason=budget")

assert "drs_aspect" in read("LemmyGridDecision220 session=18446744073709551615 target=150x100 hold=1 reason=drs_aspect")
assert "RGB10_atlandı=unknown" in read("10-bit without confirmed full-range SDR (reason=unknown)")

# Compile the real bridge and gate with deterministic host replies.
bridge = (root / "tools/dx9-x86/bridge.h").read_text(encoding="utf-8-sig")
overlay = (root / "OptiScaler/menu/menu_overlay_base.cpp").read_text(encoding="utf-8-sig")


def part(source, start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]


cpp = r"""
#include "tools/dx9-x86/Latency219.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <utility>
constexpr unsigned StateHold=8;
int64_t now=0;
int64_t Clock() {return now;}
template<class... T> void Log(const char* f, T... args) {std::printf(f,args...);std::puts("");}
struct Rest {bool Able(){return true;} void For(int64_t t){if (t>0) now+=t;}};
struct Host {bool Tells(){return true;} bool Answered(){return false;} uint32_t Began(uint64_t){return uint32_t(now);}};
struct Bridge {
    Host host; uint64_t frame=0;
    struct {unsigned state=0;} status;
    @fields@
    @letgo@
};
struct FG {
    bool IsActive(){return true;} bool IsPaused(){return false;}
    unsigned count=1;
    unsigned GetInterpolatedFrameCount(){return count;}
} feature;
namespace OpenFG {unsigned own=0; bool PacerFed(){return own!=0;} unsigned PacerOwnFrames(){return own;}}
namespace MenuCommon {bool IsVisible(){return false;}}
struct State {
    FG* currentFG=&feature; void *currentWrappedSwapchain=nullptr;
    static State& Instance(){static State s;return s;}
};
struct Config {
    struct {bool value_or_default(){return true;}} Game32LateStart;
    static Config* Instance(){static Config c;return &c;}
};
@overlay@
int main() {
    assert(OptiScalerOverlayState()==(2+8+2*16));
    OpenFG::own=3;
    assert(OptiScalerOverlayState()==(2+8+4*16));
    feature.count=0;
    assert(OptiScalerOverlayState()==(2+8+16));
    latency219::Start g;
    for(int i=0;i<72;i++) g.Frame(12000,4200,i>=68?1700:600,16667,-1);
    assert(!g.Held() && g.Remaining()==3600 && std::strcmp(g.Reason(),"reading")==0);
    g.Frame(12000,4200,600,16667,-1);
    assert(g.Remaining()==3599);
    Bridge b; b.status.state=StateHold|2|(2<<4);
    for(int i=0;i<400;i++){
        ++b.frame;
        now=1000000+16667*i;
        b.told=uint32_t(now-16000);
        b.ready=4200;
        if (i==250) b.status.state|=1;
        if (i==310) b.status.state=StateHold|2|(4<<4);
        if (i==370) b.status.state=2|(4<<4);
        b.LetGo(now-600-((i==250)?9000:500),now-600,std::exchange(b.heldFor,0));
        if(i>150 && i<370) assert(b.start.Held());
    }
    assert(!b.start.Held());
}
"""
cpp = cpp.replace("@fields@", part(bridge, "latency219::Start start;", "// The host starts"))
cpp = cpp.replace("@letgo@", part(bridge, "void LetGo(", "// Collects the answer"))
cpp = cpp.replace("@overlay@", part(overlay, "uint32_t OptiScalerOverlayState()", "// With bit 3 set"))
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "late220"
    subprocess.run(["g++", "-I", root, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-no-pie",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-O2",
                    "-x", "c++", "-", "-o", exe], input=cpp, text=True, check=True)
    log = subprocess.check_output([exe], text=True)
windows = [s for s in log.splitlines() if s.startswith("LemmyLate220 ")]
assert len(windows) == 3, log
assert "x=2 menu=0" in windows[0] and "probe=40 " in windows[0] and "wait_us=500 " in windows[0], log
assert "x=2 menu=1" in windows[1] and "n=60 held=60 " in windows[1] and "wait_us=641 " in windows[1], log
assert "x=4 menu=0" in windows[2] and "n=60 held=60 " in windows[2], log
assert len(read(*windows).splitlines()) == 3 and "ön_deneme=40" in read(*windows)
assert "geçersiz" in read(windows[1].replace("held=60", "held=61"))
print("PASS late220: aligned probe/hold/wait, menu, multiplier, disabled state, backoff, old and new logs")
