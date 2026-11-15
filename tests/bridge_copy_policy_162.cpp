// Catches busy preferred allocator selection, source/allocator aliasing, unsafe
// timeout reuse, removed-as-complete, poisoned submission reuse, and retry storms.
#include "with_dx12/BridgeCopyPolicy.h"
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace BridgeCopy;
void require(bool value,const char* message){if(!value)throw std::runtime_error(message);}
int main(){try{
 std::vector<int*> allocators(3,reinterpret_cast<int*>(1)),lists=allocators;
 std::vector<uint64_t> submitted{9,3,8};
 unsigned waits=0;uint64_t waited=0;uint32_t budget=0;uint64_t complete=3;
 auto wait=[&](uint64_t target,uint32_t ms){++waits;waited=target;budget=ms;return false;};
 auto read=[&]{return complete;};
 auto choice=AcquireAllocator(allocators,lists,submitted,0,false,5,read,wait);
 require(choice==1&&waits==0,"busy source slot must select another completed allocator without wait");
 complete=1;choice=AcquireAllocator(allocators,lists,submitted,0,false,5,read,wait);
 require(choice==InvalidSlot&&waits==1&&waited==3&&budget==5,"one bounded oldest wait; timeout cannot grant reset");
 complete=1;waits=0;
 auto finishedWait=[&](uint64_t target,uint32_t){++waits;complete=target;return true;};
 require(AcquireAllocator(allocators,lists,submitted,0,false,5,read,finishedWait)==1&&waits==1,"observed completion after oldest wait grants exactly that allocator");
 complete=1;auto falseProof=[](uint64_t,uint32_t){return true;};
 require(AcquireAllocator(allocators,lists,submitted,0,false,5,read,falseProof)==InvalidSlot,"signalled event without completed fence is not safe reset proof");
 complete=UINT64_MAX;waits=0;
 require(AcquireAllocator(allocators,lists,submitted,0,false,5,read,wait)==InvalidSlot&&waits==0,"removal is never completion");
 complete=99;
 require(AcquireAllocator(allocators,lists,submitted,0,true,5,read,wait)==InvalidSlot,"poison rejects later incidental completion");
 lists.pop_back();require(AcquireAllocator(allocators,lists,submitted,0,false,5,read,wait)==InvalidSlot,"mismatched vectors rejected");
 lists=allocators;allocators[0]=nullptr;lists[1]=nullptr;submitted[2]=0;
 require(AcquireAllocator(allocators,lists,submitted,0,false,5,read,wait)==2,"null allocator/list pairs must be skipped");
 submitted={9,3,8};complete=3;waits=0;
 require(!SourceWritable(submitted,0,false,5,read,wait)&&waits==1&&waited==9,"D3D11 write waits source lifetime independently of selected allocator");
 require(SourceWritable(submitted,1,false,5,read,wait),"completed source writable");
 require(!SourceWritable(submitted,1,true,5,read,wait),"poisoned source never overwritten");
 require(RemainingBudget(100,103)==2&&RemainingBudget(100,110)==0&&RemainingBudget(100,99)==0,"single per-Present budget saturates");
 // Recovery uses a dedicated monotonic fence epoch. The anomalous read below
 // tests only poison without a marker; it is not input to the recovery epoch.
 complete=9;Timeline timeline;uint64_t serial=9;std::vector<uint64_t> sourceReads(3),allocatorReads(3);
 unsigned signals=0;auto signal=[&](uint64_t){++signals;return false;};
 require(!timeline.Submitted(sourceReads,allocatorReads,0,2,serial,signal),"failed signal must fail submission");
 require(timeline.Poisoned()&&sourceReads[0]==10&&allocatorReads[2]==10&&sourceReads[2]==0,"failed submission owns correct source and allocator");
 auto incidentalHigh=[](){return uint64_t{100};};
 require(!timeline.Proven(incidentalHigh),"incidental high fence value cannot clear signal poison without a marker");
 require(!timeline.Recover(serial,signal,read)&&timeline.Poisoned(),"failed recovery marker retains poison");
 uint64_t recoveryMarker=0;
 auto goodSignal=[&](uint64_t value){++signals;recoveryMarker=value;return true;};
 require(!timeline.Recover(serial,goodSignal,read)&&timeline.Poisoned()&&complete==9&&recoveryMarker==12,"queued recovery marker alone is not completion; Signal does not alter completion");
 auto beforeSignals=signals;
 require(!timeline.Recover(serial,goodSignal,read)&&timeline.Poisoned()&&complete==9&&signals==beforeSignals,"pending recovery marker remains unproved without a duplicate signal");
 complete=recoveryMarker;
 require(timeline.Recover(serial,goodSignal,read)&&!timeline.Poisoned()&&signals==beforeSignals,"completed exact recovery marker unlocks timeline without duplicate signal");
 Recovery recovery;unsigned attempts=0,logs=0;
 for(uint64_t t=0;t<20000;++t){if(!recovery.Ready(t))continue;++attempts;logs+=recovery.Fail(t);}
 require(attempts==6&&logs==6,"bounded retries/logging without Present sleep");
 require(!recovery.Ready(20000),"cooldown preserved after repeated failure");
 recovery.Succeeded();require(recovery.Ready(20000),"successful visible present resets recovery");
 recovery.Fail(UINT64_MAX-3);require(!recovery.Ready(0)&&!recovery.Ready(UINT64_MAX),"deadline overflow/time reversal/repeated max clock cannot retry storm");
 std::cout<<"PASS bridge scheduler/source lifetime/recovery policy\n";
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
