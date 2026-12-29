// g++ -std=c++20 -I OptiScaler tests/lemmylevni2/game_advisor.cpp -o /tmp/oyun && /tmp/oyun
#include <cassert>
#include <iostream>
#include <menu/GameAdvice.h>

int main()
{
    using namespace DlssNr::Status222;
    using namespace GameAdvice;
    assert(SharedHost("OpTiScAlErDX9Host.EXE"));
    assert(!SharedHost("CoDWaW.exe"));
    assert(Leaf("C:\\Library\\A\\cronos.exe") == "cronos.exe");
    assert(Leaf("/test/game.exe") == "game.exe");
    View v {};
    v.valid = v.modelKnown = true;
    v.generation = v.model.epoch = 2;
    v.model.frames = 42; v.model.pass = 7; v.model.optimized = 1;
    auto& f = v.frame;
    f.path = Path::Present; f.width = 1920; f.height = 1080;
    Series series;
    auto sample = [&](unsigned seq, uint64_t now) {
        v.stamp = v.model.when = now;
        f.Confirm(Result(true, true, false, seq, seq, seq, 0));
        return series.Observe(v, now, 1);
    };
    for (int repeat=0; repeat<50; ++repeat) assert(!sample(1,1000));
    assert(!sample(2,1200));
    assert(sample(3,1400));
    assert(Recommend(v, true, 2.f) == Advice::FinalImage);
    assert(Recommend(v, true, 3.f) == Advice::CompareTwo);
    assert(Recommend(v, false, 2.f) == Advice::KeepChoice);
    assert(!series.Observe(v,2400,1)); // stale
    f.path=Path::Before; f.motion=f.realDepth=true;
    assert(!sample(4,2600)); assert(!sample(5,2800)); assert(sample(6,3000));
    assert(Recommend(v,true,2.f) == Advice::Guided);
    f.barriers=TemporalOff; assert(Recommend(v,true,2.f)==Advice::NoGuides);
    f.barriers=DirectionUnknown; assert(Recommend(v,true,2.f)==Advice::NoGuides);
    f.barriers=0;
    f.width=1280; assert(!sample(7,3200));
    f.foveated=true; assert(!sample(8,3400)); assert(!sample(9,3600)); assert(sample(10,3800));
    assert(Recommend(v,true,2.f)==Advice::Foveated);
    f.realDepth=false; assert(!sample(11,4000));
    f.foveated=false; assert(Recommend(v,true,2.f)==Advice::NoGuides);
    f.path=Path::After; f.realDepth=true; assert(Recommend(v,true,2.f)==Advice::AfterScale);
    v.model.optimized=0; assert(Recommend(v,true,2.f)==Advice::KeepModel);
    v.model.optimized=1; f.realDepth=false;
    assert(!sample(12,4200)); assert(!sample(13,4400)); assert(sample(14,4600));
    assert(!series.Observe(v,4600,2)); // changed requested settings
    for (int i=0; i<12; ++i) {
        View q=v;
        switch(i) {
        case 0: q.model.building=true; break;
        case 1: q.model.failed=true; break;
        case 2: q.modelKnown=false; break;
        case 3: q.model.epoch++; break;
        case 4: q.valid=false; break;
        case 5: q.frame.receipt.output=Output::Delayed; break;
        case 6: q.frame.receipt.output=Output::Bypass; break;
        case 7: q.frame.receipt.source++; break;
        case 8: q.frame.barriers=Cut; break;
        case 9: q.frame.width=0; break;
        case 10: q.model.smallOptimized=1; break;
        case 11: q.frame.receipt.submitted=false; break;
        }
        assert(!Usable(q,4600));
    }
    assert(!sample(2,4800)); assert(!sample(3,5000)); assert(sample(4,5200));
    f.stream++; assert(!sample(5,5400)); assert(!sample(6,5600)); assert(sample(7,5800));
    v.generation++; v.model.epoch++; assert(!sample(1,6000));
    assert(!sample(2,6200)); assert(!sample(3,7300));
    // The active network is polled separately. Reject impossible and regressing evidence.
    v.model.optimized = 5;
    assert(!Usable(v,7300));
    v.model.optimized = 1;
    f.path = static_cast<Path>(99);
    assert(!Usable(v,7300));
    f.path = Path::Before;
    assert(!sample(4,7500)); assert(!sample(5,7700)); assert(sample(6,7900));
    v.model.architecture++;
    assert(!sample(7,8100));
    assert(!sample(8,8300)); assert(sample(9,8500));
    v.model.when = 8400;
    assert(!series.Observe(v,8510,1));
    std::cout << "PASS game advisor: identity, settings, evidence, paths, invalidation\n";
}
