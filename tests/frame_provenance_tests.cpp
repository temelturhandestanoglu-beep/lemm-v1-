#include "../OptiScaler/telemetry/FrameProvenance.h"
#include <cassert>
#include <limits>
using namespace Lemmylevni::FrameProvenance;
int main(){
 Recorder r;
 auto a=r.Begin(1,2,3,100); assert(a.sequence && a.owner==1);
 assert(!r.Submitted(a,0,true,7));
 assert(r.Submitted(a,5,true,7)); assert(!r.Submitted(a,6,true,8));
 r.Completed(2,5,102); assert(!r.Read(102).completed.token.sequence);
 r.Completed(1,4,102); assert(!r.Read(102).completed.token.sequence);
 r.Completed(1,UINT64_MAX,102); assert(!r.Read(102).completed.token.sequence);
 assert(r.Handoff(a,12,101)); assert(r.Present(a,102,true));
 assert(!r.Read(102).completed.token.sequence); // Present is never a GPU fence.
 r.Completed(1,5,99); assert(!r.Read(102).completed.token.sequence);
 r.Completed(1,5,110);auto s=r.Read(115);
 assert(s.completed.observedAt==110 && s.completed.runtimeFrame==7 && s.ageMs==15 && s.ageKnown);
 r.Completed(1,6,120);assert(r.Read(120).completed.observedAt==110);
 auto b=r.Begin(1,2,4,121);assert(b.sequence>a.sequence);
 assert(!r.Read(122).completed.token.sequence); // old source generation cannot masquerade as new result.
 assert(!r.Handoff(a,13,122));assert(!r.Present(a,122,true));
 auto forged=b;forged.inputAt=0;assert(!r.Submitted(forged,6,true,9));
 assert(r.Submitted(b,6,false,0));r.Completed(1,6,124);assert(!r.Read(125).completed.token.sequence);
 auto c=r.Begin(1,2,4,126);assert(r.Submitted(c,7,true,9));
 r.Completed(1,7,130);assert(r.Read(132).completed.token==c);
 assert(!r.Read(4000).ageKnown);assert(!r.Read(125).ageKnown);
 assert(!r.Handoff(c,0,133));assert(!r.Present(c,133,true));
 assert(r.Handoff(c,14,133));assert(r.Present(c,134,false));assert(!r.Read(134).current.presentSucceeded);
 assert(!r.Begin(0,2,3,1).sequence);
 for(unsigned i=0;i<2000;++i){auto t=r.Begin(1,2,4,200+i);r.Submitted(t,8+i,true,i+1);r.Completed(1,8+i,201+i);}
 assert(r.Read(2200).completed.runtimeFrame==2000);
}
