#!/usr/bin/env python3
"""Execute real XeFG proxy loading with required/optional export matrices.

Catches advertising failed init as usable, missing mandatory indirect-call
exports and repatching a retained module. Windows loader and export lookup
are external CPU boundaries; no provider DLL or GPU runtime is executed.
"""
from pathlib import Path
import argparse,hashlib,json,re,subprocess
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args();root=a.repo;out=a.out;out.mkdir(parents=True,exist_ok=True)
src=(root/'OptiScaler/proxies/XeFG_Proxy.h').read_text()
def extract(sig):
 start=src.index(sig);left=src.index('{',start);end=left+1;depth=1
 while depth:depth+=(src[end]=='{')-(src[end]=='}');end+=1
 return src[start:end]
bodies=extract('static HMODULE Module()')+'\n'+extract('static bool InitXeFG()')+'\n'+extract('static bool HookXeFG(HMODULE libxefgModule)')
exports=re.findall(r'inline static (PFN_\w+) (_\w+)\s*=\s*nullptr;',src)
stub=r'''
#include <string>
#include <vector>
#include <optional>
#include <algorithm>
#include <iostream>
#define LOG_DEBUG(...)
#define LOG_INFO(...)
using HMODULE=void*;using DWORD=unsigned long;constexpr int MAX_PATH=260;
using LPCSTR=const char*;
int loads=0,patchWrites=0;std::string missing;bool optionalMissing=false;
DWORD GetModuleFileNameW(HMODULE,wchar_t* dst,DWORD){std::wstring path=L"C:/override/libxess_fg.dll";std::copy(path.begin(),path.end(),dst);dst[path.size()]=0;return path.size();}
std::string wstring_to_string(const std::wstring& s){return {s.begin(),s.end()};}
struct Config {std::optional<std::wstring> MainDllPath{L"C:/opti"},XeFGLibrary{L"C:/override/libxess_fg.dll"};static Config* Instance(){static Config c;return &c;}};
namespace Util {bool MfgUnlockerOwnsProvider(){return false;}void LoadProxyLibrary(const std::wstring&,const std::wstring&,const std::wstring&,HMODULE*,HMODULE* out){++loads;*out=reinterpret_cast<void*>(1);}}
namespace InputOwnership{bool HybridFG(){return false;}}
namespace XeFGUnlock{void Apply(HMODULE){++patchWrites;}}
namespace spdlog{void info(const char*){}}
struct ScopedSkipDxgiLoadChecks{};
namespace KernelBaseProxy{void* Resolve(HMODULE,const char* name){
 const std::string n=name;
 if(n==missing)return nullptr;
 if(optionalMissing && (n=="xefgSwapChainSetNumInterpolatedFrames" || n=="xefgSwapChainSetUiCompositionState" || n=="xefgSwapChainD3D12GetInitializationParameters" || n=="xefgSwapChainGetPipelineBuildStatus" || n=="xefgSwapChainSetSceneChangeThreshold" || n=="xefgSwapChainD3D12BuildPipelines" || n=="xefgSwapChainD3D12GetProperties" || n=="xefgSwapChainD3D12SetDescriptorHeap" || n=="xefgSwapChainD3D12UpdateExternalHeapOnResize" || n=="xefgSwapChainGetLastPresentStatus"))return nullptr;
 return reinterpret_cast<void*>(2);
}auto GetProcAddress_(){return &Resolve;}}
'''
# Production hook only stores these pointers; no fake vendor exports are invoked.
fields='\n'.join('using '+typ+'=void*;' for typ,name in exports)
fields+='\nclass XeFGProxy {public:\ninline static HMODULE _dll=nullptr;inline static std::wstring _dllPath;\n'
fields+='\n'.join('inline static '+typ+' '+name+'=nullptr;' for typ,name in exports)
fields+='\n'+''.join('inline static bool '+name+'=false;\n' for name in re.findall(r'inline static bool (\w+)\s*=',src))+'\nstatic void PointXeLLLookupAtOurs(HMODULE){}\n'
main=r'''
};
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string mode=argv[1];
 optionalMissing=mode=="optional-absent";if(mode!="complete"&&!optionalMissing)missing=mode;
 const bool want=mode=="complete"||optionalMissing;
 const bool first=XeFGProxy::InitXeFG();const bool second=XeFGProxy::InitXeFG();
 const bool hooked=XeFGProxy::HookXeFG(reinterpret_cast<void*>(1));
 std::cout<<"case="<<mode<<" first="<<first<<" second="<<second<<" hook="<<hooked<<" usable="<<(XeFGProxy::Module()!=nullptr)<<" loads="<<loads<<" patches="<<patchWrites<<'\n';
 if(first!=want||second!=want||hooked!=want||(XeFGProxy::Module()!=nullptr)!=want)return 1;
 if(loads!=1||patchWrites!=1||XeFGProxy::_dll==nullptr)return 1;
 return 0;
}
'''
unit=out/'proxy_partial_init.cpp';binary=out/'proxy_partial_init';unit.write_text(stub+fields+bodies+main)
cmd=['c++','-std=c++20','-O0','-g','-fsanitize=undefined',str(unit),'-o',str(binary)]
r=subprocess.run(cmd,capture_output=True,text=True);(out/'proxy-compile.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.returncode)
records=[]
for mode in ['complete','optional-absent','xefgSwapChainGetVersion','xefgSwapChainGetProperties','xefgSwapChainTagFrameConstants','xefgSwapChainSetEnabled','xefgSwapChainSetPresentId','xefgSwapChainSetLoggingCallback','xefgSwapChainDestroy','xefgSwapChainSetLatencyReduction','xefgSwapChainD3D12CreateContext','xefgSwapChainD3D12InitFromSwapChain','xefgSwapChainD3D12InitFromSwapChainDesc','xefgSwapChainD3D12GetSwapChainPtr','xefgSwapChainD3D12TagFrameResource','xefgSwapChainEnableDebugFeature']:
 r=subprocess.run([str(binary),mode],capture_output=True,text=True);(out/(mode+'.log')).write_text(r.stdout+r.stderr)
 print(r.stdout.strip(),'exit='+str(r.returncode));records.append({'mode':mode,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
(out/'proxy-results.json').write_text(json.dumps({'source_head':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'production_bodies_sha256':hashlib.sha256(bodies.encode()).hexdigest(),'extraction':'verbatim InitXeFG and HookXeFG; export lookup/loader CPU boundaries','compile_command':cmd,'gpu_tested':False,'cases':records},indent=2))
raise SystemExit(0 if all(r['exit_code']==0 for r in records) else 1)
