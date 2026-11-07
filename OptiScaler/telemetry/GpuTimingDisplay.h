#pragma once
#include "MfgTelemetry.h"

namespace Lemmylevni::Telemetry {
// UI-only aggregation. It never writes to a recorder, a raw sample, or an A/B
// capture. Sample timestamps identify already completed GPU measurements; a
// menu repaint is not an observation. Invalid evidence clears the text at once.
class GpuTimingDisplay final {
    static constexpr double RefreshMs=250,StaleMs=2000;
    std::uintptr_t context=0;
    std::uint64_t epoch=0;
    ModelIdentity model;
    double seen=-1,refreshed=-1,previousNow=-1,total=0;
    std::size_t pending=0,observed=0;
    Metric displayed;
public:
    void Clear(){*this={};}
    std::size_t SamplesObserved()const{return observed;}
    Metric Update(const Snapshot& sample,double now,bool nrEnabled,const ModelIdentity& activeModel)
    {
        if(!nrEnabled||!sample.enabled||!sample.context||!sample.model.Resolved()||
           !(sample.model==activeModel)||!sample.neuralMs.known||!TimingFinite(sample.neuralMs.value)||
           sample.neuralMs.value<=0||sample.neuralMs.value>10000||!TimingFinite(now)||now<0||
           !TimingFinite(sample.neuralSampleAt)||sample.neuralSampleAt<0||sample.neuralSampleAt>now||
           now-sample.neuralSampleAt>StaleMs||(previousNow>=0&&now<previousNow)){
            Clear();return {};
        }
        if(context!=sample.context||epoch!=sample.sourceEpoch||!(model==sample.model)){
            Clear();context=sample.context;epoch=sample.sourceEpoch;model=sample.model;
        }
        previousNow=now;
        if(sample.neuralSampleAt>seen){
            seen=sample.neuralSampleAt;total+=sample.neuralMs.value;++pending;++observed;
        }
        if(pending&&(refreshed<0||now-refreshed>=RefreshMs)){
            displayed={true,total/static_cast<double>(pending)};
            refreshed=now;total=0;pending=0;
        }
        return displayed;
    }
};
}
