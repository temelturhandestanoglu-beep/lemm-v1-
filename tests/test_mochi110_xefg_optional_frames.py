#!/usr/bin/env python3
"""Exercise native XeFG optional history and full-frame reset identity.

The production ring, constants detour and lifecycle helpers execute unchanged.
The existing reset-order fixture supplies deterministic COM/D3D/SDK boundaries.
No Windows, vendor DLL, physical GPU or rendered pixels execute. The first UI
arriving after constants is recorded separately as a known, non-gating limit.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess


STUBS = r'''
using PFN_XefgTag=int32_t(*)(void*,ID3D12GraphicsCommandList*,uint32_t,const XefgResource*);
struct DeferredXessTag {PFN_XefgTag real;void* context;XefgResource resource;};
mochi::native::DeferredProvider<DeferredXessTag> xefg_deferred;
std::set<PFN_XefgTag> xefg_deferred_supported;
std::mutex xefg_deferred_meta;
int32_t sdkConstants(void*,uint32_t,const void*);
using PFN_XefgConstants=int32_t(*)(void*,uint32_t,const void*);
PFN_XefgConstants real_xefg_constants[]={sdkConstants};
std::atomic<bool> xefg_tracks_present[1]{true};
int selectResult=0;
int32_t selectSDK(void*,uint32_t){return selectResult;}
using PFN_XefgPresentId=int32_t(*)(void*,uint32_t);
PFN_XefgPresentId real_xefg_present_id[]={selectSDK};
namespace fd { std::mutex m;std::unordered_map<void*,int> ctxs;void flush(int&,void*){} }
'''


MAIN = r'''
int main(int argc,char**argv){
 if(argc!=4)return 2;
 const std::string mode=argv[1];const unsigned type=unsigned(std::stoul(argv[2]));
 const unsigned lag=unsigned(std::stoul(argv[3]));
 if((type!=0&&type!=3)||(lag!=1&&lag!=2))return 2;
 Replay r;xd::on=true;bool good=true;Calls expected;
 if(mode=="source-overwrite"||mode=="wrap-source-overwrite"){
  const uint32_t target=mode=="wrap-source-overwrite"?0u:100u;
  const uint32_t source=target-lag;
  r.warm(source);r.tag(source,type);fgd::selected_lag=lag;r.constants(target);
  // A future capture uses the source's modulo-four slot before the target tags it.
  r.tag(source+4,type);const auto use=r.tag(target,type);
  expected={{source,0},{target,0}};
  good=!use.original&&use.content==source;
  std::cout<<"selected="<<use.content<<" original="<<use.original<<" wanted="<<source<<" ";
 }else if(mode=="lag-transition"){
  r.warm(98);r.tag(98,type);r.warm(99);r.tag(99,type);
  fgd::selected_lag=lag;r.constants(100);fgd::selected_lag=lag==2?1:2;
  const auto depth=r.tag(100,1),motion=r.tag(100,2),optional=r.tag(100,type);
  const uint32_t wanted=lag==2?98u:99u;
  good=!depth.original&&!motion.original&&!optional.original&&
       depth.content==wanted&&motion.content==wanted&&optional.content==wanted;
  expected={{98,0},{99,0},{100,0}};
  std::cout<<"depth="<<depth.content<<" motion="<<motion.content<<" optional="<<optional.content<<" ";
 }else if(mode=="reset-alias"||mode=="wrap-reset-alias"){
  const uint32_t target=mode=="wrap-reset-alias"?0u:100u;
  const uint32_t source=target-lag;
  r.warm(source);fgd::selected_lag=lag;
  r.tag(target,type);r.tag(target+4,type);
  r.constants(target);r.constants(target+4);
  // Both unconsumed fallback identities survive a shared physical ring index.
  expected={{source,0},{target,1},{target+4,1}};
 }else if(mode=="accepted-reset-consumed"||mode=="failed-constants-retry"){
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.tag(100,type);
  if(mode=="failed-constants-retry"){
   constantsResult=[](uint32_t id){return id==100?-4:0;};r.constants(100,0,-4);
   constantsResult=[](uint32_t){return 0;};
  }else r.constants(100);
  r.constants(100);
  expected={{source,0},{100,1},{100,mode=="failed-constants-retry"?1u:0u}};
 }else if(mode=="reentrant-fallback"||mode=="recreated-context-fallback"){
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.tag(100,type);
  constantsResult=[&](uint32_t id){
   if(id==100){
    if(mode=="recreated-context-fallback"){
     xefg_delay_forget(&r.context);xefg_proxy_observed(&r.context,true);r.warm(source);
     fgd::selected_lag=lag;
    }
    r.tag(100,type); // A NEW fallback arrives while the SDK callback is unlocked.
   }
   return 0;
  };
  r.constants(100);constantsResult=[](uint32_t){return 0;};r.constants(100);
  expected={{source,0},{100,1}};
  if(mode=="recreated-context-fallback")expected.emplace_back(source,0);
  expected.emplace_back(100,1);
 }else if(mode=="repeated-constants-lag"){
  r.warm(98);r.tag(98,type);r.warm(99);r.tag(99,type);
  fgd::selected_lag=lag;r.constants(100);fgd::selected_lag=lag==2?1:2;r.constants(100);
  const auto depth=r.tag(100,1),motion=r.tag(100,2),optional=r.tag(100,type);
  const uint32_t wanted=lag==2?98u:99u,wantedNext=lag==2?100u:99u;
  good=!depth.original&&!motion.original&&!optional.original&&
       depth.content==wanted&&motion.content==wanted&&optional.content==wanted;
  r.constants(101);
  const auto nextDepth=r.tag(101,1),nextMotion=r.tag(101,2),nextOptional=r.tag(101,type);
  good=good&&!nextDepth.original&&!nextMotion.original&&!nextOptional.original&&
       nextDepth.content==wantedNext&&nextMotion.content==wantedNext&&nextOptional.content==wantedNext;
  expected={{98,0},{99,0},{100,0},{100,0},{101,0}};
  good=good&&sdkSource==Calls{{98,98},{99,99},{100,wanted},{100,wanted},{101,wantedNext}};
  std::cout<<"first="<<depth.content<<" optional="<<optional.content<<" next="<<nextDepth.content<<" ";
  for(const auto&[id,sourceId]:sdkSource)std::cout<<"constants"<<id<<"="<<sourceId<<" ";
 }else if(mode=="promised-constants-overwrite"){
  r.warm(98);r.tag(98,type);r.warm(99);r.tag(99,type);
  fgd::selected_lag=lag;r.constants(100);
  const uint32_t source=lag==1?99u:98u;
  r.constants(source+4); // Same constants-ring slot as the promised source; no resource tag.
  fgd::selected_lag=lag==1?2:1;r.constants(100);
  const auto depth=r.tag(100,1),motion=r.tag(100,2),optional=r.tag(100,type);
  good=!depth.original&&!motion.original&&!optional.original&&
       depth.content==source&&motion.content==source&&optional.content==source;
  expected={{98,0},{99,0},{100,0},{source+4,1},{100,0}};
  good=good&&sdkSource==Calls{{98,98},{99,99},{100,source},{source+4,lag==1?103u:100u},{100,source}};
  for(const auto&[id,sourceId]:sdkSource)std::cout<<"constants"<<id<<"="<<sourceId<<" ";
 }else if(mode=="zero-lag-reset-ack"){
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.tag(100,type);
  fgd::selected_lag=0;r.constants(100); // A pre-existing fallback still needs an actual reset acknowledgement.
  fgd::selected_lag=lag;r.constants(100);
  expected={{source,0},{100,1},{100,0}};
 }else if(mode=="context-isolation"){
  Replay other;const uint32_t source=100-lag;
  r.warm(source);other.warm(source);fgd::selected_lag=lag;
  r.tag(100,type);other.constants(100);r.constants(100);
  expected={{source,0},{source,0},{100,0},{100,1}};
 }else if(mode=="cancel-reset"){
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.tag(100,type);
  embedded_cancel_unrecorded_copies();r.constants(100);
  expected={{source,0},{100,0}};
 }else if(mode=="forget-reset"){
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.tag(100,type);
  xefg_delay_forget(&r.context);xefg_proxy_observed(&r.context,true);
  r.warm(source);fgd::selected_lag=lag;r.constants(100);
  expected={{source,0},{source,0},{100,0}};
 }else if(mode=="reset-capacity"||mode=="reset-overflow"||
          mode=="overflow-cancel"||mode=="overflow-forget"){
  fgd::selected_lag=lag;
  // Each ID has no optional history. All share one physical ring index.
  // The 257th distinct unfinished frame exceeds the documented 256-ID bound.
  const unsigned count=mode=="reset-capacity"?256u:257u;
  for(unsigned i=0;i<count;++i)r.tag(1000+4*i,type);
  const uint32_t source=100-lag;
  r.warm(source);fgd::selected_lag=lag;r.constants(100);
  const uint32_t reset=mode=="reset-capacity"?0u:1u;
  expected={{source,0},{100,reset}};
  if(mode=="reset-overflow"){
   // Reading one fallback and unrelated constants cannot clear saturated state.
   r.constants(1000);r.constants(100);
   expected.emplace_back(1000,1);expected.emplace_back(100,1);
  }else if(mode=="overflow-cancel"||mode=="overflow-forget"){
   if(mode=="overflow-cancel")embedded_cancel_unrecorded_copies();
   else {xefg_delay_forget(&r.context);xefg_proxy_observed(&r.context,true);}
   r.warm(source);fgd::selected_lag=lag;r.constants(100);
   expected.emplace_back(source,0);expected.emplace_back(100,0);
  }
 }else if(mode=="no-optional"||mode=="warm-optional"){
  const uint32_t source=100-lag;
  r.warm(source);if(mode=="warm-optional")r.tag(source,type);
  fgd::selected_lag=lag;r.constants(100);
  if(mode=="warm-optional"){
   const auto use=r.tag(100,type);good=!use.original&&use.content==source;
  }
  expected={{source,0},{100,0}};
 }else if(mode=="characterize-late-ui"){
  r.warm(98);fgd::selected_lag=2;r.constants(100);const auto ui=r.tag(100,3);
  const bool reproduced=ui.original&&ui.content==100&&sdkReset.back()==std::pair<uint32_t,uint32_t>{100,0};
  std::cout<<"known_limit=late_first_ui_after_constants reproduced="<<reproduced
           <<" UI="<<ui.content<<" reset="<<sdkReset.back().second<<" gating=false\n";
  return 0;
 }else return 2;
 good=good&&sdkReset==expected;
 std::cout<<"case="<<mode<<" type="<<type<<" lag="<<lag;
 for(const auto&[id,reset]:sdkReset)std::cout<<" frame"<<id<<"="<<reset;
 if(!good){std::cout<<" expected";for(const auto&[id,reset]:expected)std::cout<<" frame"<<id<<"="<<reset;}
 std::cout<<" passed="<<good<<" windows=false gpu=false vendor=false\n";
 return good?0:1;
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    repo,out=args.repo.resolve(),args.out.resolve()
    if out.is_relative_to(repo):
        parser.error('Evidence must be outside the source tree')
    out.mkdir(parents=True,exist_ok=True)
    fixture=repo/'tests/test_mochi110_xefg_reset_order.py'
    spec=importlib.util.spec_from_file_location('native_reset_fixture',fixture)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    path=repo/'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp'
    source=path.read_text()
    start=source.index('namespace xd {')
    ring=source[start:source.index('}  // namespace xd',start)+len('}  // namespace xd')]
    sections={name:module.method(source,marker) for name,marker in [
        ('constants','int32_t xefg_constants(PFN_XefgConstants real,'),
        ('present_id','template<int I> int32_t xefg_present_id('),
        ('proxy_observed','void xefg_proxy_observed('),
        ('any_pending','bool xefg_any_pending()'),('pending','bool xefg_pending('),
        ('cancel','void embedded_cancel_unrecorded_copies('),
        ('forget','void xefg_delay_forget('),('defer','bool defer_xefg_tag('),
        ('flush','bool xefg_flush_deferred('),
        ('wrapper','template <int I> int32_t xefg_constants_at(')]}
    unit=module.PREFIX+ring+STUBS+'\n'.join(sections.values())
    # Opaque matrix bytes carry a hand-derived source ID in this CPU fixture.
    # Recording them at the SDK boundary verifies the selected constants payload,
    # independently of the production history-selection helpers.
    replay=module.MAIN.split('int main(int argc,')[0]
    replay=replay.replace('Calls sdkReset;', 'Calls sdkReset; Calls sdkSource;')
    replay=replay.replace('sdkReset.emplace_back(id,value);return constantsResult(id);',
        'uint32_t sourceId=0;std::memcpy(&sourceId,bytes,4);sdkSource.emplace_back(id,sourceId);'
        'sdkReset.emplace_back(id,value);return constantsResult(id);')
    replay=replay.replace('uint8_t bytes[xd::kConstants]{};',
        'uint8_t bytes[xd::kConstants]{};std::memcpy(bytes,&id,4);')
    unit+=replay+MAIN
    cpp,exe=out/'actual.cpp',out/'actual'
    cpp.write_text(unit)
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
             '-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I',str(repo),
             '-I',str(repo/'third_party/mochizuki/windows/src/core'),str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases=[];characterization=[]
    scenarios=[(name,kind,lag)
        for name in ['source-overwrite','wrap-source-overwrite','lag-transition',
                     'reset-alias','wrap-reset-alias','accepted-reset-consumed','failed-constants-retry',
                     'reentrant-fallback','recreated-context-fallback','repeated-constants-lag',
                     'promised-constants-overwrite','zero-lag-reset-ack',
                     'context-isolation','cancel-reset','forget-reset','reset-capacity',
                     'reset-overflow','overflow-cancel','overflow-forget','no-optional','warm-optional']
        for kind in [0,3] for lag in [1,2]]
    if build.returncode:
        print(build.stdout+build.stderr)
    else:
        for name,kind,lag in scenarios:
            run=subprocess.run([str(exe),name,str(kind),str(lag)],capture_output=True,text=True,timeout=10)
            identity=f'{name}-type{kind}-lag{lag}'
            (out/(identity+'.log')).write_text(run.stdout+run.stderr)
            row=dict(case=identity,exit_code=run.returncode,output=run.stdout+run.stderr)
            cases.append(row);print(row['output'].strip(),flush=True)
        run=subprocess.run([str(exe),'characterize-late-ui','3','2'],capture_output=True,text=True,timeout=10)
        row=dict(case='late-first-ui-after-constants',gating=False,exit_code=run.returncode,
                 known_limitation_reproduced='reproduced=1' in run.stdout,output=run.stdout+run.stderr)
        characterization.append(row)
        (out/'known-limit-late-ui.log').write_text(row['output']);print(row['output'].strip(),flush=True)
    report=dict(passed=not build.returncode and len(cases)==len(scenarios) and all(row['exit_code']==0 for row in cases),
        source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
        test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        deferred_header_sha256=hashlib.sha256((repo/'OptiScaler/dlssnr/backend/MochizukiNativeDeferred.h').read_bytes()).hexdigest(),
        compiled_unit_sha256=hashlib.sha256(unit.encode()).hexdigest(),
        extracted_sha256={name:hashlib.sha256(value.encode()).hexdigest() for name,value in [('xd_namespace',ring),*sections.items()]},
        compile_command=command,compile_exit=build.returncode,cases=cases,characterization=characterization,
        windows_executed=False,physical_gpu_executed=False,vendor_executed=False,
        scope='Actual native xd ring, constants detour and lifecycle helpers; optional HUD/UI source identity, reset identity/retries, bounded saturation and cancellation. Deterministic COM, command-copy, GPU-ownership and SDK boundary doubles. Late-first-UI-after-constants remains a non-gating characterization.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())
