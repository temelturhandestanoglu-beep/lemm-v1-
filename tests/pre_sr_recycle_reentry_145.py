"""Exercise actual Reserve/Recycled bodies with synchronous native Reset callbacks.

The checked mutex reproduces MSVC's same-thread acquisition error on Linux;
no Windows/GPU execution is claimed. Resource and driver calls are doubles.
"""
from pathlib import Path
import os, subprocess, tempfile

root=Path(__file__).resolve().parents[1]
source=(root/'OptiScaler/dlssnr/amd/PreSrGameSubmission.h').read_text()
def method(start):
 p=source.index(start);b=source.index('{',p);depth=1
 for i in range(b+1,len(source)):
  depth+=(source[i]=='{')-(source[i]=='}')
  if not depth:return source[p:i+1]
 raise ValueError(start)
code=r'''
#include <array>
#include <cassert>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <system_error>
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_COMMAND_LIST_TYPE_COMPUTE=2,D3D12_RESOURCE_DIMENSION_TEXTURE2D=3;
#include <cstdio>
#include <string>
struct CheckedMutex {
 bool held=false;
 void lock(){if(held)throw std::system_error(std::make_error_code(std::errc::resource_deadlock_would_occur));held=true;}
 void unlock(){assert(held);held=false;}
};
struct Desc {int Dimension=3;struct{int Count=1;} SampleDesc;int DepthOrArraySize=1,Width=1920,Height=1080,Format=26;};
struct Resource{Desc desc;Desc GetDesc(){return desc;}};
struct List {std::function<void(List*)> reset,release;int GetType(){return 0;}int Close(){return 0;}
 int Reset(void*,void*){if(reset)reset(this);return 0;}~List(){if(release)release(this);}};
struct Alloc{int Reset(){return 0;}};
using ID3D12CommandList=List;
template<class T>struct Ptr{std::shared_ptr<T> p;T* Get(){return p.get();}T* operator->(){return p.get();}
 explicit operator bool()const{return bool(p);}void Reset(){p.reset();}Ptr& operator=(T* x){p=std::shared_ptr<T>(x,[](T*){});return *this;}};
struct Life{bool ready=false;unsigned resets=0;void Record(int){ready=false;}void Seal(int){}
 void Reset(int,bool ok){if(ok){ready=true;++resets;}}};
struct Frame{Resource* colour=nullptr;Resource* motion=nullptr;Resource* depth=nullptr;Resource* exposure=nullptr;int width=1920,height=1080;};
struct Ring{unsigned next=0;template<class F>bool ReadyNext(F f){return f(next);}void Advance(){next=(next+1)%3;}};
class Pool{
public:
 struct Slot{struct{Life lifetime;}state;List* game=nullptr;Ptr<Alloc> alloc[3];Ptr<List> list[3];
 Ptr<Resource>stable;std::array<Ptr<Resource>,6>retained;Ptr<Resource>queueIdentity,stageDestination;
 int stage=0,sourceFormat=26;bool effectsRecorded=false,runtimeRecorded=false,submitted=false,inFlight=false;
 bool gameIsProxy=false;unsigned long long reservedAt=0,submittingSeen=0,submittedSeen=0,recycledSeen=0;};
 // Diagnostics doubles (the production diagnostics only count and describe).
 struct{unsigned long long reserves=0,refusals=0,frames=0,recycledCalls=0,recycledMatches=0;}events;
 unsigned long long refusalRun=0,recovered=0;std::string refusal;
 void Refuse(const char*,const Slot* =nullptr,unsigned=0){++refusalRun;++events.refusals;}
 static bool IsProxy(List*){return false;}
 std::array<std::unique_ptr<Slot>,3>slots;CheckedMutex mutex;std::mutex reservationMutex;Ring ring;
 bool failBuild=false;unsigned resetCallbacks=0,releaseCallbacks=0;
 static bool Reusable(Slot& s){return s.state.lifetime.ready&&!s.inFlight;}
 static void Check(int code){if(code)throw std::runtime_error("driver reset failed");}
 void Build(Slot& s,const Frame& f){if(failBuild)throw std::runtime_error("allocation failed");
 s.stable.p=std::make_shared<Resource>();s.stable->desc=f.colour->desc;s.sourceFormat=f.colour->desc.Format;
 for(int i=0;i<3;++i){s.alloc[i].p=std::make_shared<Alloc>();s.list[i].p=std::make_shared<List>();
 s.list[i]->reset=[this](List* p){++resetCallbacks;Recycled(p);};
 s.list[i]->release=[this](List* p){++releaseCallbacks;Recycled(p);};}}
 ~Pool(){for(auto& s:slots)if(s)for(auto& l:s->list)l->release={};}
RESERVE
RECYCLED
};
int main(){
 Pool p;Resource colour;Frame f{&colour};List game[6];
 for(int i=0;i<3;++i){auto* s=p.Reserve(&game[i],f,[](List*){});assert(s);p.Recycled(&game[i]);}
 unsigned callbacks=0;
 auto* fourth=p.Reserve(&game[3],f,[&](List* list){++callbacks;p.Recycled(list);});
 assert(fourth&&callbacks==3&&p.resetCallbacks==3);
 // Game-list recycle events still update other live slots during driver calls.
 p.slots[1]->state.lifetime.ready=false;
 fourth->list[0]->reset=[&](List* list){p.Recycled(list);p.Recycled(&game[1]);};
 p.Recycled(&game[3]);p.ring.next=0;
 assert(p.Reserve(&game[4],f,[](List*){}));assert(p.slots[1]->state.lifetime.ready);
 // Replacing an old allocation invokes native Release callbacks too.
 p.Recycled(&game[4]);p.ring.next=0;colour.desc.Width=2560;f.width=2560;
 assert(p.Reserve(&game[5],f,[](List*){}));assert(p.releaseCallbacks==3);
 // An allocation error must leave the ring retryable and the mutex released.
 p.Recycled(&game[5]);p.ring.next=0;p.failBuild=true;colour.desc.Width=3840;f.width=3840;
 bool failed=false;try{p.Reserve(&game[0],f,[](List*){});}catch(const std::runtime_error&){failed=true;}
 assert(failed&&!p.mutex.held);p.failBuild=false;assert(p.Reserve(&game[0],f,[](List*){}));
 std::cout<<"PASS actual Reserve/Recycled: Reset reentry, recycle callback, other game lists, Release reentry, failed build retry\n";
}
'''.replace('RESERVE',method('    Slot* Reserve(')).replace('RECYCLED',method('    void Recycled('))
with tempfile.TemporaryDirectory(prefix='lmv-reentry145-') as d:
 p=Path(d);(p/'test.cpp').write_text(code)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-g','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True,timeout=20,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'))
