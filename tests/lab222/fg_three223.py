"""Isolated three-tree FG policy comparison using the existing CPU fixtures; no SDK or game."""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

REVS=('ad0e36ff6a0ab158e46c557c46843413590fe635','63312fbb6eed0e4ce8f803119dc171c88f5ac9be',
      '8bfa168d8acf5b718d45518c34f2af0e6d537dc6')
SOURCES=('OptiScaler/Config.h','OptiScaler/framegen','OptiScaler/low_latency',
         'OptiScaler/menu/menu_common.cpp','OptiScaler/menu/input','OptiScaler/menu/menu_overlay_base.cpp',
         'OptiScaler/menu/menu_overlay_dx.cpp','tools/dx9-x86/Latency219.h','tools/dx9-x86/bridge.h',
         'tests/lemmylevni2')
TESTS=Path('tests/lemmylevni2')
CXX=['g++','-std=c++20','-O1','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all']
if not __debug__:
    raise RuntimeError('assertions required')


def revisions(candidate):
    if len(candidate)!=40 or set(candidate)-set('0123456789abcdef'):
        raise ValueError('a full candidate commit SHA is required')
    if subprocess.check_output(['git','rev-parse','--verify',candidate+'^{commit}'],text=True).strip()!=candidate:
        raise ValueError('invalid candidate commit')
    revs=(*REVS[:2],candidate)
    if len({r[:8] for r in revs})!=3:
        raise ValueError('candidate must be distinct from both controls')
    return revs


def text(path):
    return path.read_text(encoding='utf-8-sig')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cut(s,first,last):
    i=s.index(first)
    return s[i:s.index(last,i)]


def function(s,first):
    return cut(s,first,'\n}')+'\n}\n'


def fixture(path,key):
    for entry in ast.parse(text(path)).body:
        if isinstance(entry,ast.Assign) and entry.targets[0].id==key:
            return ast.literal_eval(entry.value)
    raise ValueError(key)


