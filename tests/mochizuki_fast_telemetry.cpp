// Latest-frame telemetry is independent of the settings request and of other sessions.
#include <cstdio>
#if __has_include("../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h") && __has_include("../OptiScaler/dlssnr/backend/LemmylevniFastStatus.h")
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniFastStatus.h"
#include <atomic>
#include <thread>

static int failures = 0;
static void check(bool ok, const char* name) {
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", name); failures += !ok;
}
int main() {
    using namespace DlssNr::MochizukiFast;
    using K = DlssNr::LemmylevniFastStatus::Kind;
    using DlssNr::LemmylevniFastStatus::Evaluate;
    Telemetry live, other;
    nr::lemmy_fast::Settings request; request.on=true;
    int runtime{};
    auto plan=nr::lemmy_fast::plan(request,3,&runtime,true);
    auto snapshot=[&] { MochizukiNrInfo info{};info.struct_size=sizeof info;live.CopyTo(info);return info; };
    auto first=live.Begin(100,7);live.Request(first,request);live.Prepared(first,plan,101);
    auto info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_WAITING && !info.fast_real_passes,
          "admitted preparation has no submitted passes");
    check(Evaluate(request,&info,true,true,101).kind==K::Waiting,
          "host does not display admission as execution");
    live.Submitted(first,plan,1,102,true);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE && info.fast_reason==MOCHIZUKI_NR_FAST_NOT_RECORDED,
          "queue submit without an actual Fast recording is unavailable");
    plan.note_recorded(true);
    live.Submitted(first,plan,1,103,false);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE && !info.fast_real_passes,
          "recording without successful queue submission is not active");
    live.Submitted(first,plan,1,104,true);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_SUBMITTED && info.fast_real_passes==1 && info.fast_requested_passes==3,
          "actual recorded and submitted Fast reports one real pass");
    check(Evaluate(request,&info,true,true,105).kind==K::Submitted,
          "host recognizes a matching fresh submitted frame");
    auto changed=request;changed.passes=3;
    check(Evaluate(changed,&info,true,true,105).kind==K::SettingsPending,
          "changed strength overrides previous submission immediately");
    changed=request;changed.on=false;
    check(Evaluate(changed,&info,true,true,105).kind==K::Off,"OFF overrides previous submission");
    changed=request;changed.passes=1;
    check(Evaluate(changed,&info,true,true,105).kind==K::Neutral,"neutral strength overrides previous submission");
    check(Evaluate(request,&info,false,true,105).kind==K::NrDisabled,"disabled NR cannot appear active");
    check(Evaluate(request,&info,true,false,105).kind==K::ModelDisabled,"no-effect model mode cannot appear active");
    check(Evaluate(request,&info,true,true,3000).kind==K::Waiting,"stale observation expires");
    check(Evaluate(request,&info,true,true,1).kind==K::Waiting,"future timestamp is not a fresh observation");
    auto old=info;old.struct_size=352;
    check(Evaluate(request,&old,true,true,105).kind==K::LegacyRuntime,"old ABI never supplies fabricated Fast status");
    old=info;old.failed=1;
    check(Evaluate(request,&old,true,true,105).kind==K::Unavailable,"failed session overrides its last submit");
    const auto next=live.Begin(106,8);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_WAITING && !info.fast_settings_key && !info.fast_real_passes,
          "new attempt clears prior submission before any validation can return");
    live.Submitted(first,plan,1,107,true);info=snapshot();
    check(info.fast_frame_id==8 && info.fast_state==MOCHIZUKI_NR_FAST_WAITING,
          "late submission from an older attempt cannot overwrite latest frame");
    live.Request(next,request);
    auto fallback=nr::lemmy_fast::plan(request,3,&runtime,false);live.Prepared(next,fallback,108);
    fallback.note_recorded(false);live.Submitted(next,fallback,3,109,true);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE && info.fast_real_passes==3,
          "fallback reports real stack submission without claiming Fast");
    live.Block(next,MOCHIZUKI_NR_FAST_CANCELLED,110);info=snapshot();
    check(info.fast_reason==MOCHIZUKI_NR_FAST_CANCELLED && !info.fast_real_passes,
          "cancel clears actual-pass and success evidence");
    live.Invalidate(MOCHIZUKI_NR_FAST_SESSION_FAILED,111);live.Submitted(next,plan,1,112,true);info=snapshot();
    check(info.fast_reason==MOCHIZUKI_NR_FAST_SESSION_FAILED && info.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE,
          "failed/reset session rejects late successful callbacks");
    MochizukiNrInfo separate{};other.CopyTo(separate);
    check(separate.fast_state==MOCHIZUKI_NR_FAST_UNKNOWN,"other sessions have no copied global status");
    const auto off=live.Begin(113,9);changed=request;changed.on=false;live.Request(off,changed);
    live.Prepared(off,nr::lemmy_fast::plan(changed,3,&runtime,true),114);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_DISABLED,"disabled request remains off during preparation");
    const auto neutral=live.Begin(115,10);changed=request;changed.method=nr::lemmy_fast::kEditStrength;changed.edit_strength=1;
    live.Request(neutral,changed);info=snapshot();
    check(info.fast_state==MOCHIZUKI_NR_FAST_NEUTRAL,"Edit Strength one is neutral independently of extrapolation");
    std::atomic<bool> done=false;std::atomic<unsigned> bad=0;
    std::thread writer([&] { for(unsigned i=0;i<2000;++i) {auto g=live.Begin(200+i,20+i);live.Request(g,request);live.Prepared(g,plan,200+i);live.Submitted(g,plan,1,200+i,true);}done=true; });
    while(!done) {info=snapshot();if(info.fast_state==MOCHIZUKI_NR_FAST_SUBMITTED &&
        (info.fast_real_passes!=1 || info.fast_requested_passes!=3 || info.fast_settings_key!=nr::lemmy_fast::settings_key(request)))++bad;}
    writer.join();check(!bad,"concurrent readers receive coherent frame/key/pass snapshots");
    return failures?1:0;
}
#else
int main() {std::puts("FAIL actual frame telemetry and host status policy are absent");return 1;}
#endif
