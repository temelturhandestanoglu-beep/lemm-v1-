#include "dlssnr/amd/NrSourceDetailLifetime.h"
#include <iostream>
#include <stdexcept>
#include <string>
using AmdPreSr::NrSourceDetail::Lease;
using AmdPreSr::NrSourceDetail::FrameIdentity;
static constexpr std::uintptr_t owner=10,list=20,queue=30,fence=40;
static constexpr FrameIdentity frame{owner,1,2,3,4};
static void require(bool value,const char* why){if(!value)throw std::runtime_error(why);}
static Lease recorded(){Lease l;require(l.Record(owner,list,frame,0),"valid first recording failed");return l;}
static void submit(Lease& l,std::uint64_t value){require(l.BeginSubmit(owner,list,queue,fence),"submission refused");require(l.Signal(owner,queue,fence,value,true),"valid signal refused");}
int main(int argc,char** argv){if(argc!=2)return 2;std::string name=argv[1];try{
 Lease l=recorded();
 if(name=="unsubmitted-recording-pinned"){
  for(std::uint64_t count:{64,66,1000000})require(!l.CanReuse(count),"record count/fence value freed an executable unsubmitted recording");
 }else if(name=="known-unforwarded-submission"){
  require(l.BeginSubmit(owner,list,queue,fence),"pre-submit lease refused");
  require(l.DiscardUnsubmitted(owner,list)&&l.CanReuse(0),"known unforwarded attempt stayed pinned");
  require(!l.recorded&&!l.target,"discard manufactured a completion or retained a recording");
 }else if(name=="discard-wrong-owner-or-list"){
  require(l.BeginSubmit(owner,list,queue,fence),"pre-submit lease refused");
  require(!l.DiscardUnsubmitted(owner+1,list)&&!l.DiscardUnsubmitted(owner,list+1),"foreign discard accepted");
  require(l.submissionPossible&&!l.CanReuse(0),"foreign discard erased a live claim");
 }else if(name=="discard-protects-published-fence"){
  submit(l,8);
  require(!l.DiscardUnsubmitted(owner,list)&&l.target==8&&!l.CanReuse(7),"discard erased a submitted fence");
  l.Reset(owner,list,true);require(l.CanReuse(8),"submitted recording did not retire normally");
 }else if(name=="failed-reset-pinned"){
  l.Reset(owner,list,false);require(!l.CanReuse(0),"failed native Reset dropped ownership");
 }else if(name=="successful-unsubmitted-reset"){
  l.Reset(owner,list,true);require(l.CanReuse(0),"unsubmitted recording was not discarded by successful native Reset");
 }else if(name=="submitted-needs-fence-and-reset"){
  submit(l,8);require(!l.CanReuse(8),"completed but replayable list reused resources");
  l.Reset(owner,list,true);require(!l.CanReuse(7),"native Reset alone freed GPU-pending work");require(l.CanReuse(8),"fence+reset failed to release");
 }else if(name=="partial-submit-before-signal"){
  require(l.BeginSubmit(owner,list,queue,fence),"begin failed");l.Reset(owner,list,true);
  require(!l.CanReuse(1000000),"unconfirmed work reused resources based on an unrelated fence value");
 }else if(name=="signal-failure-sticky"){
  require(l.BeginSubmit(owner,list,queue,fence),"begin failed");require(!l.Signal(owner,queue,fence,8,false),"failed Signal accepted");
  l.Reset(owner,list,true);require(!l.CanReuse(8),"failed Signal freed work");
  require(!l.Signal(owner,queue,fence,9,true)&&!l.CanReuse(1000000),"later successful Signal healed failed submission");
 }else if(name=="replay-extends-fence"){
  submit(l,8);submit(l,9);l.Reset(owner,list,true);require(!l.CanReuse(8)&&l.CanReuse(9),"replay retained the first submission target");
 }else if(name=="replay-cross-queue-poisons"){
  submit(l,8);require(!l.BeginSubmit(owner,list,queue+1,fence),"replay silently changed actual queue");l.Reset(owner,list,true);
  require(!l.CanReuse(1000000),"another queue's completion retired the first queue's work");
 }else if(name=="replay-cross-fence-poisons"){
  submit(l,8);require(!l.BeginSubmit(owner,list,queue,fence+1),"replay silently changed fence");l.Reset(owner,list,true);require(!l.CanReuse(1000),"foreign fence retired resources");
 }else if(name=="replay-before-first-signal-poisons"){
  require(l.BeginSubmit(owner,list,queue,fence),"begin failed");require(!l.BeginSubmit(owner,list,queue,fence),"second Begin lost an unconfirmed submission");
  require(!l.Signal(owner,queue,fence,8,true),"later Signal healed ambiguity");
 }else if(name=="out-of-order-signal-poisons"){
  submit(l,8);require(l.BeginSubmit(owner,list,queue,fence),"replay refused");require(!l.Signal(owner,queue,fence,8,true),"duplicate signal target accepted");l.Reset(owner,list,true);require(!l.CanReuse(8),"non-monotonic target freed resources");
 }else if(name=="removed-device-not-completed"){
  submit(l,8);l.Reset(owner,list,true);require(!l.CanReuse(UINT64_MAX),"device removal sentinel proved completion");
 }else if(name=="foreign-context-reset-does-not-discard"){
  l.Reset(owner+1,list,true);l.Reset(owner,list+1,true);require(!l.CanReuse(0),"foreign context/list reset freed recording");
 }else if(name=="foreign-context-submit-poisons"){
  require(!l.BeginSubmit(owner+1,list,queue,fence),"foreign context submitted old work");l.Reset(owner,list,true);require(!l.CanReuse(0),"foreign context allowed reuse");
 }else if(name=="resize-and-model-pending"){
  submit(l,8);FrameIdentity next{owner,2,7,9,11};
  require(!l.Record(owner,list+1,next,8),"new model replaced an executable old lease");require(l.identity==frame,"pending generation was relabeled");
  l.Reset(owner,list,true);require(l.Record(owner,list+1,next,8),"completed and reset model generation cannot advance");require(l.identity==next,"new recording retained old generation");
 }else if(name=="stale-reset-after-new-generation"){
  l.Reset(owner,list,true);require(l.Record(owner,list+1,{owner,2,7,9,11},0),"new record failed");l.Reset(owner,list,true);
  require(!l.CanReuse(0),"old list reset discarded a new generation");
 }else if(name=="model-context-missing-bypasses"){
  l.Reset(owner,list,true);
  for(auto identity:{FrameIdentity{0,1,2,3,4},FrameIdentity{owner,0,2,3,4},FrameIdentity{owner,1,0,3,4},FrameIdentity{owner,1,2,0,4},FrameIdentity{owner,1,2,3,0}})
   require(!l.Record(owner,list,identity,0),"unknown generation admitted a recording");
 }else if(name=="failed-provider-admission-still-signaled"){
  // SubmitOwnLists may execute both lists and return false for model admission.
  // Its final owner Signal still covers every command and is independent of admission.
  require(l.BeginSubmit(owner,list,queue,fence),"begin failed");require(l.Signal(owner,queue,fence,8,true),"covering fence was tied to neural admission");
  l.Reset(owner,list,true);require(!l.CanReuse(7)&&l.CanReuse(8),"fallback work was released too early or pinned forever");
 }else return 2;
 std::cout<<"PASS "<<name<<'\n';return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<name<<": "<<e.what()<<'\n';return 1;}}
