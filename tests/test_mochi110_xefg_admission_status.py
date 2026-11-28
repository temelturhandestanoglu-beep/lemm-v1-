#!/usr/bin/env python3
"""Exercise actual XeFG input admission and final tag commit with SDK warnings.

Reuses the production-body admission fixture. Camera/config construction and
native GPU ownership are explicit CPU boundaries. Resource admission, slot
poisoning/readiness, backbuffer tagging, constants/ID commit and cut-continuity
bookkeeping run real production code. No vendor DLL or physical GPU executes.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess


SDK = r'''
namespace XeFGProxy {
struct Call {std::string stage;unsigned id;ID3D12Resource* image;};
std::vector<Call> observed;
std::string selected;
int injected=0;
int Record(const std::string& stage,unsigned id,ID3D12Resource* image=nullptr){
 observed.push_back({stage,id,image});return stage==selected?injected:0;
}
int Constants(void*,unsigned id,ConstantsData* data){assert(data->resetHistory);return Record("constants",id);}
auto TagFrameConstants(){return &Constants;}
int Id(void*,unsigned id){return Record("present-id",id);}
auto SetPresentId(){return &Id;}
int Ui(){return 0;}
auto SetUiCompositionState(){return &Ui;}
int Tag(void*,void*,unsigned id,Data* data){
 if(data->type==XEFG_SWAPCHAIN_RES_BACKBUFFER){
  assert(!data->pResource&&data->resourceSize.x==1920&&data->resourceSize.y==1080);
  assert(data->resourceBase.x==0&&data->resourceBase.y==0);
  return Record("backbuffer",id);
 }
 assert(data->pResource);
 const auto kind=data->pResource->image;
 assert(kind>=1&&kind<=4);
 const char* stages[]={"depth","motion","hudless","ui"};
 return Record(stages[kind-1],id,data->pResource);
}
auto D3D12TagFrameResource(){return &Tag;}
}
'''

MAIN = r'''
#include <iostream>
#include <stdexcept>
void check(bool good,const char* reason){if(!good)throw std::runtime_error(reason);}
int main(int argc,char** argv){try{
 check(argc==4,"stage, result and expected acceptance required");
 const std::string stage=argv[1];const int code=std::stoi(argv[2]);const bool accepted=std::string(argv[3])=="accept";
 XeFGProxy::selected=stage;XeFGProxy::injected=code;
 State::Instance().activeFgInput=FGInput::Other;
 XeFG_Dx12 fg;
 const xefg::FrameKey key{1,100,0,100};
 fg._frameCount=100;fg._admissionSlots[0].key=key;
 const DlssNr::LegacyFrame::SourceStamp stamp{42,1};
 auto seq=fg._finalImageContinuity.Begin(1,1,stamp);
 xefg::SourceFrame cutSource{1,stamp,1,seq,100,0,xefg::GuideQuality::Unreliable};
 check(fg._finalImageContinuity.Prepare(key,cutSource,{}),"initial source should request a reset");
 ID3D12Resource depth{1},motion{2},hudless{3},ui{4};
 ID3D12Resource* images[]={&depth,&motion,&hudless,&ui};
 const FG_ResourceType types[]={FG_ResourceType::Depth,FG_ResourceType::Velocity,FG_ResourceType::HudlessColor,FG_ResourceType::UIColor};
 const unsigned bits[]={xefg::Depth,xefg::Motion,xefg::Hudless,xefg::UI};
 const char* stages[]={"depth","motion","hudless","ui","backbuffer","constants","present-id"};
 bool inputs=true;
 for(unsigned i=0;i<4;++i){
  Dx12Resource data{};data.type=types[i];data.resource=images[i];data.width=1920;data.height=1080;data.state=1;
  data.validity=FG_ResourceValidity::UntilPresentFromDispatch;
  const bool result=fg.SetResource(&data);
  const bool want=accepted||stage!=stages[i];
  check(result==want,"resource acceptance disagrees with SDK result");
  if(!want){
   check(fg._admissionSlots[0].poisoned,"negative resource result must poison its ID");
   check(!(fg._admissionSlots[0].tagged&bits[i]),"failed resource cannot be tagged");
   check(!fg._resourceReady[0].contains(types[i]),"failed resource cannot be ready");
   inputs=false;break;
  }
  check(!fg._admissionSlots[0].poisoned,"accepted resource cannot poison its ID");
  check((fg._admissionSlots[0].tagged&bits[i])&&fg._resourceReady[0].at(types[i]),"accepted resource must become ready");
 }
 const bool prepared=fg.Dispatch(key);
 check(prepared==accepted,"final transaction acceptance disagrees with SDK result");
 check(fg._presentPrepared==accepted,"prepared-state publication disagrees with SDK result");
 check(fg._admissionSlots[0].poisoned==!accepted,"only a failed SDK call may poison the source");
 if(accepted){
  check(inputs&&fg._preparedFrame==key,"successful transaction must publish the exact source key");
  check(!fg._noUi[0]&&!fg._noHudless[0],"accepted optional inputs cannot be marked absent");
  check(fg._finalImageContinuity.Acknowledge(key,1,1,true,0,true),"successful Present boundary must acknowledge prepared reset seed");
  const auto next=fg._finalImageContinuity.Begin(1,1,stamp);
  xefg::SourceFrame recovered{1,stamp,1,next,101,0,xefg::GuideQuality::CleanRecovery};
  check(!fg._finalImageContinuity.Prepare({1,101,1,101},recovered,{}),"accepted reset seed must allow the next clean source without redundant reset");
 }else{
  check(!fg._finalImageContinuity.Acknowledge(key,1,1,fg._presentPrepared,0,true),"failed transaction cannot acknowledge a reset seed");
 }
 unsigned expectedCalls=7;
 if(!accepted){expectedCalls=0;while(expectedCalls<7&&stage!=stages[expectedCalls])++expectedCalls;++expectedCalls;}
 check(XeFGProxy::observed.size()==expectedCalls,"SDK call order must stop precisely at a failure");
 for(unsigned i=0;i<expectedCalls;++i){
  check(XeFGProxy::observed[i].stage==stages[i]&&XeFGProxy::observed[i].id==100,"SDK call must receive the same admitted frame ID in order");
  if(i<4)check(XeFGProxy::observed[i].image==images[i],"SDK tag must receive its actual admitted source image");
 }
 const auto testedCalls=XeFGProxy::observed.size();
 if(!accepted){
  XeFGProxy::selected.clear();XeFGProxy::observed.clear();
  auto healthy=fg.Begin(101,&depth,&motion);
  check(fg.Dispatch(healthy)&&fg._presentPrepared&&!fg._admissionSlots[1].poisoned,"a rejected ID cannot poison a fresh source");
 }
 std::cout<<"stage="<<stage<<" sdk_result="<<code<<" accepted="<<prepared<<" calls="<<testedCalls<<" passed=1\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
'''


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    repo,out=args.repo.resolve(),args.out.resolve()
    if out.is_relative_to(repo):
        ap.error('Evidence must be outside source tree')
    out.mkdir(parents=True,exist_ok=True)
    fixture=repo/'tests/xefg_frame_admission_140.py'
    tree=ast.parse(fixture.read_text())
    tree.body=[node for node in tree.body if isinstance(node,(ast.Import,ast.ImportFrom,ast.FunctionDef))]
    namespace={'__file__':str(fixture),'ROOT':repo}
    exec(compile(tree,str(fixture),'exec'),namespace)
    captured=[]
    namespace['run']=lambda source,name:captured.append(source)
    namespace['replacement_fixture']()
    source=captured[0][:captured[0].index('int main()')]
    extract=namespace['function']
    path=repo/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'
    provider=path.read_text()
    header=(repo/'OptiScaler/framegen/xefg/XeFG_Dx12.h').read_text()
    # Preserve the existing fixture's explicit GPU ownership boundary.
    source='#include "tests/xefg_consumer_boundary103.h"\n#include "external/xess/inc/xess_fg/xefg_swapchain.h"\n'+source
    source=source.replace('struct XeFG_Dx12{','struct XeFG_Dx12{ xefg::InputUses103 _inputUses103; std::uintptr_t _presentOwnerIdentity=1; std::uint64_t _sdkContextGeneration=1; void* _applicationCommandQueue103=this;')
    source=source.replace('struct XeFG_Dx12{','struct XeFG_Dx12{ unsigned _sdkIdHighWatermark=0;'+extract(header,'void NoteSdkIdAttempt('))
    # Import result/resource enum values from the actual pinned SDK header.
    source=source.replace('XEFG_SWAPCHAIN_RESULT_SUCCESS=0,','')
    source=source.replace('constexpr unsigned XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA=16;','')
    source=source.replace('constexpr unsigned XEFG_SWAPCHAIN_RV_ONLY_NOW=1;','')
    old_data=extract(source,'struct Data{')
    source=source.replace(old_data,old_data[:-1]+'unsigned type=0;Size resourceBase{};}')
    source=source.replace(old_data[:-1]+'unsigned type=0;Size resourceBase{};};',old_data[:-1]+'unsigned type=0;Size resourceBase{};};\nusing xefg_swapchain_d3d12_resource_data_t=Data;')
    source=source.replace(extract(source,'namespace XeFGProxy{'),SDK)
    backbuffer=extract(provider,'const auto tagBackbuffer =')+';'
    source=source.replace('auto frameId=key.sdkId;ConstantsData constData{};auto tagBackbuffer=[] {return true;};',
                          'auto& state=State::Instance();auto frameId=key.sdkId;ConstantsData constData{true};\n'+backbuffer)
    unit=source+MAIN
    cpp,exe=out/'actual.cpp',out/'actual'
    cpp.write_text(unit)
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined',
             '-fno-sanitize-recover=all','-pthread','-I',str(repo),str(cpp),'-o',str(exe)]
    compile_run=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compile_run.stdout+compile_run.stderr)
    cases=[]
    # Exact pinned SDK statuses; expectations are literal API-contract choices.
    statuses=[(0,'accept'),(2,'accept'),(3,'accept'),(4,'accept'),(5,'accept'),(6,'accept'),(-4,'reject'),(-6,'reject')]
    if compile_run.returncode:
        print(compile_run.stderr)
    else:
        for stage in ('depth','motion','hudless','ui','backbuffer','constants','present-id'):
            for status,want in statuses:
                run=subprocess.run([str(exe),stage,str(status),want],capture_output=True,text=True,timeout=10)
                name=f'{stage}-result-{status}'
                (out/(name+'.log')).write_text(run.stdout+run.stderr)
                cases.append(dict(case=name,stage=stage,sdk_result=status,expected=want,exit_code=run.returncode,output=run.stdout+run.stderr))
                print(name,run.returncode,(run.stdout+run.stderr).strip(),flush=True)
    report=dict(passed=not compile_run.returncode and len(cases)==56 and all(x['exit_code']==0 for x in cases),
                source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                sdk_header_sha256=hashlib.sha256((repo/'external/xess/inc/xess_fg/xefg_swapchain.h').read_bytes()).hexdigest(),
                compiled_unit_sha256=hashlib.sha256(unit.encode()).hexdigest(),
                compile_command=command,compile_exit=compile_run.returncode,cases=cases,
                windows_executed=False,physical_gpu_executed=False,vendor_executed=False,
                scope='Actual SetResource/SetResourceInternal/TagStoredResource, Dispatch admission and SDK commit including actual backbuffer lambda, CutContinuity. Camera/config assembly, native D3D operations and GPU use-ledger are explicit CPU boundaries.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())
