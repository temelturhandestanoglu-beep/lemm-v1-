#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <optional>

// No Vulkan calls or waits here. The caller owns real submit/fence authority.
namespace MochizukiTiming {
struct Identity {
    uint64_t session=0, model=0, settings=0;
    uint32_t width=0,height=0,passes=0,dispatches=0,reset=0;
    bool stage=false;
    bool operator==(const Identity&) const = default;
};
struct Stamp { uint64_t ticks=0,available=0; };
struct Queries { Stamp bridgeStart,bridgeEnd,stageStart,stageEnd; };
struct Sample {
    Identity identity{};
    uint64_t job=0,frame=0,serial=0;
    float stageMs=0,bridgeMs=0;
    bool stageValid=false,bridgeValid=false;
};
inline bool Interval(Stamp begin,Stamp end,uint32_t bits,double period,uint64_t boundNs,float& ms) {
    ms=0;
    if(!begin.available || !end.available || bits<36 || bits>64 ||
       !std::isfinite(period) || period<=0 || !boundNs) return false;
    // Actual host monotonic interval encloses the whole submission, including
    // external semaphore stalls. Without a less-than-one-wrap bound, unknown.
    const long double wrapNs=std::ldexp(static_cast<long double>(period),int(bits));
    if(static_cast<long double>(boundNs)>=wrapNs) return false;
    const uint64_t mask=bits==64?UINT64_MAX:(uint64_t(1)<<bits)-1;
    const uint64_t ticks=((end.ticks&mask)-(begin.ticks&mask))&mask;
    const long double ns=static_cast<long double>(ticks)*period;
    if(ns>boundNs) return false;
    ms=static_cast<float>(ns/1000000.L);
    return std::isfinite(ms);
}
class Pending {
    std::optional<Sample> pending;
    uint64_t submittedNs=0;
public:
    void Submitted(Identity identity,uint64_t job,uint64_t frame,uint64_t serial,uint64_t beforeSubmitNs) {
        pending=Sample{identity,job,frame,serial};submittedNs=beforeSubmitNs;
    }
    bool Armed() const {return pending.has_value();}
    void Cancel() {pending.reset();}
    std::optional<Sample> Complete(bool fenceCompleted,Queries q,uint32_t bits,double period,uint64_t completedNs) {
        if(!fenceCompleted || !pending) return {};
        auto sample=*pending;pending.reset(); // terminal even if query retrieval failed
        if(completedNs<=submittedNs) return sample;
        // Cover host clock quantization conservatively by 2 ms. This is an
        // upper bound from actual elapsed time, never an FPS/expected-age guess.
        const uint64_t elapsed=completedNs-submittedNs;
        if(elapsed>UINT64_MAX-2000000) return sample;
        const uint64_t bound=elapsed+2000000;
        sample.bridgeValid=Interval(q.bridgeStart,q.bridgeEnd,bits,period,bound,sample.bridgeMs);
        sample.stageValid=sample.identity.stage &&
            Interval(q.stageStart,q.stageEnd,bits,period,bound,sample.stageMs);
        if(sample.stageValid && sample.bridgeValid && sample.stageMs>sample.bridgeMs)
            sample.stageValid=false;
        return sample;
    }
};
struct Statistics {
    uint32_t stageCount=0,bridgeCount=0;
    float stageMedian=0,stageP95=0,bridgeMedian=0,bridgeP95=0;
    Sample last{};
};
class Window {
    Identity active{};
    bool selected=false;
    uint64_t floor=0;
    std::array<uint64_t,120> seen{};
    std::array<float,120> stage{},bridge{};
    uint32_t stageCount=0,bridgeCount=0,stageNext=0,bridgeNext=0;
    Sample last{};
    static void Stats(std::array<float,120> values,uint32_t n,float& median,float& p95) {
        if(!n) return;
        std::sort(values.begin(),values.begin()+n);
        median=n%2?values[n/2]:(values[n/2-1]+values[n/2])*.5f;
        p95=values[(n*95+99)/100-1];
    }
public:
    void Select(Identity identity,uint64_t firstSerial=0) {
        if(selected && active==identity) return;
        *this=Window{};selected=true;active=identity;floor=firstSerial;
    }
    void Prepare(Identity identity,uint64_t firstSerial) {
        // A new prepared extent/model/settings invalidates old statistics even
        // before recording determines the actual pass/reset/dispatch class.
        if(selected && active.session==identity.session && active.model==identity.model &&
           active.settings==identity.settings && active.width==identity.width &&
           active.height==identity.height && active.stage==identity.stage) return;
        Select(identity,firstSerial);
    }
    void Add(const Sample& s) {
        if(!selected || !(active==s.identity) || !s.serial || s.serial<floor) return;
        auto& previous=seen[s.serial%seen.size()];
        if(previous>=s.serial) return;
        previous=s.serial;
        if(s.stageValid) {stage[stageNext]=s.stageMs;stageNext=(stageNext+1)%120;stageCount=std::min(stageCount+1,120u);}
        if(s.bridgeValid) {bridge[bridgeNext]=s.bridgeMs;bridgeNext=(bridgeNext+1)%120;bridgeCount=std::min(bridgeCount+1,120u);}
        if(s.serial>last.serial) last=s;
    }
    Statistics Get() const {
        Statistics s{stageCount,bridgeCount};s.last=last;
        Stats(stage,stageCount,s.stageMedian,s.stageP95);Stats(bridge,bridgeCount,s.bridgeMedian,s.bridgeP95);
        return s;
    }
};
}
