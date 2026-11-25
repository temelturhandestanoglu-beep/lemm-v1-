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
// The owning renderer serializes this object with its existing frame lock.
// Request publication, capability preparation and GPU ownership are distinct.
class Owner
{
    Kind active_=Kind::Off;
    Request requested_{},accepted_{};
    Source source_{};
    std::uint64_t epoch_=1;
    bool draining_=false;
    void Invalidate(){if(epoch_!=std::numeric_limits<std::uint64_t>::max())++epoch_;}
public:
    Kind Active()const{return active_;}
    Request Accepted()const{return accepted_;}
    Source CurrentSource()const{return source_;}
    std::uint64_t Epoch()const{return epoch_;}
    bool Draining()const{return draining_;}
    bool Follow(Source source){
        if(source_==source)return false;
        source_=source;draining_=false;Invalidate();return true;
    }
    void RequestChanged(Request request){
        if(request.generation<requested_.generation)return;
        if(requested_!=request)draining_=false;
        requested_=request;
    }
    template<class Prepare> bool Advance(Request request,bool quiescent,Prepare prepare){
        RequestChanged(request);
        if(requested_!=request)return false;
        if(request.kind==active_){accepted_=request;draining_=false;return false;}
        // A missing file, unsupported adapter, pending builder or failed public
        // context leaves the old working owner and its callbacks intact.
        // Once a prepared target has stopped new old-engine work, a temporary
        // admission/probe deferral must not start that old work again. Otherwise
        // a busy pre-SR stream could prevent its own fence drain indefinitely.
        if(request.kind!=Kind::Off){
            const auto result=Result(prepare(request.kind));
            if(result!=Preparation::Ready){
                if(result==Preparation::Failed)draining_=false;
                return false;
            }
        }
        if(requested_!=request)return false;
        if(!quiescent){draining_=true;return false;}
        active_=request.kind;accepted_=request;draining_=false;Invalidate();return true;
    }
    bool Cancel(Source source){
        if(source_!=source)return false;
        active_=Kind::Off;accepted_={Kind::Off,requested_.generation};
        source_={};draining_=false;Invalidate();return true;
    }
};
}
