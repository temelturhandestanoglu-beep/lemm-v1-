#pragma once
// Persistent settings use semantic names. This file deliberately has no inference or Windows dependency:
// the old runtime's Network/Fast numbers are not the numbers in the 0.1.0 core.
#include <algorithm>
#include <bit>
#include <charconv>
#include <cmath>
#include <cctype>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace mochi::settings110 {
inline constexpr uint32_t Schema = 110;
inline constexpr size_t MaximumBytes = 1024 * 1024;
inline std::string Trim(std::string s)
{
    const auto first=s.find_first_not_of(" \t\r\n");
    if(first==std::string::npos)return {};
    return s.substr(first,s.find_last_not_of(" \t\r\n")-first+1);
}
inline std::string Lower(std::string s)
{for(auto& c:s)c=char(std::tolower(static_cast<unsigned char>(c)));return s;}
inline std::string Key(std::string s)
{
    s=Lower(Trim(std::move(s)));
    s.erase(std::remove_if(s.begin(),s.end(),[](unsigned char c){return c==' '||c=='\t';}),s.end());
    if(s=="resetwarmup")s="resetwarm-up";
    return s;
}
struct Line {std::string text,ending;};
inline std::vector<Line> Lines(const std::string& text)
{
    std::vector<Line> result;
    for(size_t begin=0;begin<text.size();){
        const auto end=text.find('\n',begin);
        const bool cr=end!=std::string::npos&&end>begin&&text[end-1]=='\r';
        result.push_back({text.substr(begin,end==std::string::npos?end:end-begin-(cr?1:0)),
                          end==std::string::npos?"":cr?"\r\n":"\n"});
        if(end==std::string::npos)break;
        begin=end+1;
    }
    return result;
}
inline std::string Content(std::string text)
{
    if(text.compare(0,3,"\xEF\xBB\xBF")==0)text.erase(0,3);
    return Trim(text.substr(0,text.find_first_of(";#")));
}
struct Entry {std::string section,key,value;};
inline std::vector<Entry> Entries(const std::string& text)
{
    std::vector<Entry> result;std::string section;
    for(const auto& line:Lines(text)){
        const auto s=Content(line.text);if(s.empty())continue;
        if(s.front()=='['){const auto end=s.find(']');if(end!=std::string::npos)section=Lower(Trim(s.substr(1,end-1)));continue;}
        const auto equal=s.find('=');if(equal==std::string::npos)continue;
        result.push_back({section,Key(s.substr(0,equal)),Trim(s.substr(equal+1))});
    }
    return result;
}
inline std::optional<std::string> Read(const std::string& text,const std::string& section,const std::string& key)
{
    std::optional<std::string> result;const auto sec=Lower(section),name=Key(key);
    for(const auto& item:Entries(text))if(item.section==sec&&item.key==name)result=item.value;
    return result;
}
inline std::optional<bool> Boolean(const std::string& text)
{
    const auto s=Lower(Trim(text));
    if(s=="1"||s=="true"||s=="on"||s=="yes")return true;
    if(s=="0"||s=="false"||s=="off"||s=="no")return false;
    return {};
}
// The Windows product builds with /fp:fast. std::isfinite and x==x can then be optimized away; persisted
// untrusted numeric text must still be rejected before it changes a model/quality setting.
inline bool Finite(double value)
{return (std::bit_cast<uint64_t>(value)&UINT64_C(0x7ff0000000000000))!=UINT64_C(0x7ff0000000000000);}
inline double Number(std::string text,double fallback,double lo,double hi)
{
    text=Trim(std::move(text));std::replace(text.begin(),text.end(),',','.');
    if(!text.empty()&&text.front()=='+')text.erase(0,1);
    double value=0;const auto parsed=std::from_chars(text.data(),text.data()+text.size(),value);
    return parsed.ec==std::errc{}&&parsed.ptr==text.data()+text.size()&&Finite(value)
        ?std::clamp(value,lo,hi):fallback;
}
inline std::string Text(double value)
{
    char buffer[64];const auto converted=std::to_chars(buffer,buffer+sizeof buffer,value,std::chars_format::general,8);
    return converted.ec==std::errc{}?std::string(buffer,converted.ptr):"0";
}
inline uint32_t Layers(const std::string& text,uint32_t fallback)
{
    const auto word=Key(text);
    if(word=="quality"||word=="0")return 0;
    if(word=="balanced"||word=="1")return 1;
    if(word=="performance"||word=="2")return 2;
    if(word=="ultra"||word=="ultraperformance"||word=="3")return 3;
    return fallback;
}
inline bool Validate(const std::string& text,std::string& error)
{
    if(text.size()>MaximumBytes||text.find('\0')!=std::string::npos){error="Ayar dosyası boyut sınırını aşıyor veya NUL içeriyor.";return false;}
    size_t index=0;
    for(const auto& line:Lines(text)){
        ++index;const auto s=Content(line.text);if(s.empty())continue;
        if(s.front()=='['){
            const auto close=s.find(']');
            if(close==std::string::npos||Trim(s.substr(1,close-1)).empty()||!Trim(s.substr(close+1)).empty()){
                error="Geçersiz INI bölümü, satır "+std::to_string(index)+".";return false;
            }
        }else{
            const auto equal=s.find('=');
            if(equal==std::string::npos||Trim(s.substr(0,equal)).empty()){
                error="Geçersiz INI anahtarı, satır "+std::to_string(index)+".";return false;
            }
        }
    }
    error.clear();return true;
}
// Updates every duplicate of one key. The bytes of unrelated lines, comments, BOM and line endings survive.
inline std::string Put(const std::string& original,const std::string& section,const std::string& key,const std::string& value)
{
    auto lines=Lines(original);const auto wantedSection=Lower(section),wantedKey=Key(key);
    bool found=false,inSection=false;size_t insertion=lines.size();bool hasSection=false;
    for(size_t i=0;i<lines.size();++i){
        auto& line=lines[i];const auto s=Content(line.text);if(s.empty())continue;
        if(s.front()=='['){
            if(inSection)insertion=i;
            inSection=Lower(Trim(s.substr(1,s.find(']')-1)))==wantedSection;
            if(inSection){hasSection=true;insertion=lines.size();}
            continue;
        }
        const auto equal=s.find('=');
        if(!inSection||equal==std::string::npos||Key(s.substr(0,equal))!=wantedKey)continue;
        found=true;if(Trim(s.substr(equal+1))==value)continue;
        const auto rawEqual=line.text.find('=');const auto comment=line.text.find_first_of(";#",rawEqual+1);
        line.text=line.text.substr(0,rawEqual+1)+" "+value+(comment==std::string::npos?"":" "+line.text.substr(comment));
    }
    const std::string newline=original.find("\r\n")!=std::string::npos?"\r\n":"\n";
    std::string output;
    for(size_t i=0;i<=lines.size();++i){
        if(!found&&i==insertion){
            if(!output.empty()&&output.back()!='\n')output+=newline;
            if(!hasSection){if(!output.empty())output+=newline;output+='['+section+']'+newline;}
            output+=key+" = "+value+newline;
            if(i==lines.size()&&!original.empty()&&original.back()!='\n')output.resize(output.size()-newline.size());
        }
        if(i<lines.size())output+=lines[i].text+lines[i].ending;
    }
    return output;
}
inline double HostNumber(const std::string& host,const char* key,double def,double lo,double hi)
{const auto value=Read(host,"DlssNr",key);return value?Number(*value,def,lo,hi):def;}
inline bool HostBool(const std::string& host,const char* key,bool def)
{const auto value=Read(host,"DlssNr",key);return value?Boolean(*value).value_or(def):def;}
inline bool NetworkBool(const std::string& text,const char* key,bool def)
{
    for(const auto& entry:Entries(text))if(entry.section=="network"&&entry.key==Key(key))
        if(const auto b=Boolean(entry.value))def=*b;
    return def;
}
inline double NetworkNumber(const std::string& text,const char* key,double def,double lo,double hi)
{
    for(const auto& entry:Entries(text))if(entry.section=="network"&&entry.key==Key(key))
        def=Number(entry.value,def,lo,hi);
    return def;
}
inline bool OfficialModel(const std::string& value)
{
    const auto model=Lower(Trim(value));
    return model=="cc_small_fp8"||model=="cc_silver_aardwold"||
           model=="cc_small_fp8_optimized"||model=="cc_silver_aardwold_optimized";
}
// Input compatibility only. These names no longer select private graphs, weights or shaders.
inline const char* RetiredModelReplacement(const std::string& value)
{
    const auto model=Lower(Trim(value));
    if(model=="experimental"||model=="cc_small_fp8_experimental")return "CC_SMALL_FP8";
    if(model=="legacy_int4"||model=="cc_silver_aardwold_int4_mixed")return "CC_SILVER_AARDWOLD";
    return nullptr;
}
inline std::string RetireLegacyModels(const std::string& original,const std::string& host={})
{
    std::string text=original;
    const auto stored=Read(original,"Network","Model");
    const bool modern=Read(original,"Lemmylevni","SettingsSchema").value_or("")=="110";
    const auto model=Lower(Trim(stored.value_or("")));
    const auto compatibility=Lower(Read(original,"Lemmylevni","CompatibilityModel").value_or(""));
    const char* replacement=RetiredModelReplacement(model);
    const bool int4=(replacement&&std::string_view(replacement)=="CC_SILVER_AARDWOLD")||
        (compatibility=="legacy_int4"&&(model=="cc_silver_aardwold"||model.empty()||model=="old"||model=="original"||model=="310.8"))||
        ((!modern||!stored)&&HostBool(host,"MochizukiInt4",false));
    if(int4)replacement="CC_SILVER_AARDWOLD";
    if(replacement)text=Put(text,"Network","Model",replacement);
    if(int4)text=Put(text,"Network","Optimized","0");
    if(compatibility=="legacy_int4"||compatibility=="experimental")
        text=Put(text,"Lemmylevni","CompatibilityModel","");
    std::map<std::string,std::string> layerModels;
    for(const auto& entry:Entries(original)){
        const bool layer=entry.section.size()>5&&entry.section.compare(0,5,"layer")==0&&
            std::all_of(entry.section.begin()+5,entry.section.end(),[](unsigned char c){return std::isdigit(c);});
        if(layer&&entry.key=="network")layerModels[entry.section]=entry.value;
    }
    for(const auto& [section,modelName]:layerModels)
        if(const auto* official=RetiredModelReplacement(modelName))text=Put(text,section,"Network",official);
    return text;
}
struct Migration {bool ok=false,changed=false;std::string text,error;};
inline Migration Migrate(const std::string& original,const std::string& host)
{
    Migration result;result.text=original;
    if(!Validate(original,result.error)||!Validate(host,result.error))return result;
    if(const auto schema=Read(original,"Lemmylevni","SettingsSchema")){
        const double version=Number(*schema,-1,0,1000000);
        if(version==Schema){result.text=RetireLegacyModels(original,host);result.changed=result.text!=original;result.ok=true;return result;}
        if(version<0||version>Schema){result.error="Desteklenmeyen Mochi ayar şeması; dosya değiştirilmedi.";return result;}
    }
    result.text=RetireLegacyModels(original,host);
    auto put=[&](const std::string& section,const std::string& key,const std::string& value){result.text=Put(result.text,section,key,value);};
    std::string model=Lower(Read(result.text,"Network","Model").value_or("CC_SILVER_AARDWOLD"));
    const bool alias=model=="optimized"||model=="cc_silver_aardwold_optimized";
    const bool optimized=NetworkBool(result.text,"Optimized",alias);
    const bool forcedOld=HostBool(host,"MochizukiOriginalModel",false);
    const bool silver=forcedOld||alias||model=="old"||model=="original"||model=="310.8"||model=="cc_silver_aardwold";
    const bool smallOptimized=!forcedOld&&model=="cc_small_fp8_optimized";
    put("Network","Model",smallOptimized?"CC_SMALL_FP8_OPTIMIZED":
        silver?(optimized?"CC_SILVER_AARDWOLD_OPTIMIZED":"CC_SILVER_AARDWOLD"):"CC_SMALL_FP8");
    put("Network","Optimized",optimized?"1":"0");
    // Existing official levels are explicit preferences; old Optimized without a level meant Quality.
    if(!Read(original,"CC_SILVER_AARDWOLD_OPTIMIZED","Layers"))put("CC_SILVER_AARDWOLD_OPTIMIZED","Layers","0");
    if(!Read(original,"CC_SMALL_FP8_OPTIMIZED","Layers"))put("CC_SMALL_FP8_OPTIMIZED","Layers","0");
    put("Lemmylevni","CompatibilityModel","");
    put("Network","Reset Warm-up",Text(std::round(NetworkNumber(original,"Reset Warm-up",0,0,8))));
    put("Network","Style Grade",HostBool(host,"MochizukiStyleGrade",true)?"1":"0");
    auto reno=[&](const char* name,double def,double lo,double hi,bool boolean){
        const auto value=boolean?double(HostBool(host,name,def!=0)):HostNumber(host,name,def,lo,hi);
        std::string suffix=std::string(name).substr(std::string("MochizukiReno").size());
        const bool autoMoved=suffix=="SdrBlackRestore"||suffix=="DisplayPedestal";
        put("RenoDX","NR"+suffix,Text(autoMoved&&value==0?3:value));
    };
#define MZR_F(name,def,lo,hi,group,label,member,help) reno(#name,def,lo,hi,false);
#define MZR_U(name,def,lo,hi,group,label,member,help) reno(#name,def,lo,hi,false);
#define MZR_B(name,def,lo,hi,group,label,member,help) reno(#name,def,lo,hi,true);
#include "../MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    if(!HostBool(host,"MochizukiRenoUnlockPasses",false))
        put("RenoDX","NRPasses",Text(std::min(4.0,HostNumber(host,"MochizukiRenoPasses",1,1,30))));
    put("RenoDX","Enabled","1");
    put("RenoDX","NRHookPoint",HostBool(host,"DlssNrPresent",false)?"2":HostBool(host,"DlssNrRunBeforeSr",false)?"1":"0");
    const bool temporal=HostBool(host,"MochizukiTemporal",HostBool(host,"LmxxfTemporal",true));
    put("RenoDX","NRPreHistory",temporal?"1":"0");
    put("RenoDX","NRPostHistory",temporal?Text(HostNumber(host,"MochizukiHistoryStrength",1,0,1)):"0");
    // The old host toggle only chose random/fixed seeds when motion was absent. In 0.1.0 this
    // key freezes every seed, including temporal frames. Keep host admission/no-motion policy
    // live in the compatibility adapter; the explicit native route owns its 0.1.0 controls.
    put("RenoDX","NRNoiseEveryFrame",temporal||HostBool(host,"MochizukiNoiseEveryFrame",false)?"1":"0");
    put("Lemmylevni","LegacyMotionNoise","1");
    put("Lemmylevni","LegacyHostTemporal","1");
    put("Inspect","ApplyModel",HostBool(host,"MochizukiApplyModel",true)?"1":"0");
    const std::string method=Lower(Read(original,"Network","Fast Method").value_or("extrapolation"));
    const bool neural=method=="4"||method=="neural detail";
    const bool edit=method=="3"||method=="edit strength"||method=="editstrength";
    const int interleaved=int(std::round(NetworkNumber(original,"Interleaved Passes",0,0,8)));
    const bool fast=NetworkBool(original,"Fast Passes",false);
    put("Lemmylevni","CompatibilityFast",neural?"neural detail":"");
    put("RenoDX","NRPassesMode",interleaved>=2||(fast&&!neural)?"fast":"legacy");
    put("RenoDX","NRFastMethod",interleaved>=2?"0":edit?"4":"1");
    put("RenoDX","NRFastExtrapolationPasses",Text(NetworkNumber(original,neural?"Fast Saved Strength":"Fast Strength",2,1,8)));
    put("RenoDX","NRFastExtrapolationFine",Text(NetworkNumber(original,"Fast Fine",0,0,2)));
    put("RenoDX","NRFastExtrapolationHaloLimit",NetworkBool(original,"Fast Halo Limit",false)?"1":"0");
    put("RenoDX","NRFastEditStrength",Text(NetworkNumber(original,"Fast Edit Strength",2,0,4)));
    put("RenoDX","NRFastInterleavedPasses",std::to_string(interleaved>=2?interleaved:3));
    put("RenoDX","NRFastInterleavedPreset",Text(std::round(NetworkNumber(original,"Interleaved Preset",1,1,2))));
    // Product F5 and Ctrl+F10 retain their existing purpose. Native screenshot and preprocess use their UI buttons.
    put("RenoDX","NRScreenshotKey","");
    put("Preprocess","Hotkey","");
    put("Preprocess","Enabled",HostBool(host,"MochizukiPreprocess",false)?"1":"0");
    const char* exposure[]={"off","auto","fixed"};const char* curves[]={"none","neutral","reinhard","filmic","gt","aces","agx"};
    put("Preprocess","Exposure",exposure[int(HostNumber(host,"MochizukiPreprocessExposure",1,0,2))]);
    put("Preprocess","Curve",curves[int(HostNumber(host,"MochizukiPreprocessCurve",3,0,6))]);
    put("Preprocess","ExposureBias",Text(HostNumber(host,"MochizukiPreprocessBias",0,-8,8)));
    put("Preprocess","Contrast",Text(HostNumber(host,"MochizukiPreprocessContrast",1,.5,2)));
    put("Preprocess","Saturation",Text(HostNumber(host,"MochizukiPreprocessSaturation",1,.05,2)));
    put("Lemmylevni","Adapter","compatibility");
    put("Lemmylevni","SettingsSchema",std::to_string(Schema));
    result.ok=true;result.changed=result.text!=original;return result;
}

