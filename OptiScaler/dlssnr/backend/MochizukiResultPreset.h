#pragma once
#include "MochizukiNamedProfiles.h"

namespace DlssNr::Appearance {
// This is a reversible view of the existing Mochi/RenoDX composition, not a
// bypass of colour encoding or a claim that the raw tensor reaches the screen.
class ResultPreset final {
    Values saved,owned;
    std::string lutSaved,lutOwned;
    bool lutHeld=false,active=false;
    inline static constexpr const char* strengths[]={"MochizukiRenoColorStrength","MochizukiRenoTransferStrength",
        "MochizukiRenoPass2Color","MochizukiRenoPass2Transfer","MochizukiRenoPass3Color","MochizukiRenoPass3Transfer",
        "MochizukiRenoPass4Color","MochizukiRenoPass4Transfer"};
    static std::string Value(const Values& values,const char* key){const auto i=values.find(key);return i==values.end()?"auto":i->second;}
public:
    bool Active()const{return active;}
    void Clear(){*this={};}
    static Document Target(const Document& current)
    {
        auto target=current;
        // Only settings actually represented by the host capture are edited.
        for(const auto* key:strengths)if(target.host.contains(key))target.host[key]="1";
        if(target.host.contains("MochizukiRenoLookMode"))target.host["MochizukiRenoLookMode"]="false";
        if(target.host.contains("NrSourceDetail"))target.host["NrSourceDetail"]="false";
        if(target.lut.contains("Enabled"))target.lut["Enabled"]="0";
        return target;
    }
    void Accept(const Document& before,const Document& applied)
    {
        Clear();active=true;
        for(const auto& [key,value]:applied.host){
            const auto old=before.host.find(key);
            if(old!=before.host.end()&&old->second!=value){saved[key]=old->second;owned[key]=value;}
        }
        lutSaved=Value(before.lut,"Enabled");lutOwned=Value(applied.lut,"Enabled");lutHeld=lutSaved!=lutOwned;
    }
    void Observe(const Document& current)
    {
        if(!active)return;
        for(auto i=owned.begin();i!=owned.end();){
            const auto currentValue=current.host.find(i->first);
            if(currentValue==current.host.end()||currentValue->second!=i->second)i=owned.erase(i);else ++i;
        }
        if(lutHeld&&Value(current.lut,"Enabled")!=lutOwned)lutHeld=false;
    }
    Document Restore(const Document& current)
    {
        Observe(current);auto result=current;
        for(const auto& [key,value]:owned)result.host[key]=saved.at(key);
        if(lutHeld)result.lut["Enabled"]=lutSaved;
        return result;
    }
};
}
