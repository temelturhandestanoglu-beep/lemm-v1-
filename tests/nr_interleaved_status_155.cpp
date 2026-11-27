#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include <cstdio>
#include <cassert>
#ifdef MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES
#include "OptiScaler/dlssnr/backend/LemmylevniInterleavedStatus.h"
using DlssNr::MochizukiFast::Telemetry;
using namespace DlssNr::LemmylevniInterleavedStatus;
int main() {
    Telemetry t; nr::lemmy_fast::Settings fast;fast.on=false;int runtime=0;
    auto plan=nr::lemmy_fast::plan(fast,2,&runtime,true);
    MochizukiNrInfo info{};info.struct_size=sizeof info;
    auto copy=[&]{t.CopyTo(info);return Evaluate(3,2,&info,true,true,1001);};
    auto attempt=t.Begin(1000,7);t.Request(attempt,fast,3,2);t.Prepared(attempt,plan,1000);
    assert(copy().kind==Kind::Waiting);
    t.InterleavedRecorded(attempt,true,true,false,true);
    assert(copy().kind==Kind::Waiting); // recorded is not submitted
    t.Submitted(attempt,plan,3,1000,true);
    auto result=copy();assert(result.kind==Kind::Submitted && result.realPasses==3 && result.reset && result.motion && !result.depth);
    attempt=t.Begin(1000,8);t.Request(attempt,fast,3,2);t.Prepared(attempt,plan,1000);
    t.InterleavedRecorded(attempt,true,true,true,false);t.Submitted(attempt,plan,1,1000,true);
    result=copy();assert(result.kind==Kind::Submitted && result.realPasses==1 && !result.reset && result.depth);
    assert(Evaluate(0,2,&info,true,true,1001).kind==Kind::Off);
    assert(Evaluate(4,2,&info,true,true,1001).kind==Kind::SettingsPending);
    assert(Evaluate(3,1,&info,true,true,1001).kind==Kind::SettingsPending);
    assert(Evaluate(3,2,&info,true,true,2601).kind==Kind::Waiting);
    assert(Evaluate(3,2,&info,false,true,1001).kind==Kind::NrDisabled);
    assert(Evaluate(3,2,&info,true,false,1001).kind==Kind::ModelDisabled);
    auto preserved=info;info.fast_state=MOCHIZUKI_NR_FAST_UNAVAILABLE;info.fast_reason=MOCHIZUKI_NR_FAST_HOST_BYPASS;
    info.fast_real_passes=0;info.fast_settings_key=0;
    assert(Evaluate(3,2,&info,true,true,1001).kind==Kind::Unavailable);info=preserved;
    info.failed=1;assert(Evaluate(3,2,&info,true,true,1001).kind==Kind::Unavailable);info.failed=0;
    for(unsigned bytes:{616u,624u,728u,840u}){info.struct_size=bytes;assert(Evaluate(3,2,&info,true,true,1001).kind==Kind::LegacyRuntime);}info.struct_size=sizeof info;
    attempt=t.Begin(1000,9);t.Request(attempt,fast,3,2);t.InterleavedRecorded(attempt,false,false,false,false);t.Submitted(attempt,plan,1,1000,true);
    result=copy();assert(result.kind==Kind::Unavailable && !result.motion && result.realPasses==1);
    attempt=t.Begin(1000,10);t.Request(attempt,fast,3,2);t.InterleavedRecorded(attempt,true,true,true,false);t.Submitted(attempt,plan,1,1000,false);
    assert(copy().kind==Kind::Unavailable && !info.interleaved_flags && !info.fast_real_passes);
    auto old=attempt;attempt=t.Begin(1000,11);t.Request(attempt,fast,3,2);
    t.Block(attempt,MOCHIZUKI_NR_FAST_INVALID_INPUT,1000);
    t.InterleavedRecorded(old,true,true,true,false);t.Submitted(old,plan,1,1000,true);
    assert(copy().kind==Kind::Unavailable && info.fast_frame_id==11 && !info.interleaved_flags);
    t.Invalidate(MOCHIZUKI_NR_FAST_CANCELLED,1000);assert(copy().kind!=Kind::Submitted);
    attempt=t.Begin(1000,12);t.Request(attempt,fast,0,2);t.Submitted(attempt,plan,2,1000,true);
    assert(copy().kind==Kind::SettingsPending && info.interleaved_state==MOCHIZUKI_NR_IL_OFF);
    std::puts("PASS Interleaved observed mode, reset/ordinary work, missing guides, failures, stale and old ABI");
}
#else
int main(){std::puts("FAIL runtime cannot report requested versus submitted Interleaved work");return 1;}
#endif
