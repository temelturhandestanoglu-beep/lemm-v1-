#pragma once
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>

namespace EngineLab::Cpu {
using Tick=std::uint64_t;

// Snapshots come from GetSystemTimes (kernel already includes idle) and
// GetProcessTimes. The clock is monotonic ms. All four counters use 100 ns.
// One controller per owner, process, processor group and stable load context.
struct Reading {
    Tick ms{},idle{},kernel{},user{},process{};
    unsigned cores{}; // 0 means unavailable
};

class Governor {
    static constexpr Tick Interval=100, Stale=500;
    Reading previous{};
    bool started=false;
    unsigned limit=0, rise=0, systemUse=0, processUse=0;
    void clear() noexcept { limit=rise=0; systemUse=processUse=101; }
public:
    bool due(Tick now) const noexcept {
        return !started || now<previous.ms || now-previous.ms>=Interval;
    }
    unsigned quota(Tick now) const noexcept { return due(now)?0:limit; }
    unsigned busy() const noexcept { return started?systemUse:101; }
    unsigned process() const noexcept { return started?processUse:101; }

    void update(Reading s) noexcept {
        const auto a=previous;
        const bool initial=!started;
        started=true;
        previous=s;
        if(initial || s.ms<a.ms || s.ms-a.ms<Interval || s.ms-a.ms>Stale ||
           s.cores<2 || s.cores>64 || a.cores!=s.cores ||
           s.idle<a.idle || s.kernel<a.kernel || s.user<a.user || s.process<a.process)
            return clear();
        const Tick idle=s.idle-a.idle, kernel=s.kernel-a.kernel,
                   user=s.user-a.user, app=s.process-a.process;
        const Tick expected=(s.ms-a.ms)*10000*s.cores;
        // Allow for counter quantization but reject stalled, overflowing or
        // implausible samples. Arithmetic below is bounded by Stale and cores.
        if(kernel<idle || kernel>expected*2 || user>expected*2 || app>expected*2)
            return clear();
        const Tick total=kernel+user;
        if(total<expected/2 || total>expected*2) return clear();
        auto percent=[total](Tick n) {
            return static_cast<unsigned>((100*std::min(n,total)+total-1)/total);
        };
        systemUse=percent(total-idle);
        processUse=percent(app);
        // Experimental thresholds. Aggregate load is not a frame-time signal.
        unsigned target=systemUse>=85 || processUse>=75 ? 0 :
                        systemUse>=70 ? 1 : systemUse>=50 ? 3 : 6;
        // Preserve headroom on small CPUs. No per-core utilization is inferred.
        if(idle*s.cores<total) target=std::min(target,1u);
        if(target<=limit) { limit=target; rise=0; }
        else if(rise) { limit=std::min(rise,target); rise=0; }
        else rise=target;
    }
};

// All masks describe the same finite set of previously validated states.
// "owned" and "pending" are positive evidence from the caller for this device.
constexpr unsigned remaining(unsigned approved,unsigned owned,unsigned pending) noexcept {
    return approved & ~(owned|pending);
}
constexpr unsigned eligible(unsigned approved,unsigned owned,unsigned pending) noexcept {
    return static_cast<unsigned>(std::popcount(remaining(approved,owned,pending)));
}

class Window {
    struct Sample { Tick load{},cost{}; };
    std::array<Sample,5> recent{};
    unsigned n=0,index=0;
public:
    // Same unit on all paths. Use only completed windows and observed per-job
    // costs. The bounded estimate never waits for work or cancels driver calls.
    void observe(Tick load,Tick cost) noexcept {
        if(!load || !cost) { n=index=0; return; }
        recent[index]={load,cost};
        index=(index+1)%recent.size();
        n=std::min(n+1,static_cast<unsigned>(recent.size()));
    }
    Tick budget() const noexcept {
        if(n<3) return 0;
        Tick load=recent[0].load;
        for(unsigned i=1;i<n;++i) load=std::min(load,recent[i].load);
        return (load/4)*3; // leave at least 25% slack
    }
    Tick worst() const noexcept {
        Tick cost=0;
        for(unsigned i=0;i<n;++i) cost=std::max(cost,recent[i].cost);
        return cost;
    }
    unsigned plan(unsigned quota,unsigned approved,unsigned owned,unsigned pending,
                  bool memoryOk,Tick elapsed=0) const noexcept {
        const auto room=budget(),cost=worst();
        if(!memoryOk || !cost || room<=elapsed) return 0;
        const auto count=std::min({6u,quota,eligible(approved,owned,pending)});
        return static_cast<unsigned>(std::min<Tick>(count,(room-elapsed)/cost));
    }
};
} // namespace EngineLab::Cpu