def openfg(src,common):
    # Keep the SDK shim and clock from openfg_latency221. Older code directly
    # records the last owned Present and lacks a status getter. Do not fake one.
    pacer=text(src/'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp')
    driver=text(src/'OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp')
    menu=text(src/'OptiScaler/menu/menu_overlay_base.cpp')
    bridge=text(src/'tools/dx9-x86/bridge.h')
    template=fixture(common/'openfg_latency221.py','cpp').split('int main(')[0]
    note=(function(pacer,'void NoteOwnPresent(') if 'void NoteOwnPresent(' in pacer else
          'void NoteOwnPresent(Clock::time_point t){'+cut(pacer,'s_lastOwnPresent = t.time_since_epoch().count();','\n')+'}')
    replacements={
        'own':function(pacer,'uint32_t PacerOwnFrames()'),
        'recent':function(pacer,'bool PacerOwnRecently()'),
        'high':function(pacer,'bool PacerHighRecently()') if 'bool PacerHighRecently()' in pacer else '',
        'dynamic':cut(pacer,'bool PacerDynamic()', 'uint32_t PacerDynamicMax()'),
        'note':note,'status':'',
        'sleep':function(driver,'inline HRESULT AntiLag2::al2_sleep()').replace('std::chrono::steady_clock','FakeClock').replace('std::format','fmtStub'),
        'beat':function(menu,'void OptiScalerFrameBeat('),
        'fields':cut(bridge,'latency219::Start start;', '// The host starts'),
        'letgo':cut(bridge,'void LetGo(', '// Collects the answer').replace('Clock()', 'ClockUs()'),
    }
    for key,fragment in replacements.items():
        template=template.replace('@'+key+'@',fragment)
    return template+r"""
int main(int argc,char** argv){
  using namespace OpenFG;
  assert(argc==2);
  AntiLag2 d;
  std::string test=argv[1];
  auto present=[](int x){
    s_gameFrames=ReflexHooks::n=x-1;
    if(PacerOwnFrames())NoteOwnPresent(Clock::now());
  };
  if(test=="grid"){
    puts("api,feed,from,multiplier,opt_in,requested,interval_us,driver_limit,calls,enabled,first,last");
    for(int api:{11,12})for(int route:{0,1,2})for(int x=2;x<=6;++x)
    for(int opt:{0,1})for(int request:{0,1})for(int us:{0,16667,6944}){
      s_lastOwnPresent=0;s_lastHighPresent=0;
      s_fed=route==0;from=route==1?1:3;
      d.dx12_ctx.m_pAntiLagAPI=api==12;d.dx11_ctx.m_pAntiLagAPI=api==11;
      d.minimum_interval_us=us;d.requested=request;
      Config::Instance()->OpenFGAntiLagAt4X.on=opt;
      int enabled=0,first=0;
      s_gameFrames=ReflexHooks::n=x-1;
      for(int i=0;i<32;i++){
        limit=-1;
        assert(d.al2_sleep()==0 && limit==(us==0?0:us==16667?60:144));
        enabled+=observed;
        if(i==0)first=observed;
        assert(!observed || request);
        present(x);Clock::time+=16667us;
      }
      printf("%d,%d,%u,%d,%d,%d,%d,%d,32,%d,%d,%d\n",api,int(s_fed.load()),from,x,opt,request,us,limit,enabled,first,observed);
    }
    return 0;
  }
  if(test=="menu"){
    puts("openfg,multiplier,calls,menu_samples,menu_gaps,held_at_240,first_held_after_menu,held_at_600,cooldown_at_600");
    for(int open:{0,1})for(unsigned x=2;x<=6;x++){
      State::Instance().openFgActive=open;
      Bridge b;b.status.state=StateHold|2|(x<<4);
      int gaps=0,held=0,recovered=-1,after=0,remaining=0;
      for(int i=0;i<800;i++){
        ++b.frame;now=1000000+16667*i;
        const bool visible=i>=250 && i<370;
        MenuCommon::visible=visible;
        DlssNr::Beat219::at=now-16000;
        DlssNr::Beat219::lay=visible?0:4200;
        int64_t at=0,ready=0;
        OptiScalerFrameBeat(&at,&ready);
        assert(!DlssNr::Beat219::at);
        if(visible && at==0 && ready==0)++gaps;
        b.told=uint32_t(at);b.ready=ready;
        b.LetGo(now-1100,now-600,std::exchange(b.heldFor,0));
        if(i==240)held=b.start.Held();
        if(i>=370 && recovered<0 && b.start.Held())recovered=i;
        if(i==600){after=b.start.Held();remaining=b.start.Remaining();}
      }
      assert(held);
      printf("%d,%u,800,120,%d,%d,%d,%d,%d\n",open,x,gaps,held,recovered,after,remaining);
    }
    return 0;
  }
  // A fresh process for each sequence resets the per-session guard.
  int index=0,x,delay,request,opt,open,dynamic;
  long long start;
  puts("event,at_us,multiplier,request,opt_in,openfg,dynamic,hold_ms,return_code,driver_enabled,report_callback,limit");
  while(scanf("%lld%d%d%d%d%d%d%d",&start,&x,&delay,&request,&opt,&answer,&open,&dynamic)==8){
    Clock::time=Clock::time_point(std::chrono::microseconds(start));
    s_dynamic=dynamic;d.requested=request;
    State::Instance().openFgActive=open;
    Config::Instance()->OpenFGAntiLagAt4X.on=opt;
    if(open)present(x);
    else s_gameFrames=ReflexHooks::n=0;
    lag=delay;state=-1;limit=-1;
    int hr=d.al2_sleep();
    assert(hr==answer && limit==60 && d.requested==request && Config::Instance()->OpenFGAntiLagAt4X.on==opt);
    printf("%d,%lld,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",++index,start,x,request,opt,open,dynamic,delay,hr,observed,state,limit);
  }
}
"""


