#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <algorithm>
#include <chrono>

// CPU admission evidence only: neither GPU completion nor display scanout.
// Records calls to the legacy final-image NR path, not all game Presents.
namespace Lemmylevni::NrContinuity {
enum class Outcome : unsigned { Off, SubmittedReal, SubmittedBypass, SubmittedUnknown,
    RuntimeUnavailable, NoOutput, ConsumerFailed, SubmissionFailed, Stopped, Timeout,
    UnsupportedFormat, Resize, Exception, QueueBusy, Count };
enum Reset : unsigned { GuideReset=1, SourceReset=2, FoveationReset=4, NrEnabledReset=8 };
inline const char* Name(Outcome v) {
 switch(v) {
 case Outcome::Off:return "NR kapalı";
 case Outcome::SubmittedReal:return "NR işi gönderildi; gerçek geçiş bildirildi";
 case Outcome::SubmittedBypass:return "İş gönderildi; gerçek NR geçişi yok";
 case Outcome::SubmittedUnknown:return "İş gönderildi; NR geçişi doğrulanamadı";
 case Outcome::RuntimeUnavailable:return "NR çalışma zamanı hazır değil";
 case Outcome::NoOutput:return "Bu çağrıda NR çıktısı alınamadı";
 case Outcome::ConsumerFailed:return "NR çıktısı tüketiciye bağlanamadı";
 case Outcome::SubmissionFailed:return "NR gönderimi doğrulanamadı";
 case Outcome::Stopped:return "İşlem yolu durduruldu";
 case Outcome::QueueBusy:return "Önceki NR işi sürüyor; bu kare bütçe nedeniyle atlandı";
 case Outcome::Timeout:return "Önceki GPU işi bekleme sınırını aştı";
 case Outcome::UnsupportedFormat:return "Görüntü biçimi desteklenmiyor";
 case Outcome::Resize:return "Boyut/biçim değişimi bekleniyor";
 default:return "İşlem tamamlanmadan çıkıldı";
 }
}
inline std::uint64_t CpuNowNs() {
 return static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(
     std::chrono::steady_clock::now().time_since_epoch()).count());
}
inline std::uint64_t ElapsedUs(std::uint64_t start) {const auto now=CpuNowNs();return now>=start?(now-start)/1000:0;}
struct CpuSpan {
 std::uint64_t& output;std::uint64_t start=CpuNowNs();
 explicit CpuSpan(std::uint64_t& target):output(target){}
 ~CpuSpan(){output=ElapsedUs(start);}
};
struct Observation {
 std::uintptr_t context=0,source=0;std::uint64_t at=0,generation=0;
 unsigned width=0,height=0,format=0,resetFlags=0;bool sceneCut=false,flowValid=false;
 std::uint64_t cpuStartNs=0,cpuTotalUs=0,waitUs=0,guideUs=0,recordUs=0,submitUs=0,completionWaitUs=0;
 bool completionWaited=false;
 // Provenance of the CPU-submitted current input. This is NOT a completed/displayed GPU result.
 bool resultKnown=false;std::uint64_t resultInputAt=0,resultFrame=0;
 Outcome outcome=Outcome::Exception;const char* detail=nullptr;
 std::uint64_t frameSequence=0; // Exact FrameProvenance token assigned to this Render attempt.
};
struct Snapshot {
 std::uintptr_t context=0,source=0;std::uint64_t at=0,generation=0;
 std::uint64_t frames=0,real=0,bypass=0,unknown=0,off=0,skipped=0;
 std::uint64_t skipStreak=0,maxSkipStreak=0,guideResets=0,sourceResets=0,foveationResets=0,nrOnResets=0,sceneCuts=0;
 std::array<std::uint64_t,static_cast<unsigned>(Outcome::Count)> reasons{};
 unsigned width=0,height=0,format=0;bool stale=true,flowValid=false;
 std::uint64_t cpuTotalUs=0,waitUs=0,guideUs=0,recordUs=0,submitUs=0,completionWaitUs=0;
 bool completionWaited=false;
 std::uint64_t resultInputAt=0,resultAgeMs=0,resultFrame=0,lastResetAt=0;
 std::uint64_t cpuMaxUs=0,waitMaxUs=0,guideMaxUs=0,recordMaxUs=0,submitMaxUs=0,completionWaitMaxUs=0;unsigned stageSamples=0;
 unsigned lastResetFlags=0,intervalCount=0;bool resultAgeKnown=false;
 double intervalP50Ms=0,intervalP95Ms=0,intervalMaxMs=0;
 Outcome outcome=Outcome::Exception;std::array<char,256> lastProblem{};std::uint64_t lastProblemAt=0;
};
class Recorder {
 mutable std::mutex mutex;Snapshot state{};
 Observation latest{};
 std::array<double,240> intervals{};unsigned intervalCount=0,intervalNext=0;
 std::uint64_t previousStart=0;
 struct Stages {std::uint64_t total=0,wait=0,guide=0,record=0,submit=0,completionWait=0;};
 std::array<Stages,240> stages{};unsigned stageCount=0,stageNext=0;
 public:
 void Observe(const Observation& o) {
  if(!o.context||o.outcome>=Outcome::Count)return;
  std::lock_guard guard(mutex);
  if(state.context==o.context && state.frames && o.at<state.at)return;
  const bool changed=state.context!=o.context || state.source!=o.source || state.generation!=o.generation;
  latest=o;latest.detail=nullptr; // never retain the caller's borrowed string
  if(changed){intervalCount=intervalNext=stageCount=stageNext=0;previousStart=0;}
  if(state.context!=o.context)state={};
  if(previousStart && o.cpuStartNs>previousStart) {
   const auto elapsed=o.cpuStartNs-previousStart;
   if(elapsed<=2000000000ull) {
    intervals[intervalNext]=static_cast<double>(elapsed)/1000000.;intervalNext=(intervalNext+1)%intervals.size();
    if(intervalCount<intervals.size())++intervalCount;
   } else {intervalCount=intervalNext=stageCount=stageNext=0;}
  }
  previousStart=o.cpuStartNs;
  stages[stageNext]={o.cpuTotalUs,o.waitUs,o.guideUs,o.recordUs,o.submitUs,o.completionWaitUs};
  stageNext=(stageNext+1)%stages.size();if(stageCount<stages.size())++stageCount;
  state.cpuTotalUs=o.cpuTotalUs;state.waitUs=o.waitUs;state.guideUs=o.guideUs;
  state.recordUs=o.recordUs;state.submitUs=o.submitUs;
  state.completionWaitUs=o.completionWaitUs;state.completionWaited=o.completionWaited;
  state.resultAgeKnown=o.resultKnown && o.outcome==Outcome::SubmittedReal && o.resultInputAt<=o.at;
  state.resultInputAt=o.resultInputAt;state.resultFrame=o.resultFrame;
  if(o.resetFlags){state.lastResetFlags=o.resetFlags;state.lastResetAt=o.at;}
  state.context=o.context;state.source=o.source;state.generation=o.generation;state.at=o.at;
  state.width=o.width;state.height=o.height;state.format=o.format;state.flowValid=o.flowValid;
  state.outcome=o.outcome;++state.frames;++state.reasons[static_cast<unsigned>(o.outcome)];
  state.guideResets+=(o.resetFlags&GuideReset)!=0;state.sourceResets+=(o.resetFlags&SourceReset)!=0;
  state.foveationResets+=(o.resetFlags&FoveationReset)!=0;state.nrOnResets+=(o.resetFlags&NrEnabledReset)!=0;
  state.sceneCuts+=o.sceneCut;
  if(o.outcome==Outcome::Off){++state.off;state.skipStreak=0;}
  else if(o.outcome==Outcome::SubmittedReal){++state.real;state.skipStreak=0;}
  else if(o.outcome==Outcome::SubmittedBypass){++state.bypass;state.skipStreak=0;}
  else if(o.outcome==Outcome::SubmittedUnknown){++state.unknown;state.skipStreak=0;}
  else {
   ++state.skipped;++state.skipStreak;
   if(state.skipStreak>state.maxSkipStreak)state.maxSkipStreak=state.skipStreak;
   const char* why=o.detail&&*o.detail?o.detail:Name(o.outcome);
   state.lastProblem.fill(0);std::strncpy(state.lastProblem.data(),why,state.lastProblem.size()-1);
   state.lastProblemAt=o.at;
  }
 }
 Observation Latest() const {
  std::unique_lock lock(mutex,std::try_to_lock);
  return lock ? latest : Observation{};
 }
 Snapshot Read(std::uint64_t now) const {
  Snapshot copy;std::array<double,240> samples;std::array<Stages,240> stageCopy;
  {std::lock_guard guard(mutex);copy=state;samples=intervals;copy.intervalCount=intervalCount;stageCopy=stages;copy.stageSamples=stageCount;}
  for(unsigned i=0;i<copy.stageSamples;++i){const auto& x=stageCopy[i];
   copy.completionWaitMaxUs=std::max(copy.completionWaitMaxUs,x.completionWait);
   copy.cpuMaxUs=std::max(copy.cpuMaxUs,x.total);copy.waitMaxUs=std::max(copy.waitMaxUs,x.wait);
   copy.guideMaxUs=std::max(copy.guideMaxUs,x.guide);copy.recordMaxUs=std::max(copy.recordMaxUs,x.record);copy.submitMaxUs=std::max(copy.submitMaxUs,x.submit);
  }
  copy.stale=!copy.frames||now<copy.at||now-copy.at>2000;
  copy.resultAgeKnown=copy.resultAgeKnown&&!copy.stale&&now>=copy.resultInputAt;
  copy.resultAgeMs=copy.resultAgeKnown?now-copy.resultInputAt:0;
  if(copy.intervalCount) {
   std::sort(samples.begin(),samples.begin()+copy.intervalCount);
   copy.intervalP50Ms=samples[(copy.intervalCount-1)/2];
   copy.intervalP95Ms=samples[(copy.intervalCount*95+99)/100-1];
   copy.intervalMaxMs=samples[copy.intervalCount-1];
  }
  return copy;
 }
};
inline Recorder Published;
}
