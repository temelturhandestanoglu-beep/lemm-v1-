"""Compile the actual SceneCutDx12::Detect body with D3D recording doubles.
No shader execution: check pass ordering, history lifecycle and fallback gates.
"""
from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parents[1]
source=(root/'OptiScaler/legacy_motion/motion/SceneCut_Dx12.cpp').read_text()
body=source[source.index('bool SceneCutDx12::Detect('):source.index('bool SceneCutDx12::DetectColor(')]
# Baseline detector has no optional argument yet. Allow it to run its unchanged
# body so RED is a behavioral assertion (missing spatial passes), not a syntax error.
body=body.replace('float threshold)\n','float threshold, bool transientGuard)\n')
head=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <cstdint>
struct D3D12_RESOURCE_DESC { uint64_t Width=640; uint32_t Height=360; };
struct ID3D12Resource { D3D12_RESOURCE_DESC desc; auto GetDesc(){return desc;} };
struct ID3D12GraphicsCommandList {};
constexpr int kLumaFormat=1, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2;
struct Event {int pso; unsigned previous,x,y;};
struct SceneCutDx12 {
 int* _device=reinterpret_cast<int*>(1);
 int _hist=1,_diverge=2,_transientSample=3,_transientApply=4;
 bool _prevValid=false,_transientPrevValid=false;
 uint32_t _historyWidth=0,_historyHeight=0;
 int _flag=0,_distrust=0;
 std::vector<Event> events;
 struct Constants {uint32_t sizeX=0,sizeY=0,hasPrevious=0;float threshold=0;
                   uint32_t colorX=0,colorY=0,step=0;float whiteNits=0;};
 bool TransientGuardAvailable()const{return _transientSample && _transientApply;}
 void Reset(){_prevValid=_transientPrevValid=false;_historyWidth=_historyHeight=0;}
 void Pass(ID3D12GraphicsCommandList*,int pso,ID3D12Resource*,int,void*,unsigned x,unsigned y,const Constants& c){events.push_back({pso,c.hasPrevious,x,y});}
 void Transition(ID3D12GraphicsCommandList*,int,int){}
 bool Detect(ID3D12GraphicsCommandList*,ID3D12Resource*,float,bool);
};
'''
# Production uses pointer PSOs; a null comparison in its body means zero here.
body=body.replace('_diverge == nullptr','_diverge == 0')
tail=r'''
int main(){
 SceneCutDx12 cut; ID3D12Resource luma; ID3D12GraphicsCommandList list;
 auto run=[&](bool guard){cut.events.clear();return cut.Detect(&list,&luma,.45f,guard);};
 assert(run(true));
 if(cut.events.size()!=4){puts("FAIL: optional spatial confirmation passes were not recorded");return 1;}
 auto validate=[&](unsigned previous){assert(cut.events.size()==4);for(int i=0;i<4;++i)assert(cut.events[i].pso==i+1);
  assert(cut.events[2].previous==previous && cut.events[3].previous==previous);
  assert(cut.events[2].x==9 && cut.events[2].y==1 && cut.events[3].x==1 && cut.events[3].y==1);};
 validate(0);assert(run(true));validate(1);
 cut.Reset();assert(run(true));validate(0);assert(run(true));validate(1);
 assert(run(false));assert(cut.events.size()==2);assert(run(true));validate(0);
 luma.desc.Width=800;assert(run(true));validate(0);assert(cut.events[0].previous==0);
 assert(run(true));validate(1);
 cut._transientApply=0;assert(run(true));assert(cut.events.size()==2);
 cut._transientApply=4;assert(run(true));validate(0);
 luma.desc.Height=2;assert(!run(true));assert(cut.events.empty());
 luma.desc.Height=360;assert(run(true));validate(0);
 assert(!cut.Detect(&list,nullptr,.45f,true));assert(run(true));validate(0);
 assert(!cut.Detect(nullptr,&luma,.45f,true));assert(run(true));validate(0);
 puts("PASS: production Detect ordering, first/reset/resize/disable/fallback/invalid-input history gates (CPU doubles)");
}
'''
with tempfile.TemporaryDirectory() as directory:
    p=Path(directory);(p/'test.cpp').write_text(head+body+tail)
    subprocess.run(['g++','-std=c++20','-O2',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
