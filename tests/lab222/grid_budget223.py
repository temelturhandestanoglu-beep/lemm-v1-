"""Add production memory admission to the existing Black Flag grid fixture.
All driver budget readings, ownership, time, synchronization and rendering are simulated.
"""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError('tests require assertions')
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
base = runpy.run_path(str(root / 'tests/lemmylevni2/foveation210.py'))
text = base['src'].split('int main(){')[0]
extract = base['extract']
core = root / 'third_party/mochizuki/windows/src/core'
header = (core/'nr_renodx.hpp').read_text()
body = (core/'nr_renodx.cpp').read_text()
runtime = base['runtime']


def once(old, new):
    global text
    if text.count(old) != 1:
        raise ValueError(old)
    text = text.replace(old, new)


# Keep all actual admission and hold conditions, including exact real/estimated size selection.
# Limit the format stand-ins to the fixture's three active layouts and no depth.
for row in ('return { VK_FORMAT_R8G8B8A8_UNORM, 4 };', 'return { VK_FORMAT_R16G16_SFLOAT, 4 };',
            'return { VK_FORMAT_R32G32_SFLOAT, 8 };'):
    assert row in runtime
once('struct Format{UINT vk;};', '''
struct Format{UINT vk,bytes=0;};
constexpr UINT D3D12_TEXTURE_DATA_PITCH_ALIGNMENT=256;
Format MotionFormat(UINT f){assert(f==0 || f==34 || f==16); return {0,f==16 ? 8u : f==34 ? 4u : 0u};}
Format DepthFormat(UINT f){assert(f==0);return {};}
''')
once('return {f==28?37u:44u};', 'return {f==28?37u:44u,4};')
once('constexpr UINT64 kVramMarginBytes = 64ull<<20;',
     extract('constexpr uint32_t kMaxPasses =', '\n') + '\n' +
     extract('constexpr UINT64 kNetworkFixedBytes', 'constexpr uint32_t kErrorsLogged'))
once('static constexpr int kDrainWaitMs=1;', 'static ' + extract('constexpr uint32_t kDrainWaitMs', '\n'))
once('struct {int queue=0,buildQueue=1,device=0;} vk;',
     'struct {int queue=0,buildQueue=1,device=0; bool Fp16()const{return false;}} vk;')
once('bool follow_input_res=false;', 'bool follow_input_res=false,unlock_passes=false; UINT passes_mode=1;')
once('UINT stack_passes(const Settings& s){return s.passes;}',
     extract('inline constexpr uint32_t kMaxUnlockedPasses', '\n', header) + '\n' +
     extract('inline uint32_t stack_passes(', '// RenoDX', header))
once('void working_resolution(const Settings&,UINT w,UINT h,UINT,UINT,UINT* outW,UINT* outH){*outW=w;*outH=h;}',
     extract('void working_resolution(', 'uint32_t Stage::record(', body))
once(extract(' UINT64 NetworkBytes(NetworkKey)', ' using ProductRuntime=int;', text), '''
 struct {UINT64 networkMb=0,vramBudgetMb=0;} hooks;
 NetworkKey measuredKey;
 UINT64 measuredBytes=0;
 struct Monitor {
    Session& s;
    UINT64 usage=0;
    bool Read(UINT64& current,UINT64& maximum) {
        ++s.reads;
        if(!s.known)return false;
        current=usage;
        maximum=s.budget;
        return true;
    }
 } vram{*this};
 void available(UINT64 free) {
    budget=16ull<<30;
    vram.usage=UINT64(double(budget)*kVramBudgetShare)-free;
 }
''' + extract('    UINT64 NetworkEstimate(', '    // Opportunistic real R32') +
     extract('    UINT64 NetworkBytes(', '    // A stage-only change') +
     extract('    static UINT64 FrameAllowance(', "    // Passthrough k's copy"))
once(' UINT64 FrameBytes(Geometry g,Desc){return FrameBytes(g);}', '')
once(' UINT64 FrameAllowance(Geometry){return 0;}', '')
# Single producer. Pending resources are retired into a synthetic list. The driver
# budget intentionally does not recover when objects are released (competing use).
assert 'buried.push_back({ TakeBuffers(), lastFinished.load(), next, candidate });' in runtime
once('void RetireGeometry(){assert(false);}', '''
 int drains=0,waits=0,drops=0,startsFresh=0;
 void RetireGeometry(){
    if(geometry.width)buried="retired";
    geometry={}; result=nullptr;
 }
''')
once('void Drain(){assert(false);}', 'void Drain(){++drains;buried.clear();}')
once('void ReleasesDone(int){assert(false);}',
     'void ReleasesDone(int t){assert(t==2000);++waits;}')
once('void LogNetworkTime(const char*){assert(false);}', 'void LogNetworkTime(const char*){}')
once('void ResetGpuMs(){assert(false);}', 'void ResetGpuMs(){}')
once('assert(!old && !building && keep==(vk.queue!=vk.buildQueue));',
     'assert(!building); if(old){assert(!keep && !runtime && !result && f);}'
     'else if(!keep){assert(!runtime && f);++startsFresh;}')
once('assert(false);return std::move(runtime);',
     'assert(!geometry.width && runtime); ++drops; return std::move(runtime);')
once('net=buildKey;', 'net=buildKey; result=&texture;')

