"""Run under the repository root. Only synthetic callback handles are returned."""
from pathlib import Path
import argparse,hashlib,json,runpy,subprocess,sys
sys.dont_write_bytecode=True
root=Path.cwd()
cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,required=True);args=cli.parse_args()
out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
source=root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp'
read_function=runpy.run_path(str(root/'tests/test_mochizuki_model_alias20.py'))['function']
text=runpy.run_path(str(root/'tests/test_mochizuki_storage_roots20.py'))['compose']()
text=text.replace('int main(int argc, char** argv)', 'int existingStorageMain(int argc, char** argv)')
assert 'bool EnsureRuntime(){++runtimeQueries;return true;}' in text
text=text.replace('bool EnsureRuntime(){++runtimeQueries;return true;}', '''
    std::wstring runtimeFile=L"MochizukiNrRuntime.dll";
    void* runtimeDll=nullptr;
    bool EnsureRuntime();''')
text=text.replace('struct Api {LmxxfNrApi table{};', '''struct Api {
    PFN_MochizukiNrGetFeatures getFeatures{};
    PFN_MochizukiNrSetControls setControls{};
    PFN_MochizukiNrGetInfo getInfo{};
    PFN_MochizukiNrSetExposure setExposure{};
    PFN_MochizukiNrGetControlDefaults getControlDefaults{};
    MochizukiNrControls controlDefaults{};
    bool anyQueue=false;
    LmxxfNrApi table{};''')
text+=r'''
#include <atomic>
namespace HostRoot {
namespace MochizukiFastHost {std::atomic<uint32_t> features; std::atomic<bool> known;}
unsigned loads=0,lookups=0,apiCalls=0,featureCalls=0,defaultsCalls=0,unloads=0;
fs::path loadedRequest,overrideLoaded;
constexpr DWORD SEM_FAILCRITICALERRORS=1,SEM_NOOPENFILEERRORBOX=2,ERROR_FILE_NOT_FOUND=2,ERROR_MOD_NOT_FOUND=126,
                ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION=4551,ERROR_INVALID_IMAGE_HASH=577,ERROR_ACCESS_DISABLED_BY_POLICY=1260;
void SetThreadErrorMode(DWORD,DWORD*) {}
DWORD GetLastError(){return ERROR_FILE_NOT_FOUND;}
HMODULE LoadLibraryW(const char* path) {
    ++loads;loadedRequest=fs::path(path);
    fixture::runtimeModule=overrideLoaded.empty()?loadedRequest:overrideLoaded;
    return &fixture::runtimeToken;
}
void FreeLibrary(HMODULE){++unloads;}
int32_t getApi(uint32_t,LmxxfNrApi*){++apiCalls;return LMXXF_NR_OK;}
uint32_t getFeatures(){++featureCalls;return MOCHIZUKI_NR_FEATURE_DATA_ROOT;}
int32_t getDefaults(MochizukiNrControls*){++defaultsCalls;return LMXXF_NR_OK;}
using Proc=void(*)();
Proc GetProcAddress(HMODULE,const char* name){
    ++lookups;
    if(std::string(name)=="LmxxfNrGetApi")return reinterpret_cast<Proc>(getApi);
    if(std::string(name)=="MochizukiNrGetFeatures")return reinterpret_cast<Proc>(getFeatures);
    if(std::string(name)=="MochizukiNrGetControlDefaults")return reinterpret_cast<Proc>(getDefaults);
    return nullptr;
}
'''
text+=read_function(source.read_text(),'bool LmxxfBackend::EnsureRuntime()')
text+=r'''
}
int main(int argc,char**argv){
    if(argc!=3)return 2;
    fs::path work=fs::absolute(argv[1]);std::string mode=argv[2];
    // The second artificial component straddles GetModuleFileNameW's old 260-unit boundary.
    auto real=work/std::string(130,'a')/std::string(130,'b')/"module";
    file(real/"dlssnr-amd/presence","model presence");
    fixture::hostModule=real/"OptiScaler.dll";fixture::exeModule=work/"game.exe";
    const auto canonical=DlssNr::LemmylevniControls::StorageRoots().module;
    const auto truncated=Util::DllPath().parent_path();
    if(real!=canonical || truncated.empty() || truncated==real || !fs::is_directory(truncated))return 3;
    const auto supplied=mode=="mismatch"?truncated:mode=="relative"?fs::path("wrong"):real;
    if(mode=="mismatch")file(truncated/"MochizukiNrRuntime.dll","inert unrelated fixture");
    if(mode=="unexpected-return")HostRoot::overrideLoaded=work/"other"/"MochizukiNrRuntime.dll";
    HostRoot::LmxxfBackend backend;HostRoot::LmxxfBackend::Api api{};backend.directory=supplied;backend.api=&api;
    const bool ok=backend.EnsureRuntime();
    using namespace HostRoot;
    const bool pass=mode=="valid" ? ok&&loads==1&&apiCalls==1&&featureCalls==1&&defaultsCalls==1 :
      mode=="unexpected-return" ? !ok&&loads==1&&unloads==1&&!lookups&&!apiCalls :
      !ok&&!loads&&!lookups&&!apiCalls&&!featureCalls&&!defaultsCalls;
    std::cout<<mode<<" return="<<ok<<" loads="<<loads<<" lookups="<<lookups<<" GetApi="<<apiCalls
      <<" GetFeatures="<<featureCalls<<" GetControlDefaults="<<defaultsCalls<<" unloads="<<unloads
      <<" result="<<(pass?"PASS":"FAIL")<<"\n";
    return pass?0:1;
}
'''
unit=out/'loader-review.cpp';unit.write_text(text);binary=out/'loader-review'
cmd=['g++','-std=c++20','-O0','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root),'-I'+str(root/'external/nlohmann'),str(unit),'-o',str(binary)]
build=subprocess.run(cmd,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr)
rows=[]
if not build.returncode:
    for mode in ['mismatch','relative','valid','unexpected-return']:
        call=[str(binary),str(out/'cases'/mode),mode];r=subprocess.run(call,text=True,capture_output=True)
        log=r.stdout+r.stderr;(out/(mode+'.log')).write_text(log);print(log,end='');rows.append(dict(case=mode,exit=r.returncode,command=call,output=log.strip()))
else: print(build.stderr)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(compile_exit=build.returncode,compile_command=cmd,cases=rows,probe_sha256=sha(Path(__file__)),generated_sha256=sha(unit),sources={str(p.relative_to(root)):sha(p) for p in [source,root/'OptiScaler/Util.cpp',root/'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',root/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h',root/'tests/test_mochizuki_storage_roots20.py',root/'tests/mochizuki_storage_roots20.cpp.in']},windows_executed=False,real_dll_executed=False)
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
sys.exit(build.returncode or int(any(r['exit'] for r in rows)))
