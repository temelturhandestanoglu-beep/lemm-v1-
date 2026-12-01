#!/usr/bin/env python3
"""Execute the production wire, ACK/drop and provider policy at controlled OS boundaries.

This catches renewed partial-I/O budgets, blocking cancellation, stale identity
acceptance, release after an unanswered frame and live vendor teardown. It is
CPU/Win32-boundary simulation, not a Windows driver or game measurement.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def definition(text, marker):
    start = text.index(marker)
    end = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


WINDOWS = r'''
#pragma once
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <vector>
#include <algorithm>
using DWORD=uint32_t;using BOOL=int;using HANDLE=void*;using ULONGLONG=uint64_t;
constexpr BOOL TRUE=1,FALSE=0;
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
constexpr DWORD INFINITE=0xffffffffu,WAIT_OBJECT_0=0,WAIT_TIMEOUT=258,WAIT_FAILED=0xffffffffu;
constexpr DWORD ERROR_IO_PENDING=997,ERROR_IO_INCOMPLETE=996,ERROR_OPERATION_ABORTED=995;
constexpr DWORD ERROR_TIMEOUT=1460,ERROR_BROKEN_PIPE=109,ERROR_INVALID_DATA=13,ERROR_NOT_ENOUGH_MEMORY=8;
struct OVERLAPPED {uintptr_t Internal=0,InternalHigh=0;uint32_t Offset=0,OffsetHigh=0;HANDLE hEvent=nullptr;};
namespace Fake {
struct Event{bool closed=false;};
inline uint64_t now=1000,readyAt=0;inline DWORD error=0,chunk=1,activeCount=0,delay=80;
inline bool cancelling=false,never=false,lateCancel=false,blockingCancel=false,parkAfterRead=false;
inline void* pendingBuffer=nullptr;inline OVERLAPPED* pendingOverlap=nullptr;
inline std::vector<Event*> events;inline std::vector<unsigned char> incoming;inline size_t cursor=0;
inline unsigned ioCalls=0;
}
inline uint64_t GetTickCount64(){return Fake::now;}
inline DWORD GetLastError(){return Fake::error;}
inline void SetLastError(DWORD e){Fake::error=e;}
inline HANDLE CreateEventW(void*,BOOL,BOOL,void*){auto* e=new Fake::Event;Fake::events.push_back(e);return e;}
inline BOOL CloseHandle(HANDLE e){if(e&&e!=INVALID_HANDLE_VALUE)static_cast<Fake::Event*>(e)->closed=true;return TRUE;}
inline BOOL ResetEvent(HANDLE){return TRUE;}
inline BOOL StartIo(void* data,DWORD count,DWORD* n,OVERLAPPED* ov){
 ++Fake::ioCalls;Fake::pendingBuffer=data;Fake::pendingOverlap=ov;Fake::readyAt=Fake::now+Fake::delay;
 Fake::activeCount=std::min(Fake::chunk,count);*n=0;Fake::error=ERROR_IO_PENDING;Fake::cancelling=false;return FALSE;
}
inline BOOL WriteFile(HANDLE,const void* data,DWORD count,DWORD* n,OVERLAPPED* ov){return StartIo(const_cast<void*>(data),count,n,ov);}
inline BOOL ReadFile(HANDLE,void* data,DWORD count,DWORD* n,OVERLAPPED* ov){return StartIo(data,count,n,ov);}
inline DWORD WaitForMultipleObjects(DWORD,const HANDLE*,BOOL,DWORD timeout){
 const auto wait=Fake::never?uint64_t(timeout):std::min<uint64_t>(timeout,Fake::readyAt-Fake::now);
 Fake::now+=wait;return !Fake::never&&Fake::now>=Fake::readyAt?WAIT_OBJECT_0:WAIT_TIMEOUT;
}
inline DWORD WaitForSingleObject(HANDLE,DWORD){return WAIT_TIMEOUT;}
inline BOOL CancelIoEx(HANDLE,OVERLAPPED*){Fake::cancelling=true;return TRUE;}
inline BOOL GetOverlappedResult(HANDLE,OVERLAPPED*,DWORD* n,BOOL wait){
 if(Fake::cancelling){
  Fake::blockingCancel|=bool(wait);*n=0;
  Fake::error=Fake::lateCancel?ERROR_IO_INCOMPLETE:ERROR_OPERATION_ABORTED;return FALSE;
 }
 if(Fake::never||Fake::now<Fake::readyAt){Fake::error=ERROR_IO_INCOMPLETE;*n=0;return FALSE;}
 *n=Fake::activeCount;
 if(Fake::cursor+*n<=Fake::incoming.size()){
  std::memcpy(Fake::pendingBuffer,Fake::incoming.data()+Fake::cursor,*n);Fake::cursor+=*n;
 }
 if(Fake::parkAfterRead)Fake::now+=350;
 return TRUE;
}
'''

WIRE = r'''
#include "dx9_wire.h"
#include <iostream>
#include <string>
template<class T>void Stamp(T& reply,uint64_t tick){if constexpr(requires{reply.completedAt;})reply.completedAt=tick;}
int main(int argc,char** argv){
 const std::string test=argv[1];bool ok=false;unsigned char data[3]{};
 if(test=="partial-budget") {
  const auto begin=Fake::now;
  ok=!dx9wire::Receive(nullptr,nullptr,data,3,200)&&Fake::now-begin<=200;
 }else if(test=="request-total-budget") {
  Fake::chunk=1000;
  dx9wire::Hello hello;dx9wire::Ack ack;
  ack.header.kind=dx9wire::Kind::Hello;ack.header.bytes=sizeof(ack)-sizeof(ack.header);
  Fake::incoming.resize(sizeof(dx9wire::Header)+sizeof(hello)+sizeof(ack));
  std::memcpy(Fake::incoming.data()+sizeof(dx9wire::Header)+sizeof(hello),&ack,sizeof(ack));
  const auto begin=Fake::now;
  ok=!dx9wire::Request(nullptr,nullptr,dx9wire::Kind::Hello,&hello,sizeof(hello),ack,200)&&Fake::now-begin<=200;
 }else if(test=="frame-total-budget"||test=="frame-within-budget") {
  Fake::chunk=1000;Fake::delay=test=="frame-within-budget"?50:80;
  dx9wire::Frame frame;frame.generation=4;frame.id=7;
  dx9wire::IdentifiedAck reply;reply.session=123;reply.ack.generation=4;reply.ack.frame=7;
  Stamp(reply,Fake::now);
  reply.ack.header.kind=dx9wire::Kind::IdentifiedFrame;reply.ack.header.bytes=sizeof(reply)-sizeof(reply.ack.header);
  const auto posted=sizeof(dx9wire::Header)+sizeof(dx9wire::IdentifiedFrame);
  Fake::incoming.resize(posted+sizeof(reply));std::memcpy(Fake::incoming.data()+posted,&reply,sizeof(reply));
  const auto begin=Fake::now,deadline=dx9wire::Deadline(200);dx9wire::Ack ack;
  const bool accepted=dx9wire::PostFrame(nullptr,nullptr,123,frame,deadline)&&dx9wire::CollectFrame(nullptr,nullptr,123,4,7,ack,deadline,1000);
  ok=accepted==(test=="frame-within-budget")&&Fake::now-begin<=200;
 }else if(test=="prepost-no-issue"||test=="prepost-partial-issued") {
  dx9wire::Frame frame;frame.generation=4;frame.id=7;
  bool issued=false;const uint64_t deadline=test=="prepost-no-issue"?Fake::now:Fake::now+200;
  const bool posted=dx9wire::PostFrame(nullptr,nullptr,123,frame,deadline,&issued);
  ok=!posted&&issued==(test=="prepost-partial-issued")&&(issued?Fake::ioCalls>0:Fake::ioCalls==0);
 }else if(test=="cancel-no-block") {
  Fake::never=Fake::lateCancel=true;
  ok=!dx9wire::Receive(nullptr,nullptr,data,1,200)&&!Fake::blockingCancel;
  if(ok){
   // The OS may complete a cancelled operation after the caller returned.
   // Both its OVERLAPPED and buffer must still exist; ASan checks this write.
   static_cast<unsigned char*>(Fake::pendingBuffer)[0]=99;
   Fake::pendingOverlap->InternalHigh=1;
   ok=!Fake::events.back()->closed;
  }
 }else if(test.starts_with("identity-")) {
  Fake::delay=0;Fake::chunk=1000;
  dx9wire::IdentifiedAck reply;
  reply.session=123;reply.ack.generation=4;reply.ack.frame=7;reply.ack.result=dx9wire::Result::Presented;
  Stamp(reply,Fake::now);
  reply.ack.header.kind=dx9wire::Kind::IdentifiedFrame;
  reply.ack.header.bytes=sizeof(reply)-sizeof(reply.ack.header);
  if(test=="identity-session")reply.session=122;
  if(test=="identity-generation")reply.ack.generation=3;
  if(test=="identity-frame")reply.ack.frame=6;
  if(test=="identity-kind")reply.ack.header.kind=dx9wire::Kind::Frame;
  if(test=="identity-zero")Stamp(reply,0);
  if(test=="identity-future")Stamp(reply,1100);
  if(test=="identity-after-read-park")Fake::parkAfterRead=true;
  if(test=="identity-late")Fake::delay=250;
  uint64_t deadline=Fake::now+200;
  if(test.starts_with("identity-paused-")){
   Fake::now=1300;deadline=1200;Stamp(reply,1100);
   if(test=="identity-paused-late")Stamp(reply,1250);
   if(test=="identity-paused-incomplete")Fake::delay=1;
   if(test=="identity-paused-session")reply.session=122;
   if(test=="identity-paused-before")Stamp(reply,999);
  }
  Fake::incoming.resize(sizeof(reply));std::memcpy(Fake::incoming.data(),&reply,sizeof(reply));
  dx9wire::Ack ack;const auto begin=Fake::now;
  const bool accepted=dx9wire::CollectFrame(nullptr,nullptr,123,4,7,ack,deadline,1000);
  ok=accepted==(test=="identity-exact"||test=="identity-paused-ready"||test=="identity-after-read-park")&&
     (test=="identity-after-read-park"||Fake::now-begin<=200);
  if(test.starts_with("identity-paused-"))ok=ok&&Fake::now==begin;
 }
 if(!ok){std::cerr<<"FAIL "<<test<<" elapsed="<<Fake::now-1000<<" blocking="<<Fake::blockingCancel<<'\n';return 1;}
 std::cout<<"PASS "<<test<<'\n';
}
'''

ACK = r'''
#include <algorithm>
#include <array>
#include <chrono>
#include <concepts>
#include <cstdint>
#include <iostream>
#include <mutex>
#include <string>
using DWORD=unsigned;using UINT=unsigned;using HANDLE=void*;using Clock=std::chrono::steady_clock;using ULONGLONG=uint64_t;using LPARAM=intptr_t;using HWND=void*;
constexpr unsigned AnswerTimeoutMs=30000,GameplayAnswerTimeoutMs=200,GameplaySoftMs=75,StateSourcePacing=8,StateMenu=1,HostDeferred=4,HostDepth=1,HostPackedDepth=2,DXGI_FORMAT_R32_FLOAT=41,DUPLICATE_SAME_ACCESS=2,DUPLICATE_CLOSE_SOURCE=1;
constexpr unsigned StartupFrameAnswerTimeoutMs=2000,LateRetirementMs=5000,MaxLateRequests=10;
constexpr uint64_t StartupFrameCount=120,LateWindowFrames=600;
constexpr bool FALSE=false;
#define KANE_DIAG(...)
enum class Result{Ready=1,Presented=2,Failed=3,DeviceLost=4,Unhooked=5,Deferred=6,NativeFallback=7};enum class Kind{Frame,Drop,Build,Depth,LifecycleFrame,GameFence};
enum class Transport{SharedTexture,SharedMemory};
namespace dx9wire {struct Build{uint64_t generation=0,handle=0;unsigned window=0,width=0,height=0,format=0,pitch=0;Transport transport=Transport::SharedTexture;};struct Depth{uint64_t generation=0;unsigned width=640,height=480,format=41;};struct GameFence{uint64_t generation=0,handle=0;};}
// 1.1.6 A4: production Ensure()/Answer() name the E5 shared-fence wire; no fixture host advertises it.
constexpr unsigned HostLifecycleFrame=16,HostGameFence=32;
struct Frame {uint64_t generation=4,id=7;unsigned syncInterval=0,textCount=3;wchar_t text[16]{L'a',L'b',L'c'};};
struct LifecycleFrame {Frame frame;struct{uint64_t session=123,render=8,present=9,generation=4;unsigned viewport=1;}key;uint64_t softDeadline=1075;};
std::mutex typedLock;std::wstring typed=L"de";
template<class Stage>concept DepthStage=requires(Stage&s,dx9wire::Depth&d){{s.DepthBuild(d)}->std::same_as<bool>;s.DepthAnswered(true);{s.DepthFrame()}->std::same_as<bool>;};
template<class Stage>concept GameFenceStage=requires(Stage&s,dx9wire::GameFence&f,HANDLE p,uint64_t h){{s.FenceBuild(f,p)}->std::same_as<bool>;s.FenceReclaim(p,h);s.FenceAnswered(true);{s.FenceFrame()}->std::same_as<bool>;{s.FenceValue()}->std::same_as<uint64_t>;};
struct Api{static constexpr const char* Name="fixture";};
struct Ack{Result result=Result::Presented;uint64_t frame=7,generation=4;uint32_t error=0,state=0;};
inline uint64_t tick=1000;inline unsigned budget=0,releases=0;inline bool collectOk=false;
inline std::string resizeCase;inline unsigned commandDelay=80,makeDelay=0;inline uint64_t hostGeneration=4;
inline unsigned remoteSections=0,reclaimedSections=0;
struct Handle{HANDLE value=nullptr;~Handle(){if(value)++reclaimedSections;}};
Ack answer;
bool Collect(int,int,Kind,Ack& a,unsigned t){budget=t;a=answer;return collectOk;}
bool CollectFrame(int,int,uint64_t,uint64_t,uint64_t,Ack&a,uint64_t deadline,uint64_t){budget=unsigned(deadline-tick);a=answer;if(!resizeCase.empty()&&!collectOk)tick=deadline;return collectOk;}
bool RequestUntil(int,int,Kind kind,const void* data,unsigned,Ack& a,uint64_t deadline,bool* issued=nullptr){
 if(issued)*issued=deadline>tick;
 budget=unsigned(deadline>tick?deadline-tick:0);
 if(!budget)return false;
 if(!resizeCase.empty()){
  const bool stalled=(kind==Kind::Build&&resizeCase=="resize-build-timeout")||(kind==Kind::Depth&&resizeCase=="resize-depth-timeout");
  if(stalled||tick+commandDelay>deadline){tick=deadline;return false;}
  tick+=commandDelay;
 }
 if(kind==Kind::Build)hostGeneration=static_cast<const dx9wire::Build*>(data)->generation;
 a.result=Result::Ready;a.generation=kind==Kind::Depth?static_cast<const dx9wire::Depth*>(data)->generation:hostGeneration;return true;
}
bool Request(int p,int peer,Kind kind,const void*data,unsigned size,Ack&a,unsigned timeout){return RequestUntil(p,peer,kind,data,size,a,tick+timeout);}
uint64_t GetTickCount64(){return tick;}
uint64_t Deadline(unsigned timeout){return tick+timeout;}
bool Setting(const wchar_t*,bool v){return v;}int GetCurrentProcess(){return 0;}
bool DuplicateHandle(int,HANDLE,int,HANDLE*out,int,bool,unsigned flags){
 if(flags&DUPLICATE_CLOSE_SOURCE)--remoteSections;else ++remoteSections;
 *out=reinterpret_cast<void*>(99);return true;
}
template<class...T>void Log(const char*,T...){}
HWND takenSurface=nullptr;constexpr unsigned GA_PARENT=1,surfaceRequest=2;
bool IsWindow(HWND){return false;}HWND GetAncestor(HWND,unsigned){return nullptr;}void PostMessageW(HWND,unsigned,unsigned,LPARAM){}
// Terminal failure injection at the worker boundary. Healthy late deadlines and
// actual partial I/O use the production Exchange in test_dx9_late_113/exchange_hf2.
struct Exchange {
 enum class State {Pending,Ready,Fault,NotIssued,Late};
 bool active=false,discarded=false,softFixture=false,late=false,lateReported=false;
 bool TakeLateNotice(){if(!late||lateReported)return false;lateReported=true;return true;}
 bool noWireFixture=false;LifecycleFrame unposted;
 bool NotIssuedRequest(LifecycleFrame& out) const {if(!noWireFixture||active)return false;out=unposted;return true;}
 uint64_t hard=1200,soft=1075;Kind kind=Kind::LifecycleFrame;Ack ack{};double sendMs=0,waitMs=0;
 State state=State::Fault;
 bool Begin(int p,int peer,Kind k,const void* body,unsigned bytes,uint64_t,uint64_t limit,uint64_t deadline){
  kind=k;hard=deadline;soft=limit;late=lateReported=false;bool issued=false;
  state=RequestUntil(p,peer,k,body,bytes,ack,deadline,&issued)?State::Ready:State::Fault;
  active=issued;return issued;
 }
 State Poll(uint64_t limit){
  if(noWireFixture){active=false;state=State::NotIssued;return state;}
  if(kind==Kind::LifecycleFrame){
   if(softFixture&&!collectOk&&tick<hard+LateRetirementMs){if(!discarded)tick=std::min(limit,soft);discarded=true;late=tick>=hard;return late?State::Late:State::Pending;}
   state=CollectFrame(1,1,123,4,7,ack,hard,1000)?State::Ready:State::Fault;
  }
  active=false;return state;
 }
};
struct Probe {
 using Device=int;
 struct{struct{int value=1;}pipe,process;unsigned capabilities=HostDeferred|HostDepth;uint64_t session=123;bool exited=false;unsigned kills=0;void Quarantine(){++kills;}void Stop(){}bool QuarantineExited()const{return exited;}void Retire(){}}host;
 struct{void Reset(){}void Observe(bool){}bool Running(){return false;}}sourcePacing;
 struct{uint64_t bridged=0,menuFrames=0,typed=3;unsigned state=0,disabled=0,faults=0,transport=0,width=0,height=0,unhooked=0;}status;
 struct Stage{unsigned width=640,height=480,format=7,wire=28;HANDLE shared=reinterpret_cast<void*>(45);struct{HANDLE value=reinterpret_cast<void*>(1);}section;bool frozen=false,made=true;void Release(){if(made)++releases;made=false;}bool Made()const{return made;}void Quarantine(){frozen=true;}bool Make(int*,unsigned,unsigned,unsigned,bool){tick+=makeDelay;made=true;return true;}bool DepthBuild(dx9wire::Depth&){return true;}void DepthAnswered(bool){}bool DepthFrame(){return true;}template<class P>bool FenceBuild(dx9wire::GameFence&,P){return false;}template<class P>void FenceReclaim(P,uint64_t){}void FenceAnswered(bool){}bool FenceFrame(){return false;}uint64_t FenceValue(){return 0;}}stage;
 struct Api{using Stage=Probe::Stage;static constexpr const char* Name="fixture";};
 Device game=0;Device* device=&game;
 bool pipelined=true,deferred=false,pendingWaitCurrent=false,pacingReported=false,pacingReportedRunning=false,menuOpen=false;
 bool built=true,quarantined=false,disabled=false,frameAcknowledged=true,surfaceAsked=false,localIpcSkipped=false,stageSetupPending=false,fenceSetupPending=false;uint64_t pending=7,generation=4,sinceStart=2,pacingReportedAt=0,pendingDeadline=1200,pendingStartedAt=1000,retryAt=0,activeIpcDeadline=1200;
 HWND surface=nullptr;enum class Link{Down,Up};Link link=Link::Up;unsigned strikes=0;
 unsigned ackSamples=0,currentWaitSamples=0;double ackWaitSumMs=0,ackWaitMaxMs=0,ackAgeSumMs=0,ackAgeMaxMs=0;
 Clock::time_point pendingPosted=Clock::now();
 Exchange exchange;bool dropRequested=false,childHidden=false,exchangeSoftReported=false;
 uint64_t frame=120,presentAttempt=200,warmupLastPresent=120;
 std::array<uint64_t,MaxLateRequests+1> lateFrames{};size_t lateCount=0;
 void ReportExchange(const char*){}
 void NativeSurface(bool v){childHidden=v;}
 void MenuChanged(bool){}
 // @IPC_HELPERS@
 // @IPC_DEADLINE@
 // @DOWN@
 // @FAULT@
 // @ANSWER@
 // @DROP@
 // @ENSURE@
};
int main(int argc,char**argv){Probe p;std::string test=argv[1];bool ok=false;
 if(test=="gameplay-budget"){ok=!p.Answer()&&budget<=250;}
 if(test=="unanswered-drop"){p.Drop();ok=releases==0;}
 if(test=="quarantine-no-reuse"){p.Answer();p.Drop();ok=p.disabled&&p.quarantined&&p.stage.frozen&&p.host.kills==1&&releases==0&&p.pending==0;}
 if(test=="quarantine-exit-release"){p.Answer();p.host.exited=true;p.Drop();ok=p.disabled&&!p.quarantined&&releases==1&&p.pending==0;}
 if(test=="deferred-drop"){collectOk=true;answer.result=Result::Deferred;answer.error=0x887A000Au;p.Drop();ok=releases==1&&!p.quarantined&&!p.built;}
 if(test.starts_with("resize-")){
  resizeCase=test;if(test=="resize-valid")commandDelay=30;
  if(test=="resize-private-make-delay"){makeDelay=250;commandDelay=30;}
  if(test=="resize-unissued-section"){p.stage.shared=nullptr;makeDelay=250;commandDelay=30;}
  if(test=="resize-drop-not-issued")tick=1200;
  if(test=="resize-depth-not-issued")commandDelay=100;
  if(test!="resize-old-frame-no-ack")p.pending=0;
  const bool accepted=p.Ensure(p.device,1280,720,7);
  if(test=="resize-private-make-delay"||test=="resize-drop-not-issued"||test=="resize-depth-not-issued"||test=="resize-unissued-section"){
   ok=!accepted&&!p.disabled&&!p.quarantined&&p.localIpcSkipped;
   if(test=="resize-unissued-section"){
    ok=ok&&remoteSections==0&&reclaimedSections==1;
    for(unsigned retry=0;retry<3;++retry){p.localIpcSkipped=false;p.activeIpcDeadline=tick+200;
     ok=ok&&!p.Ensure(p.device,1280,720,7)&&remoteSections==0&&reclaimedSections==retry+2;
    }
   }
   makeDelay=0;commandDelay=30;p.localIpcSkipped=false;p.activeIpcDeadline=tick+200;
   ok=ok&&p.Ensure(p.device,1280,720,7)&&!p.stageSetupPending&&!p.quarantined;
  }else if(test=="resize-valid")ok=accepted&&p.generation==5&&!p.quarantined&&tick-1000<=200;
  else ok=!accepted&&p.disabled&&p.quarantined&&p.stage.frozen&&tick-1000<=200&&releases==unsigned(test!="resize-old-frame-no-ack");
  if(test=="resize-old-frame-no-ack")ok=ok&&p.generation==4;
 }
 if(!ok){std::cerr<<"FAIL "<<test<<" budget="<<budget<<" releases="<<releases<<'\n';return 1;}
 std::cout<<"PASS "<<test<<'\n';}
'''

HOST = r'''
#include "dx9_wire.h"
#include <iostream>
#include <string>
using namespace dx9wire;
struct Host {
 uint64_t session=123,lastFrame=6;bool built=true,identifiedReply=false,extendedSession=false,pendingCopy=false;unsigned dispatched=0;
 dx9wire::Build build{.generation=4};
 bool Frame(const dx9wire::Frame&){++dispatched;return true;}
 int Handle(const dx9wire::IdentifiedFrame& input){
  struct{dx9wire::IdentifiedFrame identified;}body{input};
  switch(Kind::IdentifiedFrame){
  // @IDENTIFIED_CASE@
  default:return 3;
  }
  return 0;
 }
};
int main(int argc,char**argv){std::string test=argv[1];Host h;IdentifiedFrame f;f.session=123;f.frame.generation=4;f.frame.id=7;
 if(test=="host-session")f.session=122;
 if(test=="host-generation")f.frame.generation=3;
 if(test=="host-duplicate")f.frame.id=6;
 if(test=="host-unbuilt")h.built=false;
 const bool accepted=h.Handle(f)==0;bool ok=accepted==(test=="host-exact")&&h.dispatched==unsigned(accepted);
 if(accepted)ok=ok&&h.lastFrame==7&&h.Handle(f)!=0&&h.dispatched==1;
 if(!ok){std::cerr<<"FAIL "<<test<<'\n';return 1;}std::cout<<"PASS "<<test<<'\n';}
'''

POLICY = r'''
#include <framegen/HostFgSwitch.h>
#include <iostream>
enum class FGInput{NoFG,Upscaler};enum class FGOutput{NoFG,FSRFG,DLSSG,XeFG};
enum class FGNvngxReplacement{None,Nukems,Arturs,FFX,Combo,Custom,Daniel};
template<class T>struct Option{T value{};T value_or_default()const{return value;}Option&operator=(T x){value=x;return *this;}};
struct State{FGInput activeFgInput=FGInput::Upscaler;FGOutput activeFgOutput=FGOutput::DLSSG;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Custom;std::string fgNvngxCustom="ANR",activeFgNvngxCustom="ANR";bool externalFrameGeneration=false;static State& Instance(){static State s;return s;}};
struct Config{Option<::FGInput>FGInput;Option<::FGOutput>FGOutput;Option<::FGNvngxReplacement>FGNvngxReplacement;int saves=0;static Config*Instance(){static Config c;return &c;}bool SaveIni(){++saves;return true;}};
// @SETTINGS@
int main(){using namespace HostFgSwitch;Control.Observe(1,9);const auto before=Current();
 const Selection target{uint32_t(FGInput::Upscaler),uint32_t(FGOutput::XeFG),0,{}};
 RestoreSettings(target);const bool safe=!CanApply()&&SaveSelection()&&Current()==before&&Selected()==target&&Config::Instance()->saves==1&&!Control.Take();
 if(!safe){std::cerr<<"FAIL unsafe live ANR to XeFG choice reached a vendor transition or was not persisted\n";return 1;}
 std::cout<<"PASS provider-restart-keeps-active\n";
}
'''

QUARANTINE = r'''
#include <iostream>
#include <string>
struct Ref{bool live=true;void Reset(){live=false;}explicit operator bool()const{return live;}};
struct {bool keepsTarget=true;void QuarantineShared(bool exposed=true){keepsTarget=exposed;}}sceneDepth9;
struct Stage{
 Ref texture,surface,readback,section;void* shared=nullptr;void* view=reinterpret_cast<void*>(1);
 bool prefetched=true,depthTaken=true,depthExposed=false;
 // @QUARANTINE@
};
int main(int argc,char**argv){std::string test=argv[1];Stage s;
 if(test=="quarantine-shared-texture")s.shared=reinterpret_cast<void*>(2);
 if(test=="quarantine-exposed-depth")s.depthExposed=true;
 s.Quarantine();
 const bool privateReleased=!s.texture&&!s.surface&&!s.readback;
 const bool actualSharedRetained=s.texture&&s.surface&&!s.readback;
 const bool nativeResetAllowed=s.shared?actualSharedRetained:privateReleased;
 const bool ok=nativeResetAllowed&&s.section&&s.view&&sceneDepth9.keepsTarget==s.depthExposed&&!s.prefetched;
 if(!ok){std::cerr<<"FAIL "<<test<<" private default-pool refs or unpublished depth retained\n";return 1;}
 std::cout<<"PASS "<<test<<'\n';}
'''


def bridge_helpers(bridge):
    markers = ['uint64_t SoftLimit(', 'bool Receipt(', 'bool DrainControl(', 'bool Control(']
    for marker in ('DWORD FrameAnswerBudgetMs(', 'uint64_t FrameDeadline(', 'bool NoteLate('):
        if '    '+marker in bridge:
            markers.append(marker)
    if '    bool RetireNotIssued(' in bridge:
        markers.append('bool RetireNotIssued(')
    return '\n'.join(definition(bridge, '    '+marker) for marker in markers)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/'windows.h').write_text(WINDOWS)
    wire = (ROOT/'tools/dx9-x86/dx9_wire.h').read_text()
    bridge = (ROOT/'tools/dx9-x86/bridge.h').read_text()
    settings = re.sub(r'^#.*$', '', (ROOT/'OptiScaler/framegen/HostFgSwitchSettings.h').read_text(), flags=re.M)
    host = (ROOT/'tools/dx9-x86/host.cpp').read_text()
    proxy = (ROOT/'tools/dx9-x86/proxy.cpp').read_text()
    identified_case=host[host.index('            case Kind::IdentifiedFrame:'):host.index('            case Kind::Drop:',host.index('            case Kind::IdentifiedFrame:'))]
    units = {
        'wire': (WIRE, ['partial-budget', 'request-total-budget', 'frame-total-budget','frame-within-budget','prepost-no-issue','prepost-partial-issued','cancel-no-block','identity-exact','identity-session','identity-generation','identity-frame','identity-kind','identity-late','identity-paused-ready','identity-paused-late','identity-paused-incomplete','identity-paused-session','identity-paused-before','identity-zero','identity-future','identity-after-read-park']),
        'ack': (ACK.replace('// @IPC_HELPERS@', bridge_helpers(bridge)).replace('// @ANSWER@', definition(bridge, '    bool Answer()')).replace('// @DROP@', definition(bridge, '    void Drop()')).replace('// @DOWN@', definition(bridge,'    void Down()')).replace('// @FAULT@', definition(bridge,'    void Fault(')).replace('// @ENSURE@',definition(bridge,'    bool Ensure(')).replace('// @IPC_DEADLINE@',definition(bridge,'    uint64_t IpcDeadline()') if '    uint64_t IpcDeadline()' in bridge else ''), ['gameplay-budget', 'unanswered-drop', 'quarantine-no-reuse','quarantine-exit-release','deferred-drop','resize-build-timeout','resize-depth-timeout','resize-old-frame-no-ack','resize-valid','resize-private-make-delay','resize-drop-not-issued','resize-depth-not-issued','resize-unissued-section']),
        'policy': (POLICY.replace('// @SETTINGS@', settings), ['provider-restart-keeps-active']),
        'host': (HOST.replace('// @IDENTIFIED_CASE@',identified_case), ['host-exact','host-session','host-generation','host-duplicate','host-unbuilt']),
        'quarantine': (QUARANTINE.replace('// @QUARANTINE@',definition(proxy,'        void Quarantine()')), ['quarantine-cpu-section','quarantine-shared-texture','quarantine-exposed-depth']),
    }
    records = []
    for name, (unit, cases) in units.items():
        cpp, binary = args.out/(name+'.cpp'), args.out/name
        cpp.write_text(unit)
        command = ['c++', '-std=c++20', '-fshort-wchar', '-fno-pie', '-no-pie', '-g', '-fsanitize=address,undefined', '-pthread', '-I'+str(args.out), '-I'+str(ROOT/'tools/dx9-x86'), '-I'+str(ROOT/'OptiScaler'), str(cpp), '-o', str(binary)]
        compiled = subprocess.run(command, capture_output=True, text=True)
        (args.out/(name+'-build.log')).write_text(compiled.stdout+compiled.stderr)
        if compiled.returncode:
            print(compiled.stderr)
            records.append({'case':name+'-compile','exit_code':compiled.returncode})
            continue
        for case in cases:
            if args.case and case not in args.case:
                continue
            run = subprocess.run([str(binary), case], capture_output=True, text=True, env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'}, timeout=15)
            (args.out/(case+'.log')).write_text(run.stdout+run.stderr)
            print(run.stdout+run.stderr, end='')
            records.append({'case':case,'exit_code':run.returncode})
    (args.out/'results.json').write_text(json.dumps({'cases':records,'source_sha256':hashlib.sha256((wire+bridge+settings+host+proxy).encode()).hexdigest(),'scope':'Production C++ bodies with controlled Win32/SDK boundaries; CPU only','windows_executed':False,'gpu_executed':False},indent=2)+'\n')
    return int(any(r['exit_code'] for r in records))


if __name__=='__main__':
    raise SystemExit(main())
