#pragma once
#include "Kind.h"
#include <cstdint>
#include <limits>

namespace DlssNr::Backend::Live
{
struct Request { Kind kind=Kind::Off; std::uint64_t generation=0; bool operator==(const Request&) const=default; };
struct Source { std::uintptr_t identity=0; std::uint64_t generation=0; bool operator==(const Source&) const=default; };
enum class Preparation { Deferred, Failed, Ready };
inline Preparation Result(Preparation value){return value;}
inline Preparation Result(bool value){return value?Preparation::Ready:Preparation::Failed;}
enum class Phase { Running, StopAdmission, Passthrough, Drain, Retire, Create, Warmup, Publish };
class Owner
{
    Kind route_=Kind::Off, closing_=Kind::Off;
    Request requested_{}, accepted_{};
    Source source_{};
    Phase phase_=Phase::Running;
    std::uint64_t epoch_=1;
    void Invalidate(){ if(epoch_!=UINT64_MAX)++epoch_; }
    void BeginHandoff(){ Invalidate(); phase_=Phase::StopAdmission; }
public:
    // Route may own a warm-up recording. Only a submitted output publishes it.
    Kind Active()const{return route_;}
    Kind PublishedKind()const{return phase_==Phase::Running?accepted_.kind:Kind::Off;}
    Request Accepted()const{return accepted_;}
    Source CurrentSource()const{return source_;}
    std::uint64_t Epoch()const{return epoch_;}
    Phase CurrentPhase()const{return phase_;}
    bool Preparing(Request request)const{return phase_==Phase::Create && requested_==request;}
    bool Draining()const{return phase_!=Phase::Running && phase_!=Phase::Warmup;}
    bool Follow(Source source){
        if(source_==source)return false;
        source_=source; BeginHandoff(); return true;
    }
    void RequestChanged(Request request){
        if(request.generation<requested_.generation || request==requested_)return;
        requested_=request; BeginHandoff();
    }
    bool SubmittedOutput(std::uint64_t epoch, Request current){
        if(epoch!=epoch_ || current!=requested_ || phase_!=Phase::Warmup || route_!=current.kind)return false;
        phase_=Phase::Publish;
        accepted_=requested_; phase_=Phase::Running;return true;
    }
    template<class Prepare,class Retire>
    bool Advance(Request request,bool quiescent,Prepare prepare,Retire retire){
        RequestChanged(request);
        if(request!=requested_ || phase_==Phase::Running || phase_==Phase::Warmup)return false;
        if(phase_==Phase::StopAdmission)phase_=Phase::Passthrough;
        if(phase_==Phase::Passthrough)phase_=Phase::Drain;
        if(phase_==Phase::Drain){
            if(!quiescent)return false;
            phase_=Phase::Retire;
        }
        if(phase_==Phase::Retire){
            const auto old=closing_!=Kind::Off?closing_:route_;
            if(old!=Kind::Off && !retire(old))return false;
            closing_=Kind::Off;
            route_=Kind::Off;
            phase_=Phase::Create;
        }
        if(request.kind==Kind::Off){
            accepted_=request;phase_=Phase::Running;return true;
        }
        const auto epoch=epoch_;
        if(Result(prepare(request.kind))!=Preparation::Ready || request!=requested_ || epoch!=epoch_)return false;
        route_=request.kind;phase_=Phase::Warmup;return true;
    }
    template<class Prepare> bool Advance(Request request,bool quiescent,Prepare prepare){
        return Advance(request,quiescent,prepare,[](Kind){return true;});
    }
    bool Cancel(Source source){
        if(source_!=source)return false;
        if(route_!=Kind::Off)closing_=route_;
        route_=Kind::Off;source_={}; BeginHandoff(); requested_.kind=Kind::Off;
        accepted_={Kind::Off,requested_.generation};
        return true;
    }
};
}
