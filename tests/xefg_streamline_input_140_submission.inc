#include <cassert>
#include <atomic>
#include <mutex>
#include <vector>
#include "tests/xefg_streamline_input_140_runtime.h"
#define FAILED(x) ((x)<0)
#define __uuidof(x) 1
#define WINAPI

// Command-list type comes from the shared native D3D12 CPU boundary.

struct ILogicalCommandList;
struct ID3D12CommandList{ILogicalCommandList* logical=nullptr;int QueryInterface(int,void** out){*out=logical;return logical?0:-1;}};
#include "OptiScaler/dlssnr/submission/SubmissionTls.h"
using DlssNr::Submission::PhysicalSubmissionScope104;
// These lists have no AE private tag. The optional temporal adapter is an
// identity boundary here; its real tag/prologue/fault paths have AE104 tests.
namespace FrameLifecycle::Dx12 {
template<class Forward>bool ExecuteTemporal104(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,Forward&& forward)
{forward(q,n,lists);return true;}
}
using BetweenCallback=void(*)(ID3D12CommandQueue*,void*);
struct ILogicalCommandList{ID3D12CommandList* native=nullptr;bool fail=false;int executed=0;ID3D12CommandList* UnsplitNativeList(){return native;}HRESULT ExecuteOnWithBetween(ID3D12CommandQueue* q,BetweenCallback cb,void* c){++executed;if(cb)cb(q,c);return fail?-1:0;}void Release(){}};
using PFN_ExecuteCommandLists=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*);
using BetweenFn=void(*)(ID3D12CommandQueue*,ID3D12CommandList*,void*);
struct BatchNotifications{void(*before)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*);void(*after)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*);};
std::recursive_mutex& g_executeMu = DlssNr::Submission::g_submissionMutex104;std::atomic<unsigned> g_unsplitProxySubmissions{0},g_submissionFailures{0};
int realCalls=0,listCount=0;ID3D12CommandQueue* lastQueue=nullptr;std::vector<ID3D12CommandList*> lastLists;
std::vector<int> events;
void original(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists){++realCalls;listCount+=n;lastQueue=q;lastLists.assign(lists,lists+n);events.push_back(2);}
// The production PhysicalExecute wrapper runs unchanged. Its GPU submission book is
// a forwarding boundary here; depth journal/lifetime behavior has separate fixtures.
namespace Dx12SceneDepth {
inline thread_local unsigned internalDepth=0,physicalDepth=0,forwardingNative=0;
using RawExecute=PFN_ExecuteCommandLists;
struct SubmissionBook {
 using PhysicalOrder=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*,RawExecute);
 inline static std::atomic<PhysicalOrder> physicalOrder{};
 static SubmissionBook& Instance(){static SubmissionBook value;return value;}
 void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList*const* lists,RawExecute raw){events.push_back(1);raw(q,n,lists);}
};
PRODUCTION_TEMPORAL_PHYSICAL_SCOPE
PRODUCTION_PHYSICAL_EXECUTE
}
struct ExecuteObserver{UINT64(*before)(ID3D12CommandQueue*,UINT,ID3D12CommandList*const*);void(*after)(ID3D12CommandQueue*,UINT64);};
std::atomic<const ExecuteObserver*> g_executeObserver{nullptr},g_fastExecuteObserver{nullptr};PFN_ExecuteCommandLists o_ExecuteCommandLists=original;
bool armed=false;bool IsArmed(){return armed;}struct BetweenState{BetweenFn fn=nullptr;void* ctx=nullptr;};BetweenState GetBetween(){return {};}
PRODUCTION_BODIES
int main(){
 ID3D12CommandQueue queue(&TestDevice103()),foreign(&TestDevice103());ID3D12CommandList native,proxy;ILogicalCommandList logical;logical.native=&native;proxy.logical=&logical;ID3D12CommandList* lists[]={&proxy};
 auto id=reinterpret_cast<uintptr_t>(&proxy);auto qid=reinterpret_cast<uintptr_t>(&queue);auto& book=slxefg::Recordings();book.Open(id);auto stamp=book.Snapshot(id);assert(stamp);book.Close(id);
 ExecuteExpanded(&queue,1,lists,nullptr,nullptr,original);assert(book.Submitted(*stamp,qid));assert(realCalls==1&&listCount==1);
 assert(lastQueue==&queue&&lastLists==std::vector<ID3D12CommandList*>{&native});assert((events==std::vector<int>{1,2}));
 book.Open(id);stamp=book.Snapshot(id);book.Close(id);logical.native=nullptr;logical.fail=true;ExecuteExpanded(&queue,1,lists,nullptr,nullptr,original);assert(!book.Submitted(*stamp,qid));assert(logical.executed==1&&g_submissionFailures==1);
 book.Open(id);stamp=book.Snapshot(id);book.Close(id);logical.fail=false;ExecuteExpanded(&queue,1,lists,nullptr,nullptr,original);assert(book.Submitted(*stamp,qid));assert(logical.executed==2);
 book.Open(id);stamp=book.Snapshot(id);book.Close(id);foreign.type=1;ExecuteExpanded(&foreign,1,lists,nullptr,nullptr,original);assert(!book.Submitted(*stamp,reinterpret_cast<uintptr_t>(&foreign)));
 static int before=0,after=0;static ExecuteObserver observer{[](ID3D12CommandQueue*,UINT,ID3D12CommandList*const*)->UINT64{++before;events.push_back(3);return 7;},[](ID3D12CommandQueue*,UINT64 t){assert(t==7);++after;events.push_back(4);}};
 g_executeObserver=&observer;g_fastExecuteObserver=&observer;book.Open(id);stamp=book.Snapshot(id);book.Close(id);realCalls=0;events.clear();hkExecuteCommandLists(&queue,1,lists);assert(realCalls==1&&before==2&&after==2&&book.Submitted(*stamp,qid));assert(g_executeObserver==&observer&&g_fastExecuteObserver==&observer);
 assert(lastQueue==&queue&&lastLists==std::vector<ID3D12CommandList*>{&proxy});assert((events==std::vector<int>{3,3,1,2,4,4}));
 for(auto* guard:{&Dx12SceneDepth::internalDepth,&Dx12SceneDepth::forwardingNative}){
  book.Open(id);stamp=book.Snapshot(id);book.Close(id);realCalls=0;events.clear();*guard=1;
  hkExecuteCommandLists(&queue,1,lists);*guard=0;
  assert(realCalls==1&&before==2&&after==2&&!book.Submitted(*stamp,qid));
  assert(lastQueue==&queue&&lastLists==std::vector<ID3D12CommandList*>{&proxy});assert((events==std::vector<int>{1,2}));
 }
 book.Release(id);
 ID3D12CommandList goodNative,good,bad;ILogicalCommandList goodLogical,badLogical;good.logical=&goodLogical;goodLogical.native=&goodNative;bad.logical=&badLogical;badLogical.fail=true;
 const auto goodId=reinterpret_cast<uintptr_t>(&good),badId=reinterpret_cast<uintptr_t>(&bad);
 book.Open(goodId);book.Open(badId);auto goodStamp=book.Snapshot(goodId),badStamp=book.Snapshot(badId);book.Close(goodId);book.Close(badId);
 ID3D12CommandList* partial[]={&good,&bad};realCalls=0;ExecuteExpanded(&queue,2,partial,nullptr,nullptr,original);
 assert(realCalls==1&&book.Submitted(*goodStamp,qid)&&!book.Submitted(*badStamp,qid));book.Release(goodId);book.Release(badId);
 ID3D12CommandList first,last;ID3D12CommandList* contiguous[]={&first,&good,&last};
 realCalls=0;events.clear();ExecuteExpanded(&queue,3,contiguous,nullptr,nullptr,original);
 assert(realCalls==1&&lastQueue==&queue);assert((lastLists==std::vector<ID3D12CommandList*>{&first,&goodNative,&last}));
 assert((events==std::vector<int>{1,2}));
}
