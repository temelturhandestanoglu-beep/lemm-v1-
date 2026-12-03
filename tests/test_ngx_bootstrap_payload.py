#!/usr/bin/env python3
"""Exercise real NGX carrier discovery and file gate with the shipped vendor manifest.

Windows file attributes are modeled on Linux; no NGX/GPU initialization is claimed.
windows-ngx-bootstrap.py separately checks native exports, files and trust hooks.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from ngx_history_discovery_cases import cases as history_cases, run_case as run_history_case, run_locale_cases
from test_custom_fg_runtime import block


BASELINE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'
ITERATOR_CONSTRUCTOR = 'std::filesystem::directory_iterator('


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', action='store_true', help='Extract the pinned 1.1.5 production bodies from Git')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source_hashes = {}

    def read_source(path):
        data = (subprocess.check_output(['git', 'show', f'{BASELINE}:{path}'], cwd=root)
                if args.baseline else (root / path).read_bytes())
        source_hashes[path] = hashlib.sha256(data).hexdigest()
        return data.decode()

    def read(name):
        return read_source('OptiScaler/' + name)

    util = read('Util.cpp')
    discovery = block(util, 'std::optional<std::filesystem::path> Util::FindFilePath(')
    subpath = block(util, 'bool Util::IsSubpath(')
    sysutils = read('SysUtils.h')
    narrow_lower = block(sysutils, 'inline static void to_lower_in_place(std::string&')
    wide_lower = block(sysutils, 'inline static void to_lower_in_place(std::wstring&')
    selector = block(read('Config.cpp'), '    if (auto nvngxReplacement = Util::FindFilePath(')
    gate = block(read('hooks/Kernel_Hooks.cpp'), 'DWORD WINAPI KernelHooks::hk_K32_GetFileAttributesW(')
    route = block(read('hooks/LibraryLoad_Hooks.cpp'), '    if (Config::Instance()->EnableDlssInputs.value_or_default() && CheckDllNameW(')
    nr = read('shaders/dlssnr/DlssNr_Dx12.cpp')
    primary = nr.index('if (g_nr.feature == nullptr && g_nr.output != nullptr && g_nr.colorCopy != nullptr && g_nr.hdrCopy != nullptr)')
    primary = nr[nr.index('{', primary) + 1:nr.index('// Priced here so the first extra pass', primary)]
    extra = nr.index('if (g_nr.passScratch != nullptr && g_frames >= g_nr.passBuildAfter)')
    extra = nr[nr.index('{', nr.index('for (', extra)) + 1:nr.index('// A feature\'s history is sized', extra)]
    unit = r'''
#include <algorithm>
#include <cctype>
#include <clocale>
#include <cwctype>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <optional>
#include <queue>
#include <string>
#include <vector>
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define LOG_WARN(...)
#define WINAPI
using DWORD=unsigned; using LPCWSTR=const wchar_t*; using HMODULE=void*;
constexpr DWORD FILE_ATTRIBUTE_ARCHIVE=32;
enum class FGOutput {DLSSG, XeFG};
std::filesystem::path fixture;
template<class T>struct Setting {T v;T value()const{return v;}T value_or_default()const{return v;}};
enum class GameQuirk{ExtendedSearch};struct GameQuirks{bool operator&(GameQuirk)const{return false;}};
struct State {bool nvngxExists=false;std::optional<std::wstring>nvngxReplacement;FGOutput activeFgOutput=FGOutput::DLSSG;GameQuirks gameQuirks;static State&Instance(){static State s;return s;}};
struct Config {Setting<std::wstring>MainDllPath;Setting<bool>DxgiSpoofing{true},StreamlineSpoofing{true},EnableDlssInputs{true},HookOriginalNvngxOnly{false};static Config*Instance(){static Config c;return &c;}};
std::string wstring_to_string(const std::wstring& s){return {s.begin(),s.end()};}
// @NARROW_LOWER@
// @WIDE_LOWER@
struct Util {static std::filesystem::path DllPath(){return fixture/"OptiScaler.dll";}static std::filesystem::path ExePath(){return fixture/"game.exe";}static bool IsSubpath(const std::filesystem::path&,const std::filesystem::path&);static std::optional<std::filesystem::path>FindFilePath(const std::filesystem::path&,const std::filesystem::path&,bool=false);};
// Indexed explicit/registry roles use the real Daniel runtime in test_daniel_bootstrap.
namespace DanielRuntime {
unsigned roleLookups=0;
std::vector<std::wstring> IndexedModelPaths(){++roleLookups;return {};}
bool IsIndexedModelPath(const std::filesystem::path&,const std::vector<std::wstring>&){return false;}
}
static bool recordDirectoryOpens = false;
static std::filesystem::directory_iterator ObserveDirectoryOpen(
    const std::filesystem::path& path, std::filesystem::directory_options options, std::error_code& error)
{
    if (recordDirectoryOpens)
        std::cout << "opened=" << path.lexically_relative(fixture).generic_string() << '\n';
    return std::filesystem::directory_iterator(path, options, error);
}
// @SUBPATH@
// @DISCOVERY@
void selectCarrier(){// @SELECTOR@
}
DWORD o_K32_GetFileAttributesW(LPCWSTR p){return std::filesystem::is_regular_file(std::filesystem::path(p))?FILE_ATTRIBUTE_ARCHIVE:0xffffffffu;}
bool IsInsideWindowsDirectory(const std::string& p){return p.starts_with("c:\\windows\\");}
struct KernelHooks{static DWORD hk_K32_GetFileAttributesW(LPCWSTR);};
// @GATE@
HMODULE dllModule=reinterpret_cast<void*>(0x1000);
std::vector<std::wstring>nvngxNamesW{L"nvngx.dll",L"_nvngx.dll"};
bool CheckDllNameW(std::wstring*n,std::vector<std::wstring>*names){for(auto&name:*names)if(n->ends_with(name))return true;return false;}
HMODULE routeCore(std::wstring libName){auto libNameA=wstring_to_string(libName);auto pos=std::string::npos;
// @ROUTE@
return nullptr;}
void check(bool v,const char*m){if(!v){std::cerr<<m<<'\n';std::exit(1);}}
static bool restoreRequired=true, restoreReady=false;
int cmdList=0,target=0,outputArrival=0,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=0;
struct DeviceStub{void Release(){}} stubDevice;
auto* device=&stubDevice;
struct NrStub {bool failed=false;std::string reason;unsigned passCeiling=2;void* passFeature[2]{};} g_nr;
std::filesystem::path g_dllDir;
namespace D3D12Hooks {bool CanRestoreRootSignature(int){return restoreReady;}}
void ReportSkipOnce(const char*){}
void Barrier(int,int,int,int){}
void TryPrimaryNrBuild(){
    // @PRIMARY_NR@
}
void TryExtraNrBuild(){
    for (unsigned i=1;i<2;++i) {
        // @EXTRA_NR@
    }
}
int main(int argc,char**argv){fixture=argv[1];Config::Instance()->MainDllPath.v=(fixture/"OptiScaler").wstring();
if (std::string(argv[2]) == "history-search") {
    check(argc == 7 || argc == 8, "invalid history fixture arguments");
    if (argc == 8) {
        const auto* active = std::setlocale(LC_CTYPE, argv[7]);
        check(active != nullptr, "could not activate the requested character locale");
        std::cout << "locale=" << active << '\n'
                  << "lowercase_I=" << static_cast<unsigned>(std::towlower(L'I')) << '\n';
    }
    const auto start = std::string(argv[3]) == "." ? fixture : fixture / argv[3];
    State::Instance().activeFgOutput = std::string(argv[6]) == "DLSSG" ? FGOutput::DLSSG : FGOutput::XeFG;
    recordDirectoryOpens = true;
    const auto selected = std::string(argv[5]) == "include"
        ? Util::FindFilePath(start, argv[4], true)
        : Util::FindFilePath(start, argv[4]);
    std::string content;
    if (selected) {
        std::ifstream file(*selected);
        std::getline(file, content);
    }
    const auto relative = selected ? selected->lexically_relative(fixture).generic_string() : "<none>";
    std::cout << "selected=" << relative << '\n' << "content=" << content << '\n';
    return 0;
}
if (std::string(argv[2])=="blocked-nr-dll-discovery") {
    g_dllDir=fixture;
    std::ofstream(fixture/"nvngx_dlssnr.dll")<<"ordinary SDK";
    for(unsigned frame=0;frame<4;++frame){TryPrimaryNrBuild();TryExtraNrBuild();}
    check(DanielRuntime::roleLookups==0,"legacy NR build queried SDK files while its command state was not restorable");
    restoreReady=true;
    TryPrimaryNrBuild();TryExtraNrBuild();
    check(DanielRuntime::roleLookups==2 && !g_nr.failed && g_nr.passCeiling==2,"eligible NR builds no longer find SDK files");
    return 0;
}
if (std::string(argv[2])=="daniel-private") {
    const auto data=fixture/"OptiScaler/DanielMFG/lemmylevni-data";
    const auto localData=fixture/"DanielMFG/data";
    const auto legacyData=fixture/"OptiScaler/DanielMFG/data";
    const auto runtime=fixture/"DanielMFG/runtime/neuralhub_host.dll";
    const auto ordinary=fixture/"Game/Plugins/Streamline/nvngx_dlssg.dll";
    for (const auto& path : {data/"nvngx_dlssg.dll", data/"nvngx_dlssnr.dll", localData/"nvngx_dlssg.dll",
                             legacyData/"nvngx_dlssg.dll", runtime, ordinary}) {
        std::filesystem::create_directories(path.parent_path());
        std::ofstream(path)<<"fixture";
    }
    for (const auto output : {FGOutput::XeFG, FGOutput::DLSSG}) {
        State::Instance().activeFgOutput=output;
        check(Util::FindFilePath(fixture/"OptiScaler","nvngx_dlssg.dll")==std::nullopt,
              "generic discovery exposed the indexed Daniel FG model");
        check(Util::FindFilePath(fixture,"nvngx_dlssg.dll",true)==ordinary,
              "generic discovery must keep the ordinary game provider");
        check(Util::FindFilePath(data,"nvngx_dlssnr.dll")==std::nullopt,
              "direct generic discovery exposed the indexed Daniel NR model");
        check(Util::FindFilePath(fixture,"neuralhub_host.dll")==runtime,
              "the sibling NeuralHub runtime must remain discoverable");
    }
    return 0;
}
State::Instance().activeFgOutput=FGOutput::XeFG;
selectCarrier();
check(!State::Instance().nvngxReplacement,"XeFG startup unexpectedly selected the private Streamline carrier");
State::Instance().activeFgOutput=FGOutput::DLSSG;
State::Instance().nvngxReplacement.reset();
selectCarrier();
bool expected=std::string(argv[2])=="present";
State::Instance().activeFgOutput=FGOutput::XeFG;
if(Util::FindFilePath(fixture,"nvngx_dlss.dll") ||
   Util::FindFilePath(fixture,"nvngx_dlss.dll",true).has_value()!=expected ||
   State::Instance().activeFgOutput!=FGOutput::XeFG) return 1;
State::Instance().activeFgOutput=FGOutput::DLSSG;
check(State::Instance().nvngxReplacement.has_value()==expected,"NGX signature carrier not discoverable from package");
auto core=(fixture/"nvngx.dll").wstring();
check(KernelHooks::hk_K32_GetFileAttributesW(core.c_str())==(expected?FILE_ATTRIBUTE_ARCHIVE:0xffffffffu),"NGX pre-load file gate mismatch");
if(expected){check(routeCore(core)==dllModule,"NGX core did not route to OptiScaler");check(routeCore(L"nvngx.dll_dlssnr.dll")==nullptr,"NR forwarder redirected to core");}
auto forwarder=(fixture/"nvngx.dll_dlssnr.dll").wstring();
check(KernelHooks::hk_K32_GetFileAttributesW(forwarder.c_str())==0xffffffffu,"NR forwarder file probe spoofed");
}
'''
    production = dict(SUBPATH=subpath, DISCOVERY=discovery, NARROW_LOWER=narrow_lower, WIDE_LOWER=wide_lower,
                      SELECTOR=selector, GATE=gate, ROUTE=route,
                      PRIMARY_NR=primary, EXTRA_NR=extra)
    if discovery.count(ITERATOR_CONSTRUCTOR) != 1:
        raise RuntimeError('Expected exactly one filesystem directory_iterator constructor in FindFilePath')
    for key, value in production.items():
        if key == 'DISCOVERY':
            value = value.replace(ITERATOR_CONSTRUCTOR, 'ObserveDirectoryOpen(')
        unit = unit.replace('// @' + key + '@', value)
    source = out / 'ngx-bootstrap.cpp'
    source.write_text(unit)
    binary = out / 'ngx-bootstrap'
    compile_command = ['c++', '-std=c++23', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                       str(source), '-o', str(binary)]
    compiled = subprocess.run(compile_command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    manifest = json.loads(read_source('packaging/v155/vendor-lock.json'))
    receipt = dict(
        baseline=BASELINE if args.baseline else None, compile_command=compile_command,
        compile_exit_code=compiled.returncode, unit_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        source_sha256=source_hashes, production_sha256={k: hashlib.sha256(v.encode()).hexdigest()
                                                      for k, v in production.items()},
        discovery_replacement=dict(original=ITERATOR_CONSTRUCTOR, observer='ObserveDirectoryOpen(', count=1),
        windows_executed=False, gpu_executed=False, feature_initialized=False,
    )
    if compiled.returncode:
        (out / 'results.json').write_text(json.dumps(dict(receipt, cases=[], a7_cases=[]), indent=2) + '\n')
        print(f'NGX fixture compilation failed, see {out / "compile.log"}')
        return 1
    records = []
    for missing in (False, True):
        with tempfile.TemporaryDirectory(prefix='ngx-bootstrap-') as temp:
            game = Path(temp) / 'game'
            game.mkdir()
            for row in manifest['files']:
                if row['destination'].endswith('.dll') and not (missing and row['destination'].endswith('/nvngx_dlss.dll')):
                    file = game / row['destination']
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(b'fixture; file lookup only')
            result = subprocess.run([str(binary), str(game), 'missing' if missing else 'present'], capture_output=True, text=True)
            record = dict(case='missing-carrier-reproduces-preload-failure' if missing else 'shipped-carrier-enables-core-route', exit_code=result.returncode, output=result.stdout + result.stderr)
            records.append(record)
            print(record)
    with tempfile.TemporaryDirectory(prefix='ngx-daniel-paths-') as temp:
        result = subprocess.run([str(binary), temp, 'daniel-private'], capture_output=True, text=True)
        record = dict(case='private-daniel-models-stay-out-of-generic-discovery', exit_code=result.returncode,
                      output=result.stdout + result.stderr)
        records.append(record)
        print(record)
    with tempfile.TemporaryDirectory(prefix='ngx-blocked-nr-') as temp:
        result = subprocess.run([str(binary), temp, 'blocked-nr-dll-discovery'], capture_output=True, text=True)
        record = dict(case='legacy-nr-skips-dll-discovery-until-state-is-restorable', exit_code=result.returncode,
                      output=result.stdout + result.stderr)
        records.append(record)
        print(record)
    a7_cases = [run_history_case(binary, case) for case in history_cases()]
    locale_setup, a7_locale_cases = run_locale_cases(binary)
    for record in a7_cases + a7_locale_cases:
        if record['exit_code']:
            failed = [check for check, passed in record['checks'].items() if not passed]
            print(f"A7 {record['case']}: {', '.join(failed)}")
    passed = sum(not record['exit_code'] for record in a7_cases)
    print(f'A7: {passed}/{len(a7_cases)} real-filesystem cases passed')
    locale_passed = sum(not record['exit_code'] for record in a7_locale_cases)
    print(f'A7: {locale_passed}/{len(a7_locale_cases)} character-locale cases passed')
    result = dict(receipt, cases=records, a7_cases=a7_cases, locale_setup=locale_setup, a7_locale_cases=a7_locale_cases)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    return int(any(r['exit_code'] for r in records + a7_cases + a7_locale_cases))


if __name__ == '__main__':
    raise SystemExit(main())
