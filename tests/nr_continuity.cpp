#include "../OptiScaler/telemetry/NrContinuity.h"
#include <cassert>
#include <cstring>
#include <thread>
using namespace Lemmylevni::NrContinuity;
int main() {
 Recorder r;
 assert(r.Read(0).frames==0);
 Observation o{};o.context=1;o.at=0;o.outcome=Outcome::SubmittedReal;
 r.Observe(o);auto s=r.Read(1);assert(s.frames==1&&s.real==1&&!s.stale);
 o.at=10;o.outcome=Outcome::NoOutput;o.detail="runtime busy";r.Observe(o);
 o.at=20;o.resetFlags=GuideReset;r.Observe(o);
 s=r.Read(21);assert(s.skipped==2&&s.maxSkipStreak==2&&s.guideResets==1);
 o.at=30;o.outcome=Outcome::SubmittedBypass;o.resetFlags=0;r.Observe(o);
 s=r.Read(31);assert(s.bypass==1&&s.real==1&&s.skipped==2);
 o.at=40;o.outcome=Outcome::SubmittedUnknown;r.Observe(o);
 s=r.Read(41);assert(s.unknown==1&&s.real==1); // submission is not proof of NR execution
 o.at=50;o.outcome=Outcome::SubmittedReal;r.Observe(o);
 s=r.Read(51);assert(s.skipStreak==0&&s.maxSkipStreak==2);
 assert(std::strcmp(s.lastProblem.data(),"runtime busy")==0);
 assert(r.Read(3000).stale);
 o.context=2;o.at=60;r.Observe(o);s=r.Read(60);assert(s.context==2&&s.frames==1&&s.skipped==0);
 o.at=59;r.Observe(o);assert(r.Read(60).frames==1); // reject backwards samples
 o.at=70;o.outcome=Outcome::Off;r.Observe(o);s=r.Read(71);assert(s.off==1&&s.skipped==0);
 o.context=0;o.at=80;r.Observe(o);assert(r.Read(80).frames==2);
 char longText[400];std::memset(longText,'x',399);longText[399]=0;
 o.context=2;o.at=90;o.outcome=Outcome::SubmissionFailed;o.detail=longText;r.Observe(o);
 s=r.Read(91);assert(s.lastProblem.back()==0&&s.skipped==1);
 assert(s.frames==s.real+s.bypass+s.unknown+s.off+s.skipped);
 Recorder concurrent;
 std::thread writer([&]{ Observation e{};e.context=7;e.outcome=Outcome::SubmittedReal;
   for(unsigned i=0;i<10000;++i){e.at=i;concurrent.Observe(e);} });
 for(unsigned i=0;i<10000;++i){auto v=concurrent.Read(i);assert(v.frames==v.real);}
 writer.join();assert(concurrent.Read(10000).real==10000);
 o.at=100;o.resetFlags=GuideReset|SourceReset|FoveationReset|NrEnabledReset;o.sceneCut=true;
 r.Observe(o);s=r.Read(101);assert(s.guideResets==1&&s.sourceResets==1&&s.foveationResets==1&&s.nrOnResets==1&&s.sceneCuts==1);

 Recorder timed;
 Observation t{};t.context=19;t.source=33;t.generation=1;t.outcome=Outcome::SubmittedReal;
 t.at=100;t.cpuStartNs=100000000;t.cpuTotalUs=18700;t.waitUs=100;t.guideUs=200;t.recordUs=300;t.submitUs=100;
 t.completionWaitUs=18000;t.completionWaited=true;
 t.resultKnown=true;t.resultInputAt=100;t.resultFrame=7;timed.Observe(t);
 auto latest=timed.Latest();assert(latest.context==19&&latest.source==33&&latest.generation==1);
 assert(latest.cpuStartNs==100000000&&latest.guideUs==200&&latest.completionWaitUs==18000);
 assert(latest.detail==nullptr); // no borrowed text survives the recording call
 auto m=timed.Read(105);assert(m.resultAgeKnown&&m.resultAgeMs==5&&m.resultFrame==7);
 assert(m.intervalCount==0&&m.cpuTotalUs==18700&&m.waitUs==100);
 assert(m.completionWaitUs==18000&&m.completionWaitMaxUs==18000&&m.completionWaited);
 for(unsigned i=1;i<=300;++i){t.at=100+i*10;t.cpuStartNs=100000000ull+i*10000000ull;t.resultInputAt=t.at;timed.Observe(t);}
 m=timed.Read(t.at);assert(m.intervalCount==240&&m.intervalP95Ms==10&&m.intervalMaxMs==10);
 t.at+=10;t.cpuStartNs+=10000000;t.resetFlags=GuideReset|SourceReset;t.resultKnown=false;timed.Observe(t);
 m=timed.Read(t.at);assert(!m.resultAgeKnown&&m.lastResetFlags==(GuideReset|SourceReset)&&m.lastResetAt==t.at);
 t.generation=2;t.at+=10;t.cpuStartNs+=10000000;t.resetFlags=0;timed.Observe(t);
 assert(timed.Read(t.at).intervalCount==0); // source epoch never inherits timing history
 t.at+=4000;t.cpuStartNs+=4000000000ull;timed.Observe(t);
 assert(timed.Read(t.at).intervalCount==0); // paused sampling is not a frame time
 t.at+=10;t.cpuStartNs+=10000000;t.resultKnown=true;t.resultInputAt=t.at+1;timed.Observe(t);
 assert(!timed.Read(t.at).resultAgeKnown); // future/foreign result provenance rejected
 t.at+=10;t.cpuStartNs+=10000000;t.resultInputAt=t.at;t.outcome=Outcome::SubmittedBypass;timed.Observe(t);
 assert(!timed.Read(t.at).resultAgeKnown); // zero passes do not masquerade as a new NR result
 t.at+=10;t.cpuStartNs+=10000000;t.outcome=Outcome::SubmittedReal;timed.Observe(t);
 assert(!timed.Read(t.at+2001).resultAgeKnown);assert(!timed.Read(t.at-1).resultAgeKnown);
 Recorder hitch;Observation h{};h.context=1;h.at=1;h.cpuStartNs=1;h.waitUs=50000;h.cpuTotalUs=51000;hitch.Observe(h);
 h.at=2;h.cpuStartNs=10000001;h.waitUs=10;h.cpuTotalUs=100;hitch.Observe(h);
 auto hs=hitch.Read(2);assert(hs.waitUs==10&&hs.waitMaxUs==50000&&hs.cpuMaxUs==51000&&hs.stageSamples==2);
 for(int i=0;i<240;++i){h.at++;h.cpuStartNs+=10000000;hitch.Observe(h);}
 hs=hitch.Read(h.at);assert(hs.waitMaxUs==10&&hs.cpuMaxUs==100&&hs.stageSamples==240);
 h.completionWaited=false;h.completionWaitUs=0;h.at++;h.cpuStartNs+=10000000;hitch.Observe(h);
 hs=hitch.Read(h.at);assert(!hs.completionWaited&&hs.completionWaitUs==0);

 // Independent nearest-rank bounds verified for all supported window sizes.
 for(unsigned count=1;count<=240;++count){Recorder ranks;Observation q{};q.context=1;q.cpuStartNs=1000000;q.at=1;ranks.Observe(q);
  for(unsigned step=1;step<=count;++step){q.cpuStartNs+=step*1000000ull;q.at+=step;ranks.Observe(q);}
  auto rs=ranks.Read(q.at);assert(rs.intervalCount==count);assert(rs.intervalP95Ms==(count*95+99)/100);}
}
