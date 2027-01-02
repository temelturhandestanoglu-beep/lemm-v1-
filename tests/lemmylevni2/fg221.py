"""Portable regression probes for 2.1.21; use real control code with synthetic resources and time."""
from pathlib import Path
import subprocess, tempfile, runpy
for test in ("pacer_lifetime221.py", "openfg_latency221.py", "openfg_input221.py",
             "hud_open221.py", "residency221.py", "menu_owner221.py"):
    runpy.run_path(str(Path(__file__).with_name(test)))
root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
header = (opti / 'Config.h').read_text()
cfg = (opti / 'Config.cpp').read_text()
for key in ('LemmyLookProfile','LemmyLookStrength','LemmySkinGuard','LemmyDualHalo','LemmyAutoPostDetail'):
    saved = [w for w in ('ini.SetValue("DlssNr", "'+key+'", ', 'PassStrengthIni::SetValue("DlssNr", "'+key+'", ini, ') if w in cfg]
    assert key in header and key+'.set_from_config(' in cfg and len(saved) == 1, key   # the second keeps decimals in any locale
xe = (opti/'framegen/xefg/XeFG_Dx12.cpp').read_text()
op = (opti/'framegen/openfg/OpenFG_Pacer.cpp').read_text()
fg = (opti/'hooks/FG_Hooks.cpp').read_text()
device = (opti/'hooks/D3D12_Hooks.cpp').read_text()
assert 'Fg221::Transition' in xe and '_uiComposition = false;' in xe
assert 'Fg221::Allocate' in op and 'Fg221::Window' in fg and 'Fg221::Window' in op
assert 'Fg221::DirectIntel' in device and 'ReShadeRegisterAddon' in device
with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'fg221'
    subprocess.run(['g++','-std=c++20','-Werror','-Wall','-Wextra','-O1','-no-pie',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(opti),
        str(root/'tests/fg221.cpp'),'-o',str(out)],check=True)
    subprocess.run([str(out)],check=True)

# Exercise the real resize and retry branches with a counting D3D12 mock.
src = op
def extract(name):
 s=src.index(name)
 return src[s:src.index('\n    }',s)+6]
