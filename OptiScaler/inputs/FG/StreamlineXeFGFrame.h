#pragma once
// Bounded, platform-independent metadata shared by the real SL hooks and CPU fixtures.
#include <array>
#include <cstdint>
#include <limits>
#include <optional>
#include <mutex>
#include <vector>
#include <cmath>
#include <bit>
#include "../../framegen/lifecycle/FrameBundle.h"
namespace slxefg {
inline bool Finite(float value){return (std::bit_cast<uint32_t>(value)&0x7f800000u)!=0x7f800000u;}
struct Rect { uint32_t left=0,top=0,width=0,height=0; bool operator==(const Rect&) const=default; };
inline bool ValidRect(Rect r,uint64_t w,uint32_t h) {
 return r.width && r.height && r.left<=w && r.width<=w-r.left && r.top<=h && r.height<=h-r.top;
}
inline std::optional<bool> ResolveBoolean(int value,bool explicitSetting,bool convention) {
 if(value==0)return false;
 if(value==1)return true;
 return explicitSetting?std::optional<bool>(convention):std::nullopt;
}
class InputRoute {
 enum class Mode { Undecided, Legacy, AwaitFresh, Modern };Mode mode=Mode::Undecided;uint64_t watermark=0;
 public:
 void ObserveExact(){if(mode!=Mode::Modern)mode=Mode::AwaitFresh;}
 bool HasExact()const{return mode==Mode::Modern || mode==Mode::AwaitFresh;}
 bool Exact(uint32_t token,std::optional<uint32_t> usedId=0){if(mode==Mode::Modern)return true;
  if(usedId && *usedId>watermark)watermark=*usedId;
  if(!usedId || ((mode==Mode::Legacy||mode==Mode::AwaitFresh||watermark>0) && token<=watermark)){mode=Mode::AwaitFresh;return false;}
  mode=Mode::Modern;return true;}
 bool LegacyPresent(){if(mode==Mode::Undecided)mode=Mode::Legacy;return mode==Mode::Legacy;}
 bool Legacy() const{return mode==Mode::Legacy;}
 void LegacyWork(uint64_t id){if(id>watermark)watermark=id;}
};
struct SlFrameKey { uint64_t sourceEpoch=0;uint32_t viewport=0;std::optional<uint32_t> frameToken;bool operator==(const SlFrameKey&) const=default; };
struct RecordingStamp { uintptr_t listIdentity=0;uint64_t recordingGeneration=0;uint64_t sourceEpoch=0;uint32_t sdkId=0;bool operator==(const RecordingStamp&) const=default; };
// Only lists whose full lifecycle is already observed enter this bounded book.
// No COM/SDK or owner callback is made while its mutex is held.
class RecordingBook {
 struct Entry {uintptr_t list=0,queue=0;uint64_t generation=0;bool open=false,submitted=false,ambiguous=false,inFlight=false;};
 std::array<Entry,256> entries{};uint64_t serial=0;mutable std::mutex mutex;
 Entry* Find(uintptr_t p){for(auto& e:entries)if(e.list==p)return &e;return nullptr;}
 public:
 struct Batch {uintptr_t queue=0;std::vector<RecordingStamp> stamps;};
 void Open(uintptr_t p,bool open=true){if(!p)return;std::lock_guard lock(mutex);auto* e=Find(p);if(!e)for(auto& candidate:entries)if(!candidate.list){e=&candidate;break;}
  if(e){if(serial==UINT64_MAX)*e={};else *e={p,0,++serial,open,false,false};}}
 void Close(uintptr_t p){std::lock_guard lock(mutex);if(auto* e=Find(p))e->open=false;}
 void Release(uintptr_t p){std::lock_guard lock(mutex);if(auto* e=Find(p))*e={};}
 std::optional<RecordingStamp> Snapshot(uintptr_t p){std::lock_guard lock(mutex);auto* e=Find(p);if(!e||!e->open||e->ambiguous)return {};return RecordingStamp{p,e->generation};}
 bool Current(RecordingStamp s){auto now=Snapshot(s.listIdentity);return now && now->listIdentity==s.listIdentity && now->recordingGeneration==s.recordingGeneration;}
 Batch Before(uintptr_t q,const std::vector<uintptr_t>& lists){std::lock_guard lock(mutex);Batch b;b.queue=q;
  for(auto p:lists)if(auto* e=Find(p);e && !e->open){
   if(e->inFlight || e->submitted)e->ambiguous=true;
   e->inFlight=true;b.stamps.push_back({p,e->generation});}
  return b;}
 void After(const Batch& b){std::lock_guard lock(mutex);for(auto s:b.stamps)if(auto* e=Find(s.listIdentity);e && e->generation==s.recordingGeneration && !e->open){
  if(e->submitted && e->queue!=b.queue)e->ambiguous=true;
  e->submitted=true;e->queue=b.queue;e->inFlight=false;}}
 bool Submitted(RecordingStamp s,uintptr_t q){std::lock_guard lock(mutex);auto* e=Find(s.listIdentity);return q && e && e->generation==s.recordingGeneration && e->submitted && !e->inFlight && !e->ambiguous && e->queue==q;}
};
inline RecordingBook& Recordings(){static RecordingBook book;return book;}
template<class Sink> bool TagOnlyNow(RecordingStamp s,RecordingBook& book,Sink&& sink){return book.Current(s) && sink() && book.Current(s);}
struct Resource {uintptr_t identity=0;Rect rect{};uint32_t state=0;bool presentLifetime=false,sdkTagged=false;std::optional<RecordingStamp> recording;FrameLifecycle::ResourceReceipt receipt{};};
struct Constants {bool valid=false;float mvX=0,mvY=0;unsigned invalidMask=0;};
inline constexpr size_t SdkResourceCount=4, ColorResource=SdkResourceCount, ResourceCount=SdkResourceCount+1;
inline constexpr std::array<FrameLifecycle::ResourceRole,ResourceCount> ResourceRoles={
 FrameLifecycle::ResourceRole::Depth,FrameLifecycle::ResourceRole::Motion,FrameLifecycle::ResourceRole::Hudless,
 FrameLifecycle::ResourceRole::Ui,FrameLifecycle::ResourceRole::Color};
struct SlFrameRecord {SlFrameKey key{};uint64_t localSerial=0;uint32_t ringIndex=0;Constants constants{};std::array<Resource,ResourceCount> resources{};std::optional<Rect> outputRect;bool poisoned=false,consumed=false,outputDeclared=false;FrameLifecycle::FrameBundle bundle{};};
enum class Rejection : unsigned {
 None, NoRecord, DisabledViewport, Unmarked, ZeroToken, TokenMissing, Consumed, OutOfOrder,
 Poisoned, ConstantsInvalid, OutputInvalid, DepthMissing, MotionMissing, ExtentMismatch, ScaleInvalid, Count
};
inline const char* RejectionName(Rejection reason) {
 constexpr const char* names[]={"ready","no-record","viewport-disabled-or-ambiguous","PCL-unmarked",
  "zero-token","PCL-token-missing","already-consumed","out-of-order-present","conflicting-resource",
  "constants-invalid","output-invalid","depth-missing","motion-missing","extent-mismatch","motion-scale-invalid"};
 const auto index=static_cast<unsigned>(reason);
 return index<static_cast<unsigned>(Rejection::Count)?names[index]:"unknown";
}
struct FrameInspection {
 Rejection reason=Rejection::NoRecord;
 SlFrameKey key{};
 uint64_t localSerial=0;
 std::optional<uint32_t> presentToken;
 unsigned constantsInvalidMask=0;
};
template<size_t Capacity> class SlFrameTable {
 static_assert(Capacity>0);
 std::array<SlFrameRecord,Capacity> records{};uint64_t epoch=0;
 uint64_t ownerSession=0,swapchainGeneration=0;
 std::optional<uint32_t> viewport,lastToken,marked,lastConsumed;
 bool options=false,enabled=true,ambiguous=false;
 public:
 void SetScope(uint64_t session,uint64_t generation){
  if(ownerSession!=session || swapchainGeneration!=generation)records={};
  ownerSession=session;swapchainGeneration=generation;
 }
 void Reset(uint64_t e){records={};epoch=e;lastToken.reset();marked.reset();lastConsumed.reset();viewport.reset();options=false;enabled=true;ambiguous=false;}
 void ResetSource(uint64_t e){records={};epoch=e;marked.reset();} // Preserve context token/viewport ambiguity history.
 void SelectViewport(uint32_t v,bool on){options=true;if(on){if(viewport && *viewport!=v && enabled)ambiguous=true;else{viewport=v;enabled=true;}}else if(!viewport || viewport==v){viewport=v;enabled=false;}}
 bool AcceptViewport(uint32_t v){if(ambiguous||!enabled)return false;if(!viewport){if(options||v!=0){ambiguous=true;return false;}viewport=0;}if(*viewport!=v){if(!options)ambiguous=true;return false;}return true;}
 SlFrameRecord* Find(uint32_t token){for(auto& r:records)if(r.localSerial && r.key.sourceEpoch==epoch && r.key.frameToken==token)return &r;return nullptr;}
 SlFrameRecord* Find(const SlFrameKey& key){auto* r=key.frameToken?Find(*key.frameToken):nullptr;return r && r->key==key?r:nullptr;}
 bool CanOpen(uint32_t v,uint32_t token){
  if(!AcceptViewport(v)||!epoch||(lastConsumed && token<=*lastConsumed))return false;
  if(auto* r=Find(token))return !r->consumed && r->key.viewport==v;
  return !lastToken || token>*lastToken;
 }
 SlFrameRecord* Current(){return lastToken?Find(*lastToken):nullptr;}
 bool Matches(const SlFrameKey& key){auto* r=Find(key);return !ambiguous && enabled && viewport && *viewport==key.viewport && r && !r->consumed && (!lastConsumed || *key.frameToken>*lastConsumed);}
 std::optional<SlFrameRecord> Open(uint32_t v,uint32_t token,uint64_t localSerial){if(!CanOpen(v,token))return {};if(auto* existing=Find(token))return *existing;
  if(!localSerial)return {};
  SlFrameRecord r;r.key={epoch,v,token};r.localSerial=localSerial;r.ringIndex=localSerial%Capacity;
  if(ownerSession && swapchainGeneration)r.bundle.identity={ownerSession,token,0,swapchainGeneration,v};
  records[r.ringIndex]=r;lastToken=token;return r;}
 std::optional<SlFrameRecord> Global(uint32_t v){if(!AcceptViewport(v))return {};size_t count=0;SlFrameRecord* found=nullptr;for(auto& r:records)if(r.localSerial&&Matches(r.key)){++count;found=&r;}if(count!=1||!found)return {};return *found;}
 bool ConstantsFor(SlFrameKey k,Constants c){if(!Matches(k))return false;auto* r=Find(k);r->constants=c;
  r->bundle.constants={r->bundle.identity,c.valid,c.mvX,c.mvY};return true;}
 bool ResourceFor(SlFrameKey key, size_t type, Resource resource)
 {
  if(type >= ResourceCount || !Matches(key))
   return false;
  auto& frame = *Find(key);
  auto& accepted = frame.resources[type];
  if(accepted.sdkTagged || (type==ColorResource && accepted.identity))
  {
   const bool sameOriginal = accepted.identity == resource.identity && accepted.rect == resource.rect;
   // Mandatory duplicates never replace the accepted declaration or its recording proof.
   // State/list/generation/lifetime differences alone are not an incompatible resource.
   if(type < 2)
   {
    if(!sameOriginal)
     frame.poisoned = true;
    return false;
   }
   const bool sameDeclaration = sameOriginal && accepted.state == resource.state &&
       accepted.presentLifetime == resource.presentLifetime && accepted.recording == resource.recording;
   if(!sameDeclaration)
    frame.poisoned = true;
   return !frame.poisoned;
  }
  if(ownerSession && resource.identity && resource.receipt.identity!=frame.bundle.identity){frame.poisoned=true;return false;}
  accepted = resource;
  frame.bundle.Get(ResourceRoles[type])=resource.receipt;
  return !frame.poisoned;
 }
 bool OutputFor(SlFrameKey k,std::optional<Rect> rect){if(!Matches(k))return false;auto* r=Find(k);r->outputDeclared=true;r->outputRect=rect;return true;}
 bool MarkPresent(uint32_t token){marked=token;auto* r=Find(token);if(!token || !r || !Matches(r->key))return false;
  r->bundle.pcl={r->bundle.identity,0,true};return true;}
 FrameInspection Inspect(){
  FrameInspection result;result.presentToken=marked;
  auto* r=marked?Find(*marked):Current();
  if(r){result.key=r->key;result.localSerial=r->localSerial;result.constantsInvalidMask=r->constants.invalidMask;}
  auto reject=[&](Rejection why){result.reason=why;return result;};
  if(ambiguous||!enabled||!viewport)return reject(Rejection::DisabledViewport);
  if(!marked)return reject(r?Rejection::Unmarked:Rejection::NoRecord);
  if(!*marked)return reject(Rejection::ZeroToken);
  if(lastConsumed && *marked<=*lastConsumed)return reject(r && r->consumed?Rejection::Consumed:Rejection::OutOfOrder);
  if(!r)return reject(Rejection::TokenMissing);
  if(!Matches(r->key))return reject(r->consumed?Rejection::Consumed:Rejection::DisabledViewport);
  if(r->poisoned)return reject(Rejection::Poisoned);
  if(!r->constants.valid)return reject(Rejection::ConstantsInvalid);
  if(r->outputDeclared && !r->outputRect)return reject(Rejection::OutputInvalid);
  const auto& d=r->resources[0];const auto& m=r->resources[1];
  if(!d.identity)return reject(Rejection::DepthMissing);
  if(!m.identity)return reject(Rejection::MotionMissing);
  if(!d.rect.width||!d.rect.height||d.rect.width!=m.rect.width||d.rect.height!=m.rect.height)return reject(Rejection::ExtentMismatch);
  if(!Finite(r->constants.mvX*m.rect.width)||!Finite(r->constants.mvY*m.rect.height))return reject(Rejection::ScaleInvalid);
  return reject(Rejection::None);
 }
 std::optional<SlFrameRecord> Prepare(){const auto inspection=Inspect();return inspection.reason==Rejection::None?std::optional(*Find(inspection.key)):std::nullopt;}
 void DiscardPresentBoundary(){
  // A real owning Present without exact preparation ends every pending input
  // lifetime. Poison also revokes an already-selected metadata snapshot if a
  // reentrant fallback crossed the boundary before SDK preparation finished.
  for(auto& r:records)if(r.localSerial){r.consumed=true;r.poisoned=true;r.resources={};}
  if(lastToken && (!lastConsumed || *lastToken>*lastConsumed))lastConsumed=lastToken;
  marked.reset();
 }
 std::optional<SlFrameRecord> TakePresent(){
  auto snapshot=Prepare();
  if(snapshot && snapshot->bundle.identity.Valid()){
   auto& bundle=snapshot->bundle;bundle.identity.presentId=*marked;
   bundle.constants.identity.presentId=*marked;bundle.pcl.identity.presentId=*marked;
   for(auto& r:bundle.resources)if(r.resource)r.identity.presentId=*marked;
   for(auto& r:snapshot->resources)if(r.identity)r.receipt.identity.presentId=*marked;
  }
  auto* selected=marked?Find(*marked):nullptr;
  if(selected && Matches(selected->key)){selected->consumed=true;lastConsumed=*marked;}
  else {
   // No exact source can be attributed to this actual Present. The declared
   // UNTIL_PRESENT lifetime has ended; a later marker must not revive its data.
   DiscardPresentBoundary();
  }
  // Future simulation constants can overlap this Present, but an UNTIL_PRESENT
  // texture declaration cannot be carried through it. Require a fresh tag;
  // SDK-owned ONLY_NOW copies retain their exact recording/queue witness.
  for(auto& r:records)if(!r.consumed)for(size_t type=0;type<r.resources.size();++type)
   if(r.resources[type].presentLifetime){r.resources[type]={};r.bundle.Get(ResourceRoles[type])={};}
  marked.reset();return snapshot;
 }
 bool SnapshotCurrent(SlFrameKey k){auto* r=Find(k);return r && r->consumed && !r->poisoned && !ambiguous && enabled && viewport && *viewport==k.viewport;}
 bool Consume(SlFrameKey k){if(!Matches(k))return false;Find(k)->consumed=true;lastConsumed=k.frameToken;marked.reset();return true;}
};
} // namespace slxefg
