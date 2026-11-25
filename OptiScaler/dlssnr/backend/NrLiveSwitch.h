#pragma once
#include "Kind.h"
#include <cstdint>
#include <limits>

namespace DlssNr::Backend::Live
{
struct Request { Kind kind=Kind::Off; std::uint64_t generation=0; bool operator==(const Request&) const=default; };
struct Source { std::uintptr_t identity=0; std::uint64_t generation=0; bool operator==(const Source&) const=default; };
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
        source_=source;Invalidate();return true;
    }
    void RequestChanged(Request request){if(request.generation>=requested_.generation)requested_=request;}
    template<class Prepare> bool Advance(Request request,bool quiescent,Prepare prepare){
        RequestChanged(request);
        if(requested_!=request)return false;
        if(request.kind==active_){accepted_=request;draining_=false;return false;}
        // A missing file, unsupported adapter, pending builder or failed public
        // context leaves the old working owner and its callbacks intact.
        if(request.kind!=Kind::Off && !prepare(request.kind)){draining_=false;return false;}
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