def wake(src,common):
    fg=src/'OptiScaler/framegen'
    body=text(fg/'xefg/XeFG_Dx12.cpp')
    base=text(fg/'IFGFeature.cpp')
    dx=text(fg/'IFGFeature_Dx12.cpp')
    template=fixture(common/'xefg_wake222.py','source')
    # Only the wake and shutdown cases exist in both versions. The 2.1.22
    # per-swapchain debug setters are checked by xefg_wake222 separately.
    template=template[:template.index('    void Created()')]+'};\n'+cut(template,'int main(){','    Feature d;')+'\n}\n'
    template=template.replace('    @FIELDS@','')
    for key,fragment in {
        'STATE':cut(base,'bool IFGFeature::IsActive()', 'bool IFGFeature::IsDispatched()'),
        'TARGET':cut(base,'void IFGFeature::UpdateTarget()', 'UINT64 IFGFeature::FrameCount()'),
        'WAKE':cut(dx,'    if (_waitingNewFrameData)', '    auto fIndex = GetIndex();'),
        'PRESENT':cut(body,'    if ((_fgFramePresentId - _lastFGFramePresentId) > 3', 'bool XeFG_Dx12::SetResource('),
        'LIFETIME':cut(body,'void XeFG_Dx12::Activate()', 'bool XeFG_Dx12::Shutdown()'),
        'EVALUATE':cut(body,'    // If FG Enabled from menu', '    state.scChanged = false;'),
    }.items():
        template=template.replace('@'+key+'@',fragment.replace('XeFG_Dx12::','').replace('IFGFeature::',''))
    old=cut(template,'    int failures = 0;', '    auto& cfg =')
    return template.replace(old,r"""
    puts("input,check,success,starts,stops");
    auto check = [&](bool ok,const char* what){
        printf("%s,%s,%d,%d,%d\n",State::Instance().activeFgInput==FGInput::DLSSG?"DLSSG":"Upscaler",what,ok,starts,stops);
    };
""")


def startup(src,common):
    path=src/TESTS/'openfg_input221.py'
    # Use the unchanged production-code extraction of openfg_input221, replacing
    # only the measurement clock for deterministic exact-boundary probes.
    scope={'__file__':str(path)}
    code=text(common/'openfg_input221.py').partition('with tempfile.TemporaryDirectory() as ')[0]
    exec(compile(code,str(path),'exec'),scope)
    body=scope['cpp'].split('int main()')[0]
    body=body.replace('std::chrono::steady_clock::now()', 'std::chrono::steady_clock::time_point(std::chrono::seconds(100))')
    return body+r"""
int main(){
    using namespace InputCommon;
    using enum ForceReflex;
    auto& s=State::Instance();
    auto& force=Config::Instance()->FN_ForceReflex.value;
    auto& preference=Config::Instance()->LowLatencyOutput.value;
    auto start=[](LowLatencyMode mode){
        currently_active_tech.store(nullptr);
        assert(init_tech(nullptr,API::DX12,mode));
        return currently_active_tech.load();
    };
    int selection=0;
    puts("case,selection,mode,applied,force,preference,actual,desired");
    auto report=[&](const char* name){
        auto tech=currently_active_tech.load();
        printf("%s,%d,%d,%d,%d,%d,%d,%d\n",name,selection,int(s.dlssgLastSetMode),int(tech->applied),
               int(force),int(preference),int(activeOutput),int(desired()));
    };
    for(auto mode:{LowLatencyMode::AntiLag2,LowLatencyMode::XeLL,LowLatencyMode::LatencyFlex,
                   LowLatencyMode::Reflex,LowLatencyMode::FpsLimiter}){
        selection=int(mode);force=InGame;preference=mode;s.dlssgDetectedInterpolationCount=1;
        s.dlssgLastSetMode=sl::DLSSGMode::eOn;
        start(mode);tick();report("fixed2");
        s.dlssgLastSetMode=sl::DLSSGMode::eDynamic;
        tick();report("dynamic");
        s.dlssgLastSetMode=sl::DLSSGMode::eOn;
        tick();report("return2");
        force=InGame;s.dlssgDetectedInterpolationCount=2;
        start(mode);report("fixed3_start");
        tick();report("fixed3");
        force=ForceEnable;tick();report("manual_on");
        force=ForceDisable;tick();report("manual_off");
        force=InGame;s.dlssgLastSetMode=sl::DLSSGMode::eOff;
        tick();report("off");
    }
    force=InGame;s.dlssgDetectedInterpolationCount=1;s.dlssgLastSetMode=sl::DLSSGMode::eOn;
    for(auto mode:{LowLatencyMode::Auto,LowLatencyMode::AntiLag2,LowLatencyMode::Reflex,LowLatencyMode::XeLL}){
        selection=int(mode);preference=mode;fail=true;
        auto target=mode==LowLatencyMode::Auto?LowLatencyMode::AntiLag2:mode;
        start(target);
        auto anchor=failed_time;
        failed_time=anchor-std::chrono::milliseconds(9999);report("fallback9999");
        failed_time=anchor-std::chrono::milliseconds(10000);report("fallback10000");
        fail=false;start(desired());report("retry");
    }
    paced=true;s.openFgActive=false;s.dlssgDetectedInterpolationCount=3;s.dlssgLastSetMode=sl::DLSSGMode::eDynamic;
    preference=LowLatencyMode::XeLL;selection=int(preference);start(preference);tick();report("xefg_xell");
}
"""


