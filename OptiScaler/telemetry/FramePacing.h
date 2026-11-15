#pragma once
#include <cstdint>
#include <mutex>
#include <algorithm>
namespace Lemmylevni::FramePacing {
enum class State {Ready,Busy,Timeout,Unsafe};
constexpr unsigned WaitBudget(int chosen){return chosen<0?4000u:static_cast<unsigned>(std::clamp(chosen,0,16));}
constexpr State Classify(std::uint64_t completed,std::uint64_t target,bool uncertain,int budget){
 if(uncertain||completed==UINT64_MAX)return State::Unsafe;
 if(completed>=target)return State::Ready;
 return budget<0?State::Timeout:State::Busy;
}
struct Snapshot {std::uintptr_t owner=0;std::uint64_t at=0,calls=0,skipped=0,streak=0,maxStreak=0;int pending=-1,budget=-1;State state=State::Ready;};
class Recorder {
 mutable std::mutex mutex;Snapshot value{};
 public:
 void Observe(std::uintptr_t owner,std::uint64_t at,State state,int budget){
  std::lock_guard lock(mutex);if(value.owner!=owner)value={};
  value.owner=owner;value.at=at;value.state=state;value.budget=budget;++value.calls;
  value.pending=state==State::Ready?0:state==State::Busy||state==State::Timeout?1:-1;
  if(state==State::Busy){++value.skipped;++value.streak;value.maxStreak=std::max(value.maxStreak,value.streak);}else value.streak=0;
 }
 Snapshot Read()const{std::lock_guard lock(mutex);return value;}
};
inline Recorder Published;
}
