#!/usr/bin/env python3
"""Execute ordinary startup and real XeFG/XeLL init/hook/ownership bodies.

Only Win32 loader/export lookup, unrelated proxies and patch writes are boundary
substitutes. No ASI worker, SDK capacity, readiness or GPU result is simulated.
Use --ref d419a82 to reproduce H026's ordinary-path XeLL double-patch decision.
"""
from pathlib import Path
import argparse, hashlib, json, re, subprocess


def extract(source, signature):
    begin=source.index(signature);left=source.index('{',begin);end=left+1;depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[begin:end]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);p.add_argument('--ref');a=p.parse_args();a.repo=a.repo.resolve();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
    sources={}
    def read(name):
        s=subprocess.check_output(['git','show',a.ref+':'+name],cwd=a.repo,text=True) if a.ref else (a.repo/name).read_text();sources[name]=hashlib.sha256(s.encode()).hexdigest();return s
    startup=read('OptiScaler/dllmain.cpp');util=read('OptiScaler/Util.cpp');fg=read('OptiScaler/proxies/XeFG_Proxy.h');ll=read('OptiScaler/proxies/XeLL_Proxy.h')
    line=next(l.strip() for l in startup.splitlines() if l.strip().startswith('if (') and 'LoadAsiPlugins.value_or_default()' in l)
    asi=extract(startup,line);check=extract(startup,'void CheckMemoryForProxies()')
    assert startup.index('        CheckMemoryForProxies();')<startup.index(line)
    ownership=extract(util,'bool Util::MfgUnlockerOwnsProvider()') if 'bool Util::MfgUnlockerOwnsProvider()' in util else ''
    old_ownership=extract(fg,'static bool MfgUnlockerOwnsProvider()') if not ownership else ''
    preload=extract(util,'void Util::PreloadMfgUnlockerProviders()') if 'void Util::PreloadMfgUnlockerProviders()' in util else ''
    load=extract(util,'void Util::LoadProxyLibrary(')
    fg_body='\n'.join(extract(fg,sig) for sig in ['static bool InitXeFG()','static bool HookXeFG(HMODULE libxefgModule)'])
    ll_body='\n'.join(extract(ll,sig) for sig in ['inline static std::filesystem::path DllPath(HMODULE module)', 'static void RedirectToInput(HMODULE module)', 'static bool InitXeLLProper()','static bool InitXeLLInput()','static bool InitXeLL()','static bool HookXeLL(HMODULE libxellModule)'])
    entries=ll[ll.index('    struct RealEntry'):ll.index('  public:',ll.index('    struct RealEntry'))]
    aliases='\n'.join('using '+x+'=void*;' for x in sorted(set(re.findall(r'PFN_\w+',fg_body+ll_body))))
    def proxy(name,body,extra=''):
        fields=sorted(set(re.findall(r'\b_(?:xefg|xell)\w+',body)))
        return 'struct '+name+'{inline static HMODULE _dll=nullptr,_memoryDll=nullptr;inline static std::wstring _dllPath;'+''.join('inline static void* '+x+'=nullptr;' for x in fields)+extra+body+'\n};\n'
    stub=r'''
#include <algorithm>
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <vector>
#include <cwchar>
#include <mutex>
#include <ranges>
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
using HMODULE=void*;using PVOID=void*;using DWORD=unsigned;constexpr unsigned MAX_PATH=1024;
HMODULE dllModule=reinterpret_cast<void*>(1);
std::filesystem::path hostPath,gamePath;
bool asiLoaded=false,asiExists=false,failAsi=false;int fgWrites=0,llWrites=0,asiCalls=0;
int fgAtAsi=-1,llAtAsi=-1;bool pairAtAsi=false;
std::vector<std::string> events;std::map<std::wstring,HMODULE> loaded;
std::map<HMODULE,std::filesystem::path> modulePaths;
std::map<std::wstring,HMODULE> gameModules;
enum class FGOutput{NoFG,XeFG};
template<class T>struct Option{T current{};T value_or_default()const{return current;}};
struct Config{Option<bool> LoadAsiPlugins{true};Option<::FGOutput> FGOutput{::FGOutput::XeFG};std::optional<std::wstring> MainDllPath,PluginPath,XeFGLibrary,XeLLLibrary;static Config* Instance(){static Config c;return &c;}};
std::string wstring_to_string(const std::wstring& s){return {s.begin(),s.end()};}
DWORD GetModuleFileNameW(HMODULE m,wchar_t* out,unsigned n){auto s=modulePaths.at(m).wstring();assert(s.size()+1<n);std::wcscpy(out,s.c_str());return unsigned(s.size());}
struct ScopedSkipDxgiLoadChecks{};
namespace spdlog{template<class...T>void info(T&&...) {}}
namespace KernelBaseProxy{
HMODULE Module(const wchar_t* name){if(std::wstring(name)==L"MFGUnlocker.asi")return asiLoaded?reinterpret_cast<void*>(2):nullptr;auto it=gameModules.find(name);return it==gameModules.end()?nullptr:it->second;}
auto GetModuleHandleW_(){return &Module;}
void* Proc(HMODULE module,const char*){assert(module);return reinterpret_cast<void*>(50);}
auto GetProcAddress_(){return &Proc;}
}
namespace NtdllProxy{template<class T>HMODULE LoadLibraryExW_Ldr(const T* name,void*,unsigned){
 auto request=std::filesystem::path(name);auto path=request.is_absolute()?request:gamePath/request;
 events.push_back("load:"+path.filename().string());if(!std::filesystem::is_regular_file(path))return nullptr;
 auto [it,inserted]=loaded.emplace(path.wstring(),nullptr);if(inserted)it->second=reinterpret_cast<void*>(100+loaded.size());modulePaths[it->second]=path;return it->second;
}}
constexpr int NO_ERROR=0;
int DetourTransactionBegin(){events.push_back("detour-begin");return 0;}
int GetCurrentThread(){return 1;}int DetourUpdateThread(int){return 0;}
int DetourAttach(PVOID* target,PVOID ours){assert(target&&*target&&ours);events.push_back("detour-attach");return 0;}
int DetourTransactionCommit(){events.push_back("detour-commit");return 0;}
void RedirectAllExports(HMODULE from,HMODULE to){assert(from&&to);events.push_back("other-xell-input");}
namespace Util{std::filesystem::path DllPath(){return hostPath;}std::filesystem::path ModulePath(HMODULE m){return modulePaths.at(m);}bool MfgUnlockerOwnsProvider();void PreloadMfgUnlockerProviders();void LoadProxyLibrary(const std::wstring&,const std::wstring&,const std::wstring&,HMODULE*,HMODULE*);}
namespace XeFGUnlock{bool Apply(HMODULE m){assert(m);++fgWrites;events.push_back("fg-write");return true;}}
namespace XeLLUnlock{bool Apply(HMODULE m){assert(m);++llWrites;events.push_back("ll-write");return true;}}
namespace FfxApiProxy{void InitFfxDx12(){}void InitFfxDx12_SR(){}void InitFfxDx12_FG(){}void InitFfxDx12_Denoiser(){}void InitFfxDx12_Radiance(){}}
namespace XeSSProxy{void InitXeSS(){}void InitXeSSDx11(){}}
namespace XeFGInputs{void Hook(HMODULE){}}
namespace NVNGXProxy{void InitNVNGX(){}}
void LoadAsiPlugins(){++asiCalls;events.push_back("asi");fgAtAsi=fgWrites;llAtAsi=llWrites;
 auto root=std::filesystem::path(*Config::Instance()->MainDllPath);
 pairAtAsi=loaded.contains((root/"libxess_fg.dll").wstring())&&loaded.contains((root/"libxell.dll").wstring());
 if(asiExists&&!failAsi)asiLoaded=true;
}
'''
    program=stub+aliases+'\n'+load+'\n'+ownership+'\n'+preload+'\n'
    program+=proxy('XeFGProxy',fg_body,'inline static bool _ready=false;\n'+old_ownership+'\nstatic void PointXeLLLookupAtOurs(HMODULE m){assert(m);events.push_back("fg-iat");}\n')
    program+=proxy('XeLLProxy',ll_body,entries)
    program+=check+'\nvoid Startup(){CheckMemoryForProxies();\n'+asi+'\n}\n'
    program+=r'''
void Touch(const std::filesystem::path& p){std::filesystem::create_directories(p.parent_path());std::ofstream(p)<<"fixture";}
int main(int argc,char**argv){
 assert(argc==3);std::string mode=argv[1];auto root=std::filesystem::absolute(std::filesystem::path(argv[2])/mode);std::filesystem::remove_all(root);std::filesystem::create_directories(root);
 hostPath=root/"dxgi.dll";gamePath=root/"game";auto*c=Config::Instance();c->MainDllPath=(root/"OptiScaler").wstring();
 c->LoadAsiPlugins.current=mode!="disabled"&&mode!="loaded-disabled";
 asiExists=mode!="absent";failAsi=mode=="load-failed";
 auto plugin=root/"plugins/MFGUnlocker.asi";if(mode=="custom-plugin"){c->PluginPath=(root/"custom").wstring();plugin=root/"custom/MFGUnlocker.asi";}
 if(asiExists)Touch(plugin);
 if(mode=="loaded-disabled"){asiLoaded=true;std::filesystem::remove(plugin);asiExists=false;}
 auto fg=root/"OptiScaler/libxess_fg.dll",ll=root/"OptiScaler/libxell.dll";
 if(mode!="missing-fg")Touch(fg);if(mode!="missing-ll")Touch(ll);
 if(mode=="game-pair"){gameModules[L"libxess_fg.dll"]=reinterpret_cast<void*>(3);gameModules[L"libxell.dll"]=reinterpret_cast<void*>(4);modulePaths[reinterpret_cast<void*>(4)]=gamePath/"libxell.dll";}
 Startup();
 bool builtin=mode=="absent"||mode=="disabled";
 std::cout<<"ordinary="<<true<<" fg_writes="<<fgWrites<<" ll_writes="<<llWrites<<" pair_at_asi="<<pairAtAsi<<" asi_calls="<<asiCalls<<std::endl;
 assert(fgWrites==(builtin&&mode!="missing-fg"?1:0));assert(llWrites==(builtin&&mode!="missing-ll"?1:0));
 assert(asiCalls==(c->LoadAsiPlugins.current?1:0));
 if(asiCalls){assert(fgAtAsi==(builtin?1:0));assert(llAtAsi==(builtin?1:0));assert(pairAtAsi==(mode!="missing-fg"&&mode!="missing-ll"));}
 assert(asiLoaded==(mode=="loaded-disabled"||(asiCalls&&asiExists&&!failAsi)));
 assert((XeFGProxy::_dll!=nullptr)==(mode!="missing-fg"));assert((XeLLProxy::_dll!=nullptr)==(mode!="missing-ll"));
 if(XeFGProxy::_dll)assert(modulePaths.at(XeFGProxy::_dll)==fg);
 if(XeLLProxy::_dll)assert(modulePaths.at(XeLLProxy::_dll)==ll);
 // Cached init must not reapply either stock gate after ASI load/failure.
 CheckMemoryForProxies();assert(fgWrites==(builtin?1:0));assert(llWrites==(builtin?1:0));
 std::cout<<"PASS actual ordinary init/loader/patch ownership "<<mode<<'\n';
}
'''
    unit=a.out/'ordinary.cpp';unit.write_text(program);binary=a.out/'ordinary';records=[]
    commands=[('compile',['c++','-std=c++20','-O0','-g','-fsanitize=undefined','-I'+str(a.repo/'OptiScaler'),str(unit),'-o',str(binary)])]
    commands += [(mode,[str(binary),mode,str(a.out/'material')]) for mode in ['pending','game-pair','custom-plugin','absent','disabled','loaded-disabled','load-failed','missing-fg','missing-ll']]
    for name,cmd in commands:
        r=subprocess.run(cmd,capture_output=True,text=True);(a.out/(name+'.log')).write_text(r.stdout+r.stderr);records.append({'name':name,'exit_code':r.returncode});print(name,r.returncode,flush=True)
        if name=='compile' and r.returncode:break
    (a.out/'results.json').write_text(json.dumps({'ref':a.ref or 'working-tree','commands':records,'source_sha256':sources,'extracted_unit_sha256':hashlib.sha256(program.encode()).hexdigest(),'gpu_tested':False,'asi_worker_executed':False,'sdk_capacity_simulated':False},indent=2)+'\n')
    return int(any(r['exit_code'] for r in records))
if __name__=='__main__':raise SystemExit(main())
