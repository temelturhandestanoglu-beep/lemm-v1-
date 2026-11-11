#include "../OptiScaler/telemetry/ModelComparison.h"
#include <cassert>
#include <cmath>
#include <clocale>
#include <iostream>
#include <limits>
using namespace Lemmylevni::Telemetry;
int main(int argc, char** argv)
{
    // JSON must remain valid when Windows/game code changes the process locale.
    if (argc > 1) assert(std::setlocale(LC_NUMERIC, argv[1]));
    ModelCapture run; Snapshot s;
    assert(!run.Start("A", s, 100));
    s.enabled = true; s.context = 1;
    assert(!run.Start("A", s, 100));
    s.neuralMs = {true, 5}; s.neuralSampleAt = 90;
    assert(run.Start("Türkçe \"A\"\n", s, 100));
    run.Observe(s, 100); assert(run.Count() == 0);
    for (int i=1;i<=120;++i) {
        s.neuralMs = {true, double(i)}; s.neuralSampleAt = 100+i;
        run.Observe(s, 100+i); run.Observe(s, 100+i); // duplicate observation is never an extra sample
    }
    assert(run.Count() == 120 && run.State() == CaptureState::Complete);
    auto stats=run.Statistics();
    assert(stats.known && stats.mean == 60.5 && stats.median == 60.5 && stats.p95 == 114 && stats.maximum == 120);
    auto json=run.Json();assert(json.find("\"model_identity_verified\":false")!=json.npos);
    assert(json.find("Türkçe \\\"A\\\"\\u000a")!=json.npos);
    std::cout << json << '\n';
    assert(run.Start("A",s,300));
    s.context=2;run.Observe(s,301);
    assert(run.State()==CaptureState::ContextChanged&&!run.Statistics().known&&run.Count()==0);
    assert(run.Start("aynı bağlam yeni kaynak",s,350));
    ++s.sourceEpoch;run.Observe(s,351);
    assert(run.State()==CaptureState::ContextChanged&&!run.Statistics().known&&run.Count()==0);
    assert(run.Start("B",s,400));s.enabled=false;run.Observe(s,401);
    assert(run.State()==CaptureState::Disabled&&!run.Statistics().known);
    s.enabled=true;assert(run.Start("B",s,500));
    s.neuralSampleAt=501;s.neuralMs.value=std::numeric_limits<double>::quiet_NaN();run.Observe(s,501);
    assert(run.Count()==0);s.neuralMs.value=4;s.neuralSampleAt=700;run.Observe(s,600);assert(run.Count()==0);
    s.neuralSampleAt=501;run.Observe(s,2600);assert(run.Count()==0); // stale
    run.Observe(s,30501);assert(run.State()==CaptureState::TimedOut&&!run.Statistics().known);
    s.neuralMs={true,4};assert(run.Start("B",s,31000));
    for(int i=1;i<=30;++i){s.neuralSampleAt=31000+i;run.Observe(s,31000+i);}
    run.Stop();assert(run.Statistics().known&&run.Statistics().median==4);
    std::string longLabel(94,'a');longLabel+="ş";longLabel+='z';
    assert(run.Start(longLabel,s,32000));assert(run.Label()==std::string(94,'a'));
    run.Stop();assert(!run.Statistics().known);
    assert(!run.Start("bad",s,std::numeric_limits<double>::quiet_NaN()));
    std::cerr << "PASS CPU model-capture contracts: completed evidence only, bounded samples, no duplicates, context/disable cancellation, stale/NaN rejection, statistics, locale-independent JSON and UTF-8\n";
}
