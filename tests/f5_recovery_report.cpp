#include <diagnostics/DiagnosticReport.h>
#include <iostream>
#include <stdexcept>
#include <cstring>
using namespace Lemmylevni;
using namespace AmdPresentExperimental::LegacyGuideSafety;
static unsigned checks=0;
static void check(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
static std::uint32_t bits(float value){std::uint32_t result;std::memcpy(&result,&value,4);return result;}
static FirstInvalidCapture evidence(std::uint64_t epoch)
{
    FirstInvalidCapture c;c.available=true;c.sessionEpoch=epoch;
    c.frame={{1,2},3,10,8,8};c.originalCounters.pixels=64;
    c.originalCounters.invalid=c.originalCounters.invalidTargetMotion=c.recovery.repairedOnly=1;
    c.producerMotion=11;c.guideInput=12;c.rawMotion=13;c.fullDepth=14;c.proxyDepth=15;c.trustMask=16;c.fence=17;
    c.submittedValue=10;c.completedValue=11;c.capturedTick=1234;
    auto& h=c.gpu.header;h[State]=2;h[Schema]=1;h[ReasonMask]=XNaN;
    h[ModeFlags]=InputsVerified|HasDepth|SurfaceApplied|UncoverApplied;
    h[PixelX]=3;h[PixelY]=4;h[OriginalX]=0x7fc00001;h[OriginalY]=bits(-1);
    h[OriginalZ]=bits(.75f);h[OriginalW]=bits(.875f);
    h[FullDepthBits]=bits(.5f);h[ConvertedHereBits]=bits(2);
    h[ExpectedFullW]=h[ExpectedFullH]=h[ObservedSourceW]=h[ObservedSourceH]=8;
    h[ExpectedFlowW]=h[ExpectedFlowH]=h[ObservedInputW]=h[ObservedInputH]=h[ObservedRawW]=h[ObservedRawH]=4;
    h[ObservedDepthW]=h[ObservedDepthH]=8;h[ObservedProxyW]=h[ObservedProxyH]=4;
    h[MappedRawMotionXBits]=bits(2);h[MappedRawMotionYBits]=bits(-1);h[CandidateXBits]=bits(2);h[CandidateYBits]=bits(-1);h[RepairFlags]=RepairSuccess;
    const float weights[]={.1875f,.0625f,.5625f,.1875f};
    for(unsigned i=0;i<4;++i){auto& d=c.gpu.donors[i];d.x=1+(i&1);d.y=1+(i>>1);
        d.guideInputBits[0]=bits(2);d.guideInputBits[1]=bits(-1);d.guideInputBits[2]=bits(.75f);d.guideInputBits[3]=bits(.875f);
        std::memcpy(d.rawFlowBits,d.guideInputBits,sizeof(d.rawFlowBits));d.proxyDepthBits=bits(2);d.bilinearWeightBits=bits(weights[i]);}
    return c;
}
int main(){try{
    Telemetry::FrameDrop::Session session;
    session.invalidMotion=1;
    const auto result=Diagnostics::GameTestJson(session);
    check(result.contains("f5_onarimi"),"game report lacks original/repaired/unrepaired evidence");
    check(result["f5_onarimi"]["olcum_var"]==false,"missing counters not measured zero");
    check(result["gozlenen_sorun"]==true&&!result["temiz_ornek"].get<bool>(),"original invalid motion remains an observed issue");
    const auto empty=Diagnostics::F5CaptureJson({},true);
    check(empty["kayit_var"]==false&&empty["oyun_testi_oturumu_eslesiyor"]==false,"no capture is never proof or matched evidence");
    const auto capture=evidence(2);check(ValidCapture(capture),"complete fenced fixture accepted");
    const auto json=Diagnostics::F5CaptureJson(capture,true);
    check(json["kayit_var"]==true&&json["oyun_testi_oturumu_eslesiyor"]==true,"proven historical capture included");
    check(json["ozgun_hedef"][0]["fp32_bits"]=="0x7fc00001"&&json["ozgun_hedef"][0]["deger"].is_null(),"NaN bits preserved without invalid JSON number");
    check(Diagnostics::F5BitsValue(0xff800000)["deger"].is_null(),"infinity uses null");
    check(Diagnostics::F5BitsValue(bits(-1))["deger"]==-1,"finite signed value preserved");
    check(json["eslenen_ham_hareket"][0]["deger"]==2&&json["eslenen_ham_hareket"][1]["deger"]==-1,
        "mapped raw motion decoded from FP32 bits");
    check(json["eslenen_ham_koordinat"]==nlohmann::ordered_json({1,2}),"mapped raw coordinates derived from pixel and expected dimensions");
    check(json["dort_ornek"].size()==4&&json["ham_baslik_sozcukleri"].size()==32,"all donor/header words included");
    check(json["dort_ornek"][0]["gercek_girdi"][0]["deger"]==2&&json["kare"]["gonderim_serisi"]==10,"actual donor and historical identity retained");
    check(nlohmann::ordered_json::parse(json.dump())==json,"capture is strict roundtrip JSON");
    auto incomplete=capture;incomplete.gpu.header[State]=1;
    check(Diagnostics::F5CaptureJson(incomplete,true)["kayit_var"]==false,"partial GPU packet rejected");
    check(Diagnostics::F5CaptureText(capture,false).find("eşleşmesi doğrulanmadı")!=std::string::npos,"foreign capture never labeled game-test evidence");
    Diagnostics::ReportData data;data.firstInvalidGuide=capture;data.firstInvalidGuideSessionMatched=true;
    check(Diagnostics::BuildSummary(data)["f5_ilk_gecersiz_hedef"]==json,"CPU snapshot reaches Rapor.json");
    using namespace Telemetry::FrameDrop;
    Recorder recorder;recorder.StartSession(0);
    Frame f;f.owner=1;f.source=2;f.generation=3;f.provider=Provider::XeFG;f.fgRequested=f.f5=true;
    f.guideReason=5;f.guideRecoveryKnown=true;f.guideEpoch=3;f.guideSampleSerial=10;f.guideCounterPixels=64;
    f.guideInvalidPixels=f.guideTargetInvalidPixels=f.guideRepairedPixels=3;f.sequence=1;f.atMs=0;f.cpuTotalMs=1;
    f.guideStage=Telemetry::GuideStage::MissingTextures;f.preparedMotion=false;f.preparedDepth=true;f.guideSubmitSerial=10;
    recorder.Observe(f);
    f.guideStage=Telemetry::GuideStage::Signal;
    f.sequence=2;f.atMs=10;f.guideSampleSerial=11;f.historyReset=true;f.guideInvalidPixels=f.guideTargetInvalidPixels=4;f.guideRepairFailedPixels=1;recorder.Observe(f);
    f.guideStage=Telemetry::GuideStage::OwnershipHandoff;
    f.sequence=3;f.atMs=20;f.guideSampleSerial=12;f.guideInvalidPixels=f.guideTargetInvalidPixels=f.guideRepairedPixels=2;f.guideRepairFailedPixels=0;recorder.Observe(f);
    f.sequence=4;f.atMs=30;f.guideRepairedPixels=3;recorder.Observe(f);
    const auto sameConditionTail=recorder.Read(31);
    f.sequence=5;f.atMs=40;f.f5=false;recorder.Observe(f);
    const auto snap=recorder.FinishSessionAndRead(41);const auto& s=snap.session;
    check(s.guideRecoveryObservations==3&&s.guideRecoveryUnknown==1,"only coherent measured F5 counters count");
    check(s.guideOriginalInvalidPixels==9&&s.guideRepairedPixels==8&&s.guideUnrepairedPixels==1&&s.guideRepairFailedPixels==1,"original repaired and residual observations separated");
    check(s.guideFullyRepairedFrames==2&&s.guideFullyRepairedAndReset==1,"repair and reset correlation stays same observation");
    const auto observed=Diagnostics::GameTestJson(s);
    check(observed["f5_onarimi"]["kalan_gecersiz_piksel_gozlemi"]==1&&observed["gozlenen_sorun"]==true,"residual invalidity never reported clean");
    check(Diagnostics::GameTestText(observed).find("onarılan 8, kalan geçersiz 1")!=std::string::npos,"SONUC text exposes meaningful outcome");
    const auto tail=Diagnostics::FrameDropJson(sameConditionTail)["son_kareler"];
    check(tail[0]["kilavuz_asamasi"]=="MissingTextures" && tail[0]["hareket_hazir"]==false &&
          tail[0]["derinlik_hazir"]==true && tail[0]["kilavuz_gonderim_serisi"]==10 &&
          tail[0]["kaynak"]==2 && tail[0]["nesil"]==3 && tail[0]["girdi_sirasi"]==1,
          "attempt stage, partial resources and source frame must round-trip together");
    check(tail[1]["kilavuz_asamasi"]=="Signal" && tail[2]["kilavuz_asamasi"]=="OwnershipHandoff",
          "a rejected ownership handoff must retain a distinct stage from a failed queue signal");
    check(tail[0]["f5_onarim_sayaclari"]["ornek_serisi"]==10,"per-frame evidence retains sample serial");
    check(tail[3]["f5_onarim_sayaclari"].is_null(),"malformed count is unknown in JSON");
    recorder.StartSession(100);check(recorder.ReadSummary(100).session.guideRepairedPixels==0,"new test clears repair totals");
    FirstInvalidStore archive;const auto epoch=archive.BeginSession();auto first=evidence(epoch);
    check(archive.Publish(first,epoch),"publish completed capture");data.firstInvalidGuide=archive.Read();archive.BeginSession();
    check(Diagnostics::BuildSummary(data)["f5_ilk_gecersiz_hedef"]["kare"]["gonderim_serisi"]==10,"frozen report independent of next capture session");
    std::cout<<"PASS F5 recovery report: "<<checks<<" assertions\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<"\n";return 1;}}
