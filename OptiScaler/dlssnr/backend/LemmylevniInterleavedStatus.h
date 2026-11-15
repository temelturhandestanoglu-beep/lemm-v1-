#pragma once
#include "mochizuki_runtime/MochizukiNrControls.h"
#include <cstddef>
#include <cstdint>

namespace DlssNr::LemmylevniInterleavedStatus {
enum class Kind {Off,NrDisabled,ModelDisabled,Waiting,LegacyRuntime,SettingsPending,Unavailable,Submitted};
struct View {Kind kind;uint32_t realPasses=0;bool motion=false,depth=false,reset=false;};
inline View Evaluate(int requested,int preset,const MochizukiNrInfo* info,bool nrEnabled,bool applied,uint64_t now) {
    if(requested<2)return {Kind::Off};
    if(!nrEnabled)return {Kind::NrDisabled};
    if(!applied)return {Kind::ModelDisabled};
    if(!info)return {Kind::Waiting};
    if(info->failed)return {Kind::Unavailable};
    if(info->struct_size<offsetof(MochizukiNrInfo,interleaved_flags)+sizeof(info->interleaved_flags))return {Kind::LegacyRuntime};
    // The host can invalidate its cached snapshot before the runtime observes
    // another frame. Its Fast invalidation also covers the shared attempt.
    if(info->fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE && info->fast_reason!=MOCHIZUKI_NR_FAST_NONE)
        return {Kind::Unavailable};
    if(info->building || !info->fast_observed_tick || now<info->fast_observed_tick || now-info->fast_observed_tick>1500)
        return {Kind::Waiting};
    if(info->interleaved_requested_passes!=uint32_t(requested) || info->interleaved_preset!=uint32_t(preset==2?2:1))
        return {Kind::SettingsPending};
    View out{Kind::Waiting,info->fast_real_passes,
        bool(info->interleaved_flags&MOCHIZUKI_NR_IL_MOTION),bool(info->interleaved_flags&MOCHIZUKI_NR_IL_DEPTH),
        bool(info->interleaved_flags&MOCHIZUKI_NR_IL_RESET)};
    if(info->interleaved_state==MOCHIZUKI_NR_IL_SUBMITTED && (info->interleaved_flags&MOCHIZUKI_NR_IL_ACTIVE) &&
       out.motion && out.realPasses && info->fast_frame_id)out.kind=Kind::Submitted;
    else if(info->interleaved_state==MOCHIZUKI_NR_IL_UNAVAILABLE)out.kind=Kind::Unavailable;
    return out;
}
}
