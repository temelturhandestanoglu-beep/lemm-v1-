#include "../OptiScaler/telemetry/FramePacing.h"
#include <cassert>
using namespace Lemmylevni::FramePacing;
int main(){
 assert(WaitBudget(-1)==4000);assert(WaitBudget(-10)==4000);assert(WaitBudget(0)==0);assert(WaitBudget(99)==16);
 assert(Classify(7,7,false,0)==State::Ready);
 assert(Classify(6,7,false,0)==State::Busy);
 assert(Classify(6,7,false,-1)==State::Timeout);
 assert(Classify(UINT64_MAX,7,false,2)==State::Unsafe);
 assert(Classify(7,7,true,2)==State::Unsafe);
 assert(Classify(0,0,false,0)==State::Ready);
 Recorder r;r.Observe(1,100,State::Busy,0);r.Observe(1,101,State::Busy,0);
 auto a=r.Read();assert(a.skipped==2&&a.pending==1&&a.maxStreak==2);
 r.Observe(1,102,State::Ready,0);a=r.Read();assert(a.pending==0&&a.streak==0&&a.skipped==2);
 r.Observe(2,103,State::Unsafe,1);a=r.Read();assert(a.owner==2&&a.skipped==0&&a.pending==-1);
}
