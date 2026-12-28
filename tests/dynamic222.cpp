// Run the actual picker. Partial visibility of a V-Sync wait, not a hardware benchmark.
#include "../OptiScaler/framegen/xefg/XeFG_DynamicCount.h"
#include <cassert>
#include <cstdio>
struct Run {
    int up = 0, down = 0, highest = 1, count = 1;
    double rise = -1, fall = -1;
};
template<class Picker = XeFG_DynamicCount>
static Run trial(double hz, double goal, double wait, bool limit, int mode, bool dip, bool sustained=false, bool wave=false) {
    Run r;
    Picker dc;
    for (double t=0; t < (sustained ? 900000 : 180000);) {
        const bool busy = dip && t>=10000 && ((wave ? std::fmod(t-10000.,40000.) < 2000. : sustained || t < 12000));
        const double work=((busy ? 20. : 13.)+1.+(r.count-1)*.5)*120./hz;
        const double frame=std::max(work,(r.count+1)*1000./hz);
        t += frame;
        const int next = dc.Update({t,frame,(frame-work)*wait,hz*goal,hz,limit?hz:0.,5,r.count,mode,1});
        assert(next>=1 && next<=5);
        if (next>r.count && ++r.up==1) r.rise=t;
        if (next<r.count && ++r.down==1) r.fall=t;
        r.highest=std::max(r.highest,next);
        r.count=next;
    }
    return r;
}
int main(){
#ifdef REFERENCE_221
    int oldStuck=0;
#endif
    int improved=0, total=0, stuck=0, other=0;
    for(double hz:{60.,90.,120.,144.,165.,240.})
    for(double goal:{.9,116./120.,1.})
    for(double wait:{0.,.25,.5,.75,1.})
    for(bool cap:{false,true})
    for(int mode:{0,1,2})
    for(bool dip:{false,true}) {
        auto r=trial(hz,goal,wait,cap,mode,dip);
#ifdef REFERENCE_221
        const auto prev = trial<Picker221>(hz,goal,wait,cap,mode,dip);
        if (mode==2 && dip && !cap && prev.count>1) {
            ++oldStuck;
            assert(prev.count==2 && r.count==1 && prev.rise==r.rise && r.down==1 && r.fall-r.rise>=15000.);
        } else {
            assert(prev.rise==r.rise && prev.fall==r.fall && prev.highest==r.highest);
            assert(prev.up==r.up && prev.down==r.down && prev.count==r.count);
        }
#endif
        ++total;
        if(mode==2 && dip && !cap) {
            improved+=r.highest==2 && r.count==1;
            stuck+=r.count>1;
        } else {
            other+=r.count>1;
            if(!dip || mode!=2) assert(r.highest==1);
        }
    }
    std::printf("%d scenarios: successful returns %d, stuck %d, controls still above 2x %d\n",total,improved,stuck,other);
    if (stuck || improved!=60 || other!=36 || total!=1080) return 1;
#ifdef REFERENCE_221
    assert(oldStuck==36);
    std::printf("2.1.21 stuck %d, %d identical traces including OpenFG nearest rounding\n",oldStuck,total-oldStuck);
#endif
    auto wave=trial(120.,116./120.,.5,false,2,true,true,true);
    std::printf("15min oscillating: %d up %d down\n",wave.up,wave.down);
    assert(wave.up>1 && wave.up<=23 && wave.down>0 && wave.up-wave.down==wave.count-1);
    auto dip=trial(120.,116./120.,.5,false,2,true);
    assert(dip.up==1 && dip.down==1 && dip.count==1 && dip.fall-dip.rise>=15000 && dip.fall<60000);
    auto cap=trial(120.,116./120.,.5,true,2,true);
    assert(cap.count==2 && cap.down==0);
    auto heavy=trial(120.,116./120.,.5,false,2,true,true);
    std::printf("120Hz: 3x at %.1fms, 2x at %.1fms. 15min sustained load probes: %d\n",dip.rise,dip.fall,heavy.down);
    assert(heavy.count==2 && heavy.down>0 && heavy.down<=10);
    puts("PASS Dynamic MFG V-Sync recovery, fixed cap, unchanged other rounding, no 1x and sustained load");
}
