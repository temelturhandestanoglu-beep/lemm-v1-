// Paired discrete-event model. All times in milliseconds. This is not a device benchmark.
#include "../../tools/latency/Gate.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>

struct Run
{
    latency::Gate gate;
    long long waits = 0, late = 0;
    double post = 0, reply = 0, prevNr = 0, gpu = 0, first = 0, previous = 0;
    double excess = 0, squared = 0, longest = 0, duration = 0, eventSum = 0;
    std::vector<double> samples;

    void Frame(double t, int m, int q, double game, double nr, double capture, double fg, bool valid, bool active)
    {
        const double wait = active && valid ? gate.budget : 0;
        const double sample = post + wait;
        const double ready = sample + game;
        const double collected = std::max(ready, reply);
        const double sent = collected + capture;
        const double nextNr = std::max(sent + .35, gpu) + nr;
        const double done = nextNr + fg;
        const double display = std::max(first + m*t, std::ceil(done/t - 1e-7)*t);
        // q is hypothetical release lead in output intervals, not DXGI buffer count.
        const double ack = std::max({sent + .35, prevNr, display - q*t});
        const double slack = std::max(0., reply-ready);
        const double elapsed = collected-post;
        gate.observe(valid, m, elapsed, slack, wait);
        assert(std::isfinite(gate.budget) && gate.budget >= 0 && gate.budget <= .8);
        if (!valid || slack < 20 || elapsed < 30 || elapsed > 100)
            assert(!gate.budget);
        if (!samples.empty())
        {
            const double extra = display - first - m*t;
            const double step = sample - previous;
            assert(extra >= -1e-7 && step > 0);
            excess += extra;
            squared += extra*extra;
            if (extra > .5*t) ++late;
            if (wait > 0) ++waits;
            longest = std::max(longest,extra);
            eventSum += step*(display-sample+.5*step);
            duration += step;
        }
        samples.push_back(display-sample);
        previous = sample;
        first = display;
        reply = ack;
        post = sent;
        gpu = done;
        prevNr = nextNr;
    }

    // Within each batch the m-1 generated intervals are nominal. All
    // deviations occur between batches. Include every interval except the
    // nonexistent interval before the first displayed frame.
    double Deviation(int m) const
    {
        const double n = double(samples.size())*m - 1;
        const double mean = excess / n;
        return std::sqrt(std::max(0.,squared/n - mean*mean));
    }

    double P95()
    {
        auto it = samples.begin() + 95*samples.size()/100 - 1;
        std::nth_element(samples.begin(),it,samples.end());
        return *it;
    }
};

int main()
{
    // Aggregate counts can hide a late frame compensated by an earlier one.
    // A vsync miss shifts the entire group, since the model spaces the
    // other outputs at exactly one refresh interval.
    long long changed = 0, stretched = 0, deferred = 0;
    long long cases = 0, frames = 0, waits = 0, worse = 0, missed = 0, dormant = 0;
    for (int suite : {0,1,2})
    {
        const bool holdout = suite==1, shock = suite==2;
        std::vector<int> hzList = shock ? std::vector<int>{60,120,144,165} : holdout ?
            std::vector<int>{50,59,72,75,85,100,119,135,150,180,200,215,225,280,300,360} :
            std::vector<int>{60,90,120,144,165,240};
        for (int hz : hzList)
        for (int m = 2; m <= 8; ++m)
        for (int q = 0; q <= 2; ++q)
        for (int load = 0; load < (shock ? 3 : 5); ++load)
        {
            if (!suite && (m == 5 || m == 7)) continue;
            std::mt19937_64 rng((shock ? 13122026 : holdout ? 841347 : 212000) + hz*1000 + m*100 + q*10 + load);
            std::normal_distribution<double> jitter(0,1);
            Run a,b;
            int n = shock ? 1000000 : holdout ? 100000 : 200000;
            long long previousShift = 0;
            a.samples.reserve(n);
            b.samples.reserve(n);
            for (int i = 0; i < n; ++i)
            {
                double game = std::max(.5,(load==4?12.:5.)+.65*jitter(rng));
                double nr = std::max(.2,(load==4?9.:6.)+.45*jitter(rng));
                double capture = std::max(.1,.55+.1*jitter(rng));
                double fg = std::max(.1,1.1+.22*(m-2)+.13*jitter(rng));
                if (shock)
                {
                    // Isolated, independent CPU stalls or simultaneous CPU + NR stalls.
                    if (load==1 && rng()%1931==0) game+=double(rng()%3400)/100.;
                    if (load==2 && rng()%1777==0)
                    {
                        nr+=3+double(rng()%1700)/100.;
                        game+=3+double(rng()%1450)/100.;
                    }
                }
                else
                {
                    if (load == 1 || load == 4)
                    {
                        if (i%41 == 0) game += 6;
                        if (i%83 == 0) nr += 7;
                    }
                    if (load == 2 && i%1237 == 0) game += 1.+double(rng()%2400)/100.;
                    if (load == 3)
                    {
                        if (i%3211 == 0) nr += 8+double(rng()%2900)/100.;
                        if (i%5511 == 0) game += 23;
                    }
                }
                const bool valid = i%4001>2 && i%19451>6;
                a.Frame(1000./hz,m,q,game,nr,capture,fg,valid,false);
                b.Frame(1000./hz,m,q,game,nr,capture,fg,valid,true);
                const auto shift = std::llround(b.first * hz / 1000.) - std::llround(a.first * hz / 1000.);
                if (!changed && !deferred && (shift > 0 || (i && shift != previousShift)))
                    std::printf("First pacing change suite=%d hz=%d M=%d q=%d load=%d i=%d shift=%lld previous=%lld\n",
                                suite,hz,m,q,load,i,shift,previousShift);
                changed += i && shift != previousShift;
                stretched += i && shift > previousShift;
                deferred += shift > 0;
                previousShift = shift;
            }
            const double p95a = a.P95(), p95b = b.P95();
            const double sda = a.Deviation(m), sdb = b.Deviation(m);
            if (shock && q==1)
                std::printf("MODEL hz=%d M=%d load=%d waits=%lld event_ms=%.6f/%.6f p95_ms=%.6f/%.6f sd_ms=%.6f/%.6f late=%lld/%lld\n",
                            hz,m,load,b.waits,a.eventSum/a.duration,b.eventSum/b.duration,
                            p95a,p95b,sda,sdb,a.late,b.late);
            if (b.late > a.late || b.squared > a.squared+.01 || b.longest > a.longest+.0001 ||
                b.eventSum/b.duration > a.eventSum/a.duration+.0001 || p95b > p95a+.0001 || sdb > sda+.0001)
            {
                ++worse;
                std::printf("Regression hz=%d M=%d q=%d load=%d late=%lld/%lld\n",hz,m,q,load,a.late,b.late);
            }
            missed += std::max(0LL,b.late-a.late);
            waits += b.waits;
            dormant += !b.waits;
            frames += n;
            ++cases;
        }
        std::printf("Cumulative paired cases=%lld frames/arm=%lld waits=%lld dormant=%lld worse=%lld extra_long=%lld\n",
                    cases,frames,waits,dormant,worse,missed);
        std::printf("Per-frame comparison: changed_intervals=%lld longer_intervals=%lld later_groups=%lld\n",
                    changed,stretched,deferred);
        std::fflush(stdout);
    }
    return cases == 2382 && frames == 510000000 && waits > 0 && !worse &&
           !changed && !stretched && !deferred ? 0 : 1;
}