enum class Preference { Automatic, Compatibility, Native };
struct RouteRequest {
    Preference preference=Preference::Automatic;
    bool requiresNative=false,blocked=false,compatibilityExtensions=false;
    std::string compatibilityModel;
    std::vector<std::string> reasons;
};
inline bool CompatibilityRenoKey(const std::string& key)
{
#define MZR_F(name,def,lo,hi,group,label,member,help) if(key==Key("NR"+std::string(#name).substr(13)))return true;
#define MZR_U MZR_F
#define MZR_B MZR_F
#include "../MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    for(const auto* allowed:{"Enabled","NRHookPoint","NRPreHistory","NRPostHistory","NRNoiseEveryFrame",
        "NRPassesMode","NRFastMethod","NRFastExtrapolationPasses","NRFastExtrapolationFine",
        "NRFastExtrapolationHaloLimit","NRFastEditStrength","NRFastInterleavedPasses","NRFastInterleavedPreset",
        "NRScreenshotKey"})if(key==Key(allowed))return true;
    return false;
}
struct LayerModelRequests {
    bool layered=false,usesGlobal=false;
    std::vector<std::string> models;
};
inline LayerModelRequests NativeLayerModels(const std::string& text)
{
    LayerModelRequests result;
    std::map<int,std::map<std::string,std::string>> layers;
    std::string section;int number=0;bool firstControl=false,many=false;
    for(const auto& line:Lines(text)){
        const auto content=Content(line.text);if(content.empty())continue;
        if(content.front()=='['){
            section=Lower(Trim(content.substr(1,content.find(']')-1)));number=0;
            if(section=="nrcontrol"){if(firstControl)section="ignored-nrcontrol";else firstControl=true;}
            if(section.size()>5&&section.size()<=9&&section.compare(0,5,"layer")==0&&
               std::all_of(section.begin()+5,section.end(),[](unsigned char c){return std::isdigit(c);})){
                number=std::stoi(section.substr(5));if(number>0)layers[number].clear();
            }
            continue;
        }
        const auto equal=content.find('=');if(equal==std::string::npos)continue;
        const auto key=Lower(Trim(content.substr(0,equal))),value=Trim(content.substr(equal+1));
        if(section=="nrcontrol"&&key=="layers")many=Boolean(value).value_or(many);
        if(number>0&&(key!="enabled"||Boolean(value).has_value()))layers[number][key]=value;
    }
    const auto global=Read(text,"Network","Model").value_or("CC_SMALL_FP8");
    result.layered=!layers.empty();
    if(!result.layered){result.usesGlobal=true;result.models.push_back(global);return result;}
    for(const auto& pair:layers){
        const auto& keys=pair.second;const auto enabled=keys.find("enabled"),toggle=keys.find("togglekey"),network=keys.find("network");
        // ToggleKey can enable a dormant layer without publishing a new INI.
        const bool active=enabled==keys.end()||Boolean(enabled->second).value_or(true)||
                          (toggle!=keys.end()&&!toggle->second.empty());
        if(active){
            const bool inherit=network==keys.end()||network->second.empty();
            result.usesGlobal|=inherit;result.models.push_back(inherit?global:network->second);
        }
        if(!many)break;
    }
    return result;
}
inline RouteRequest Route(const std::string& text)
{
    RouteRequest request;
    const auto preference=Lower(Read(text,"Lemmylevni","Adapter").value_or("auto"));
    if(preference=="compatibility")request.preference=Preference::Compatibility;
    else if(preference=="native")request.preference=Preference::Native;
    else if(preference!="auto"){request.blocked=true;request.reasons.push_back("Bilinmeyen Mochi işleme yolu.");}
    auto need=[&](const std::string& reason){request.requiresNative=true;if(std::find(request.reasons.begin(),request.reasons.end(),reason)==request.reasons.end())request.reasons.push_back(reason);};
    for(const auto& entry:Entries(text)){
        if(entry.section.size()>5&&entry.section.compare(0,5,"layer")==0&&
           std::all_of(entry.section.begin()+5,entry.section.end(),[](unsigned char c){return std::isdigit(c);}))need("Katman başına model, işleme ve yerleşim resmî kaynak yolunu gerektirir.");
        if((entry.key=="nrframereuse"||entry.key=="framereuse")&&Boolean(entry.value).value_or(false))need("Frame Reuse, Present ve eşlenmiş hareket/HUD/kare üretimi girdileri gerektirir.");
        if(entry.section=="wilsjo2"&&Lower(entry.value)!="auto")need("wilsjo2 işleme ayarları resmî kaynak yolunu gerektirir.");
        if(entry.section=="renodx"&&entry.key=="enabled"&&!Boolean(entry.value).value_or(true))need("wilsjo2 işleme resmî kaynak yolunu gerektirir.");
        if(entry.section=="hudfix"&&(entry.key!="mode"||Lower(entry.value)!="off"))need("Resmî HUD koruması resmî kaynak yolunu gerektirir.");
        if(entry.section=="inspect"&&entry.key!="applymodel")need("Resmî karşılaştırma ve tanılama araçları resmî kaynak yolunu gerektirir.");
        if(entry.section=="nrcontrol"&&entry.key=="layers"&&Boolean(entry.value).value_or(false))need("Çok katmanlı işleme resmî kaynak yolunu gerektirir.");
        if(entry.section=="network"&&(entry.key=="residency"||entry.key=="osd"||entry.key=="memoryguard"))need("Ağ belleği ve resmî OSD denetimi resmî kaynak yolunu gerektirir.");
        if(entry.section=="renodx"&&(entry.key=="nrfastfeedbackpasses"||entry.key=="nrfasthybridpasses"||entry.key=="nrpresentframes"||entry.key=="nrpresentfgsource"||entry.key=="nrpresentencoding"||entry.key=="nrpresentguides"))need("Yeni geçiş/Present denetimi resmî kaynak yolunu gerektirir.");
        if(entry.section=="renodx"&&!CompatibilityRenoKey(entry.key))need("Bu RenoDX denetimi resmî kaynak yolunu gerektirir: "+entry.key);
        if(entry.section=="renodx"&&entry.key=="nrfastmethod"&&(entry.value=="2"||entry.value=="3"))need("Feedback ve Hybrid resmî kaynak yolunu gerektirir.");
    }
    if(request.preference==Preference::Native)request.requiresNative=true;
    if(request.preference==Preference::Compatibility&&request.requiresNative){request.blocked=true;request.reasons.push_back("Uyumluluk yolu seçiliyken resmî kaynak özelliği istenmiş; ayar sessizce yok sayılmaz.");}
    if(request.requiresNative){
        const auto unsupported=[&](const char* reason){request.blocked=true;request.compatibilityExtensions=true;request.reasons.push_back(reason);};
        const auto method=Lower(Read(text,"Network","Fast Method").value_or("extrapolation"));
        const bool neural=method=="neural detail"||method=="4"||Lower(Read(text,"Lemmylevni","CompatibilityFast").value_or(""))=="neural detail";
        const bool edit=method=="edit strength"||method=="editstrength"||method=="3";
        const bool fast=NetworkBool(text,"Fast Passes",false)&&NetworkNumber(text,"Interleaved Passes",0,0,8)<2;
        if(fast&&neural)unsupported("Neural Detail uyumluluk yoluna aittir; resmî Fast yöntemlerinden biri açıkça seçilmeden başka yönteme çevrilmez.");
        if(fast&&!neural&&!edit&&NetworkNumber(text,"Fast Strength",2,1,8)>1&&NetworkBool(text,"Fast Match Passes",true))
            unsupported("Gerçek geçişe uydurulan Fast değerleri (Fast Match Passes) uyumluluk yoluna aittir; resmî Fast aynı hesap değildir.");
        if(NetworkNumber(text,"Halo Guard",0,0,1)>0||NetworkNumber(text,"Glow Guard",0,0,1)>0)
            unsupported("Lemmylevni Halo Guard / Glow Guard uyumluluk yoluna aittir; resmî yol bu özel korumaları uygulamaz.");
        if(NetworkNumber(text,"Reset Warm-up",0,0,8)>0)
            unsupported("Ek Reset Warm-up çalışmaları uyumluluk yoluna aittir; resmî yol bu ek geçişleri uygulamaz.");
    }
    return request;
}
// Called only by the explicit same-page user action. Preserve the official Fast
// request and model identity; do not silently disable these extensions on route election.
inline std::string DisableCompatibilityExtensionsForNative(std::string text)
{
    for(const auto* key:{"Fast Passes","Fast Match Passes","Halo Guard","Glow Guard","Reset Warm-up"})
        text=Put(text,"Network",key,"0");
    return Put(text,"Lemmylevni","CompatibilityFast","");
}
inline bool ValidateEdit(const std::string& previous,const std::string& edited,std::string& error)
{
    if(!Validate(edited,error))return false;
    if(Read(edited,"Lemmylevni","SettingsSchema").value_or("")!=std::to_string(Schema)){
        error="Mochi ayar şeması silinemez veya değiştirilemez.";return false;
    }
    for(const auto& entry:Entries(edited))if(entry.key=="nrscreenshotkey"&&Key(entry.value)=="f5"){
        error="F5 mevcut Lemmylevni işlevine ayrıldı; ekran görüntüsü için başka tuş veya boş değer kullanın.";return false;
    }
    // Shared names do not mean shared consumers: host Reno/preprocess controls still live in
    // OptiScaler.ini. Never accept native-editor changes that a compatibility host would ignore.
    const auto official=[](const Entry& entry){
        if(entry.section=="network"){
            for(const auto* key:{"Model","Hotkey","Sound","History Precision","Style Grade",
                "Style Grade Acceleration","Resize History","Motion Without Depth","Memory Guard","Residency","OSD"})
                if(entry.key==Key(key))return true;
            return false;
        }
        for(const auto* section:{"renodx","wilsjo2","preprocess","inspect","hudfix","nrcontrol",
                                "d3d12passthrough","gpu","log","cc_silver_aardwold_optimized","cc_small_fp8_optimized"})
            if(entry.section==section)return true;
        return entry.section.size()>5&&entry.section.compare(0,5,"layer")==0&&
            std::all_of(entry.section.begin()+5,entry.section.end(),[](unsigned char c){return std::isdigit(c);});
    };
    const auto values=[&](const std::string& text){
        std::map<std::pair<std::string,std::string>,std::string> result;
        for(const auto& entry:Entries(text))if(official(entry))result[{entry.section,entry.key}]=entry.value;
        return result;
    };
    const bool changedOfficial=values(previous)!=values(edited);
    const auto route=Route(edited);
    if(changedOfficial&&(route.preference==Preference::Compatibility||!route.requiresNative)){
        error="Bu denetimler resmî kaynak yoluna aittir. [Lemmylevni] Adapter=native seçin veya uyumluluk denetimlerini kullanın.";return false;
    }
    error.clear();return true;
}
} // namespace mochi::settings110
