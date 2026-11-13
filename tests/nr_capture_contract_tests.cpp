#include "../OptiScaler/dlssnr/capture/NrCaptureRead.h"
#include <cassert>
#include <cstring>
#include <sstream>
#include <iostream>
using namespace Lemmylevni::NrCapture;
int failures=0;
void Check(bool ok,const char* name){if(!ok){std::cerr<<"FAIL: "<<name<<"\n";++failures;}}
void ReplayFastPreferences(){
 MochizukiNrInfo captured{},played{};
 captured.struct_size=616;played.struct_size=728;
 captured.fast_settings_key=41;played.fast_settings_key=41;
 Check(std::string_view(ReplayFastSettings(captured,played))=="eşleşiyor","same requested Fast settings key");
 played.fast_settings_key=42;
 Check(std::string_view(ReplayFastSettings(captured,played))=="farklı","different requested Fast settings key");
 played.fast_settings_key=0;
 Check(std::string_view(ReplayFastSettings(captured,played))=="bilinmiyor","missing Fast settings key");
 played.struct_size=352;played.fast_settings_key=41;
 Check(std::string_view(ReplayFastSettings(captured,played))=="bilinmiyor","unpublished layout has no trustworthy key");
}
void TelemetryLayouts(){
 for(unsigned size:{616u,624u,728u,840u,856u}){
  DiskHeader d{};Initialise(d);d.frameInfoBytes=sizeof(LmxxfNrFrameInfo);d.controlsBytes=sizeof(MochizukiNrControls);d.infoBytes=size;
  d.texture[0]={1,1,28,4,4};d.texture[3]=d.texture[0];
  Check(ValidHeader(d,0),"known header layout");
  Check(FrameBytes(d)==160+152+524+size+8,"declared file length");
  MochizukiNrInfo original{};original.struct_size=size;original.model_generation=7;original.model_settings_generation=11;
  original.fast_frame_id=42;original.fast_real_passes=1;original.model_identity_flags=MOCHIZUKI_NR_MODEL_BASE_PINNED;
  std::memset(original.model_sha256,'a',64);original.prepared_colour_flags=1;original.timing_completed_serial=81;
  original.interleaved_state=MOCHIZUKI_NR_IL_SUBMITTED;original.interleaved_requested_passes=3;original.interleaved_preset=2;original.interleaved_flags=MOCHIZUKI_NR_IL_ACTIVE|MOCHIZUKI_NR_IL_MOTION;
  original.completion_flags=MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED;original.completed_serial=93;original.completed_session=5;original.completed_job=8;
  MochizukiNrInfo captured;std::memset(&captured,0xcd,sizeof captured);
  Check(CaptureInfo(d,captured,original)&&d.infoBytes==size,"writer retains old runtime declared bytes");
  Check(captured.timing_completed_serial==(size>=728?81u:0u),"writer zeros missing timing tail");
  Check(captured.completed_serial==(size>=840?93u:0u)&&captured.completion_flags==(size>=840?MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED:0u),"writer zeros old completion tail or retains full new layout");
  std::string wire(reinterpret_cast<char*>(&captured),d.infoBytes);
  std::istringstream in(wire+"pixels");MochizukiNrInfo parsed;std::memset(&parsed,0xcd,sizeof(parsed));
  Check(ReadInfoBlock(in,size,parsed),"known telemetry body");
  Check(in.peek()=='p',"read declared bytes only");
  Check(parsed.model_settings_generation==11&&parsed.model_generation==7,"complete existing prefix retained");
  Check(parsed.prepared_colour_flags==(size>=624?1u:0u)&&parsed.reserved_colour==0,"optional tail cleared or preserved");
  Check(parsed.timing_completed_serial==(size>=728?81u:0u),"timing tail cleared for old capture");
  Check(parsed.completed_serial==(size>=840?93u:0u)&&parsed.completed_session==(size>=840?5u:0u)&&parsed.completed_job==(size>=840?8u:0u),"completed identity survives full capture only");
  Check(parsed.interleaved_state==(size==856?uint32_t(MOCHIZUKI_NR_IL_SUBMITTED):0u)&&parsed.interleaved_requested_passes==(size==856?3u:0u),"new Interleaved tail retained, historical layouts zero it");
  Check(ValidReplayInfo(original),"known runtime response size");
  Evidence evidence;Check(evidence.Observe(42,parsed.fast_frame_id,parsed.fast_real_passes>0,(parsed.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED)!=0,parsed.model_sha256,parsed.model_generation),"old/new identity evidence");
  std::istringstream truncated(wire.substr(0,size-1));Check(!ReadInfoBlock(truncated,size,parsed),"truncated info rejected");
  original.struct_size=size==616?624:616;std::istringstream mismatch(std::string(reinterpret_cast<char*>(&original),size));
  Check(!ReadInfoBlock(mismatch,size,parsed),"header/body size mismatch rejected");
  d.infoBytes=size==616?624:616;Check(FrameBytes(d)!=160+152+524+size+8,"file/header size mismatch rejected");
 }
 for(unsigned size:{0u,352u,392u,608u,615u,617u,620u,623u,625u,632u,736u,800u,839u,841u,0xffffffffu}){
  DiskHeader d{};Initialise(d);d.frameInfoBytes=152;d.controlsBytes=524;d.infoBytes=size;d.texture[0]={1,1,28,4,4};d.texture[3]=d.texture[0];
  Check(!ValidHeader(d,0),"unknown/insufficient header rejected");
  MochizukiNrInfo info{};info.struct_size=size;MochizukiNrInfo untouched{};untouched.timing_completed_serial=123;
  Check(!CaptureInfo(d,untouched,info)&&untouched.timing_completed_serial==123,"writer refuses unknown layout without mutation");
  Check(!ValidReplayInfo(info),"unknown/insufficient runtime response rejected");
  std::istringstream in(std::string(624,'x'));Check(!ReadInfoBlock(in,size,info),"unknown/insufficient block rejected");
 }
}
int main(){
 TelemetryLayouts();ReplayFastPreferences();
 assert(sizeof(DiskHeader)==160);
 Budget b;assert(b.Take(256*MiB));assert(b.Take(256*MiB));assert(!b.Take(1));assert(!b.Take(UINT64_MAX));
 TextureHeader t{1920,1080,28,7680,8294400};assert(ValidTexture(t));
 t.bytes++;assert(!ValidTexture(t));t={1,1,999,4,4};assert(!ValidTexture(t));
 t={0,0,0,0,0};assert(ValidTexture(t));t.width=1;assert(!ValidTexture(t));
 Evidence e;assert(!e.Observe(1,1,true,false,"abc",0));
 const char* h="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";
 assert(e.Observe(1,1,true,true,h,1));assert(!e.Observe(2,3,true,true,h,1));
 assert(!e.Observe(2,2,true,true,"abc",1));assert(!e.Observe(2,2,true,false,h,1));
 assert(!e.Observe(2,2,false,true,h,1));assert(!e.Observe(2,2,true,true,h,2));
 assert(e.Observe(2,2,true,true,h,1));assert(!Completed(UINT64_MAX,2));assert(!Completed(1,2));assert(Completed(2,2));
 DiskHeader d{};Initialise(d);d.frameInfoBytes=sizeof(LmxxfNrFrameInfo);d.controlsBytes=sizeof(MochizukiNrControls);d.infoBytes=sizeof(MochizukiNrInfo);
 d.texture[0]={1,1,28,4,4};d.texture[3]=d.texture[0];assert(ValidHeader(d,0));
 d.index=1;assert(!ValidHeader(d,0));d.index=0;d.frameInfoBytes++;assert(!ValidHeader(d,0));
 return failures?1:0;
}
