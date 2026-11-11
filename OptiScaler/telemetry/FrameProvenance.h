#pragma once
#include <array>
#include <cstdint>
#include <mutex>

// CPU-observed provenance. A covering consumer fence proves completion of the
// ordered NR work, not the time at which it completed or physical scanout.
namespace Lemmylevni::FrameProvenance {
struct Token {
 std::uintptr_t owner=0;std::uint64_t source=0,generation=0,sequence=0,inputAt=0;
 bool operator==(const Token&) const = default;
};
struct Entry {
 Token token{};std::uint64_t fence=0,runtimeFrame=0,observedAt=0,sdkId=0,handoffAt=0,presentAt=0;
 bool realNr=false,complete=false,presentSucceeded=false;
};
struct Snapshot {Entry current{},completed{};bool ageKnown=false,stale=true;std::uint64_t ageMs=0;};
class Recorder {
 mutable std::mutex mutex;
 std::array<Entry,64> entries{};Token current{};std::uint64_t sequence=0;
 Entry* Find(Token t){if(!t.sequence)return nullptr;auto& e=entries[t.sequence%entries.size()];return e.token==t?&e:nullptr;}
 static bool SameSource(Token a,Token b){return a.owner==b.owner&&a.source==b.source&&a.generation==b.generation;}
 public:
 Token Begin(std::uintptr_t owner,std::uint64_t source,std::uint64_t generation,std::uint64_t at){
  std::lock_guard lock(mutex);
  if(!owner||sequence==UINT64_MAX)return {};
  current={owner,source,generation,++sequence,at};entries[sequence%entries.size()]={current};return current;
 }
 bool Submitted(Token t,std::uint64_t fence,bool realNr,std::uint64_t runtimeFrame){
  std::lock_guard lock(mutex);auto* e=Find(t);
  if(!e||!fence||fence==UINT64_MAX||e->fence)return false;
  e->fence=fence;e->realNr=realNr&&runtimeFrame!=0;e->runtimeFrame=runtimeFrame;return true;
 }
 void Completed(std::uintptr_t owner,std::uint64_t fence,std::uint64_t observedAt){
  if(fence==UINT64_MAX)return;
  std::lock_guard lock(mutex);
  for(auto& e:entries)if(e.token.owner==owner&&e.fence&&e.fence<=fence&&!e.complete&&observedAt>=e.token.inputAt){
   e.complete=true;e.observedAt=observedAt;
  }
 }
 bool Handoff(Token t,std::uint64_t sdkId,std::uint64_t at){
  std::lock_guard lock(mutex);auto* e=Find(t);
  if(!e||t!=current||!e->fence||!sdkId||at<t.inputAt)return false;
  e->sdkId=sdkId;e->handoffAt=at;return true;
 }
 bool Present(Token t,std::uint64_t at,bool succeeded){
  std::lock_guard lock(mutex);auto* e=Find(t);
  if(!e||t!=current||!e->sdkId||at<e->handoffAt)return false;
  e->presentAt=at;e->presentSucceeded=succeeded;return true;
 }
 Snapshot Read(std::uint64_t now)const{
  std::lock_guard lock(mutex);Snapshot out;
  if(!current.sequence)return out;
  out.current=entries[current.sequence%entries.size()];
  for(const auto& e:entries)if(SameSource(e.token,current)&&e.complete&&e.realNr&&e.token.sequence>out.completed.token.sequence)out.completed=e;
  out.stale=now<current.inputAt||now-current.inputAt>2000;
  out.ageKnown=!out.stale&&out.completed.token.sequence&&now>=out.completed.observedAt&&now>=out.completed.token.inputAt;
  if(out.ageKnown)out.ageMs=now-out.completed.token.inputAt;
  return out;
 }
};
inline Recorder Published;
}
