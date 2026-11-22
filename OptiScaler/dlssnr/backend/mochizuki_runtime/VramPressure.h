#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <mutex>
namespace Lemmylevni::VramPressure {
constexpr std::uint64_t Add(std::uint64_t a,std::uint64_t b){return a>UINT64_MAX-b?UINT64_MAX:a+b;}
constexpr std::uint64_t RecoveryMargin(std::uint64_t need) {
 return std::clamp<std::uint64_t>(need/32,4ull<<20,64ull<<20);
}
constexpr bool RecoveryFits(std::uint64_t need,std::uint64_t available) {
 return available>=need && available-need>=RecoveryMargin(need);
}
constexpr std::uint64_t RetryDelay(unsigned failures){return failures<=1?10000:failures==2?20000:failures==3?40000:60000;}
constexpr bool RetiredReady(std::uint64_t produced,std::uint64_t finished,std::uint64_t producerTarget,std::uint64_t consumerTarget){
 return produced!=UINT64_MAX&&finished!=UINT64_MAX&&produced>=producerTarget&&finished>=consumerTarget;
}
struct Key {std::uint64_t need=0;unsigned width=0,height=0;std::uintptr_t purpose=0;bool operator==(const Key&)const=default;};
enum class Decision {Admit,Unknown,Insufficient,RecoveryMargin};
class Gate {
 struct Slot {Key key{};bool used=false,pressure=false;};
 std::array<Slot,8> slots{};unsigned next=0;std::mutex mutex;
 public:
 Decision Check(Key key,std::uint64_t available,bool known,bool preview=false){
  if(!known)return Decision::Unknown;
  std::lock_guard lock(mutex);Slot* slot=nullptr;
  for(auto& s:slots)if(s.used&&s.key==key){slot=&s;break;}
  if(!slot){slot=&slots[next++%slots.size()];*slot={key,true,false};}
  if(available<key.need){slot->pressure=true;return Decision::Insufficient;}
  // Recovery only, never an extra charge on a running model. 4..64 MiB
  // prevents allocation/rebuild oscillation at the exact budget boundary.
  if(slot->pressure&&!RecoveryFits(key.need,available))return Decision::RecoveryMargin;
  if(!preview)slot->pressure=false;return Decision::Admit;
 }
};
}
