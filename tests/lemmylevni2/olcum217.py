"""Exercise partial NR/XeFG overlap using production collectors and controlled timestamps."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
code = r"""
#include <cassert>
#include <cstdio>
#include <string_view>
static unsigned lines{};
template<class... T> void capture(std::string_view format, T...) {
    if (format.starts_with("LemmyFrame213 ")) {
        assert(format.find("nr_calls=all") != std::string_view::npos);
        ++lines;
    }
}
#include <dlssnr/FrameEvents213.h>
namespace H = DlssNr::Hitch217;
using namespace DlssNr::Events213;

static void reset() {
    for (auto& track: tracks) track = {};
    current = 0;
    H::journal = {};
}

int main() {
    int owner{};
    H::enabled = true;
    // 1,069 uniform intervals, exactly 95 same-thread joins. Stop before the first 30 s rollover.
    // All starts are known here, unlike a real log containing only the two window summaries.
    for (unsigned i=0; i<=1069+Delay; ++i) {
        const Tick at = 10000 + i * 27500;
        // 81 single joins and 7 pairs. Missing those starts would fabricate 88 long gaps.
        const bool joined = (i && i<=968 && i%11==0) || (i>1 && i<=78 && i%11==1);
        Source(i+1, &owner, at);
        if (!joined) Submitted(i+1, &owner, at+10);
        const auto t = Begin(1, at+20);
        assert((t == current) == joined);
        Cpu(t, {210,1,2,3,4,5});
        if (joined) Submitted(i+1, &owner, at+30);
    }
    const auto& nr = tracks[1].window;
    const auto& fg = tracks[0].window;
    std::fprintf(stderr,"observed NR: n=%u over50=%u; XeFG: n=%u joined=%u over50=%u\n",
                 nr.count,nr.gaps,fg.count,fg.joined,fg.gaps);
    assert(fg.count==1069 && fg.joined==95 && !fg.gaps);
    assert(nr.count==1069 && nr.joined==95 && !nr.gaps);
    assert(nr.Percent(990)==27500 && nr.Percent(999)==27500 && !H::journal.count);

    // One real gap at a joined call, one exactly at the threshold. Timers arrive two
    // calls late. Every NR path should keep its own timestamps and costs, even on XeFG.
    for (unsigned path=1; path<=3; ++path) {
        reset();
        Tick stamp = 10000;
        Tick ring[3] {};
        for (unsigned i=1; i<=100+Delay; ++i) {
            stamp += i==21 ? 50000 : i==31 ? 70001 : 28000;
            Source(i, &owner, stamp);
            Tick call{};
            assert(Begin(path, stamp+5, &call)==current);
            assert((call>>60)==path);
            Cpu(call,{i,1,2,3,4,5});
            ring[i%3]=call;
            if (i>2) Gpu(ring[(i-2)%3], 0.001 * (i-2));
            Submitted(i,&owner,stamp+100);
        }
        for (unsigned k : {0u, path}) {
            const auto& w = tracks[k].window;
            assert(w.count==99 && w.joined==99 && w.late==99 && w.gaps==1);
            assert(w.high.gap==70001 && w.high.gpu==31 && w.preceding.gpu==30);
            assert(w.high.cpu.wall==31 && w.preceding.cpu.wall==30);
            assert(w.high.fg==(k==0 ? 100u : 0u));
            H::Sample row{};
            assert(H::journal.Pop(row) && row.stream==k);
            assert(row.before.id==30 && row.after.id==31 && row.after.gap==70001);
        }
        assert(!H::journal.count);
        H::enabled = false;
        Source(117,&owner,stamp+30000000);
        Tick call{};
        Begin(path,stamp+30000005,&call);
        assert(tracks[0].pending && tracks[path].pending);
        Poll();
        Poll();
        assert(lines==2*path);
        H::enabled = true;
    }

    // Two siblings share one provider. Do not overwrite the other call's timer, sum
    // costs, or accidentally credit a recycled provider or call slot with an old sample.
    reset();
    Source(1,&owner,10000);
    Tick a{}, b{};
    assert(Begin(1,10005,&a)==current && Begin(1,10020,&b)==current && a!=b);
    Cpu(a,{400,1,2,3,4,5});
    Cpu(b,{100,5,4,3,2,1});
    Gpu(b,3.25);
    Gpu(a,1.75);
    assert(Get(current)->cpu.wall==400 && Get(current)->gpu==3250);
    assert(Get(a)->gpu==1750 && Get(b)->gpu==3250 && Get(b)->cpu.wall==100);
    for(unsigned i=2;i<=Delay+1;++i) Source(i,&owner,10000*i);
    Gpu(a,7.75);
    assert(Get(a)->gpu==7750 && !Get(current)->gpu);
    for(unsigned i=1;i<=Delay;++i) Begin(1,180000+i,&b);
    assert(!Get(a));
    Gpu(a,12.5);
    Cpu(a,{1000,1,2,3,4,5});
    assert(!Get(b)->cpu.wall && !Get(b)->gpu && !Get(current)->gpu);

    // Observer is the production path. Nested observers must stay transparent.
    reset();
    H::enabled=false;
    Source(1,&owner,Now());
    {
        Observer outer(1);
        const Tick tag = Ticket();
        assert(Get(tag) && tag!=current && tracks[1].seq==1);
        { Observer nested(2); assert(Ticket()==tag && !tracks[2].seq); }
        Gpu(tag,5.25);
        assert(Get(current)->gpu==5250 && Get(tag)->gpu==5250);
    }
    assert(!Ticket());
    Tick stale=42;
    { Try lock; assert(!Begin(1,Now(),&stale) && !stale); }
    assert(tracks[1].seq==1 && drops.load()==1);
    std::puts("PASS mixed overlaps, real gaps on all three paths, windows, timestamps, late GPU, sibling, wrap and nesting");
}
"""
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder)
    (path / "Logger.h").write_text("#pragma once\n#define LOG_INFO(...) capture(__VA_ARGS__)\n")
    exe = path / "olcum217"
    args = ["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread",
            "-I", str(path), "-I", str(root / "OptiScaler"), "-x", "c++", "-", "-o", str(exe)]
    if os.environ.get("SANITIZE") == "1":
        args.extend(["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
    subprocess.run(args, input=code.encode(), check=True)
    subprocess.run([exe], cwd=path, check=True)
