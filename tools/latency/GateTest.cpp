#include "Gate.h"
#include <cassert>
#include <cstdio>

int main()
{
    latency::Gate g;
    for (int n=0;n<5000;++n)
    {
        g.observe(true,2,33.,29.,0);
        if (n<90) assert(!g.budget);
        assert(g.budget>=0 && g.budget<=.8);
    }
    assert(g.budget==.8);
    for (int i=0;i<6;++i)
    {
        g.observe(i!=0,i==1?3:2,i==2?18:33,i==3?.2:29,i==4?2:0);
        if (i==5) g.observe(true,1,33.,29.,0);
        assert(!g.budget);
        for(int n=0;n<250;++n) g.observe(true,2,33.,29.,0);
        assert(g.budget==.8);
    }
    for (int n=0;n<5000;++n)
    {
        g.observe(true,2,16.67,6,0);
        assert(!g.budget);
    }
    for (int n=0;n<5000;++n)
    {
        g.observe(true,2,33,19.99,0);
        assert(!g.budget);
    }
    for (int n=0;n<5000;++n)
    {
        g.observe(true,2,29.99,25,0);
        assert(!g.budget);
    }
    // Smooth but short cadences that were vulnerable to CPU stalls in E2.
    for (double period : {3000./144., 4000./165.})
        for (int n=0;n<5000;++n)
        {
            g.observe(true, 3, period, period-4, 0.);
            assert(!g.budget);
        }
    for (double invalid : {NAN, INFINITY, -INFINITY, -1.f})
    {
        g.observe(true,2,33,29,invalid);
        assert(!g.budget);
    }
    // Matched synthetic workload. Hold only in a known idle interval and check every deadline.
    int count=0;
    for (int hz:{60,120,144,165})
        for (int m:{2,3,4,6,8})
        {
            g.reset();
            double period=1000.*m/hz;
            for(int n=0;n<50000;++n)
            {
                double slack=period-7-((n%83==0)?2.:0.);
                double wait=g.budget;
                assert(wait<=.8 && wait<=slack);
                g.observe(true,m,period,slack-wait,wait);
                count+=wait>0;
            }
        }
    assert(count>0);
    printf("Gate passed: 1000000 synthetic source frames, %d waits inside slack\n",count);
}
