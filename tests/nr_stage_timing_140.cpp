#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStageTiming.h"
#include <cassert>
#include <iostream>
using namespace MochizukiTiming;
int main() {
 Identity id{1,2,3,1920,1080,1,3,1,true};
 Pending p; Queries q{{100,1},{200,1},{110,1},{190,1}};
 assert(!p.Complete(true,q,64,1000,1000000)); // stale ready without real submit
 p.Submitted(id,1,10,1,100);
 assert(!p.Complete(false,q,64,1000,1000000)); // timeout: retains exact pending
 auto s=p.Complete(true,q,64,1000,1000000);
 assert(s && s->job==1 && s->frame==10 && s->stageValid && s->bridgeValid);
 assert(s->stageMs==.08f && s->bridgeMs==.1f);
 assert(!p.Complete(true,q,64,1000,1000000)); // duplicate GetInfo/read cannot publish
 p.Submitted(id,2,11,2,100);p.Cancel();assert(!p.Complete(true,q,64,1000,1000000));
 p.Submitted(id,3,12,3,100);auto unavailable=q;unavailable.stageEnd.available=0;
 s=p.Complete(true,unavailable,64,1000,1000000);assert(s&&!s->stageValid&&s->bridgeValid);
 assert(!p.Complete(true,q,64,1000,1000000));
 float ms=99;
 assert(Interval({(1ull<<36)-4,1},{6,1},36,1000,1000000,ms)&&ms==.01f);
 assert(Interval({UINT64_MAX-3,1},{5,1},64,1000,1000000,ms)&&ms==.009f);
 assert(!Interval({1,1},{2,1},36,1,1ull<<36,ms)); // possible multiple wraps
 assert(!Interval({1,1},{2,1},0,1,100,ms));
 assert(!Interval({1,1},{2,1},65,1,100,ms));
 assert(!Interval({1,1},{2,1},64,0,100,ms));
 assert(!Interval({1,1},{2,1},64,NAN,100,ms));
 assert(!Interval({1,0},{2,1},64,1,100,ms));
 assert(!Interval({1,1},{200,1},64,1,100,ms)); // impossible outside host bound
 p.Submitted(id,7,8,9,100);s=p.Complete(true,q,36,1,(1ull<<36)+100);assert(s&&!s->stageValid&&!s->bridgeValid);
 assert(!p.Complete(true,q,36,1,(1ull<<36)+100));
 Window window;window.Select(id);p.Submitted(id,4,13,4,100);s=p.Complete(true,q,64,1000,1000000);window.Add(*s);
 auto stats=window.Get();assert(stats.stageCount==1&&stats.bridgeCount==1&&stats.last.job==4);
 for(int i=0;i<100;++i)assert(window.Get().stageCount==1); // reads don't sample
 window.Add(*s);assert(window.Get().stageCount==1); // duplicate serial blocked
 auto changed=id;changed.passes=2;window.Select(changed);window.Add(*s);assert(window.Get().stageCount==0);
 changed=id;changed.settings=4;window.Select(changed);window.Add(*s);assert(window.Get().stageCount==0);
 changed=id;changed.dispatches=4;window.Select(changed);window.Add(*s);assert(window.Get().stageCount==0);
 changed=id;changed.reset=0;window.Select(changed);window.Add(*s);assert(window.Get().stageCount==0);
 changed=id;changed.model=7;window.Select(changed);window.Add(*s);assert(window.Get().stageCount==0);
 window.Select(id);
 for(unsigned i=5;i<150;++i){p.Submitted(id,i,i,i,100);window.Add(*p.Complete(true,q,64,1000,1000000));}
 assert(window.Get().stageCount==120&&window.Get().stageMedian==.08f);
 auto held=*s;window.Select(changed,151);window.Select(id,152);window.Add(held);
 assert(window.Get().stageCount==0); // same class returned: old pending cohort cannot revive
 window.Select(id);held.serial=200;window.Add(held);assert(window.Get().stageCount==1);window.Prepare(Identity{1,2,3,1280,720,0,0,0,true},153);
 window.Add(held);assert(window.Get().stageCount==0); // extent changes before recording
 auto native=id;native.stage=false;window.Select(native);p.Submitted(native,150,150,150,100);
 s=p.Complete(true,q,64,1000,1000000);window.Add(*s);assert(window.Get().stageCount==0&&window.Get().bridgeCount==1);
 std::cout<<"stage timing: submit/fence identity, stale-ready, timeout, cancellation, unique bounded classes, wrap passed\n";
}
