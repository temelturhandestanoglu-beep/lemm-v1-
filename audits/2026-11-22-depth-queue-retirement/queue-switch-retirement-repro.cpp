#include <vector>
#include <cstdint>
#include <cstdio>
#include <utility>
#include <memory>
#include <iostream>
using UINT64=std::uint64_t;
using HRESULT=int;
inline bool FAILED(HRESULT result){return result<0;}
struct Resource { bool released=false; int releases=0; };
struct IUnknown {
  Resource* resource;
  void Release() { resource->released=true; ++resource->releases; }
};
struct ID3D12Fence {
  UINT64 completed=0;
  UINT64 GetCompletedValue() const {return completed;}
};
struct FakeComPtr {
  ID3D12Fence* value;
  explicit operator bool() const { return value != nullptr; }
  ID3D12Fence* Get() const {return value;}
};
struct ID3D12CommandQueue {
  const char* name;
  bool complete;
  unsigned signals=0;
  HRESULT Signal(ID3D12Fence* fence, UINT64 target) {
    ++signals;
    if(complete)fence->completed=target;
    return 0;
  }
};
namespace GpuRetirement {
struct Batch {
  ID3D12Fence* fence;
  UINT64 target;
  std::vector<IUnknown*> objects;
  Batch(ID3D12Fence* f, UINT64 v):fence(f),target(v){}
  void Take(IUnknown*& x) { if(x){objects.push_back(x);x=nullptr;} }
  void Schedule() {
    if(fence->GetCompletedValue()>=target){for(auto* o:objects)o->Release();}
    else { for(auto* o:objects)pending.push_back({fence,target,o}); }
  }
  struct Pending{ ID3D12Fence* fence;UINT64 target;IUnknown* object;};
  inline static std::vector<Pending> pending;
};
}
class Tracker {
public:
  std::vector<std::pair<UINT64,IUnknown*>> graveyard;
  UINT64 frames=0, fenceValue=0;
  FakeComPtr fence;
    void Retire(ID3D12CommandQueue* q, std::vector<IUnknown*>& objects)
    {
        for (auto* o : objects)
            if (o)
                graveyard.emplace_back(frames, o);
        objects.clear();
        std::vector<IUnknown*> due;
        for (auto it = graveyard.begin(); it != graveyard.end();)
            if (it->first + 3 <= frames)
            {
                due.push_back(it->second);
                it = graveyard.erase(it);
            }
            else
                ++it;
        if (due.empty())
            return;
        if (!fence || FAILED(q->Signal(fence.Get(), ++fenceValue)))
        {
            // No proof the GPU is done with them: kept for the process's life.
            return;
        }
        auto* batch = new GpuRetirement::Batch(fence.Get(), fenceValue);
        for (auto* o : due)
            batch->Take(o);
        batch->Schedule();
    }
};
int main(){
  // Control: unchanged queue; the tracked fence does not complete.
  {
    ID3D12Fence fence;
    Tracker t{ {},0,0,{&fence} };
    Resource r; IUnknown object{&r};
    ID3D12CommandQueue original{"original",false};
    std::vector<IUnknown*> captured{&object}; t.Retire(&original,captured);
    t.frames=3; std::vector<IUnknown*> empty; t.Retire(&original,empty);
    if(r.released || original.signals != 1 || fence.completed!=0) return 11;
    // Asynchronous completion is separate: the old fence could complete later.
  }
  // Negative case: a different same-device queue has finished its own work,
  // while the original queue still owns the resource (no interqueue wait).
  ID3D12Fence fence;
  Tracker t{ {},0,0,{&fence} };
  Resource previousResource; IUnknown old{&previousResource};
  ID3D12CommandQueue oldQueue{"old-queue",false};
  ID3D12CommandQueue newQueue{"new-queue",true};
  std::vector<IUnknown*> borrowed{&old}; t.Retire(&oldQueue,borrowed);
  for(int i=1;i<=2;i++){t.frames=i;std::vector<IUnknown*> empty;t.Retire(&oldQueue,empty);}
  const bool before=previousResource.released;
  t.frames=3; std::vector<IUnknown*> noObjects; t.Retire(&newQueue,noObjects);
  const bool oldWorkFinished=oldQueue.complete;
  const bool release=previousResource.released;
  std::cout << "{\"same_queue_incomplete_control_passed\":true,\"old_work_complete\":"
            << (oldWorkFinished?"true":"false")
            << ",\"old_resource_released\":" << (release?"true":"false")
            << ",\"released_before_switch\":" << (before?"true":"false")
            << ",\"old_queue_signal_count\":" << oldQueue.signals
            << ",\"new_queue_signal_count\":" << newQueue.signals
            << "}" << std::endl;
  return (!oldWorkFinished && release && !before && oldQueue.signals==0 && newQueue.signals==1) ? 0 : 17;
}
