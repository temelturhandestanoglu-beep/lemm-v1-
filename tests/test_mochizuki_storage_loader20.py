#!/usr/bin/env python3
"""Actual EnsureRuntime admission and exported-call ordering; synthetic Win32/runtime callbacks only.

Adapted from the independent loader-closure probe. Production code is extracted
unchanged; no DLL, private model, Windows loader or GPU is executed by this test.
"""
from pathlib import Path
import argparse,hashlib,json,re,runpy,shlex,subprocess,sys
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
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
    PFN_MochizukiNrPrepareModel prepareModel{};
    PFN_MochizukiNrReleaseIdle releaseIdle{};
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
    bool retryPolicy=true;
    if(mode=="mismatch" || mode=="relative") {
        retryPolicy=backend.sessionFailures==1 && backend.nextSessionRetry==2000;
        clockNow=1;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        clockNow=1999;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        retryPolicy=retryPolicy && backend.sessionFailures==1;
        clockNow=2000;retryPolicy=(!backend.EnsureSession())&&retryPolicy;
        retryPolicy=retryPolicy && backend.sessionFailures==2 && backend.nextSessionRetry==6000;
    }
    const bool pass=mode=="valid" ? ok&&loads==1&&apiCalls==1&&featureCalls==1&&defaultsCalls==1 :
      mode=="unexpected-return" ? !ok&&loads==1&&unloads==1&&!lookups&&!apiCalls :
      !ok&&!loads&&!lookups&&!apiCalls&&!featureCalls&&!defaultsCalls&&retryPolicy;
    std::cout<<mode<<" return="<<ok<<" loads="<<loads<<" lookups="<<lookups<<" GetApi="<<apiCalls
      <<" GetFeatures="<<featureCalls<<" GetControlDefaults="<<defaultsCalls<<" unloads="<<unloads
      <<" retry_policy="<<retryPolicy
      <<" result="<<(pass?"PASS":"FAIL")<<"\n";
    return pass?0:1;
}
'''
unit=out/'storage-loader.cpp';unit.write_text(text);binary=out/'storage-loader';depfile=out/'dependencies.d'
cmd=['g++','-std=c++20','-O0','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-MMD','-MF',str(depfile),'-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),'-I'+str(root),'-I'+str(root/'external/nlohmann'),str(unit),'-o',str(binary)]
build=subprocess.run(cmd,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr)
rows=[]
if not build.returncode:
    for mode in ['mismatch','relative','valid','unexpected-return']:
        call=[str(binary),str(out/'cases'/mode),mode];r=subprocess.run(call,text=True,capture_output=True)
        log=r.stdout+r.stderr;(out/(mode+'.log')).write_text(log);print(log,end='')
        counts={key:int(value) for key,value in re.findall(r'(loads|lookups|GetApi|GetFeatures|GetControlDefaults|unloads)=([0-9]+)',log)}
        rows.append(dict(case=mode,exit=r.returncode,command=call,counts=counts,
                         retry_policy='retry_policy=1' in log,output=log.strip()))
else: print(build.stderr)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
# Bind both extracted bodies/generator inputs and the real non-system include graph.
inputs=[source,Path(__file__),root/'OptiScaler/Util.cpp',
        root/'OptiScaler/Config.cpp',root/'OptiScaler/Config.h',
        root/'OptiScaler/framegen/nvngx/DanielRuntime.cpp',root/'OptiScaler/dlssnr/backend/NrAssetCheck.h',
        root/'OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
        root/'OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h',
        root/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
        root/'OptiScaler/dlssnr/backend/mochizuki_runtime/lemmy_settings.hpp',
        root/'OptiScaler/dlssnr/DlssNr_Menu.cpp']
inputs += [root/'tests'/name for name in ('test_mochizuki_storage_roots20.py','mochizuki_storage_roots20.cpp.in',
            'nr_asset_controller_fixture.py','nr_asset_check_hf6.cpp.in',
            'test_mochizuki_model_alias20.py','mochizuki_model_alias20.cpp.in',
            'optimized_alias_menu_flags.cpp.in','optimized_alias_profile.cpp.in')]
if depfile.exists():
    dependencies=depfile.read_text().replace('\\\n','')
    inputs += [Path(name) for name in shlex.split(dependencies.split(':',1)[1])]
sources={}
for path in inputs:
    path=path.resolve()
    if path==unit or not path.is_relative_to(root):continue
    sources[str(path.relative_to(root))]=sha(path)
passed=not build.returncode and len(rows)==4 and all(row['exit']==0 for row in rows)
report=dict(passed=passed,compile_exit=build.returncode,compile_command=cmd,cases=rows,
            probe_sha256=sha(Path(__file__)),generated_sha256=sha(unit),sources=dict(sorted(sources.items())),
            scope='Actual unchanged EnsureRuntime, RuntimeModuleMatches, StorageRoots and rejection retry consumer; synthetic Win32 loader/export/COM callbacks with explicit call counters, real temporary directories, actual Util::DllPath truncation reproduction; no Windows DLL/model/GPU execution.',
            windows_executed=False,real_dll_executed=False,gpu_executed=False)
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
sys.exit(0 if passed else 1)