def archive(rev,path):
    path.mkdir()
    data=subprocess.check_output(['git','archive',rev,'--',*SOURCES])
    subprocess.run(['tar','-xC',path],input=data,check=True)


def suite(src,common):
    tests='input_return220 input_health xefg_al2_217 xefg_rejection xell217 xell_compare222 fg213 openfg_input221 openfg_latency221 xefg_wake222'
    items={}
    for name in tests.split():
        file=src/TESTS/(name+'.py')
        origin=src.name
        if not file.exists():
            assert src.name==REVS[0][:8]
            if name in ('openfg_latency221','xefg_wake222'):
                items[name]={'status':'unsupported'}
                continue
            assert name in ('xell_compare222','openfg_input221')
            file.write_bytes((common/file.name).read_bytes())
            origin=REVS[1][:8]
        result=subprocess.run([sys.executable,'-B',file],cwd=src,capture_output=True,text=True)
        log=result.stdout+result.stderr
        if result.returncode:
            if (name=='openfg_input221' and src.name==REVS[0][:8] and result.returncode==1
                    and log.count('failed: ')==18 and 'non-zero exit status 1' in log):
                # The old arm lacks the fixes asserted in this post-release regression test.
                log=log.partition('Traceback')[0]
            else:
                raise RuntimeError((name,src.name,log))
        items[name]={'fixture':origin,'sha256':digest(file),'exit':result.returncode,
                     'output':log.strip().splitlines()}
    return items


