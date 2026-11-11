#pragma once
#include <array>
#include <cstdint>
#include <optional>
#include <cmath>

namespace TvCadence
{
struct Rate { uint32_t numerator=0, denominator=1; bool operator==(const Rate&) const = default; };
enum class Owner { None, External, Cpu, XeLL, Uncertain };
enum class Quality { Missing, Approximate, SdkAccepted };
struct Input
{
    bool native2x=false, dynamic=false, forceVsync=false, tearing=false, vrrKnownOn=false;
    bool external=false, gameSleepFresh=false, generationBypassed=false;
    uint32_t width=0,height=0,syncInterval=0;
    double explicitCap=0;
    std::optional<Rate> display;
    std::array<uint32_t,3> outputIdentity{};
};
struct CadencePlan
{
    uint64_t sourceEpoch=0;
    bool profile=false;
    Owner owner=Owner::None;
    Rate outputRate{}, realPeriod{};
    uint32_t sdkIntervalUs=0;
    static CadencePlan Resolve(const Input& i)
    {
        CadencePlan p;
        // Known external owners win even when physical-mode admission fails.
        if(i.native2x && i.external) p.owner=Owner::External;
        if(!i.native2x || i.dynamic || !i.forceVsync || i.syncInterval!=1 || i.tearing ||
           i.vrrKnownOn || i.width!=3840 || i.height!=2160 || !i.display ||
           (i.display!=Rate{60,1} && i.display!=Rate{60000,1001}) ||
           !(i.explicitCap>0 && i.explicitCap<=60)) return p;
        p.profile=true;
        p.outputRate=i.explicitCap==60 ? *i.display : Rate{uint32_t(std::llround(i.explicitCap*1000000)),1000000};
        // Keep integer explicit values canonical; fractional values remain literal, never monitor-rounded.
        if(i.explicitCap!=60 && std::floor(i.explicitCap)==i.explicitCap) p.outputRate={uint32_t(i.explicitCap),1};
        if (!p.outputRate.numerator) return {};
        p.realPeriod={2*p.outputRate.denominator,p.outputRate.numerator};
        p.sdkIntervalUs=uint32_t(std::llround(1000000.0*p.outputRate.denominator/p.outputRate.numerator));
        p.owner=i.external ? Owner::External : (i.gameSleepFresh ? Owner::XeLL : Owner::Cpu);
        return p;
    }
};
// QPC frequency is supplied by the OS; retain the division remainder, never a rounded period.
class Deadline
{
    uint64_t deadline_=0,whole_=0,remainder_=0,carry_=0,divisor_=1;
public:
    void Reset(uint64_t now,uint64_t frequency,Rate output)
    {
        deadline_=now; carry_=0; divisor_=output.numerator;
        const auto ticks=frequency*2*output.denominator;
        whole_=ticks/divisor_;remainder_=ticks%divisor_;
    }
    uint64_t Next(uint64_t now)
    {
        // No burst of catch-up sleeps after a missed interval.
        if(now>deadline_+whole_+1){deadline_=now;carry_=0;}
        deadline_+=whole_;carry_+=remainder_;
        if(carry_>=divisor_){deadline_+=carry_/divisor_;carry_%=divisor_;}
        return deadline_;
    }
};
struct Attempt
{
    uint64_t epoch=0, serial=0;
    uint32_t frame=0,phase=0;
    explicit operator bool() const {return serial!=0;}
};
// Metadata only: callers reserve under their lock, release it before provider calls,
// and commit the immutable ticket only into the same context epoch/frame tuple.
class Evidence
{
    struct Frame { uint64_t serial=0;uint32_t id=0;unsigned next=0,accepted=0;bool slept=false,bad=false; };
    std::array<Frame,16> frames_{};
    uint64_t epoch_=0,serial_=0;
public:
    void Reset(uint64_t epoch){epoch_=epoch;frames_={};}
    Attempt ReserveSleep(uint64_t epoch,uint32_t id)
    {
        if(epoch!=epoch_)return {};
        auto& f=frames_[id%frames_.size()];
        if(f.serial && f.id==id)return {};
        f={++serial_,id,0,0,false,false};return {epoch,f.serial,id,0};
    }
    void CommitSleep(Attempt a,bool success)
    {
        auto& f=frames_[a.frame%frames_.size()];
        if(a && a.epoch==epoch_ && a.serial==f.serial && a.frame==f.id)f.slept=success;
    }
    Attempt ReserveMarker(uint64_t epoch,uint32_t id,unsigned phase)
    {
        auto& f=frames_[id%frames_.size()];
        if(epoch!=epoch_ || !f.serial || f.id!=id || phase>=6)return {};
        if(phase!=f.next){f.bad=true;return {};}
        ++f.next;return {epoch,f.serial,id,phase};
    }
    void CommitMarker(Attempt a,bool success)
    {
        auto& f=frames_[a.frame%frames_.size()];
        if(a && a.epoch==epoch_ && a.serial==f.serial && a.frame==f.id)
        {if(success)f.accepted|=1u<<a.phase;else f.bad=true;}
    }
    TvCadence::Quality Quality(uint64_t epoch,uint32_t id) const
    {
        const auto& f=frames_[id%frames_.size()];
        return epoch==epoch_ && f.serial && f.id==id && f.slept && !f.bad && f.accepted==63
            ? TvCadence::Quality::SdkAccepted : TvCadence::Quality::Missing;
    }
};
}
