"""Portable regression probes for 2.1.21; use real control code with synthetic resources and time."""
from pathlib import Path
import subprocess, tempfile
root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
header = (opti / 'Config.h').read_text()
cfg = (opti / 'Config.cpp').read_text()
for key in ('LemmyLookProfile','LemmyLookStrength','LemmySkinGuard','LemmyDualHalo','LemmyAutoPostDetail'):
    assert key in header and key+'.set_from_config(' in cfg and ('ini.SetValue("DlssNr", "'+key+'"') in cfg, key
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
part=extract('bool MakeGens(')+'\n'+extract('bool GrowGens(')
own=src[src.index('uint32_t SlOwnFrom()\n{'):]
own=own[:own.index('\n}')+2]
control=src[src.index('const bool remake = format != _genFormat'):src.index('// textures replaced a few seconds ago:')]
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
 bool _setBusy[Sets]{},_gensFailed=false;
 struct Old{ID3D12Resource* resource;Clock::time_point since;};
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
