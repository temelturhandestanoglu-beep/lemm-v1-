#!/usr/bin/env python3
"""Execute production ACK handling, preserving host and excluding deferred receipts."""
from pathlib import Path
import argparse,subprocess,os
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
s=(a.repo/'tools/dx9-x86/bridge.h').read_text();start=s.index('    bool Answer()');pos=s.index('{',start)+1;d=1
while d:d+=(s[pos]=='{')-(s[pos]=='}');pos+=1
method=s[start:pos]
unit=r'''
#include <chrono>
#include <cstdint>
#include <algorithm>
#include <iostream>
#include <stdexcept>
using Clock=std::chrono::steady_clock;constexpr unsigned AnswerTimeoutMs=30000,StateSourcePacing=8,StateMenu=1,HostDeferred=4;
enum class Result {Presented=2,Failed=3,DeviceLost=4,Deferred=6,NativeFallback=7};enum class Kind {Frame};
struct Ack{Result result=Result::Deferred;uint64_t frame=7,generation=4;uint32_t error=0x887A000Au,state=0;};
Ack answer;bool collectOk=true;unsigned faults=0;
bool CollectFrame(int,int,uint64_t,uint64_t generation,uint64_t frame,Ack& a,uint64_t,uint64_t){a=answer;return collectOk&&answer.generation==generation&&answer.frame==frame;}
uint64_t GetTickCount64(){return 1000;}
template<class...T>void Log(const char*,T...){}
struct Probe {
 struct{struct{int value=1;}pipe,process;unsigned capabilities=HostDeferred;uint64_t session=123;}host;
 struct{void Observe(bool){}bool Running(){return false;}}sourcePacing;
 struct{uint64_t bridged=0,menuFrames=0;unsigned state=0;}status;
 bool pipelined=true,deferred=false,pendingWaitCurrent=false,pacingReported=false,pacingReportedRunning=false,menuOpen=false,frameAcknowledged=false;
 uint64_t pending=7,generation=4,sinceStart=0,pacingReportedAt=0,pendingDeadline=1200,pendingStartedAt=1000;
 unsigned ackSamples=0,currentWaitSamples=0;double ackWaitSumMs=0,ackWaitMaxMs=0,ackAgeSumMs=0,ackAgeMaxMs=0;
 Clock::time_point pendingPosted=Clock::now();
 struct{Ack ack;bool discarded=false;}exchange;uint64_t activeIpcDeadline=0;bool localIpcSkipped=false;
 void NativeSurface(bool){}
 bool Receipt(uint64_t deadline){
  if(CollectFrame(1,1,123,generation,pending,exchange.ack,deadline,pendingStartedAt))return true;
  Fault("wire receipt");return false;
 }
 void Fault(const char*){++faults;}void MenuChanged(bool){}
 // METHOD
};
void require(bool b,const char* m){if(!b)throw std::runtime_error(m);}
int main(){try{
 Probe p;require(!p.Answer()&&p.deferred&&faults==0&&p.status.bridged==0&&p.pending==0,"deferred ACK must keep healthy host without fabricated present counter");
 p.pending=8;answer.frame=8;answer.result=Result::Presented;
 require(p.Answer()&&!p.deferred&&faults==0&&p.status.bridged==1,"next actual present must resume same host");
 p.pending=9;answer.frame=8;answer.result=Result::Deferred;
 require(!p.Answer()&&faults==1,"stale deferred frame is a protocol fault");
 p.pending=9;answer.frame=9;answer.generation=3;require(!p.Answer()&&faults==2,"stale deferred generation is a protocol fault");
 p.pending=9;answer.generation=4;p.host.capabilities=0;require(!p.Answer()&&faults==3,"unnegotiated deferred result rejected");
 p.pending=9;p.host.capabilities=HostDeferred;answer.result=Result::DeviceLost;
 require(!p.Answer()&&faults==4,"actual device loss still faults transport");
 std::cout<<"PASS production deferred ACK and subsequent same-host recovery\n";
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''.replace('// METHOD',method)
cpp=a.out/'deferred.cpp';cpp.write_text(unit);exe=a.out/'deferred'
subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-fno-pie','-no-pie','-fsanitize=address,undefined',str(cpp),'-o',str(exe)],check=True)
raise SystemExit(subprocess.run([str(exe)],env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'}).returncode)
