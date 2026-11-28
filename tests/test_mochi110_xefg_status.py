#!/usr/bin/env python3
"""Run actual native XeFG tag/UI bookkeeping across success, warnings and errors.

SDK and D3D boundaries are CPU doubles. The production wrapper, full-frame
admission, UI leases and frame/context bookkeeping execute unchanged. No Windows,
vendor DLL, physical GPU or rendered pixels execute.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess


EXTRA = r'''
#include "external/xess/inc/xess_fg/xefg_swapchain.h"
#include "third_party/mochizuki/windows/src/core/nr_hud_inventory.hpp"
using HMODULE=void*;using DXGI_FORMAT=int;
constexpr int DXGI_FORMAT_UNKNOWN=0,D3D12_RESOURCE_DIMENSION_TEXTURE2D=2;
constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=3;
inline bool SUCCEEDED(HRESULT r){return r>=0;}
using ID3D12CommandList=ID3D12GraphicsCommandList;
uint64_t GetTickCount64(){return 5000;}
int format_group(int value){return value;}
int ui_alpha_format(int value){return value;}
struct Trace {template<class...Args>void add(Args...) {}};
Trace& trace(){static Trace result;return result;}
std::string module_of(void*){return "test";}
namespace nr::frame_reuse {constexpr const char* xe_list="xe_list";}
namespace nr::embedded {void fault(mochi::native::Reason){}}
struct Global {uint64_t presents=50;std::atomic<uint64_t>chain_stamp{1};} g;
bool (*g_game_caller)(void*)=nullptr;
nr::hudcap::InputInventory fg_inventory;
bool input_inventory_enabled(){return false;}
using PFN_XefgTag=int32_t(*)(void*,ID3D12CommandList*,uint32_t,const XefgResource*);
bool defer_xefg_tag(PFN_XefgTag,void*,uint32_t,const XefgResource&){assert(false);return false;}
'''

MAIN = r'''
int32_t sdkResult=0;
unsigned sdkCalls=0;
const XefgResource* forwarded=nullptr;
int32_t sdkTag(void*,ID3D12CommandList*,uint32_t,const XefgResource* tag){
 ++sdkCalls;forwarded=tag;return sdkResult;
}
static_assert(XEFG_SWAPCHAIN_RESULT_SUCCESS==0);
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_OLD_DRIVER==2);
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES==3);
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_FRAMES_ID_MISMATCH==4);
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_MISSING_PRESENT_STATUS==5);
static_assert(XEFG_SWAPCHAIN_RESULT_WARNING_RESOURCE_SIZES_MISMATCH==6);
static_assert(XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT==-4);
static_assert(XEFG_SWAPCHAIN_RESULT_ERROR_DEVICE==-6);
int main(int argc,char**argv){
 if(argc!=3)return 2;
 const std::string type=argv[1];sdkResult=std::stoi(argv[2]);
 ID3D12Device device;ID3D12Resource image,copy;
 image.device=copy.device=&device;
 gf.armed=true;gf.copy=&copy;gf.w=gf.h=16;gf.format=1;
 int context=0;
 XefgResource tag;tag.type=type=="ui"?3:0;tag.resource=&image;
 if(type=="ui")xess_ui_note(nullptr,&context,99,tag); // An error must also clear an older accepted UI tag.
 xd::on=false; // Default FrameReuse-off path; the SDK receives the original resource.
 const auto result=xefg_tag(sdkTag,nullptr,&context,nullptr,100,&tag);
 const bool expected=sdkResult>=0;
 const bool actual=type=="ui" ? gf.ui.image==&image : gf.xess_full_frame;
 const bool identity=type=="ui" ? (!expected || (gf.ui.context==&context&&gf.ui.frame==100&&gf.ui.at==50))
   : (gf.xess_context==&context&&gf.xess_frame==100);
 const bool ok=result==sdkResult&&sdkCalls==1&&forwarded==&tag&&actual==expected&&identity;
 std::cout<<"type="<<type<<" result="<<result<<" retained="<<actual<<" expected="<<expected
  <<" sdkCalls="<<sdkCalls<<" frameReuse=off passed="<<ok<<"\n";
 gf.ui={};gf.ui_leases.clear();gf.copy=nullptr;
 return ok?0:1;
}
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
    fixture=repo/'tests/test_mochi110_xefg_reset_order.py'
    spec=importlib.util.spec_from_file_location('native_reset_fixture',fixture)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    sourcepath=repo/'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp'
    source=sourcepath.read_text()
    # Keep the production ring too; it stays disabled in these status-only scenarios.
    start=source.index('namespace xd {')
    ring=source[start:source.index('}  // namespace xd',start)+len('}  // namespace xd')]
    sections={name:module.method(source,marker) for name,marker in [
        ('chain_snapshot','struct ChainSnapshot {'),('fg_state','struct FgState {'),
        ('fg_note','void fg_note(void* caller,'),('xess_ui_note','void xess_ui_note('),
        ('xefg_tag','int32_t xefg_tag(PFN_XefgTag real,'),('tag_name','const char* xefg_tag_name(')]}
    prefix=module.PREFIX.replace(
        'struct ID3D12GraphicsCommandList{void CopyResource',
        'struct ID3D12GraphicsCommandList{HRESULT QueryInterface(void*,void**p){*p=this;return 0;} void Release(){} void CopyResource')
    unit=prefix+EXTRA+sections['chain_snapshot']+';\n'+sections['fg_state']+' gf;\n'+ring+'\n'
    unit+='\n'.join(sections[x] for x in ['fg_note','xess_ui_note','tag_name','xefg_tag'])+MAIN
    cpp,exe=out/'actual.cpp',out/'actual'
    cpp.write_text(unit)
    command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             '-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I',str(repo),
             '-I',str(repo/'third_party/mochizuki/windows/src/core'),str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    cases=[]
    if build.returncode:
        print(build.stderr)
    else:
        for resource in ['ui','hudless']:
            for result in [0,2,3,4,5,6,-4,-6]:
                run=subprocess.run([str(exe),resource,str(result)],capture_output=True,text=True,timeout=10)
                name=f'{resource}-result-{result}'
                (out/(name+'.log')).write_text(run.stdout+run.stderr)
                row=dict(case=name,resource=resource,sdk_result=result,exit_code=run.returncode,output=run.stdout+run.stderr)
                cases.append(row);print(row['output'].strip())
    report=dict(compile_exit=build.returncode,compile_command=command,cases=cases,
                test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                sdk_header_sha256=hashlib.sha256((repo/'external/xess/inc/xess_fg/xefg_swapchain.h').read_bytes()).hexdigest(),
                compiled_unit_sha256=hashlib.sha256(unit.encode()).hexdigest(),
                source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                source_sha256=hashlib.sha256(sourcepath.read_bytes()).hexdigest(),
                sections_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in sections.items()},
                windows_executed=False,physical_gpu_executed=False,vendor_executed=False,
                scope='Unchanged actual native xefg_tag, xess_ui_note, fg_note, FgState and ChainSnapshot; deterministic D3D/SDK boundary doubles; FrameReuse disabled.',
                passed=not build.returncode and len(cases)==16 and all(x['exit_code']==0 for x in cases))
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':
    raise SystemExit(main())

