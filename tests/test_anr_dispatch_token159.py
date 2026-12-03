"""Exercise the SDK token handoff with two controlled dispatches and a serialized Vulkan present."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().repo
d=root/'OptiScaler/framegen/dlssg'
common=(d/'DLSSG_Common.cpp').read_text()
tail=common[common.index('    uint32_t slFrameId ='):].removesuffix('\n')
vk=(d/'DLSSG_Vk.cpp').read_text()
present=vk[vk.index('bool DLSSG_Vk::Present()'):vk.index('bool DLSSG_Vk::Dispatch()')]
dx=(d/'DLSSG_Dx12.cpp').read_text()
calls={}
for key,text in [('dx',dx),('vk',vk)]:
    start=text.index('    if (!SetConstants(fIndex')
    end=text.index('    return true;',start)
    if key=='vk':
        direct=text.find('    return TagResources(',start,end)
        if direct>=0:end=direct # Older production returned the tag call directly.
    call=text[start:text.index(';',end)+1]
    if 'frameToken' in call:
        call='sl::FrameToken* frameToken=nullptr;\n'+call
    calls[key]=call
lock=(root/'OptiScaler/OwnedMutex.h').read_text()
lock=lock[lock.index('class OwnedMutex'):lock.index('class OwnedTryLockGuard')]
hooks=(root/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
# Internal lock admission is exercised behaviorally by test_daniel_inner_nonblocking.
assert 'fg->Present()' in hooks
has_out='sl::FrameToken*&' in common[common.index('bool DLSSG_Common::SetConstants'):common.index('    sl::Constants constData')]
fixture=r"""
#include <array>
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <shared_mutex>
#include <thread>
#include "external/streamline/sl_core_types.h"
#include "OptiScaler/framegen/dlssg/GuideFormatState.h"
#define LOG_DEBUG(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) ((void)0)
LOCK
struct Token:sl::FrameToken{unsigned id{};operator uint32_t()const override{return id;}};
std::array<Token,4> tokens;
std::atomic<unsigned> wrong{},calls{},tags{},paused{},prepared{};
std::mutex gateMutex;std::condition_variable gate;
bool firstReady=false,releaseFirst=false;
thread_local unsigned target;
struct StreamlineProxy{
 static auto GetNewFrameToken(){return [](sl::FrameToken*& out,uint32_t* id){
   if(*id==3){out=nullptr;return sl::Result::eOk;}
   out=&tokens[*id];tokens[*id].id=*id;
   if(*id==1){std::unique_lock g(gateMutex);firstReady=true;gate.notify_all();gate.wait(g,[]{return releaseFirst;});}
   return sl::Result::eOk;};}
 static auto SetConstants(){return [](int,sl::FrameToken& token,int){
   ++calls;

   wrong+=unsigned(token)!=target;return sl::Result::eOk;};}
};
struct DLSSG_Vk{
 OwnedMutex Mutex;unsigned _fgFramePresentId=0,_lastFGFramePresentId=0;bool _waitingNewFrameData=false;
 sl::FrameToken* _frameToken=nullptr; int _viewport{};
 bool _guideHolding=false,_guideRetiring=false,_guideOffConfirmed=false;
 struct { void reset(){} } _guideRetireIdle;
 GUIDE_PUBLICATION
 GuideFormatState _guideFormat;std::atomic<bool> _danielOffConfirmed{};
 // Token handoff observes this independent D3D12 input-book boundary. Its
 // actual lifetime implementation runs in test_ifg_copy_consumers103.
 struct InputUsesBoundary{void Prepared(uint64_t frame){++prepared;wrong+=frame!=target;}} _inputUses103;
 uint64_t InputOwner103(uint64_t frame)const{return frame;}
 bool TrySetOptions(bool,uint64_t=0){return true;}
 // This fixture isolates token handoff under healthy admission. The complete
 // production owner/options admission is exercised by test_native_vk_admission23.
 bool configuredOwner()const{return true;}
 bool retire(){++paused;return false;}
 struct Resource{unsigned width=10,height=10;}resource;
 bool IsActive(){return true;}void Deactivate(){}void PauseAfterError(){++paused;}
 bool SetConstants(int,uint64_t frameId,uint32_t,uint32_t OUTPUT){int constData=0;
 TAIL
 bool dx(){uint64_t dispatchEpoch=0;unsigned fIndex=target,willDispatchFrame=target;auto* mv=&resource;
 DX_CALL
 }
 bool Dispatch(){unsigned fIndex=target,willDispatchFrame=target;auto* velocity=&resource;
 VK_CALL
 }
 bool TagResources(int,sl::FrameToken& token){++tags;wrong+=unsigned(token)!=target;return true;}
 bool TagResources(int i){return TagResources(i,*_frameToken);}
 bool Present();
};
PRESENT
int main(int argc,char**){
 bool nullCase=argc>1;
 int failures=0;
 for(bool vk:{false,true}){
   DLSSG_Vk fg; firstReady=releaseFirst=false;wrong=0;calls=0;tags=0;prepared=0;
   std::thread a([&]{target=1;vk?fg.Present():fg.dx();});
   {std::unique_lock g(gateMutex);gate.wait(g,[]{return firstReady;});}
   if(vk){
      // Production Present holds its provider's exclusive lock all the way through TagResources.
      if(fg.Mutex.try_lock(9)){++failures;fg.Mutex.unlockThis(9);}
   }else{target=2;fg.dx();} // FGHooks may run without a provider lock.
   {std::lock_guard g(gateMutex);releaseFirst=true;gate.notify_all();}
   a.join();
   if(vk){target=2;fg.Present();}
   failures+=wrong.load()+unsigned(calls!=2)+unsigned(tags!=(vk?2u:0u));
   failures+=unsigned(prepared!=(vk?0u:2u));
   std::printf("%s calls=%u wrong_frame=%u tags=%u\n",vk?"vulkan_locked":"dx_overlapping",calls.load(),wrong.load(),tags.load());
 }
 // No SDK token issued: under UBSan the old path would bind a reference to nullptr.
 if(nullCase){DLSSG_Vk fg;target=3;calls=0;paused=0;prepared=0;bool ok=fg.dx();failures+=ok||calls||paused!=1||prepared!=0;}
 std::printf("failures=%d\n",failures);
 return failures!=0;
}
"""
dx_header=(d/'DLSSG_Dx12.h').read_text()
publication=''
if 'enum class GuidePresentState' in dx_header:
    publication=dx_header[dx_header.index('    enum class GuidePresentState'):dx_header.index('    uint32_t _guideHoldSince')].replace('DLSSG_Dx12','DLSSG_Vk')
fixture=fixture.replace('GUIDE_PUBLICATION',publication)
for key,val in [('LOCK',lock),('OUTPUT',',sl::FrameToken*& frameToken' if has_out else ''),
                ('TAIL',tail),('DX_CALL',calls['dx']),('VK_CALL',calls['vk']),('PRESENT',present)]:
    fixture=fixture.replace(key,val)
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'token.cpp';exe=src.with_suffix('')
    src.write_text(fixture)
    subprocess.run(['g++','-std=c++20','-O1','-pthread','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-I',str(root),str(src),'-o',str(exe)],check=True)
    dispatch=subprocess.run([str(exe)]).returncode
    null=subprocess.run([str(exe),'--null'],capture_output=True,text=True)
    print(f'null_token_ubsan={null.returncode} {null.stderr.strip()}')
    raise SystemExit(dispatch or null.returncode)
