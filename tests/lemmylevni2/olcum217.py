"""Exercise partial NR/XeFG overlap using production collectors and controlled timestamps."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
# JobTimes217 consumes record_all samples, whose query slot advances before
# read_timing. A new upstream ring protocol requires a new attribution test.
core = (root / "third_party/mochizuki/windows/src/core/nr_runtime.cpp").read_text(encoding="utf-8")
assert "static constexpr uint32_t kTimingSlots = 4;" in core
assert "const uint32_t oldest = timing_slot;" in core
assert "timings_recorded <= kTimingSlots" in core
record = core[core.index("ControlMaskResult Runtime::record_all("):]
assert record.index("++impl_->counters.timed;") < record.index(
    "impl_->timing_slot = (timing_slot + 1) % Impl::kTimingSlots;") < record.index("impl_->read_timing();")
code = r"""
#include <cassert>
#include <cstdio>
#include <string_view>
#include <thread>
#include <barrier>
static unsigned lines{};
template<class... T> void capture(std::string_view format, T...) {
    if (format.starts_with("LemmyFrame213 ")) {
        assert(format.find("nr_calls=all") != std::string_view::npos);
        ++lines;
    }
}
#include <dlssnr/FrameEvents213.h>
#include <dlssnr/backend/mochizuki_runtime/JobTimes217.h>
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

    // The producer's SL frame number and XeFG's dispatch number can differ.
    reset();
    int other{};
    auto input=[&](unsigned token, unsigned id, Tick at) {
        StreamScope scope(inputFrame,&owner,token,9);
        Source(id,&owner,at);
        return current;
    };
    auto callFor=[&](unsigned token, Tick at, unsigned view=9, int* provider=nullptr) {
        StreamScope scope(evaluatedFrame,provider ? provider : &owner,token,view);
        Tick key{};
        Begin(1,at,&key);
        assert(key);
        return key;
    };
    auto first=input(103,20,10000);
    auto second=input(105,21,20000);
    assert(Begin(1,20001)!=second);  // unlabelled call cannot borrow an explicit frame
    assert(!Get(callFor(103,20002,8))->source && !Get(callFor(103,20003,9,&other))->source);
    assert(!Get(callFor(0,20004))->source && !Get(callFor(105,20005,UINT32_MAX))->source);
    assert(!Get(callFor(104,20006))->source);
    Tick a1{},a2{},future{};
    std::thread worker([&]{
        a1=callFor(103,20007);
        a2=callFor(103,20008);
        future=callFor(108,20009);
        Cpu(a1,{201,1,2,3,4,5});Cpu(a2,{400,0,0,0,0,0});
        Cpu(future,{305,0,0,0,0,0});
        Gpu(future,2.5);
    });
    worker.join();
    assert(Get(a1)->source==first && Get(a2)->source==first && Get(first)->cpu.wall==400);
    assert(!Get(second)->cpu.wall && !Get(future)->source);
    Submitted(21,&owner,20010);
    assert(!Get(callFor(105,20011))->source);  // closed before NR
    auto third=input(108,22,30000);
    assert(Get(future)->source==third && Get(third)->cpu.wall==305 && Get(third)->gpu==2500);
    Gpu(future,4.75);
    assert(Get(third)->gpu==4750);
    assert(!Get(callFor(108,280000))->source); // stale
    auto pending=callFor(109,280001);
    {
        StreamScope stale(evaluatedFrame,&owner,109,9);
        NewContext();   // owner pointer reused on context recreation
        auto early=callFor(109,280005);
        auto fresh=input(109,23,280010);
        assert(Get(early)->source==fresh);
        assert(!Get(pending)->source && !Get(fresh)->cpu.wall);
        Tick staleCall{};
        Begin(1,280011,&staleCall);
        assert(!Get(staleCall)->source);
    }
    assert(Get(callFor(109,280012))->source==current);
    assert(!Get(callFor(108,280013))->source);
    auto expired=callFor(110,280014);
    input(1,1,280015);
    input(110,2,280016);
    assert(!Get(expired)->source);
    assert(Get(callFor(110,280017))->source==current);

    // Force slot reuse and alternating event order, 5,000 complete frames.
    reset();
    auto provider=input(1,31,10000);
    assert(Get(callFor(1,10001))->source==provider);
    Submitted(31,&owner,10003);
    for (unsigned i=2;i<=5001+Delay;++i){
        Tick when=10000+Tick(i-1)*5000;
        if (i%2==0)provider=input(i,i+30,when);
        Tick key=callFor(i,when+1);
        Cpu(key,{i,0,0,0,0,0});
        if (i%2)provider=input(i,i+30,when+2);
        assert(Get(key)->source==provider && Get(provider)->cpu.wall==i && Get(provider)->exact);
        Gpu(key,3.);
        Submitted(i+30,&owner,when+3);
    }
    for(unsigned path: {0u,1u}){
        const auto& w=tracks[path].window;
        assert(w.count==5000 && w.joined==5000 && w.exact==5000 && w.tagged==5000 && w.late==5000);
    }
    reset();
    H::enabled=true;
    std::barrier together(2);   // synchronous test fixture only
    constexpr unsigned steps=50000+Delay;
    auto start=[](unsigned i){ return Tick(i)*500+i/5000*51000; };
    std::thread render([&]{
        for(unsigned i=1;i<=steps;++i){
            if (i%2) together.arrive_and_wait();
            auto key=callFor(2*i,start(i)+1);
            Cpu(key,{i,0,0,0,0,0});Gpu(key,1.);
            if (!(i%2)) together.arrive_and_wait();
            together.arrive_and_wait();
            together.arrive_and_wait();
        }
    });
    for(unsigned i=1;i<=steps;++i){
        if (!(i%2)) together.arrive_and_wait();
        auto key=input(2*i,i+30,start(i)+(i%2 ? 0 : 2));
        if (i%2) together.arrive_and_wait();
        together.arrive_and_wait();
        assert(Get(key)->cpu.wall==i && Get(key)->gpu==1000 && Get(key)->exact);
        Submitted(i+30,&owner,start(i)+3);
        together.arrive_and_wait();
    }
    render.join();
    H::Sample s{};
    unsigned hitches=0;
    while(H::journal.Pop(s)){
        assert(s.after.matchedProvider && s.after.matchedProvider % 5000 == 0);
        assert(s.after.frame==s.after.matchedProvider*2 && s.after.viewport==9);
        assert(s.before.matchedProvider+1==s.after.matchedProvider);
        ++hitches;
    }
    assert(hitches==20 && !H::journal.lost);
    std::puts("PASS numbered Streamline joins, both event orders, stale context, viewport, siblings, "
              "5000 slot reuse frames, 50000 two-thread frames and 10 shared hitches");

    using Jobs = DlssNr::JobTimes217;
    static_assert(Jobs::Slots == 4);
    Jobs jobs{};
    Tick record=0, sample=0, fence=0;
    auto submit=[&](unsigned path, unsigned n, float duration, bool reset=false){
        jobs.Begin(record,sample,fence);
        for(unsigned i=0;i<n;++i){
            ++record;
            if (record>4)++sample;
            jobs.Observe(record,sample,duration);
        }
        jobs.Submitted(++fence,path,path==1,n,reset);
    };
    submit(1,2,7); // the first pair cannot be complete (slot 1 never observed)
    submit(1,2,7);
    submit(2,2,7); // real 2 samples arrive while Fast is priming
    submit(2,1,7);
    submit(2,1,5);
    submit(2,1,5);
    submit(1,2,6);
    submit(1,1,6);
    const auto& pair=jobs.groups[Jobs::Pair];
    assert(pair.complete==1 && pair.calls==2 && pair.sum==14 && pair.sum/pair.calls==7);
    assert(jobs.groups[Jobs::Pair+Jobs::Modes].submitted==2 && !jobs.groups[Jobs::Pair+Jobs::Modes].complete);
    assert(jobs.groups[Jobs::Interleaved+Jobs::Modes].sum==10);
    assert(jobs.groups[Jobs::Interleaved].sum==18);
    // Create an otherwise complete real pair, independently drop each half.
    for (unsigned problem=0;problem<6;++problem){
        jobs={};
        jobs.Begin(5,1,5);
        jobs.Observe(6,2,1);jobs.Observe(7,3,1);
        jobs.Submitted(9,1,true,2,false);
        jobs.Begin(7,3,problem==0 ? 8 : problem==1 ? UINT64_MAX : 9);
        jobs.Observe(8,4,7);
        jobs.Observe(9,problem==2 ? 4 : 5,problem==3 ? 0 : 7);
        jobs.Observe(10,problem==4 ? 5 : 6,problem==5 ? 0 : 7);
        for(unsigned k=11;k<1000;++k) jobs.Observe(k,k,7);
        for(const auto& g : jobs.groups) assert(!g.complete && !g.calls && !g.sum);
    }
    jobs={};
    record=sample=fence=0;
    for(unsigned k=0;k<100000;++k)submit(1,2,7);
    const auto& measured=jobs.groups[Jobs::Pair];
    assert(measured.complete==99997 && measured.calls==199994 && measured.sum==99997*14.);
    std::puts("PASS per-job query ownership, 2x7 ms, priming, switching, late/stale samples and 100000 two-call jobs");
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
