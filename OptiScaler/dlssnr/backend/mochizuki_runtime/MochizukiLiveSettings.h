#pragma once
#include "MochizukiSettingsMigration.h"

namespace mochi::settings110 {
// Only the compatibility runtime's per-frame INI controls. Model, allocation,
// adapter and native controls retain the existing drained reconfiguration path.
inline bool LiveCompatibilityKey(const std::string& section,const std::string& key)
{
    if(section=="network") {
        for(const auto* name:{"Fast Passes","Fast Method","Fast Edit Strength","Fast Strength",
            "Fast Saved Strength","Fast Detail Strength","Fast Match Passes","Halo Guard",
            "Glow Guard","Reset Warm-up","Interleaved Passes","Interleaved Preset"})
            if(key==Key(name))return true;
    } else if(section=="lemmylevni") {
        return key=="compatibilityfast";
    } else if(section=="renodx") {
        for(const auto* name:{"NRPassesMode","NRFastMethod","NRFastExtrapolationPasses",
            "NRFastEditStrength","NRFastInterleavedPasses","NRFastInterleavedPreset"})
            if(key==Key(name))return true;
    }
    return false;
}

inline bool LiveCompatibilityValue(const Entry& entry)
{
    const auto value=Lower(Trim(entry.value));
    const auto number=[&](double lo,double hi,bool integer=false) {
        auto text=value;
        if(!text.empty()&&text.front()=='+')text.erase(0,1);
        if(text.empty())return false;
        if(integer) {
            unsigned parsed=0;
            const auto result=std::from_chars(text.data(),text.data()+text.size(),parsed);
            return result.ec==std::errc{}&&result.ptr==text.data()+text.size()&&parsed>=lo&&parsed<=hi;
        }
        std::replace(text.begin(),text.end(),',','.');
        double parsed=0;
        const auto result=std::from_chars(text.data(),text.data()+text.size(),parsed);
        return result.ec==std::errc{}&&result.ptr==text.data()+text.size()&&Finite(parsed)&&parsed>=lo&&parsed<=hi;
    };
    const auto& key=entry.key;
    if(entry.section=="network") {
        if(key=="fastpasses"||key=="fastmatchpasses")return Boolean(value).has_value();
        if(key=="fastmethod")return value=="0"||value=="extrapolation"||value=="3"||
            value=="edit strength"||value=="editstrength"||value=="4"||value=="neural detail";
        if(key=="faststrength"||key=="fastsavedstrength")return number(1,8);
        if(key=="fastdetailstrength"||key=="haloguard"||key=="glowguard")return number(0,1);
        if(key=="fasteditstrength")return number(0,4);
        if(key=="resetwarm-up"||key=="interleavedpasses")return number(0,8,true);
        if(key=="interleavedpreset")return number(1,2,true);
    } else if(entry.section=="lemmylevni"&&key=="compatibilityfast") {
        return value.empty()||value=="neural detail";
    } else if(entry.section=="renodx") {
        if(key=="nrpassesmode")return value=="legacy"||value=="fast";
        // The native parser accepts 02/+2 as Feedback and 03/+3 as Hybrid.
        // These may not enter compatibility through an alternate numeric spelling.
        if(key=="nrfastmethod")return number(0,1,true)||number(4,4,true);
        if(key=="nrfastextrapolationpasses")return number(1,8);
        if(key=="nrfasteditstrength")return number(0,4);
        if(key=="nrfastinterleavedpasses")return number(2,8,true);
        if(key=="nrfastinterleavedpreset")return number(1,2,true);
    }
    return false;
}

inline bool LiveCompatibilityEdit(const std::string& previous,const std::string& edited)
{
    std::string error;
    if(!Validate(previous,error)||!Validate(edited,error))return false;
    const auto compatible=[](const std::string& text) {
        if(Read(text,"Lemmylevni","SettingsSchema").value_or("")!="110")return false;
        // Syntax validation alone is insufficient: malformed or out-of-range
        // controls use the conservative drain, including overridden duplicates.
        for(const auto& entry:Entries(text))
            if(LiveCompatibilityKey(entry.section,entry.key)&&!LiveCompatibilityValue(entry))return false;
        const auto route=Route(text);
        return !route.blocked && !route.requiresNative && route.preference!=Preference::Native;
    };
    if(!compatible(previous)||!compatible(edited))return false;
    const auto structural=[](const std::string& text) {
        std::string result,section;
        for(const auto& line:Lines(text)) {
            const auto content=Content(line.text);
            if(!content.empty() && content.front()=='[')
                section=Lower(Trim(content.substr(1,content.find(']')-1)));
            else if(const auto equal=content.find('=');equal!=std::string::npos &&
                    LiveCompatibilityKey(section,Key(content.substr(0,equal))))continue;
            // Keep unknown keys, section order, duplicates, comments and byte
            // layout. An unclassified edit must never silently bypass a drain.
            result+=line.text;result+=line.ending;
        }
        return result;
    };
    return structural(previous)==structural(edited);
}
}
