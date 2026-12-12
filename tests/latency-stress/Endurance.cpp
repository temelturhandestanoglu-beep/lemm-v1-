#include "../../tools/latency/Gate.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <random>

int main(){
    const uint64_t steps=3456000; // 24 hours of samples at a nominal 25 ms cadence, not wall time
    for(int n=2;n<=8;++n){
        latency::Gate g;
        uint64_t active=0, faults=0, stable=0;
        // The jitter bounds translate to 17.6 ms minimum slack after a full hold.
        // The hold may drop below the hard ceiling to maintain the reserve.
        double time=0, hi=0;
        std::mt19937_64 rnd(9012+n);
        for(uint64_t i=0;i<steps;i++){
            bool valid=true; int m=n;
            double tm=25.+(int(rnd()%201)-100)*0.001;
            double slack=tm-6.-g.budget-.01*(int(rnd()%101)-50);
            double used=g.budget;
            if (i%997==0) {
                ++faults;
                switch((i/997)%15){
                    case 0:valid=false; break;
                    case 1:tm=19.999;break;
                    case 2:tm=100.001;break;
                    case 3:slack=11.999;break;
                    case 4:slack=tm+0.001;break;
                    case 5:used=1.2001;break;
                    case 6:m=9;break;
                    case 7:m=1;break;
                    case 8:used=INFINITY;break;
                    case 9:slack=NAN;break;
                    case 10:tm=NAN;break;
                    case 11:m=n==2 ? 8:2;break;
                    case 12:tm=85.;break;
                    case 13:tm=20.;break;
                    case 14:used=-0.001;break;
                }
                stable=0;
            }else ++stable;
            g.observe(valid,m,tm,slack,used);
            assert(std::isfinite(g.budget)&&g.budget>=0&&g.budget<=.8);
            if(stable<=180) assert(g.budget==0);
            else assert(g.budget>0);
            if(stable>=212) assert(g.budget>=.70-1e-9 && g.budget<=(slack-12)*.125+1e-9);
            hi=std::max(hi,g.budget);
            time+=g.budget;
            active+=g.budget!=0;
        }
        assert(faults==3467 && active==2828473 && hi==.8);
        printf("M=%d frames=%llu resets=%llu positive=%llu peak=%.2f sum=%.2f\n",n,(unsigned long long)steps,(unsigned long long)faults,(unsigned long long)active,hi,time);
    }
}