def caps(src,common):
    root=src/'OptiScaler/low_latency'
    source=text(root/'input/input_common.cpp')
    limiter=text(root/'low_latency_tech/ll_fps_limiter.cpp')
    header=text(root/'low_latency_tech/ll_fps_limiter.h')
    return r"""
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <optional>
#include <string>
enum class FGOutput { XeFG, Other };
enum class LowLatencyMode { XeLL, Reflex, AntiLag2, FpsLimiter };
enum class LowLatencyInput { None, AntiLag2 };
enum class API { DX12, Vulkan };
struct FG {
    bool paused;
    uint32_t n;
    bool IsActive(){return true;}
    bool IsPaused(){return paused;}
    bool OwnsSwapchain(int sc){return sc==1;}
    uint32_t GetInterpolatedFrameCount(){return n;}
};
struct State {
    FGOutput activeFgOutput;
    FG* current;
    FG* currentVkFG;
    FG* CurrentFG(){return current;}
    int dlssgDetectedInterpolationCount;
    static State& Instance(){static State s;return s;}
};
LowLatencyMode activeOutput;
LowLatencyInput activeInput;
API output_api;
namespace VulkanHooks {int LowLatencySwapchain(){return 1;}}
namespace ReflexHooks {unsigned n;unsigned dlssgFrameCountToGenerate(){return n;}}
bool reports_frame_generation(LowLatencyInput){return true;}
"""+function(source,'bool InputCommon::xefg_paced()').replace('InputCommon::','')+r"""
uint32_t target(bool active,float fpsLimit){
    auto& state=State::Instance();
"""+cut(source,'    uint32_t interval = 0;','    limits_fps = active;')+r"""
    return interval;
}
enum class ForceReflex {InGame,ForceDisable};
using IUnknown=int;
enum class MarkerType {SIMULATION_START,OTHER};
struct MarkerParams {MarkerType marker_type;};
namespace Util {uint64_t now=100000000; uint64_t GetTimestamp(){return now;}}
uint64_t waited=0;
int eepy(uint64_t t){waited+=t;Util::now+=t;return 0;}
#define LOG_ERROR(...) ((void)0)
struct FpsLimiter {
    ForceReflex low_latency_override=ForceReflex::InGame;
"""+cut(header,'    uint32_t minimum_interval_us =','    void limit();')+cut(header,'    bool is_limiting()', '\n')+r"""
    void limit();
    void sleep(std::optional<uint32_t>);
    void set_marker(IUnknown*,const MarkerParams&);
};
"""+function(limiter,'void FpsLimiter::limit()')+function(limiter,'void FpsLimiter::sleep(')+function(limiter,'void FpsLimiter::set_marker(')+r"""
int main(){
    auto& s=State::Instance();
    puts("route,multiplier,active,fps,interval_us,next_after_1ms_ns,miss_1s_ns,force_off_ns,marker22_ns");
    for(std::string route:{"own","paused","xefg_xell","vk_reflex","al2","dlssg","fsr_input"}){
      for(unsigned n=1;n<=5;++n){
        if(route=="fsr_input"&&n!=1)continue;
        FG fg{route=="paused",n};
        bool dlssg=route=="dlssg"||route=="al2";
        s.current=dlssg||route=="fsr_input"?nullptr:&fg;
        s.currentVkFG=route=="vk_reflex"?&fg:nullptr;
        s.dlssgDetectedInterpolationCount=dlssg?n:0;
        ReflexHooks::n=s.dlssgDetectedInterpolationCount;
        s.activeFgOutput=route=="xefg_xell"?FGOutput::XeFG:FGOutput::Other;
        output_api=route=="vk_reflex"?API::Vulkan:API::DX12;
        activeInput=route=="fsr_input"?LowLatencyInput::AntiLag2:LowLatencyInput::None;
        activeOutput=route=="al2"?LowLatencyMode::AntiLag2:route=="xefg_xell"?LowLatencyMode::XeLL:
                     route=="vk_reflex"?LowLatencyMode::Reflex:LowLatencyMode::FpsLimiter;
        for(int active:{0,1})for(int fps:{0,60,144}){
          uint32_t base=!active||!fps?0:fps==60?16667:6944;
          uint32_t expected=base;
          if(route=="own"||route=="dlssg"||route=="fsr_input"||(route=="al2"&&n==1))expected*=n+1;
          uint32_t t=target(active,fps);assert(t==expected);
          uint64_t normal=t?1000ull*t-1000000:0;
          FpsLimiter a,b;a.minimum_interval_us=b.minimum_interval_us=t;
          waited=0;a.sleep(1);assert(!waited);
          Util::now+=1000000;a.sleep(2);auto next=waited;assert(next==normal);
          waited=0;Util::now+=1000000000;a.sleep(3);auto miss=waited;assert(!miss);
          a.low_latency_override=ForceReflex::ForceDisable;
          a.sleep(4);auto disabled=waited;assert(!disabled&&!a.next_frame_timestamp);
          for(int i=1;i<=20;++i){
            b.set_marker(nullptr,{MarkerType::OTHER});
            b.set_marker(nullptr,{MarkerType::SIMULATION_START});
            assert(!b.next_frame_timestamp&&!waited);
          }
          b.set_marker(nullptr,{MarkerType::SIMULATION_START});
          assert(!waited&&bool(b.next_frame_timestamp)==bool(t));
          Util::now+=1000000;b.set_marker(nullptr,{MarkerType::SIMULATION_START});
          assert(waited==normal);
          printf("%s,%u,%d,%d,%u,%lu,%lu,%lu,%lu\n",route.c_str(),n+1,active,fps,t,next,miss,disabled,waited);
        }
      }
    }
}
"""


def rows(exe,*args,events=''):
    res=subprocess.run([exe,*args],input=events,text=True,capture_output=True)
    if res.returncode or res.stderr:
        raise RuntimeError((exe,args,res.returncode,res.stderr))
    data=list(csv.DictReader(res.stdout.splitlines()))
    assert data and all(None not in r and None not in r.values() for r in data)
    return data