text += r"""
int main() {
 std::setbuf(stdout,nullptr);
 using audit222::Driver;
 constexpr UINT outW=2128,outH=1200,w=1856,h=1152;
 constexpr UINT64 area=UINT64(w)*h;
 constexpr UINT64 unwarp=UINT64(outW)*outH*8;
 constexpr UINT64 addon=64ull<<20;
 for(UINT mv:{34u,16u}) {
    Driver sizes({outW,outH},0,1,0,28,mv);
    auto& s=sizes.s;
    assert(sizes.request.workWidth==w && sizes.request.workHeight==h && s.net.int4 && s.net.original);
    auto g=s.geometry;
    g.width=g.motionWidth=w;
    g.height=g.motionHeight=h;
    auto key=s.RenoKey(g,37,false,true,sizes.cfg.flags,s.controls.reno,w,h);
    assert(key.int4 && key.original && !key.layers && key.maxPasses==1 && key.renoWidth==w && key.renoHeight==h);
    const UINT64 model=s.NetworkBytes(key), buffers=s.FrameBytes(g);
    const UINT64 direct=model+buffers+kVramMarginBytes;
    const UINT64 warp=(mv==16?20:12)*area;
    const UINT64 optional=direct+warp+unwarp;
    std::printf("motion=%u old_model=%llu target_model=%llu buffers=%llu margin=%llu warp=%llu unwarp=%llu "
                "direct=%llu optional=%llu bytes\n",mv,(unsigned long long)s.NetworkBytes(s.net),
                (unsigned long long)model,(unsigned long long)buffers,(unsigned long long)kVramMarginBytes,
                (unsigned long long)warp,(unsigned long long)unwarp,(unsigned long long)direct,(unsigned long long)optional);
    // The production hold is per incoming key. This fixture uses two independent
    // sessions to prove that the measured-size override cannot alter a different key.
    s.Measured(key,model+addon);
    assert(s.NetworkBytes(key)==model+addon && s.NetworkBytes(s.net)==s.NetworkEstimate(s.net));
    for(UINT mode:{0u,1u}) {
       int admitted=0,held=0;
       for(int test=0;test<8;++test) {
          Driver d({outW,outH},0,1,mode,28,mv);
          auto& p=d.s;
          p.available(optional+(test==0?-1:test==2?1:0));
          if(test==3)p.known=false;
          if(test==4)p.vk.buildQueue=p.vk.queue;
          if(test==5)p.vram.usage=0;
          if(test>=6){
              p.Measured(key,model+addon);
              p.available(optional+addon-(test==6?1:0));
          }
          const bool eligible=test==1 || test==2 || test==7;
          for(UINT i=1;i<=67;++i) {
              assert(d.draw() && p.output==i && p.runtime && p.result && p.net.width==outW);
              assert(p.launches==int(eligible) && !p.drains && !p.waits && !p.drops);
          }
          if(eligible){
              ++admitted;
              p.done();
              assert(d.draw() && d.arrived() && p.installed==1 && p.output==68);
          } else {
              ++held;
              assert(!p.gridBuild && !p.installed && d.draw() && p.output==68);
          }
          assert(!d.missing && !p.drains && !p.waits);
       }
       assert(admitted==3 && held==5);
       std::printf("motion=%u drs=%u optional admitted=%d held=%d fresh=%u missing=0 drains=0 waits=0\n",
                   mv,mode,admitted,held,8u*68);
    }
    for(UINT mode:{0u,1u}) for(int test=0;test<4;++test) {
       Driver d({outW,outH},0,1,mode,28,mv);
       auto& q=d.s;
       q.available(direct-(test==0?1:0));
       if(test==2)q.known=false;
       if(test==3)q.Measured(key,model+addon);
       const bool pressure=test==0 || test==3;
       int missed=0;
       for(UINT i=1;i<=67;++i){
          missed+=!q.frame(w,h,false,28,false,mv,true);
          assert(q.input==i && !q.runtime && !q.result && !q.output);
       }
       assert(missed==67 && q.launches==int(!pressure) && q.drops==int(!pressure));
       assert(q.drains==2*int(pressure) && q.waits==q.drains && q.buildHold.active==pressure);
       UINT frame68=0;
       if(pressure){
           assert(!q.building && q.buildHold.until==tick+kVramRetryMs);
           q.available(direct+addon);
           tick+=kVramRetryMs-1;
           assert(!q.frame(w,h,false,28,false,mv,true) && !q.launches && q.input==68);
           ++tick;
           assert(!q.frame(w,h,false,28,false,mv,true) && q.launches==1 && q.startsFresh==1);
           q.done();
           assert(q.frame(w,h,false,28,false,mv,true) && q.installed==1 && q.output==70);
       }else{
           q.done();
           assert(q.frame(w,h,false,28,false,mv,true) && q.installed==1 && q.output==68);
           frame68=q.output;
       }
       assert(q.geometry.width==w && q.geometry.height==h && !q.geometry.bucketed);
       std::printf("motion=%u drs=%u direct case=%s direct_missing=%d active_at_67=0 launches_at_67=%d "
                   "drains=%d waits=%d retry_ms=%u frame68=%u first_recovered_id=%u\n",mv,mode,
                   test==0?"one_byte_short":test==1?"exact":test==2?"unknown":"larger_measurement",
                   missed,int(!pressure),q.drains,q.waits,pressure?UINT(kVramRetryMs):0u,frame68,q.output);
    }
 }
 std::puts("PASS grid budget boundaries, observed size override, direct pressure and optional retention");
}
"""
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'grid_budget'
    compiler = os.environ.get('CXX','g++')
    subprocess.run([compiler, '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(base['root'] / 'backend/mochizuki_runtime'), '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-no-pie', '-x', 'c++', '-', '-o', str(exe)],
                   check=True, input=text, text=True)
    for key, raw in [('runtime',runtime.encode()), ('fixture',text.encode()), ('binary',exe.read_bytes())]:
        print('grid_budget223',compiler,key,sha256(raw).hexdigest(),flush=True)
    subprocess.run([exe],check=True)
