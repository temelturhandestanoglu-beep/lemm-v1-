#pragma once
#include "../LemmyLutSettings.h"
#include "mochizuki_runtime/MochizukiSettingsMigration.h"
#include <bit>
#include <map>
#include <set>
#include <string_view>
#include <optional>

namespace DlssNr::Appearance {
inline constexpr size_t MaximumBytes=256*1024;
using Values=std::map<std::string,std::string>;
struct Document {
    std::string name,game;
    Values host,network,lut;
    bool operator==(const Document&) const = default;
};
inline bool Utf8(std::string_view value)
{
    for(size_t i=0;i<value.size();) {
        const auto lead=static_cast<unsigned char>(value[i++]);
        if(lead<0x80) {if(lead<32 || lead==127)return false;continue;}
        unsigned count=0,code=0,minimum=0;
        if(lead>=0xc2 && lead<=0xdf){count=1;code=lead&31;minimum=0x80;}
        else if(lead>=0xe0 && lead<=0xef){count=2;code=lead&15;minimum=0x800;}
        else if(lead>=0xf0 && lead<=0xf4){count=3;code=lead&7;minimum=0x10000;}
        else return false;
        if(i+count>value.size())return false;
        while(count--){const auto c=static_cast<unsigned char>(value[i++]);if((c&0xc0)!=0x80)return false;code=(code<<6)|(c&63);}
        if(code<minimum || code>0x10ffff || (code>=0xd800&&code<=0xdfff))return false;
    }
    return true;
}
inline bool SafeName(std::string_view name)
{
    if(name.empty()||name.size()>96||name.front()=='.'||name.back()=='.'||name.back()==' '||!Utf8(name)||
       name.find_first_of("/\\:<>\"|?*")!=std::string_view::npos)return false;
    return !LemmyLut::ReservedDeviceStem(std::string(name));
}
enum class Type { Boolean, Integer, Real, Model, Method, DynamicResolution, LutFile };
struct Rule { const char* key;Type type;double low=0,high=0; };
inline const std::vector<Rule>& HostRules()
{
    // Explicit allowlist. No prefix-based copying: new future keys cannot silently change the route.
    // RenoDX encoding (group 9) and movement calibration (group 10) always stay game-local.
    static const std::vector<Rule> rules=[] {
        std::vector<Rule> out;
#define LMP_BOOL(name) out.push_back({#name,Type::Boolean});
#define LMP_INT(name,lo,hi) out.push_back({#name,Type::Integer,lo,hi});
#define LMP_REAL(name,lo,hi) out.push_back({#name,Type::Real,lo,hi});
#include "MochizukiAppearanceKeys.inc"
#undef LMP_BOOL
#undef LMP_INT
#undef LMP_REAL
#define MZR_F(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)out.push_back({#name,Type::Real,lo,hi});
#define MZR_U(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)out.push_back({#name,Type::Integer,lo,hi});
#define MZR_B(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)out.push_back({#name,Type::Boolean});
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
        return out;
    }();
    return rules;
}
inline const std::vector<Rule>& NetworkRules()
{
    static const std::vector<Rule> rules {
        {"Model",Type::Model},{"Optimized",Type::Boolean},{"Fast Passes",Type::Boolean},{"Fast Method",Type::Method},
        {"Fast Saved Strength",Type::Real,1,8},{"Fast Detail Strength",Type::Real,0,1},
        {"Fast Strength",Type::Real,1,8},{"Fast Edit Strength",Type::Real,0,4},
        {"Fast Match Passes",Type::Boolean},{"Halo Guard",Type::Real,0,1},
        {"Glow Guard",Type::Real,0,1},{"Reset Warm-up",Type::Integer,0,8},
        // Lemmylevni 1.4.9 (mochi 0.0.9 Interleaved): 0 off, 2..8; preset 1 or 2
        {"Interleaved Passes",Type::Integer,0,8},{"Interleaved Preset",Type::Integer,1,2}
    };return rules;
}
inline bool Number(std::string_view value,double& output)
{
    const auto read=std::from_chars(value.data(),value.data()+value.size(),output);
    return read.ec==std::errc{}&&read.ptr==value.data()+value.size()&&
        (std::bit_cast<uint64_t>(output)&UINT64_C(0x7ff0000000000000))!=UINT64_C(0x7ff0000000000000);
}
inline bool Valid(const Rule& rule,const std::string& value,bool allowAuto)
{
    if(allowAuto&&value=="auto")return true;
    switch(rule.type) {
    case Type::Boolean:return value=="0"||value=="1"||value=="true"||value=="false";
    case Type::Model:return value=="CC_SMALL_FP8"||value=="CC_SILVER_AARDWOLD"||
        value=="CC_SMALL_FP8_OPTIMIZED"||value=="CC_SILVER_AARDWOLD_OPTIMIZED";
    case Type::Method:return value=="extrapolation"||value=="edit strength"||value=="neural detail";
    case Type::DynamicResolution:return value=="auto"||value=="exact"||value=="always";
    case Type::LutFile:return value.empty()||(Utf8(value)&&LemmyLut::SafeLutReference(value));
    default:double number=0;return Number(value,number)&&number>=rule.low&&number<=rule.high&&
        (rule.type!=Type::Integer||std::floor(number)==number);
    }
}
inline std::string Trim(std::string_view text)
{
    const auto first=text.find_first_not_of(" \t\r");
    if(first==std::string_view::npos)return {};
    return std::string(text.substr(first,text.find_last_not_of(" \t\r")-first+1));
}
inline bool Parse(const std::string& text,Document& output,std::string& error)
{
    auto fail=[&](const char* message){error=message;return false;};
    if(text.size()>MaximumBytes||text.find('\0')!=std::string::npos)return fail("Profil boyut sınırını aşıyor veya bozuk.");
    Document next;std::string section,line;std::set<std::string> seen;
    std::istringstream input(text);bool schema=false,retiredInt4=false;
    while(std::getline(input,line)) {
        if(line.size()>4096)return fail("Profil satırı çok uzun.");
        line=Trim(line);
        if(line.empty()||line[0]==';'||line[0]=='#')continue;
        if(line[0]=='['){if(line.back()!=']')return fail("Profil bölümü bozuk.");section=line.substr(1,line.size()-2);continue;}
        const auto equals=line.find('=');if(equals==std::string::npos)return fail("Profil ayarı bozuk.");
        const auto key=Trim(std::string_view(line).substr(0,equals));
        auto value=Trim(std::string_view(line).substr(equals+1));
        if(!seen.insert(section+"/"+key).second)return fail("Profil anahtarı birden fazla tanımlanmış.");
        if(section=="Profile") {
            if(key=="Schema"){if(value!="1")return fail("Profil şeması desteklenmiyor.");schema=true;}
            else if(key=="Name"){if(!SafeName(value))return fail("Profil adı geçersiz.");next.name=value;}
            else if(key=="Game"){if(!value.empty()&&!SafeName(value))return fail("Profil oyun kimliği geçersiz.");next.game=value;}
            continue;
        }
        if(section=="DlssNr"||section=="Network") {
            // Read old profiles once without retaining or serializing the removed host option.
            if(section=="DlssNr"&&key=="MochizukiInt4"){
                if(!Valid({"MochizukiInt4",Type::Boolean},value,true))return fail("Profil ayarının değeri geçersiz.");
                retiredInt4=value=="true"||value=="1";continue;
            }
            if(section=="Network"&&key=="Model")
                if(const auto* official=mochi::settings110::RetiredModelReplacement(value))value=official;
            const auto& rules=section=="DlssNr"?HostRules():NetworkRules();
            const auto found=std::find_if(rules.begin(),rules.end(),[&](const Rule& r){return key==r.key;});
            if(found==rules.end())continue; // Legacy Native* and all non-allowlisted keys are ignored, never executed.
            if(!Valid(*found,value,section=="DlssNr"))return fail("Profil ayarının değeri geçersiz.");
            (section=="DlssNr"?next.host:next.network)[key]=value;
        } else if(section=="PostNRLUT") {
            Rule rule {"",Type::Integer,0,1};bool known=key=="Enabled"||key=="Count";
            if(key=="Count")rule.high=4;
            for(unsigned i=1;i<=4;++i){const auto suffix=std::to_string(i);
                if(key=="File"+suffix){rule.type=Type::LutFile;known=true;}
                if(key=="Strength"+suffix){rule.type=Type::Real;known=true;}
                if(key=="Input"+suffix||key=="LayerEnabled"+suffix)known=true;
            }
            if(!known)continue;
            if(!Valid(rule,value,false))return fail("Profilin LUT ayarı geçersiz.");
            next.lut[key]=value;
        }
    }
    if(!schema||next.name.empty())return fail("Profil şeması veya adı eksik.");
    if(retiredInt4){
        next.network["Model"]="CC_SILVER_AARDWOLD";
        next.network["Optimized"]="0";
        next.host["MochizukiOriginalModel"]="true";
    }
    output=std::move(next);error.clear();return true;
}
inline std::string SectionText(std::string_view section,const Values& values)
{
    std::string result="["+std::string(section)+"]\n";
    for(const auto& [key,value]:values)result+=key+"="+value+"\n";
    return result;
}
inline std::string Serialize(const Document& document)
{
    const auto text="[Profile]\nSchema=1\nName="+document.name+"\nGame="+document.game+"\n"+
        SectionText("DlssNr",document.host)+SectionText("Network",document.network)+SectionText("PostNRLUT",document.lut);
    Document verified;std::string error;
    if(!Parse(text,verified,error)||verified!=document)return {};
    return text;
}
inline Document Merge(const Document& current,const Document& requested)
{
    Document result=current;result.name=requested.name;result.game=current.game;
    for(const auto& [key,value]:requested.host)result.host[key]=value;
    for(const auto& [key,value]:requested.network)result.network[key]=value;
    // Merge effective preferences across the compatibility wire representation.
    // A partial profile changing only the method must not retain Method4's
    // legacy-neutral Fast Strength=1 as the user's ordinary strength.
    const auto value = [](const Values& values, const char* key, const char* fallback) {
        const auto found=values.find(key); return found==values.end()?std::string(fallback):found->second;
    };
    const bool wasDetail=value(current.network,"Fast Method","")=="neural detail";
    const bool isDetail=value(result.network,"Fast Method","")=="neural detail";
    if(wasDetail && !isDetail && !requested.network.contains("Fast Strength"))
        result.network["Fast Strength"]=value(current.network,"Fast Saved Strength","2");
    if(!wasDetail && isDetail && !requested.network.contains("Fast Saved Strength"))
        result.network["Fast Saved Strength"]=value(current.network,"Fast Strength","2");
    if(isDetail)result.network["Fast Strength"]="1";
    // A supplied LUT stack replaces the stack as one value; omitted LUTs leave it alone.
    if(!requested.lut.empty())result.lut=requested.lut;
    return result;
}
template<class Config,class Visitor> void VisitHost(Config& config,Visitor visit)
{
#define LMP_BOOL(name) visit(#name,config.name);
#define LMP_INT(name,lo,hi) visit(#name,config.name);
#define LMP_REAL(name,lo,hi) visit(#name,config.name);
#include "MochizukiAppearanceKeys.inc"
#undef LMP_BOOL
#undef LMP_INT
#undef LMP_REAL
#define MZR_F(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)visit(#name,config.name);
#define MZR_U(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)visit(#name,config.name);
#define MZR_B(name,def,lo,hi,group,label,member,help) if constexpr(group<=8)visit(#name,config.name);
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
}
template<class FileOps> bool SaveDocument(const Document& document,FileOps& ops)
{
    const auto text=Serialize(document);
    if(text.empty()||!ops.Lock())return false;
    struct Guard{FileOps& ops;~Guard(){ops.Discard();ops.Unlock();}} guard{ops};
    std::string previous;bool missing=false;
    return ops.Read(previous,missing)&&ops.Stage(text)&&ops.Publish();
}
template<class Adapter> bool ApplyDocument(const Document& requested,Adapter& adapter,
                                            std::optional<Document>& undo,std::string& error)
{
    if(Serialize(requested).empty()){error="Profil doğrulanamadı; ayarlar korunuyor.";return false;}
    auto previous=adapter.Capture();
    auto applied=Merge(previous,requested);
    if(Serialize(applied).empty()||!adapter.Prepare(applied,error))return false;
    // Prepare owns all allocations and validates model/LUT availability. A rejected model never changes the INI.
    if(!adapter.PersistNetwork(applied)){error="Çalışma zamanı ayarları yazılamadı; önceki ayarlar korunuyor.";return false;}
    adapter.Commit(applied); // UI-thread scalar assignments and preallocated LUT publication only.
    undo=std::move(previous);error.clear();return true;
}
} // namespace DlssNr::Appearance