def sequences(exe):
    def event(t,x,hold=0,*,request=1,opt=1,hr=0,active=1,dynamic=0):
        return f'{100000000+t} {x} {hold} {request} {opt} {hr} {active} {dynamic}\n'
    result=[]
    def replay(case,events):
        data=rows(exe,'events',events=''.join(events))
        assert len(data)==len(events)
        result.extend({'case':case,**r} for r in data)

    for x in (4,5,6):
        for name,span,ms,n,hr in (
                ('medium',5000000,25,6,0),('medium_spaced',10000000,25,6,0),
                ('medium_just_in',9999999,25,5,0),('medium_exact',10000000,25,5,0),
                ('threshold',5000000,24,6,0),('long',1000000,70,2,0),
                ('long_exact',10000000,70,2,0),('failed',1000000,70,2,-1)):
            events=[event(i*span//(n-1),x,ms,hr=hr) for i in range(n)]
            events.extend([event(span+1000000,x),event(span+5000000,2),event(span+6000000,x)])
            replay(name,events)
    for x in (2,3):
        replay('dynamic',[event(0,x,opt=0,dynamic=1),event(2999000,x,opt=0),event(3000000,x,opt=0)])
        replay('switch',[event(0,4,opt=0),event(1000000,x,opt=0,active=0),event(2999000,x,opt=0),
                         event(3000000,x,opt=0),event(3100000,x,opt=0,dynamic=1)])
    return result


def run_cross(src,common):
    result,build={},{}
    for make in (openfg,wake,startup,caps):
        code='#include <cassert>\n'+make(src,common)
        exe=src/make.__name__
        subprocess.run([*CXX,'-I',src,'-x','c++','-','-o',exe],input=code,text=True,check=True)
        build[exe.name]={'source_sha256':hashlib.sha256(code.encode()).hexdigest(),'exe_sha256':digest(exe)}
        if make==openfg:
            result.update(grid=rows(exe,'grid'),menu=rows(exe,'menu'),events=sequences(exe))
        else:
            result[exe.name]=rows(exe)
    return result,build


def stats(d):
    def enabled(low,opt):
        return sum(int(r['enabled']) for r in d['grid'] if r['requested']=='1' and
                   (int(r['multiplier'])<4)==low and r['opt_in']==str(opt))
    return {'rows':{k:len(v) for k,v in d.items()},
            'enabled_2x_3x_default_of_1152':enabled(True,0),
            'enabled_4x_6x_default_of_1728':enabled(False,0),
            'enabled_4x_6x_opt_in_of_1728':enabled(False,1),
            'wake_errors_of_34':sum(r['success']=='0' for r in d['wake']),
            'return2_forced_off_of_5':sum(r['case']=='return2' and r['applied']=='2' for r in d['startup']),
            'retry_latencyflex_of_4':sum(r['case']=='retry' and r['actual']=='6' for r in d['startup'])}


def compare(results):
    a,b,c=results
    diff={}
    for key in a:
        assert len(a[key])==len(b[key])==len(c[key])
        changes=[(i,r,s) for i,(r,s) in enumerate(zip(b[key],c[key]),1) if r!=s]
        diff[key]={'20_to_22':sum(r!=s for r,s in zip(a[key],b[key])),
                   '20_to_candidate':sum(r!=s for r,s in zip(a[key],c[key])),
                   '22_to_candidate':len(changes)}
        if key!='events':
            assert not changes
        else:
            assert changes and {r['case'] for _,r,s in changes}=={'medium','medium_just_in','medium_spaced'}
            for _,r,s in changes:
                assert all(k in ('driver_enabled','report_callback') or r[k]==s[k] for k in r)
                assert s['report_callback']=='2'
        if key=='caps':
            assert a[key]==b[key]
    assert stats(a)['wake_errors_of_34']==8 and stats(c)['wake_errors_of_34']==0
    return diff


def dump(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')


def collect(root,out,revs):
    results=[]
    info={'test_sha256':digest(Path(__file__).resolve()),'python':platform.python_version(),
          'host':[platform.system(),platform.machine()],'flags':CXX,
          'compiler':subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
          'revisions':{}}
    common=root/REVS[1][:8]/TESTS
    for rev in revs:
        print('cross',rev,flush=True)
        data,build=run_cross(root/rev[:8],common)
        results.append(data)
        info['revisions'][rev]={'fixtures':build,**stats(data)}
    info['different_rows']=compare(results)
    out.mkdir(parents=True,exist_ok=True)
    for key in results[0]:
        with (out/(key+'.csv')).open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['revision',*results[0][key][0]],lineterminator='\n')
            w.writeheader()
            for rev,data in zip(revs,results):
                w.writerows({'revision':rev[:8],**row} for row in data[key])
    dump(out/'summary.json',info)
    print(info['different_rows'],flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--candidate',default=REVS[2],help='full candidate commit SHA')
    args=parser.parse_args()
    revs=revisions(args.candidate)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        for rev in revs:
            archive(rev,root/rev[:8])
        collect(root,args.output,revs)
        reports={}
        for rev in revs:
            print('suite',rev,flush=True)
            reports[rev[:8]]=suite(root/rev[:8],root/REVS[1][:8]/TESTS)
        dump(args.output/'suites.json',reports)


if __name__=='__main__':
    main()
