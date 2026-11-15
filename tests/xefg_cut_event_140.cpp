#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <cassert>
#include "OptiScaler/telemetry/FrameProvenance.h"
#include <iostream>
using namespace xefg;
static SourceFrame current(unsigned n){return {11,{22,33},44,n,n};}
static SceneCutEvidence cut(unsigned n){return {{22,33},44,n};}
int main(){
 SourceFrame last{};
 for(unsigned n=1;n<=11;++n){
  auto now=current(n); SceneCutEvidence event{};
  if(n==2 || n==6)event=cut(n);
  if(n==7)event=cut(6); // F5 duplicate consume
  if(n==8){event=cut(n);event.source.identity=99;}
  if(n==10)continue; // missing guide real-only entry
  const bool reset=ChooseXeFGReset(last,now,event);
  assert(reset==(n==2 || n==6 || n==11));
  now.cutSerial=reset && CurrentCut(now,event)?event.submitSerial:last.cutSerial;last=now;
 }
 for(unsigned mask:{1u,2u,4u,8u}) assert(CurrentFfxCut(mask)==(mask==1));
 for(unsigned mask:{1u,3u})assert(CurrentFfxCut(mask));
 for(bool adjacent:{false,true}){
  SourceFrame accepted{};unsigned pulses=0,n=0;
  const std::initializer_list<unsigned> consecutive{1,3}, separated{1,2,4,8};
  for(unsigned mask:(adjacent ? consecutive : separated)){
   auto now=current(++n);const auto event=CurrentFfxCut(mask)?cut(n):SceneCutEvidence{};
   pulses+=ChooseXeFGReset(accepted,now,event);
   now.cutSerial=CurrentCut(now,event)?event.submitSerial:accepted.cutSerial;accepted=now;
  }
  assert(pulses==(adjacent?2u:1u));
 }
 Lemmylevni::FrameProvenance::Recorder provenance;
 for(unsigned i=0;i<100;++i)provenance.Begin(99,98,97,i); // unrelated global source sequence

 CutContinuity state;
 auto begin=[&](unsigned serial,SceneCutEvidence event={}){
  auto now=current(serial);now.sourceSequence=state.Begin(11,7,now.source);
  FrameKey key{7,serial,serial%4,serial};return state.Prepare(key,now,event);
 };
 assert(!begin(1));assert(state.Acknowledge({7,1,1,1},11,7,true,0));
 assert(begin(2,cut(2)));assert(!state.Acknowledge({7,2,2,2},11,7,true,0x087a0001));
 assert(begin(3));assert(!state.Acknowledge({7,3,3,3},11,7,true,-1));
 assert(begin(4));assert(!state.Acknowledge({7,4,0,4},11,7,false,0));
 assert(!state.Acknowledge({7,4,0,4},99,7,true,0));
 assert(!state.Acknowledge({7,4,0,4},11,8,true,0));
 assert(state.Acknowledge({7,4,0,4},11,7,true,0));
 assert(!state.Acknowledge({7,4,0,4},11,7,true,0));
 assert(!begin(5));assert(state.Acknowledge({7,5,1,5},11,7,true,0));
 // NR off / no work: real source entry advances only our sequence, no SDK serial.
 state.Begin(11,7,{22,33});state.Begin(11,7,{22,33});
 assert(begin(6));assert(state.Acknowledge({7,6,2,6},11,7,true,0));
 // Global provenance, TEST and generated calls never enter this source counter.
 assert(!begin(7));assert(state.Acknowledge({7,7,3,7},11,7,true,0));
 state.Begin(11,8,{22,34});
 assert(!state.Acknowledge({7,7,3,7},11,8,true,0));
 auto next=current(8);next.source={22,34};next.sourceSequence=1;
 assert(state.Prepare({8,8,0,8},next,{}));
 assert(state.Acknowledge({8,8,0,8},11,8,true,0));
 std::cout<<"A-K reset B/F/K; 1/2/4/8 one, 1/3 two; exact S_OK acknowledgement PASS\n";
}
