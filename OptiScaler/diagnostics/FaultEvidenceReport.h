#pragma once
#include "FaultEvidence.h"
#include "../../external/nlohmann/json.hpp"
#include <memory>
#include <set>
#include <string_view>

namespace Lemmylevni::Diagnostics::FaultEvidence::Report {
using Json=nlohmann::ordered_json;
inline const char* StatusName(RecorderStatus status) {
    switch(status){
    case RecorderStatus::Uninitialized:return "uninitialized";case RecorderStatus::Initializing:return "initializing";
    case RecorderStatus::Ready:return "ready";case RecorderStatus::Unavailable:return "unavailable";
    case RecorderStatus::Stopped:return "stopped";case RecorderStatus::MappingFault:return "mapping_fault";
    }
    return "unknown";
}
inline const char* SiteName(SiteId site){
    switch(site){
#define FE_SITE(id,name,component,file,op) case SiteId::name:return #name;
#include "FaultEvidenceSites.def"
#undef FE_SITE
    }
    return "unknown";
}
inline Json Key(const Correlation& c){
    Json key=Json::object();
    const char* names[]={"session","generation","frame","render","present","viewport","request_generation","owner_epoch","source_identity","source_generation","job"};
    const uint64_t values[]={c.session,c.generation,c.frame,c.render,c.present,c.viewport,c.requestGeneration,c.ownerEpoch,c.sourceIdentity,c.sourceGeneration,c.job};
    for(unsigned i=0;i<std::size(values);++i)if(c.valid&(1u<<i))key[names[i]]=values[i];
    return key;
}
inline Json Entry(const Record& r){
    Json d=Json::object();const auto& v=r.details;
    const char* names[]={"object","expected","observed","auxiliary_error","phase","role","detail"};
    const uint64_t values[]={v.object,v.expected,v.observed,v.auxiliaryError,v.phase,v.role,v.detail};
    for(unsigned i=0;i<std::size(values);++i)if(v.valid&(1u<<i))d[names[i]]=values[i];
    Json row={{"site",static_cast<unsigned>(r.site)},{"operation",SiteName(r.site)},{"invocation",r.invocation},{"parent",r.parent},
        {"end_origin",r.flags&Record::EndCopy?Json(r.parent):Json(nullptr)},{"thread",r.thread},{"entered_qpc",r.entered},
        {"returned_qpc",r.returned?Json(r.returned):Json(nullptr)},{"flags",r.flags},{"class",unsigned(r.evidence)},{"kind",unsigned(r.kind)},
        {"outcome",unsigned(r.outcome)},{"domain",unsigned(r.domain)},{"raw",r.raw},{"key",Key(r.correlation)},{"details",std::move(d)}};
    if(r.site==SiteId::DecisionSamples && (v.valid&Details::Observed))row["suppressed_repeats"]=v.observed;
    return row;
}
inline Json Format(const Snapshot* snapshot,const std::string& path){
    Json out={{"status",StatusName(Availability())},{"available",snapshot!=nullptr},{"path",path},
        {"retention_incomplete",RetentionIncomplete()},{"early_coverage","unknown"},{"sdk_internal_cause","unknown"},
        {"bridge_termination_verified",nullptr},{"global_atomic_snapshot",false}};
    if(!snapshot)return out;
    const auto& s=*snapshot;
    out["header"]={{"format",Wire::Format},{"dictionary",Wire::Dictionary},{"pid",s.header.pid},{"birth",s.header.birth},
        {"capture",s.header.capture},{"architecture",s.header.arch},{"build",s.header.build},{"revision",s.header.revision},
        {"product",s.header.product},{"frequency",s.header.frequency},{"qpc",s.header.qpc},{"utc",s.header.utc}};
    out["loss"]={{"flags",s.lossFlags},{"dropped",s.dropped},{"overwritten",s.overwritten}};
    for(auto k:{"live","history","failures","open","uncertain_running"})out[k]=Json::array();
    unsigned incomplete=0,superseded=0;
    const auto append=[&](auto& slots,const char* pool){
        for(unsigned i=0;i<slots.size();++i){
            const auto& slot=slots[i];if(!slot.committed && !slot.incomplete && !slot.superseded)continue;
            incomplete+=slot.incomplete;superseded+=slot.superseded;
            Json row={{"slot",i},{"committed",slot.committed},{"incomplete",slot.incomplete},{"superseded",slot.superseded}};
            if(slot.committed){
                const auto& r=slot.record;row["record"]=Entry(r);
                if(r.outcome==Outcome::Running && !slot.superseded){
                    const char* category=slot.incomplete?"uncertain_running":"open";
                    Json op=Entry(r);
                    if(r.correlation.valid)for(const auto& f:s.failures)
                        if(f.committed && !f.superseded && Wire::SameCorrelation(f.record.correlation,r.correlation))
                            op["matching_retained_error"]=f.record.invocation;
                    out[category].push_back(std::move(op));
                }
            }
            out[pool].push_back(std::move(row));
        }
    };
    append(s.live,"live");append(s.history,"history");append(s.failures,"failures");
    out["incomplete_slots"]=incomplete;out["superseded_slots"]=superseded;
    return out;
}
inline Json Collect(const std::string& path){
    std::unique_ptr<Snapshot> s(new(std::nothrow) Snapshot{});const bool read=s && ReadSnapshot(*s);
    return Format(read?s.get():nullptr,path);
}
inline std::string Win32Code(uint64_t code){
    auto result="Win32 "+std::to_string(code);
    if(code==5)result+=" (ERROR_ACCESS_DENIED)";
    if(code==32)result+=" (ERROR_SHARING_VIOLATION)";
    return result;
}

template<size_t N>
inline std::string NamedValue(uint64_t code,const char* const (&names)[N]){
    return code<N && *names[code]?names[code]:std::to_string(code);
}

inline std::string RecordText(const Json& r){
    static constexpr const char* outcomes[]={"Running","Returned","Failed","Deferred","Cancelled","Unwound","NoResult"};
    static constexpr const char* domains[]={"None","HResult","Win32","Win32Wait","Ffx","XeFG","Ngx","ExceptionCode","Boolean","Vulkan","Lmxxf"};
    const auto site=r.at("site").get<SiteId>();
    const auto raw=r.at("raw").get<uint64_t>();
    const auto domain=r.at("domain").get<uint32_t>();
    const auto& d=r.at("details");
    std::string text=r.at("operation").get<std::string>()+" | çağrı ";
    if(!r.at("end_origin").is_null())text+=r.at("end_origin").dump()+" | olay ";
    text+=r.at("invocation").dump()+" | TID "+r.at("thread").dump()+" | "+NamedValue(r.at("outcome").get<uint32_t>(),outcomes);
    text+=" | "+(domain==unsigned(ResultDomain::Win32)?Win32Code(raw):NamedValue(domain,domains)+" "+std::to_string(raw));
    if(d.contains("auxiliary_error"))text+=" | yardımcı "+Win32Code(d.at("auxiliary_error").get<uint64_t>());
    if(site==SiteId::DanielSettingsFile || site==SiteId::DanielFileCreate || site==SiteId::DanielFileWrite ||
       site==SiteId::DanielFileFlush || site==SiteId::DanielFileReplace){
        static constexpr const char* roles[]={"","global","oyun"};
        if(d.contains("role"))text+=" | hedef "+NamedValue(d.at("role").get<uint64_t>(),roles);
        if(d.contains("object"))text+=" | yol parmak izi "+d.at("object").dump();
    }
    if((site==SiteId::DanielWorker || site==SiteId::DanielPrepareStage || site==SiteId::DanielPrepareException) && d.contains("phase")){
        static constexpr const char* phases[]={"","emeklilik","taşıyıcı","bağlam","çıktı","staging","dönüşüm","Fast"};
        static constexpr const char* reasons[]={"","önceki sahip kilitli","önceki sahip farklı cihazda","önceki sahibin işi sürüyor",
            "önceki yok etme hatası kalıcı","sahibin işi sürüyor","destroy işlevi eksik","destroy dönüş hatası","gerekli export eksik",
            "create dönüş hatası","boş bağlam","observe dönüş hatası","geçersiz moduleId/contextId","çıkış sürüyor"};
        static constexpr const char* exceptions[]={"","std::exception","diğer C++ istisnası"};
        const auto phase=d.at("phase").get<uint64_t>();
        text+=" | aşama "+NamedValue(phase,phases);
        if(phase>=4 && phase<=7 && d.contains("observed"))text+=" | slot "+d.at("observed").dump();
        if(d.contains("role"))text+=" | ret "+NamedValue(d.at("role").get<uint64_t>(),reasons);
        if(d.contains("detail"))text+=" | istisna "+NamedValue(d.at("detail").get<uint64_t>(),exceptions);
    }
    if(site==SiteId::FgLockHeld){
        if(d.contains("object"))text+=" | mutex "+d.at("object").dump();
        if(d.contains("role"))text+=" | işlem etiketi "+d.at("role").dump();
    }
    return text+" | kimlik "+r.at("key").dump();
}

inline void AppendErrors(std::string& text,const Json& data){
    std::set<std::string> seen;
    // A history copy has its own event ticket. Its parent identifies the original scope.
    for(const char* pool:{"failures","history","live"}){
        for(const auto& slot:data.at(pool)){
            if(!slot.at("committed").get<bool>() || slot.at("superseded").get<bool>())continue;
            const auto& r=slot.at("record");
            const auto outcome=r.at("outcome").get<Outcome>();
            if(outcome!=Outcome::Failed && outcome!=Outcome::Unwound)continue;
            const auto& origin=r.at("end_origin").is_null()?r.at("invocation"):r.at("end_origin");
            const auto key=Json::array({origin,r.at("thread"),r.at("site"),r.at("entered_qpc"),r.at("class"),r.at("key")});
            if(!seen.insert(key.dump()).second)continue;
            if(outcome==Outcome::Unwound)text+="\nİstisnayla kapanan kapsam: ";
            else text+=std::string_view(pool)=="failures"?"\nBu kimlik için saklanan ilk hata: ":"\nDiğer saklanan hata: ";
            text+=RecordText(r);
        }
    }
}

inline std::string Text(const Json& data){
    if(!data.is_object())return {};
    std::string text="Olay kaydı ("+data.at("status").get<std::string>()+")";
    if(data.value("available",false))
        text+=". Kopyada dönüşü görülmeyen işlem: "+std::to_string(data.at("open").size())+
              ". Eksik yuva: "+std::to_string(data.at("incomplete_slots").get<unsigned>())+
              ". Düşürülen kayıt: "+std::to_string(data.at("loss").at("dropped").get<unsigned>())+
              ". Üzerine yazılan kayıt: "+std::to_string(data.at("loss").at("overwritten").get<unsigned>())+".";
    else text+=". Geçerli anlık kopya alınamadı.";
    if(data.contains("header")){
        text+=" Derleme: "+data.at("header").at("build").get<std::string>()+".";
        for(const auto& op:data.at("open")){
            text+="\nDönüşü gözlenmedi: "+RecordText(op);
            if(op.contains("matching_retained_error"))text+=" için aynı kimlikle saklanan hata #"+
                std::to_string(op.at("matching_retained_error").get<uint32_t>());
            text+=".";
        }
        AppendErrors(text,data);
    }
    return text+"\nSDK iç nedeni ve bağımsız köprü sonlandırma kanıtı bilinmiyor. İlk şans istisnası terminal sonuç göstermeyebilir.";
}
}
