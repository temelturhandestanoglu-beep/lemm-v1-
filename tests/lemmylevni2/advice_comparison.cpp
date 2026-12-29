#include <menu/GameAdviceTrial.h>
#include <cassert>
#include <iostream>
using namespace GameAdvice;
int main()
{
    using namespace LemmyBench222;
    // A synthetic producer emits two extra frames per real input. Count only the real intervals.
    Meter m;
    assert(m.Begin(Source::Xe, 1, false, false, true));
    const auto id = m.Token();
    m.Model(id, 1, true, false, 8, 1280, 720, 0, 1);
    for (unsigned i=0; i<=4500; ++i)
    {
        const auto time = m.Start() + i*20000;
        m.Model(id, time, true, false, 8, 1280, 720, 0, 2+i);
        m.Add(id, Source::Xe, &m, time, 2, 3);
    }
    Samples input;
    assert(m.Finish(&input));
    const auto report=input.Summarize();
    assert(report.usable && report.generated==9000 && report.fps==50);
    assert(report.epoch==8 && report.width==1280 && report.height==720 && report.route==0);
    const auto cost=Cost(report);
    assert(cost.mean==20 && cost.p99==20 && cost.count==4500);
    for(int i=0;i<7;++i)
    {
        auto r=report;
        switch(i)
        {
        case 0: r.delayed++; break;
        case 1: r.host=true; break;
        case 2: r.needsModel=false; break;
        case 3: r.usable=false; break;
        case 4: r.kind=Source::Off; break;
        case 5: r.validModel--; break;
        case 6: r.p99=0; break;
        }
        assert(!Cost(r).count);
    }
    Choice a {};
    a.mode=1; a.passes=1; a.power=3.f; a.amount=1.f;
    assert(Suggest(Stop::None,a,0,{}).field==Field::None);
    assert(Suggest(Stop::None,a,0,cost).field==Field::Power);
    assert(Suggest(Stop::None,a,Bit(Field::Power),cost).field==Field::None);
    assert(Suggest(Stop::Colour,a,0,cost).field==Field::None);
    auto noisy=cost; noisy.gaps=1;
    assert(Suggest(Stop::None,a,0,noisy).field==Field::None);
    a.power=2.f;
    assert(Suggest(Stop::None,a,0,cost).field==Field::None);
    a.mode=0;
    assert(Suggest(Stop::None,a,0,cost).field==Field::Pass);
    a.variant=1;
    assert(Suggest(Stop::None,a,0,cost).field==Field::None);
    std::cout<<"PASS real callback times exclude extra frames, missing evidence and locks veto proposals\n";
}
