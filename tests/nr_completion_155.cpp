#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompletion.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h"
#include "../OptiScaler/diagnostics/NrCompletionLedger.h"
#include "../OptiScaler/dlssnr/capture/NrCaptureFormat.h"
#include <cassert>
#include <cstring>
#include <iostream>
int main(){
    using namespace MochizukiCompletion;
    Telemetry<3> telemetry;
    Identity a{1,2,3,4,5,6}; // session/job/frame/model/settings/submit serial
    telemetry.Prepared(a,HostFrame|FrameGap,true);
    MochizukiNrInfo info{};info.struct_size=sizeof info;telemetry.CopyTo(info,false);
    assert((info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_PREPARED)!=0);
    assert(!(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED));
    assert(info.prepared_reset_mask==(HostFrame|FrameGap));
    // No successful submit means no completion, regardless of time or fence signal.
    assert(!telemetry.Complete(0,true,100));
    telemetry.Submitted(0,a,HostFrame,true);
    assert(!telemetry.Complete(0,false,100)); // timeout/failure has no authority
    telemetry.CopyTo(info,false);assert(!(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED));
    assert(telemetry.Complete(0,true,101)); // real existing successful fence wait, no query dependency
    telemetry.CopyTo(info,false);
    assert(info.completed_frame==3 && info.completed_job==2 && info.completed_serial==6);
    assert(info.completed_observed_tick==101 && info.completed_reset_mask==HostFrame);
    assert(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED);
    assert(!telemetry.Complete(0,true,102)); // cannot count the same fence twice
    // Slots may retire out of order; an earlier serial cannot roll latest backwards.
    auto old=a;old.serial=4;old.frame=1;
    telemetry.Submitted(1,old,0,true);assert(!telemetry.Complete(1,true,103));
    telemetry.CopyTo(info,false);assert(info.completed_serial==6);
    auto b=a;b.serial=7;b.frame=4;b.job=3;
    telemetry.Submitted(2,b,NoMotion,false);telemetry.Cancel(2);
    assert(!telemetry.Complete(2,true,104));
    telemetry.CopyTo(info,true);assert(!(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED));
    Telemetry<1> disabled;
    disabled.Submitted(0,b,NoMotion,false);assert(disabled.Complete(0,true,105));
    MochizukiNrInfo disabledInfo{};disabled.CopyTo(disabledInfo,false);
    assert(disabledInfo.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED);
    assert(!(disabledInfo.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_MODEL_APPLIED));
    PendingReset pending(Startup);
    pending.Request(Extent);pending.Request(HostCall);
    assert(pending.Take()==(Startup|Extent|HostCall));assert(pending.Take()==0);
    pending.Request(NoMotion|HostFrame);assert(pending.Take()==(NoMotion|HostFrame));
    // The original prefix and short callers stay untouched; only whole appended fields fit.
    static_assert(offsetof(MochizukiNrInfo,completion_flags)==728);
    static_assert(offsetof(MochizukiNrInfo,interleaved_state)==MOCHIZUKI_NR_INFO_COMPLETION_BYTES && sizeof(MochizukiNrInfo)==MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES);
    for(size_t size=0;size<=sizeof info;++size){
        const auto n=MochizukiInfo::Bytes(size);assert(n<=size);
        if(size>=728)assert(n>=728);
        unsigned char buffer[sizeof info+16];std::memset(buffer,0xA5,sizeof buffer);
        std::memcpy(buffer,&info,n);
        for(size_t i=n;i<sizeof buffer;++i)assert(buffer[i]==0xA5);
    }
    assert(MochizukiInfo::Bytes(728)==728 && MochizukiInfo::Bytes(735)==732);
    assert(Lemmylevni::NrCapture::SupportedInfoBytes(616));
    assert(Lemmylevni::NrCapture::SupportedInfoBytes(624));
    assert(Lemmylevni::NrCapture::SupportedInfoBytes(728));
    assert(Lemmylevni::NrCapture::SupportedInfoBytes(840));
    assert(!Lemmylevni::NrCapture::SupportedInfoBytes(836));
    Lemmylevni::NrCapture::DiskHeader capture{};MochizukiNrInfo stored{};
    info.struct_size=728;assert(Lemmylevni::NrCapture::CaptureInfo(capture,stored,info));
    assert(capture.infoBytes==728 && !stored.completion_flags);
    info.struct_size=sizeof info;assert(Lemmylevni::NrCapture::CaptureInfo(capture,stored,info));
    assert(capture.infoBytes==856 && stored.completed_serial==6);
    using namespace Lemmylevni::NrDiagnostics;
    assert(RuntimeResetNames(0)=="none");
    assert(RuntimeResetNames(HostCall|FrameGap)=="host_api|frame_gap");
    assert(RuntimeResetNames(1u<<20)=="unknown_bits");
    CompletionLedger<2> ledger;
    Event e;e.frame=40;e.stream=100;e.reset=Source;
    telemetry.CopyTo(info,false);
    ledger.Remember(info,40,1000,e); // prepared identity a -> local capture40/serial1000
    auto completed=ledger.Observe(info,1003,50);
    assert(completed && completed->frame==40 && completed->ageFrames==3);
    assert(completed->gpuCompleted && completed->observedFrame==50);
    assert(completed->completedModelApplied==true);
    auto formatted=Format(*completed);
    assert(formatted.find("displayed=unknown")!=std::string::npos);
    assert(formatted.find("completed_result_age_frames=3")!=std::string::npos);
    assert(formatted.find("runtime_reset_reasons=host_frame")!=std::string::npos);
    assert(!ledger.Observe(info,1004,51)); // same completion is one event
    // Unknown/old ABI, missing mapping, evicted mapping, another session remain unknown.
    info.struct_size=728;assert(!ledger.Observe(info,1004,51));
    info.struct_size=sizeof info;telemetry.CopyTo(info,false);info.completed_serial=7;info.completed_frame=999;
    auto missing=ledger.Observe(info,1004,51);assert(missing && !missing->ageFrames && missing->frame==0);
    info.completed_serial=8;info.completed_session=99;
    auto foreign=ledger.Observe(info,1004,51);assert(foreign && !foreign->ageFrames);
    // A mapping evicted by two newer captures cannot be guessed from frame differences.
    CompletionLedger<2> evicted;
    info.struct_size=sizeof info;telemetry.CopyTo(info,false);
    evicted.Remember(info,40,1000,e);
    auto newer=info;newer.prepared_job=10;newer.prepared_frame=10;evicted.Remember(newer,41,1001,e);
    newer.prepared_job=11;newer.prepared_frame=11;evicted.Remember(newer,42,1002,e);
    auto unknown=evicted.Observe(info,1003,50);assert(unknown && !unknown->ageFrames && !unknown->frame);
    assert(Format(*unknown).find("frame=unknown")!=std::string::npos);
    std::cout<<"PASS real fence-only completion, exact reset masks, append-only ABI and bounded local-frame correlation\n";
}
