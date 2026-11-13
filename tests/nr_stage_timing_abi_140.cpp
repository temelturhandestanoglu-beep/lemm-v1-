#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h"
#include <cassert>
#include <iostream>
int main(){
 static_assert(sizeof(MochizukiNrControls)==524);
 static_assert(offsetof(MochizukiNrInfo,completion_flags)==728);
 static_assert(offsetof(MochizukiNrInfo,interleaved_state)==MOCHIZUKI_NR_INFO_COMPLETION_BYTES && sizeof(MochizukiNrInfo)==MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES);
 static_assert(offsetof(MochizukiNrInfo,prepared_colour_flags)==616);
 static_assert(offsetof(MochizukiNrInfo,timing_flags)==624);
 static_assert(offsetof(MochizukiNrInfo,timing_session)==664);
 static_assert(offsetof(MochizukiNrInfo,timing_completed_serial)==712);
 static_assert(offsetof(MochizukiNrInfo,timing_bridge_ms)==724);
 const size_t ends[]={624,628,632,636,640,644,648,652,656,660,664,672,680,688,696,704,708,712,720,724,728};
 for(unsigned i=0;i<sizeof ends/sizeof *ends;++i){
  assert(MochizukiInfo::Bytes(ends[i])==ends[i]);
  if(i)for(size_t n=ends[i-1];n<ends[i];++n)assert(MochizukiInfo::Bytes(n)==ends[i-1]);
 }
 assert(MochizukiInfo::Bytes(616)==616&&MochizukiInfo::Bytes(800)==800);
 MochizukiNrInfo info{};info.timing_completed_serial=123;info.timing_flags=3;
 DlssNr::MochizukiModel::Telemetry model;model.PrepareSettings({});model.CopyTo(info);
 assert(info.timing_completed_serial==123&&info.timing_flags==3); // identity owner cannot overwrite timing tail
 assert(MOCHIZUKI_NR_FEATURE_STAGE_TIMING==4&&MOCHIZUKI_NR_FEATURE_OBSERVED_WORK==2);
 std::cout<<"728-byte preserved timing prefix and append-only completion Info, all complete-field boundaries, telemetry ownership passed\n";
}