part=(extract('void CollectGens(') if 'void CollectGens(' in src else '')+extract('bool MakeGens(')+'\n'+extract('bool GrowGens(')
own=src[src.index('uint32_t SlOwnFrom()\n{'):]
own=own[:own.index('\n}')+2]
control=src[src.index('const bool remake = format != _genFormat'):src.index('// the copies out of this set done')]
cpp=r'''
#include <misc/FrameAudit221.h>
#include <atomic>
#include <cassert>
#include <deque>
#include <cstdio>
using Clock=std::chrono::steady_clock;
using DXGI_FORMAT=int;
const int DXGI_FORMAT_UNKNOWN=0,D3D12_RESOURCE_DIMENSION_TEXTURE2D=1,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=1,D3D12_HEAP_TYPE_DEFAULT=0,D3D12_HEAP_FLAG_NONE=0,D3D12_RESOURCE_STATE_COMMON=0;
const unsigned Sets=6,MaxGen=5,PrepareGen=3;
std::atomic<unsigned>s_gameFrames{0},s_dynMax{0};std::atomic<bool>s_dynamic{false};
#define IID_PPV_ARGS(x) x
#define SUCCEEDED(x) ((x)==0)
#define LOG_ERROR(...) ((void)0)
#define LOG_INFO(...) ((void)t0)
struct D3D12_HEAP_PROPERTIES{int type;};
struct D3D12_RESOURCE_DESC{int Dimension,Width,Height,DepthOrArraySize,MipLevels,Format;struct {int Count,Quality;} SampleDesc; int Flags;};
struct ID3D12Resource{static inline int live=0;int width,height,format;void Release(){--live;delete this;}};
struct ID3D12Device{int fail=-1,calls=0;
 int CreateCommittedResource(void*,int,D3D12_RESOURCE_DESC* desc,int,void*,ID3D12Resource** out){
 if(calls++==fail)return -1;
 ++ID3D12Resource::live; *out=new ID3D12Resource{desc->Width,desc->Height,desc->Format};return 0;}};
void* reshadeModule=nullptr;
struct Config{struct {bool x=false; bool value_or_default(){return x;}}OpenFGPacerWithReShade;static Config* Instance(){static Config c;return &c;}};
@own@
struct Pacer {
 struct{int busy=0;} _stats;
 struct{int Width=2560,Height=1440;} _desc1;
 ID3D12Resource* _gens[Sets][MaxGen]{};
 bool _setBusy[Sets]{},_capturing[Sets]{},_gensFailed=false;
 unsigned _pendingMark[Sets]{};
 bool MarkDone(unsigned,unsigned){return false;}
 struct Fence{uint64_t done=0;uint64_t GetCompletedValue(){return done;}} fence;
 struct {Fence* fence;} _present{&fence},_game{&fence};
 uint64_t _setFence[Sets]{},_setGameFence[Sets]{};
 struct Old{ID3D12Resource* resource;Clock::time_point since;uint64_t done=0,game=0;};
 std::deque<Old> _graveyard;
 Clock::time_point _gensFailedAt{};
 unsigned _gensN=0;int _gensW=0,_gensH=0;DXGI_FORMAT _genFormat=0;
 @part@
 bool request(ID3D12Device* device,int format,unsigned count){
 @control@
 return true;}
 void release(){for(auto& row:_gens)for(auto*& p:row)if(p){p->Release();p=nullptr;}for(auto g:_graveyard)g.resource->Release();_graveyard.clear();}
};
int main(){
 for(int i=0;i<1000;++i){
   Pacer pacer; ID3D12Device device;
   assert(pacer.request(&device,87,1));
   pacer._pendingMark[3]=9;assert(!pacer.request(&device,28,1));pacer._pendingMark[3]=0;
   pacer._capturing[2]=true;assert(!pacer.request(&device,28,1));pacer._capturing[2]=false;
   for(auto& f:pacer._setFence)f=4;
   device.fail=device.calls; assert(!pacer.request(&device,28,1));
   assert(ID3D12Resource::live==18);
   for(auto& old:pacer._graveyard)old.since-=std::chrono::seconds(4);
   assert(!pacer.request(&device,28,1));assert(ID3D12Resource::live==18);
   pacer.fence.done=4;
   assert(!pacer.request(&device,28,1));assert(ID3D12Resource::live==0);
   pacer._gensFailedAt-=std::chrono::seconds(3);
   assert(pacer.request(&device,28,1));pacer.release();
 }
 puts("PASS 1000 failed resizes, no early destruction, reclaim during backoff");
 unsigned swaps=0,transitions=0;
 for(unsigned i=0;i<1000;++i){
   Pacer pacer; ID3D12Device device;
   bool ui=false;
   for(unsigned re=0;re<4;++re){
     reshadeModule=(re&1)?&device:nullptr;Config::Instance()->OpenFGPacerWithReShade.x=(re&2);
     assert(SlOwnFrom()==(re==3?1u:3u));
   }
   for(int k=0;k<8;++k){
     const int fmt=(k%2==0?87:28);
     pacer._desc1={(k%3==0)?3840:2560,(k%3==0)?2160:1440};
     if(k){pacer._setBusy[i%Sets]=true;int before=device.calls;assert(!pacer.request(&device,fmt,1));assert(device.calls==before);pacer._setBusy[i%Sets]=false;}
     assert(pacer.request(&device,fmt,1));
     if(!k){
       int failedAt=device.calls+(i%12);device.fail=failedAt;
       assert(!pacer.request(&device,fmt,5));assert(device.calls==failedAt+1);
       assert(ID3D12Resource::live==18);assert(!pacer.request(&device,fmt,5));assert(device.calls==failedAt+1);
       assert(pacer.request(&device,fmt,1));pacer._gensFailedAt-=std::chrono::seconds(3);
     }
     for(unsigned n:{1u,2u,3u,5u,1u,4u,1u}){
      assert(pacer.request(&device,fmt,n));++swaps;
      for(auto& row:pacer._gens)for(unsigned j=0;j<n;++j)assert(row[j] && row[j]->format==fmt && row[j]->width==pacer._desc1.Width);
      assert(Fg221::Transition(ui,true,true,[](bool){return true;}));assert(Fg221::Transition(ui,false,false,[](bool){return true;}));++transitions;
     }
   }
   pacer.release();assert(ID3D12Resource::live==0);
 }
 printf("PASS %u multiplier requests, %u HUD on/off, 7000 busy resize refusals, 1000 retry delays, 4000 ReShade combinations, no remaining simulated textures\n",swaps,transitions);
}
'''.replace('@part@',part).replace('@control@',control).replace('@own@',own)
with tempfile.TemporaryDirectory() as d:
 exe=Path(d)/'fg'
 subprocess.run(['g++','-std=c++20','-O1','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(opti),'-x','c++','-','-o',exe],input=cpp,text=True,check=True)
 subprocess.run([exe],check=True)

# SDK ownership must survive a handoff, including a rejected disable followed by a retry.
section = xe[xe.index('    if (!((hudVersion & 1) && RecordOpaqueHud'):]
section = section[:section.index('    // LEMMY_HUD213_END')]
handoff = r'''
#include <cassert>
#include <memory>
#include <cstdio>
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
constexpr int XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED=0, XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
struct Fence{int GetCompletedValue(){return 1;}};
struct Hud{bool enabled=true,started=true;bool Retired(int){return true;}};
int calls=0,error=0;
namespace XeFGProxy{
 int Disable(int ctx,int state){assert(ctx && !state);++calls;return error;}
 auto SetUiCompositionState(){return &Disable;}
}
struct Owner{
 int _swapChainContext=1, fIndex=0, hudVersion=0;
 bool _uiComposition=false;
 Fence f;
 Fence* _uiFence=&f;
 std::unique_ptr<Hud> _hud213=std::make_unique<Hud>();
 bool RecordOpaqueHud(int,int){return false;}
 void apply(){
''' + section + r'''
 }
};
int main(){
 for(int i=0;i<2000;++i){
  Owner a,b;calls=0;error=1;a._uiComposition=true;a.apply();assert(!a._hud213 && !calls);
  b.apply();assert(b._hud213 && b._hud213->enabled && calls==1);
  error=0;b.apply();assert(!b._hud213 && calls==2);
 }
 puts("PASS 2000 XeFG opaque HUD handoffs and rejected disables with retry");
}
'''
with tempfile.TemporaryDirectory() as d:
 exe = Path(d)/'hud'
 subprocess.run(['g++','-std=c++20','-O1','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 '-x','c++','-','-o',exe],input=handoff,text=True,check=True)
 subprocess.run([exe],check=True)
