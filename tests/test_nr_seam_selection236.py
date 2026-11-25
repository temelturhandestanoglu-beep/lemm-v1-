#!/usr/bin/env python3
"""Execute the product EvaluateAtSeam body with opaque D3D/bridge boundaries."""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
path=root/'OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp';source=path.read_text()
body=source[source.index('void EvaluateAtSeam('):source.index('\nvoid EvaluateAfterUpscale(',source.index('void EvaluateAtSeam('))]
fixture=r'''
#include <cstdint>
#include <climits>
#include <optional>
#include <cstdlib>
#include <cstdio>
#include "OptiScaler/dlssnr/backend/Kind.h"
using UINT=unsigned;using D3D12_RESOURCE_STATES=unsigned;
constexpr auto D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1u;
struct ID3D12GraphicsCommandList{};struct NVSDK_NGX_Parameter{};struct ID3D12CommandQueue{};
struct ID3D12Resource {struct Desc {uint64_t Width=32;UINT Height=20;} desc;Desc GetDesc(){return desc;}};
struct Option {bool value=true;bool value_or_default()const{return value;}};
struct Config {Option DlssNrEnabled,RestoreComputeSignature,RestoreGraphicSignature;static Config* Instance(){static Config c;return &c;}};
namespace DlssNr::Backend {Kind selected=Kind::Mochizuki;bool pending=false;
Kind ActiveKindFromConfig(){return selected;}
bool SubmissionHooksWanted(){return true;}
bool WorkRequested(){return pending || (HasFrameRoute(selected)&&Config::Instance()->DlssNrEnabled.value);}}
namespace DlssNr::AmdBridge {
int before=0,stage=0;bool available=true;
struct ExplicitStage {ID3D12Resource *source,*destination;D3D12_RESOURCE_STATES a,b;UINT w,h;};
bool HasFiles(){return available;}void InvalidateHistory(){}
void Before(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,ID3D12CommandQueue*){++before;}
bool Stage(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,ID3D12CommandQueue*,const ExplicitStage&){++stage;return true;}
}
namespace D3D12Hooks {bool restore=true;bool CanRestoreRootSignature(ID3D12GraphicsCommandList*){return restore;}}
void ReportSkipOnce(const char*){}
struct ScopedNrStateEnvelope{ScopedNrStateEnvelope(ID3D12GraphicsCommandList*,bool){}};
struct {bool wroteTarget=false;}g_nr;
'''
tests=r'''
void Check(bool v,const char* why){if(!v){std::fprintf(stderr,"%s\n",why);std::exit(1);}}
int main(){using namespace DlssNr;ID3D12GraphicsCommandList list;NVSDK_NGX_Parameter params;ID3D12CommandQueue queue;ID3D12Resource src,dst;
 for(auto kind:{Backend::Kind::Mochizuki,Backend::Kind::Daniel}){
  Backend::selected=kind;int before=AmdBridge::before,stage=AmdBridge::stage;
  EvaluateAtSeam(&list,&params,&queue,true);Check(AmdBridge::before==before+1,"selected live NR cannot reach bridge");
  EvaluateAtSeam(&list,&params,&queue,true,&src,&dst,1);Check(AmdBridge::stage==stage+1,"selected live NR cannot reach explicit stage");
 }
 Backend::selected=Backend::Kind::Off;Backend::pending=true;Config::Instance()->DlssNrEnabled.value=false;
 const auto pendingBefore=AmdBridge::before;EvaluateAtSeam(&list,&params,&queue,true);
 Check(AmdBridge::before==pendingBefore+1,"pending candidate cannot retire after Off/disable");
 Backend::pending=false;Config::Instance()->DlssNrEnabled.value=true;
 const auto before=AmdBridge::before,stage=AmdBridge::stage;
 Backend::selected=Backend::Kind::Off;EvaluateAtSeam(&list,&params,&queue,true);
 Backend::selected=Backend::Kind::Daniel;Config::Instance()->DlssNrEnabled.value=false;EvaluateAtSeam(&list,&params,&queue,true);
 Config::Instance()->DlssNrEnabled.value=true;AmdBridge::available=false;EvaluateAtSeam(&list,&params,&queue,true);
 AmdBridge::available=true;D3D12Hooks::restore=false;EvaluateAtSeam(&list,&params,&queue,true);
 D3D12Hooks::restore=true;EvaluateAtSeam(nullptr,&params,&queue,true);EvaluateAtSeam(&list,nullptr,&queue,true);
 EvaluateAtSeam(&list,&params,&queue,false);EvaluateAtSeam(&list,&params,&queue,true,&src,nullptr,1);
 src.desc.Width=uint64_t(UINT_MAX)+1;EvaluateAtSeam(&list,&params,&queue,true,&src,&dst,1);
 Check(AmdBridge::before==before&&AmdBridge::stage==stage,"invalid/off/post/partial stage entered bridge");
 std::puts("PASS both NR engine routes and disabled/missing/unsafe/duplicate-post guards");}
'''
test=out/'seam.cpp';test.write_text(fixture+body+tests);binary=out/'seam'
command=['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
 '-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root),str(test),'-o',str(binary)]
compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10) if compiled.returncode==0 else None
report=dict(passed=bool(run and run.returncode==0),compile_exit_code=compiled.returncode,
 exit_code=run.returncode if run else None,stdout=run.stdout if run else '',stderr=run.stderr if run else compiled.stderr,
 production_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),gpu_executed=False,
 boundary='Actual EvaluateAtSeam function; injected bridge and graphics objects')
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
