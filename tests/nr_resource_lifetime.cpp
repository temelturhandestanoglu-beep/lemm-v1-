#include "../OptiScaler/dlssnr/amd/NrSourceDetailLifetime.h"
#include "../OptiScaler/dlssnr/amd/FoveationLifetime.h"
#include <cassert>
#include <stdexcept>
#include <cstdio>
namespace SD=AmdPreSr::NrSourceDetail;
namespace FV=AmdPreSr::Foveation;
int main(){
 const SD::FrameIdentity id{1,1,1,1,1};
 // Real consumer fence completion AND command-list reset are both necessary.
 SD::Lease live;assert(live.Record(1,11,id,0));
 assert(live.BeginSubmit(1,11,21,31));assert(!live.CanReuse(UINT64_MAX));
 assert(live.Signal(1,21,31,100,true));assert(!live.CanReuse(100));
 live.Reset(1,11,true);assert(!live.CanReuse(99));assert(!live.CanReuse(UINT64_MAX));assert(live.CanReuse(100));
 // Wrong-owner/reset failures and producer completion do not authorize release.
 SD::Lease other;assert(other.Record(1,11,id,0));other.Reset(2,11,true);assert(!other.CanReuse(0));
 other.Reset(1,11,false);assert(!other.CanReuse(0));other.Reset(1,11,true);assert(other.CanReuse(0));
 // Lost submit/signal is quarantined even if the GPU's removal sentinel is maximal.
 SD::Lease failed;assert(failed.Record(1,11,id,0));assert(failed.BeginSubmit(1,11,21,31));
 assert(!failed.Signal(1,21,31,101,false));failed.Reset(1,11,true);
 assert(!failed.CanReuse(101)&&!failed.CanReuse(UINT64_MAX));assert(!failed.Record(1,11,id,101));
 SD::Lease wrongFence;assert(wrongFence.Record(1,11,id,0));assert(wrongFence.BeginSubmit(1,11,21,31));
 assert(!wrongFence.Signal(1,21,32,101,true));assert(wrongFence.poisoned);
 // Resize/model switch cannot relabel a live old-generation recording.
 SD::Lease resized;assert(resized.Record(1,11,id,0));auto newer=id;newer.modelGeneration=2;newer.frame=2;
 assert(!resized.Record(1,11,newer,0));assert(resized.identity==id);
 resized.Reset(1,11,true);assert(resized.Record(1,11,newer,0));assert(resized.identity==newer);
 // Both lists reference warp resources, including the post-NR consumer tail.
 FV::Lease warp;assert(warp.Record(1));warp.Seal(3);warp.Signal(50,true);
 warp.Reset(1,true);assert(!warp.CanReuse(50));warp.Reset(2,false);assert(!warp.CanReuse(50));
 warp.Reset(2,true);assert(!warp.CanReuse(49));assert(!warp.CanReuse(UINT64_MAX));assert(warp.CanReuse(50));
 FV::Lease duplicate;assert(duplicate.Record(1));duplicate.Seal(1);duplicate.Signal(1,true);duplicate.Signal(1,true);
 duplicate.Reset(1,true);assert(!duplicate.CanReuse(1));
 FV::Lease lost;assert(lost.Record(1));lost.Seal(3);lost.Signal(1,false);lost.Reset(3,true);assert(!lost.CanReuse(100));
 // Exception paths must seal the current list after producer/consumer swap.
 struct Owner {int calls=0,last=0;void End(int list){++calls;last=list;}} owner;
 int list=1;
 try {FV::RecordScope scope(&owner,[&]{return list;});list=2;throw std::runtime_error("injected failure");}catch(const std::runtime_error&){}
 assert(owner.calls==1&&owner.last==2);
 {FV::RecordScope scope(&owner,[&]{return list;});scope.Finish();scope.Finish();}
 assert(owner.calls==2);
 // Repeated real retirement permits bounded slot reuse. No cumulative frame counter shortcut.
 SD::Lease cycle;
 for(std::uint64_t n=1;n<=10000;++n){auto stamp=id;stamp.frame=n;
  assert(cycle.Record(1,11,stamp,n-1));assert(cycle.BeginSubmit(1,11,21,31));assert(cycle.Signal(1,21,31,n,true));
  cycle.Reset(1,11,true);assert(!cycle.CanReuse(n-1));assert(cycle.CanReuse(n));}
 puts("PASS: production NR/warp resource leases; 10000 retirement cycles; failure/reset/consumer-tail cases");
}
