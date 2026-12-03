// 1.1.7.1: invariants of the production Dynamic MFG controller on synthetic,
// GPU-cost-modelled frame sequences. CPU only; not a GPU or game measurement.
#include "../OptiScaler/framegen/xefg/XeFG_DynamicCount.h"
#include <cmath>
#include <cstdio>
#include <limits>
#include <random>
static int failed=0;
static void Check(bool ok,const char* name){std::printf("%s %s\n",ok?"PASS":"FAIL",name);failed+=!ok;}
using S=XeFG_DynamicCount::Sample;

struct Run { int changes=0, lateChanges=0, outOfRange=0, last=-1; };
// realMs = base + cost*count : each generated frame costs GPU time.
static Run Simulate(double base,double cost,double target,int minC,int maxC,int rounding,double seconds,
                    double refresh=0,double limit=0,unsigned seed=0,double jitter=0){
    XeFG_DynamicCount c; std::mt19937 rng(seed); std::normal_distribution<double> n(0,1);
    Run r; double now=1000; int count=std::max(minC,1);
    while(now<1000+seconds*1000){
        double frame=base+cost*count; if(jitter>0)frame*=std::max(0.5,1+jitter*n(rng));
        if(limit>0)frame=std::max(frame,1000.0*(count+1)/limit);
        now+=frame;
        const int next=c.Update(S{now,frame,0,target,refresh,limit,maxC,count,rounding,minC,2});
        if(next<minC||next>maxC)++r.outOfRange;
        if(next!=count){++r.changes; if(now>1000+seconds*1000*0.5)++r.lateChanges;}
        count=next;
    }
    r.last=count; return r;
}
int main(){
    // 1. Range: random loads, caps, slider limits and rounding never leave [min,max].
    int bad=0;
    for(unsigned seed=1;seed<=300;++seed){
        std::mt19937 g(seed); std::uniform_real_distribution<double> u(0,1);
        const int maxC=1+int(u(g)*5), minC=u(g)<0.3?0:1, rounding=int(u(g)*3)%3;
        auto r=Simulate(4+u(g)*40,u(g)*4,30+u(g)*200,minC,maxC,rounding,20,u(g)<0.3?60+u(g)*180:0,
                        u(g)<0.3?30+u(g)*200:0,seed,u(g)*0.3);
        bad+=r.outOfRange;
    }
    Check(bad==0,"count stays within [min,max] over 300 random runs");
    // 2. Settles under a stationary, uncapped load: no lasting 2X<->3X oscillation.
    for(int rounding=0;rounding<3;++rounding){
        auto r=Simulate(16.0,1.0,144,1,5,rounding,120);
        char name[96];std::snprintf(name,sizeof name,"stationary load settles (rounding=%d, late changes=%d)",rounding,r.lateChanges);
        Check(r.lateChanges<=8,name);
    }
    // 3. Under a V-Sync cap at the target the controller does not cycle every hold period.
    {auto r=Simulate(10.0,0.5,120,1,5,1,120,120);
     char name[96];std::snprintf(name,sizeof name,"capped load settles (late changes=%d)",r.lateChanges);Check(r.lateChanges<=8,name);}
    // 4. Invalid samples (0, negative, NaN, inf frame time) keep the count valid and finite.
    {
        XeFG_DynamicCount c; double now=1000; int count=2; int badv=0;
        const double values[]={16,0,-5,std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::infinity(),16,16};
        for(int i=0;i<2000;++i){ const double f=values[i%7]; now+=16; int next=c.Update(S{now,f,0,120,0,0,4,count,1,1,2});
            if(next<1||next>4)++badv;
            count=next; }
        Check(badv==0 && std::isfinite(c.PresentedFps()),"invalid frame times keep a valid count");
    }
    // 5. Lowering the slider below the current count is obeyed on the next frame.
    {
        XeFG_DynamicCount c; double now=1000; int count=1;
        for(int i=0;i<3000;++i){now+=8;count=c.Update(S{now,8,0,500,0,0,5,count,1,1,2});}
        now+=8; const int next=c.Update(S{now,8,0,500,0,0,2,count,1,1,2});
        Check(next<=2,"slider reduction is applied immediately");
    }
    std::printf("failures=%d\n",failed); return failed?1:0;
}
