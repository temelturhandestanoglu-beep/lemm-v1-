#pragma once
#include "FaultEvidence.h"
#include "../../external/nlohmann/json.hpp"
#include <memory>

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
                    Json op={{"invocation",r.invocation},{"operation",SiteName(r.site)},{"key",Key(r.correlation)}};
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
        unsigned shown=0;
        for(const auto& op:data.at("open")){
            if(shown++==4)break;
            text+=" "+op.at("operation").get<std::string>()+" #"+std::to_string(op.at("invocation").get<uint32_t>());
            if(op.contains("matching_retained_error"))text+=" için aynı kimlikle saklanan hata #"+
                std::to_string(op.at("matching_retained_error").get<uint32_t>());
            text+=".";
        }
    }
    return text+" SDK iç nedeni ve bağımsız köprü sonlandırma kanıtı bilinmiyor. İlk şans istisnası terminal sonuç göstermeyebilir.";
}
}
