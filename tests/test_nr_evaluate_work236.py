#!/usr/bin/env python3
"""Execute production BetweenThunk on CPU with opaque COM queue/list identities."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
path=root/'OptiScaler/dlssnr/backend/LmxxfEvaluateCut.h';production=path.read_text()
body=production[production.index('namespace DlssNr::Backend::LmxxfCut'):production.index('// QI for ILogicalCommandList')]
setter=production[production.index('inline void SetPendingEnqueue('):production.index('struct EnqueueDiagnostic')]
fixture=r'''
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <mutex>
#include <unordered_map>
#include <utility>
using UINT=unsigned;
constexpr int IID_IUnknown=0;
struct IUnknown { void Release() {} };
struct ID3D12CommandList {};
struct ID3D12CommandQueue {
 IUnknown* identity;
 void QueryInterface(int,void** out) {*out=identity;}
};
'''
tests=r'''
static void Check(bool ok,const char* why) {if(!ok){std::fprintf(stderr,"%s\n",why);std::exit(1);}}
int main(){using namespace DlssNr::Backend::LmxxfCut;
 IUnknown a,b;ID3D12CommandQueue q{&a},alias{&a},foreign{&b};ID3D12CommandList one,two;
 int hits=0;
 auto arm=[&](ID3D12CommandList* list){SetPendingWork(list,&q,
   [&](ID3D12CommandQueue*){++hits;});};
 arm(&one);BetweenThunk(&q,&two,nullptr);Check(hits==0,"foreign list consumed callback");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"public callback without HIP tuple did not run");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"replayed public callback ran twice");
 arm(&one);BetweenThunk(&foreign,&one,nullptr);Check(hits==1,"foreign queue ran callback");
 BetweenThunk(&q,&one,nullptr);Check(hits==1,"foreign queue rejection left executable callback");
 arm(&one);BetweenThunk(&alias,&one,nullptr);Check(hits==2,"same COM queue alias rejected");
 arm(&one);BetweenThunk(nullptr,&one,nullptr);Check(hits==2,"null queue ran callback");
 arm(&one);ClearPendingEnqueueIf(&one,nullptr);BetweenThunk(&q,&one,nullptr);Check(hits==2,"reset list retained callback");
 arm(&two);ClearPendingEnqueueIf(&one,nullptr);BetweenThunk(&q,&two,nullptr);Check(hits==3,"foreign reset destroyed newer work");
 SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){
   ++hits;BetweenThunk(&q,&one,nullptr);
 });BetweenThunk(&q,&one,nullptr);Check(hits==4,"recursive submit invoked twice");
 arm(&one);arm(&two);BetweenThunk(&q,&two,nullptr);Check(hits==5,"second pending work missing");
 BetweenThunk(&q,&one,nullptr);Check(hits==6,"independent pending work was overwritten");
 int selected=0;
 Check(SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){selected=1;}),"initial exact callback refused");
 Check(!SetPendingWork(&one,&q,[&](ID3D12CommandQueue*){selected=2;}),"duplicate exact recording replaced live callback");
 BetweenThunk(&q,&one,nullptr);Check(selected==1,"duplicate insertion changed original owner");
 Check(!SetPendingWork(nullptr,&q,[](ID3D12CommandQueue*){}),"null list accepted");
 Check(!SetPendingWork(&one,nullptr,[](ID3D12CommandQueue*){}),"missing construction queue accepted");
 Check(!SetPendingWork(&one,&q,{}),"empty work accepted");
 std::array<ID3D12CommandList,33> bounded{};int completed=0;
 for(unsigned i=0;i<32;++i)
   Check(SetPendingWork(&bounded[i],&q,[&](ID3D12CommandQueue*){++completed;}),"bounded slot refused too early");
 Check(!SetPendingWork(&bounded[32],&q,[&](ID3D12CommandQueue*){++completed;}),"bounded queue overflow accepted");
 for(unsigned i=32;i>0;--i)BetweenThunk(&q,&bounded[i-1],nullptr);
 Check(completed==32,"bounded work was overwritten or lost");
 Check(SetPendingWork(&bounded[32],&q,[&](ID3D12CommandQueue*){++completed;}),"retired bounded slot was not reusable");
 BetweenThunk(&q,&bounded[32],nullptr);Check(completed==33,"reused bounded slot did not execute");
 arm(&one);arm(&two);ID3D12CommandList* cleared[]{&one,&two};
 ClearPendingEnqueueIfSubmitted(2,cleared);
 Check(!HasPendingWork(&one)&&!HasPendingWork(&two),"submitted-list cleanup retained public work without HIP state");
 BetweenThunk(&q,&one,nullptr);BetweenThunk(&q,&two,nullptr);Check(hits==6,"cleared recording executed again");
 arm(&one);g_exiting=true;BetweenThunk(&q,&one,nullptr);Check(hits==6,"exit entered private callback");
 Check(Pending().enqueueCalls.load()==0,"public callback invented native HIP calls");
 std::puts("PASS public between-work exact list/queue/replay/reset/reentrancy/duplicate/capacity controls");
}
'''
source=out/'between.cpp';source.write_text(fixture+body+setter+'}\n'+tests);binary=out/'between'
command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-pthread',
 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',str(source),'-o',str(binary)]
compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0'
run=subprocess.run([str(binary)],capture_output=True,text=True,env=env,timeout=15) if compiled.returncode==0 else None
report=dict(passed=bool(run and run.returncode==0),compile_exit_code=compiled.returncode,
 exit_code=run.returncode if run else None,stdout=run.stdout if run else '',stderr=run.stderr if run else compiled.stderr,
 production_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),command=command,
 boundary='Exact production namespace before D3D split helper plus setter; injected opaque COM identities',gpu_executed=False)
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
