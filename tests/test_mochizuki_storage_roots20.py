#!/usr/bin/env python3
"""Real host/runtime data-root and Create contracts; controlled Win32/COM seams, no GPU."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

def compose():
    runner = ROOT / 'tests/test_mochizuki_model_alias20.py'
    namespace = runpy.run_path(str(runner))
    function = namespace['function']
    parsed = ast.parse(runner.read_text())
    main = next(n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
    def assigns(node, name):
        return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
    start = next(i for i,n in enumerate(main.body) if assigns(n,'controls'))
    end = next(i for i,n in enumerate(main.body) if assigns(n,'unit'))
    exec(compile(ast.Module(body=main.body[start:end],type_ignores=[]),str(runner),'exec'),namespace)
    prefix = namespace['code'].split('// Compile the Network widget and the two RenderMenu blocks',1)[0]
    seam = prefix[prefix.index('// BEGIN MODULE QUERY SEAM'):prefix.index('// END MODULE QUERY SEAM')+len('// END MODULE QUERY SEAM')]
    platform = r'''
using HMODULE = void*; using LPCWSTR = const wchar_t*;
constexpr DWORD MAX_PATH=260,GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2;
namespace fixture { int hostToken,runtimeToken; fs::path hostModule,runtimeModule,exeModule;
    std::wstring hostName,runtimeName,exeName; }
HMODULE dllModule=&fixture::hostToken;
DWORD GetModuleFileNameW(HMODULE module,wchar_t* output,DWORD capacity) {
    const auto& file=!module?fixture::exeModule:module==&fixture::runtimeToken?fixture::runtimeModule:fixture::hostModule;
    const auto& overrideName=!module?fixture::exeName:module==&fixture::runtimeToken?fixture::runtimeName:fixture::hostName;
    const auto name=overrideName.empty()?file.wstring():overrideName; if(!capacity)return 0;
    const auto count=std::min<DWORD>(capacity-1,static_cast<DWORD>(name.size()));
    std::copy_n(name.data(),count,output);output[count]=0;
    return name.size()>=capacity?capacity:count;
}
extern "C" int32_t LmxxfNrGetApi(uint32_t,LmxxfNrApi*){return 0;}
bool GetModuleHandleExW(DWORD,LPCWSTR address,HMODULE* result){
    *result=address==reinterpret_cast<LPCWSTR>(&LmxxfNrGetApi)?&fixture::runtimeToken:&fixture::hostToken;return true;}
#define LOG_INFO(...) ((void)0)
#define __declspec(x)
namespace Util {fs::path root;fs::path DllPath();fs::path ExePath();}
@UTIL_DLL@
@UTIL_EXE@
'''
    util = (ROOT/'OptiScaler/Util.cpp').read_text()
    prefix = prefix.replace(seam,platform.replace('@UTIL_DLL@',function(util,'std::filesystem::path Util::DllPath()'))
                            .replace('@UTIL_EXE@',function(util,'std::filesystem::path Util::ExePath()')))
    prefix=prefix.replace('struct Config {', '''struct Config {
    static Config* Instance() { static Config config; return &config; }
    struct BackendChoice { const char* value_or_default() const { return "mochi"; } } NrBackend;
    bool NrEngineSwitchSupported() const { return true; }
    void QueueNrEngine(DlssNr::Backend::Kind, bool) {}
''')
    runtime = (ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
    fixture = (ROOT/'tests/mochizuki_storage_roots20.cpp.in').read_text()
    optional=[]
    for marker in ('std::wstring ExecutableDirectory()', 'mochi::storage::Binding& DataRoots()',
                   'bool BindDataDirectory('):
        if marker in runtime: optional.append(function(runtime,marker))
    fixture = fixture.replace('@ROOT_BINDING_FUNCTIONS@','\n'.join(optional))
    backend=(ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    has_request='bool ConfigureMochizukiDataRoot(' in backend
    fixture=fixture.replace('@HAS_HOST_REQUEST@','1' if has_request else '0')
    fixture=fixture.replace('@HOST_REQUEST@',function(backend,'bool ConfigureMochizukiDataRoot(') if has_request else '')
    fixture=fixture.replace('@HOST_MODULE_MATCH@',function(backend,'bool RuntimeModuleMatches(') if 'bool RuntimeModuleMatches(' in backend else '')
    fixture=fixture.replace('@RESOLVE_MODULES@',function(backend,'std::filesystem::path ResolveModulesDir('))
    fixture=fixture.replace('@SESSION_START_FAILED@',function(backend,'bool LmxxfBackend::SessionStartFailed('))
    fixture=fixture.replace('@APPLY_CONTROLS@',function(backend,'void ApplyMochizukiControls(')).replace('@SEND_CONTROLS@',function(backend,'bool LmxxfBackend::SendControls('))
    fixture=fixture.replace('@ENSURE_SESSION@',function(backend,'bool LmxxfBackend::EnsureSession()'))
    fixture=fixture.replace('@BUILD_MARKER@',function(runtime,'    struct BuildMarker')+';')
    fixture=fixture.replace('@LOG_LINE@',function(runtime,'void LogLine(const char* line)'))
    for marker,signature in (('DLL_DIRECTORY','std::wstring DllDirectory()'),('DATA_DIRECTORY','std::wstring DataDirectory()'),
                             ('CREATE','int32_t Create(const LmxxfNrCreateInfo*'),
                             ('FEATURES','extern "C" __declspec(dllexport) uint32_t MochizukiNrGetFeatures(')):
        fixture=fixture.replace('@'+marker+'@',function(runtime,signature))
    menu=(ROOT/'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text()
    from nr_asset_controller_fixture import compose as checker
    fixture=fixture.replace('@CHECKER@',checker(ROOT))
    fixture=fixture.replace('@MENU_ROOT@','const auto runtimeRoot=LemmylevniControls::StorageRoots().data;')
    start=menu.index('        static auto* assetCheck=')
    end=menu.index('        ImGui::Separator();',start)
    fixture=fixture.replace('@MENU_SECTION@',menu[start:end])
    assert '@' not in fixture
    return prefix+fixture

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--only')
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    unit=out/'storage-roots.cpp';unit.write_text(compose());exe=out/'storage-roots'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
             '-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),'-I'+str(ROOT/'OptiScaler/dlssnr/backend'),'-I'+str(ROOT),'-I'+str(ROOT/'external/nlohmann'),str(unit),'-o',str(exe)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    cases=['copied','normal','x86','both','no-data','invalid-local-file','invalid-local-link','publish-failure',
           'features','frozen-executable','bind-twice','invalid-create','early-access','legacy-create','host-request',
           'library-junction','path-equality','module-path-boundaries','long-path','repair-invalid','replaced-data',
           'backend-retry','menu-invalid']
    if args.only: cases=args.only.split(',')
    rows=[]
    if not compiled.returncode:
        for case in cases:
            cmd=[str(exe),str(out/'files'/case),case]
            run=subprocess.run(cmd,capture_output=True,text=True)
            (out/(case+'.log')).write_text(run.stdout+run.stderr)
            rows.append({'case':case,'command':cmd,'exit':run.returncode})
            print(case+': '+run.stdout.splitlines()[-1] if run.stdout.strip() else case+': '+run.stderr.strip())
    else: print(compiled.stderr)
    names=['OptiScaler/Util.cpp','OptiScaler/dlssnr/DlssNr_Menu.cpp',
           'tests/test_mochizuki_model_alias20.py','tests/mochizuki_model_alias20.cpp.in',
           'tests/optimized_alias_profile.cpp.in','tests/optimized_alias_menu_flags.cpp.in',
           'tests/test_mochizuki_storage_roots20.py','tests/mochizuki_storage_roots20.cpp.in']
    names += ['OptiScaler/dlssnr/backend/'+name for name in
              ('LemmylevniControls.h','LemmylevniControls.cpp','LemmylevniControlsSettings.h','ObservedNrOptions.h','MochizukiProfilesMenu.h',
               'MochizukiNamedProfiles.h','MochizukiResultPreset.h','LmxxfBackend.cpp','NrEngineAssets.h','NrAssetModelSelection.h',
               'lmxxf_runtime/LmxxfNrApi.h','mochizuki_runtime/MochizukiNrRuntime.cpp','mochizuki_runtime/MochizukiNrControls.h',
               'mochizuki_runtime/lemmy_settings.hpp','mochizuki_runtime/LemmylevniSettingsCore.h',
               'mochizuki_runtime/LemmylevniSettingsStore.h','mochizuki_runtime/MochizukiStorageRoots.h')]
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    passed=not compiled.returncode and all(row['exit']==0 for row in rows)
    report={'passed':passed,'compile_command':command,'compile_exit':compiled.returncode,'cases':rows,
            'sources':{name:sha(ROOT/name) for name in names if (ROOT/name).exists()},
            'generated_source_sha256':sha(unit),
            'scope':'Actual extracted host controls, runtime root resolution/Create/features/LogLine/BuildMarker, complete host EnsureSession/SessionStartFailed and menu root-validation block; controlled Win32 module/attributes/time, COM, UI action, runtime-call and publication boundaries; no actual Windows DLL/model/GPU execution. Linux fixture module parents are ASCII; wide Unicode string extraction is covered, native Windows filesystem identity is a separate probe.',
            'windows_executed':False,'gpu_executed':False}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if passed else 1

if __name__=='__main__': raise SystemExit(main())
