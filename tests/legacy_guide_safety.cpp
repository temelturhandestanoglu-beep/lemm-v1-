#include "../OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include "dlssnr/amd/F5GuideCapture.h"
#include <thread>
#include <atomic>
#include <vector>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

namespace Safety=AmdPresentExperimental::LegacyGuideSafety;
static unsigned checks=0;
static void Require(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
static Safety::FrameStamp Frame(std::uint64_t serial){return {{71,3},9,serial,10,10};}
static Safety::Sample Clean(std::uint64_t serial){
    Safety::Sample s;s.frame=Frame(serial);s.flowValid=true;s.counters.pixels=100;return s;
}
static bool Publish(Safety::Gate& gate,const Safety::Sample& sample,std::uintptr_t fence=17){
    return gate.Publish(sample,{fence,sample.frame.serial},{fence,sample.frame.serial});
}
static void Ready(Safety::Gate& gate){Require(Publish(gate,Clean(1)),"First completed sample was lost");
    Require(Publish(gate,Clean(2)),"Second completed sample was lost");}

template<class T> static void MarkRepaired(T& sample){
    if constexpr(requires {sample.recovery.repairedOnly;})sample.recovery.repairedOnly=sample.counters.invalid;
}
int main(int argc,char** argv){
    try {
        Require(argc==2,"A case is required");const std::string test=argv[1];Safety::Gate gate;
        if(test=="capture-store"){
            Safety::FirstInvalidStore store;const auto epoch=store.BeginSession();
            Safety::FirstInvalidCapture c;c.frame=Frame(1);c.sessionEpoch=epoch;c.available=true;
            c.originalCounters.pixels=100;c.originalCounters.invalid=c.originalCounters.invalidTargetMotion=1;
            c.recovery.failedRepair=1;c.producerMotion=11;c.guideInput=12;c.rawMotion=13;c.trustMask=14;
            c.fence=17;c.submittedValue=c.completedValue=1;c.capturedTick=123;
            auto& h=c.gpu.header;h[Safety::State]=2;h[Safety::Schema]=1;h[Safety::ReasonMask]=Safety::XNaN;
            h[Safety::OriginalX]=0x7fc12345;h[Safety::ExpectedFullW]=h[Safety::ExpectedFullH]=10;
            h[Safety::ExpectedFlowW]=h[Safety::ExpectedFlowH]=5;h[Safety::RepairFlags]=Safety::UnverifiedSource;
            auto partial=c;partial.gpu.header[Safety::State]=1;
            Require(!store.Publish(partial,epoch),"Partially written GPU packet accepted");
            Require(store.NeedsCapture(epoch)&&store.Publish(c,epoch),"Complete matching capture rejected");
            Require(!store.NeedsCapture(epoch)&&!store.Publish(c,epoch),"First capture overwritten");
            Require(store.Read().gpu.header[Safety::OriginalX]==0x7fc12345&&store.Read().capturedTick==123,"Historical bit evidence changed");
            auto next=store.BeginSession();Require(!store.Read().available&&!store.Publish(c,epoch),"Old in-flight capture crossed session epoch");
            c.sessionEpoch=next;std::vector<std::thread> threads;std::atomic<unsigned> accepted=0;
            for(int i=0;i<16;++i)threads.emplace_back([&]{if(store.Publish(c,next))++accepted;});
            for(auto& thread:threads)thread.join();Require(accepted==1,"Concurrent publishers overwrote first capture");
        } else if(test=="repaired-all-rejected" || test=="repaired-incomplete"){
            for(std::uint64_t serial=1;serial<=3;++serial){auto sample=Clean(serial);
                sample.counters.invalid=sample.counters.invalidTargetMotion=2;MarkRepaired(sample);
                if(test=="repaired-all-rejected")sample.counters.rejected=100;
                else sample.recovery.repairedOnly=1;
                Publish(gate,sample);}
            const auto d=gate.Evaluate(Frame(3));
            const auto reason=test=="repaired-all-rejected"?Safety::Reason::LowConfidence:Safety::Reason::InvalidMotion;
            Require(d.continuityReset&&!d.eligible&&d.reason==reason,"Incomplete or rejected repairs retained history");
        } else if(test=="repaired-continuity"){
            for(std::uint64_t serial=1;serial<=3;++serial){auto sample=Clean(serial);
                sample.counters.invalid=sample.counters.invalidTargetMotion=1;MarkRepaired(sample);Publish(gate,sample);}
            const auto d=gate.Evaluate(Frame(3));
            Require(!d.continuityReset,"Fully repaired target-only defects still reset FG history");
            Require(d.eligible&&d.reason==Safety::Reason::Ready,"Complete validated repair never reached normal quality admission");
            Require(d.counters.invalid==1&&d.counters.invalidTargetMotion==1&&d.recovery.repairedOnly==1,
                    "Admission erased original target-invalid diagnostics");
        } else if(test=="unknown"){
            const auto d=gate.Evaluate(Frame(1));
            Require(!d.eligible&&d.resetHistory&&d.reason==Safety::Reason::Unknown,
                    "An unmeasured frame became eligible");
        } else if(test=="source-required"){
            Ready(gate);
            auto frame=Frame(2);frame.source.identity=0;
            Require(!gate.Evaluate(frame).eligible,"Unknown source identity was accepted");
            frame=Frame(2);frame.source.generation=0;
            Require(!gate.Evaluate(frame).eligible,"Unknown source generation was accepted");
            frame=Frame(2);frame.epoch=0;
            Require(!gate.Evaluate(frame).eligible,"Unknown history epoch was accepted");
            frame=Frame(2);frame.width=0;
            Require(!gate.Evaluate(frame).eligible,"Empty dimensions were accepted");
        } else if(test=="fence-incomplete"){
            Require(!gate.Publish(Clean(1),{17,4},{17,3}),"Incomplete GPU work was published");
            Require(!gate.Evaluate(Frame(1)).eligible,"An incomplete readback made MFG eligible");
        } else if(test=="fence-wrong"){
            Require(!gate.Publish(Clean(1),{17,1},{18,1}),"A different fence proved this readback");
            Require(!gate.Publish(Clean(1),{0,1},{0,1}),"A null fence proved this readback");
            Require(!gate.Publish(Clean(1),{17,0},{17,1}),"An unsignaled target proved this readback");
            Require(!gate.Publish(Clean(1),{17,2},{17,2}),"A different submission serial proved this sample");
        } else if(test=="device-removed"){
            Require(!gate.Publish(Clean(1),{17,1},{17,std::numeric_limits<std::uint64_t>::max()}),
                    "The removed-device fence sentinel was treated as completion");
        } else if(test=="recovery"){
            Require(Publish(gate,Clean(1)),"Completed sample was lost");
            auto d=gate.Evaluate(Frame(1));
            Require(!d.eligible&&d.reason==Safety::Reason::Recovering,"One clean sample resumed MFG");
            Require(!Publish(gate,Clean(1)),"A duplicate was accepted as another observation");
            Require(!gate.Evaluate(Frame(1)).eligible,"Repeated polling advanced recovery");
            Require(Publish(gate,Clean(2)),"Second clean sample was lost");d=gate.Evaluate(Frame(2));
            Require(d.eligible&&d.resetHistory&&d.currentFrame&&d.ageFrames==0,"Recovery lost its reset/current-frame evidence");
            Publish(gate,Clean(3));d=gate.Evaluate(Frame(3));
            Require(d.eligible&&!d.resetHistory,"Uninterrupted clean samples kept resetting history");
        } else if(test=="invalid-motion"){
            Ready(gate);auto sample=Clean(3);sample.counters.invalid=1;Publish(gate,sample);
            auto d=gate.Evaluate(Frame(3));
            Require(!d.eligible&&d.reason==Safety::Reason::InvalidMotion,"Sanitized invalid vectors were trusted");
            Publish(gate,Clean(4));Require(!gate.Evaluate(Frame(4)).eligible,"Invalid motion did not clear recovery");
            Publish(gate,Clean(5));Require(gate.Evaluate(Frame(5)).resetHistory,"Recovery did not request history reset");
        } else if(test=="scene-cut"){
            Ready(gate);auto sample=Clean(3);sample.sceneCut=true;Publish(gate,sample);
            Require(gate.Evaluate(Frame(3)).reason==Safety::Reason::SceneCut,"Current scene cut was ignored");
            Publish(gate,Clean(4));Require(!gate.Evaluate(Frame(4)).eligible,"A cut resumed before clean recovery");
            Publish(gate,Clean(5));Require(gate.Evaluate(Frame(5)).eligible,"A cut permanently disabled MFG");
        } else if(test=="warmup"){
            auto sample=Clean(1);sample.flowValid=false;sample.counters={};Publish(gate,sample);
            auto d=gate.Evaluate(Frame(1));
            Require(!d.eligible&&d.reason==Safety::Reason::WarmingUp,"Warmup masqueraded as a measured zero-motion frame");
            Publish(gate,Clean(2));Require(!gate.Evaluate(Frame(2)).eligible,"Warmup counted toward recovery");
        } else if(test=="statistics-invalid"){
            auto sample=Clean(1);sample.counters.pixels=99;Publish(gate,sample);
            Require(gate.Evaluate(Frame(1)).reason==Safety::Reason::InvalidStatistics,"Partial readback was accepted");
            sample=Clean(2);sample.counters.unreliable=10;sample.counters.weakEvidence=5;sample.counters.rejected=10;
            Publish(gate,sample);Require(!gate.Evaluate(Frame(2)).eligible,"Impossible counter subset was accepted");
        } else if(test=="flat-stable"){
            for(std::uint64_t serial=1;serial<=2;++serial){auto sample=Clean(serial);
                sample.counters.lowStructure=sample.counters.weakEvidence=100;Publish(gate,sample);}
            Require(gate.Evaluate(Frame(2)).eligible,"Flat but temporally trusted content was rejected");
        } else if(test=="weak-rejected"){
            Ready(gate);auto sample=Clean(3);
            sample.counters.weakEvidence=sample.counters.rejected=sample.counters.unreliable=20;Publish(gate,sample);
            Require(gate.Evaluate(Frame(3)).reason==Safety::Reason::LowConfidence,
                    "Widespread weak vectors on rejected history were accepted");
        } else if(test=="all-rejected"){
            Ready(gate);auto sample=Clean(3);sample.counters.rejected=100;Publish(gate,sample);
            Require(!gate.Evaluate(Frame(3)).eligible,"A fully changed picture passed on high vector confidence alone");
        } else if(test=="delayed"){
            Ready(gate);const auto d=gate.Evaluate(Frame(3));
            Require(d.eligible&&!d.currentFrame&&d.sampleSerial==2&&d.ageFrames==1,
                    "Previous completed evidence was mislabeled as current");
        } else if(test=="stale"){
            Ready(gate);const auto d=gate.Evaluate(Frame(4));
            Require(!d.eligible&&d.reason==Safety::Reason::Stale&&d.ageFrames==2,
                    "Stale evidence kept MFG enabled");
        } else if(test=="future"){
            Ready(gate);const auto d=gate.Evaluate(Frame(1));
            Require(!d.eligible&&d.reason==Safety::Reason::FutureSample,"A later frame proved an earlier input");
        } else if(test=="source-change"){
            Ready(gate);auto frame=Frame(3);frame.source.identity++;
            Require(gate.Evaluate(frame).reason==Safety::Reason::SourceChanged,"Another source reused confidence");
            frame=Frame(3);frame.source.generation++;
            Require(!gate.Evaluate(frame).eligible,"A recreated swapchain reused confidence");
            frame=Frame(3);frame.epoch++;
            Require(!gate.Evaluate(frame).eligible,"A changed history epoch reused confidence");
            frame=Frame(3);frame.width++;
            Require(!gate.Evaluate(frame).eligible,"A resized input reused confidence");
            auto sample=Clean(3);sample.frame.source.identity++;Publish(gate,sample);
            Require(!gate.Evaluate(sample.frame).eligible,"A new source skipped clean recovery");
        } else if(test=="gap"){
            Ready(gate);Publish(gate,Clean(5));
            Require(!gate.Evaluate(Frame(5)).eligible,"A gap in completed samples kept clean continuity");
        } else if(test=="out-of-order"){
            Ready(gate);Require(!Publish(gate,Clean(1)),"An older measurement replaced the latest one");
            const auto d=gate.Evaluate(Frame(2));Require(d.eligible&&d.sampleSerial==2,"A late result erased the current sample");
        } else if(test=="fence-change"){
            Ready(gate);Publish(gate,Clean(3),18);
            Require(!gate.Evaluate(Frame(3)).eligible,"A new fence owner inherited clean recovery");
        } else if(test=="current-invalid"){
            Ready(gate);const auto d=gate.Evaluate(Frame(3),false);
            Require(!d.eligible&&d.reason==Safety::Reason::WarmingUp,"Old completed data overruled failed current flow");
        } else if(test=="reset"){
            Ready(gate);gate.Reset();Require(!gate.Evaluate(Frame(3)).eligible,"A reset retained old permission");
        } else throw std::runtime_error("Unknown case");
        std::cout<<test<<": "<<checks<<" checks passed (CPU policy; no GPU)\n";return 0;
    } catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
