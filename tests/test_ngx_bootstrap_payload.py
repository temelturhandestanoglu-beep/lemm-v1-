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

from test_custom_fg_runtime import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    read = lambda name: (root / 'OptiScaler' / name).read_text()
    discovery = block(read('Util.cpp'), 'std::optional<std::filesystem::path> Util::FindFilePath(')
    subpath = block(read('Util.cpp'), 'bool Util::IsSubpath(')
    selector = block(read('Config.cpp'), '    if (auto nvngxReplacement = Util::FindFilePath(')
    gate = block(read('hooks/Kernel_Hooks.cpp'), 'DWORD WINAPI KernelHooks::hk_K32_GetFileAttributesW(')
    route = block(read('hooks/LibraryLoad_Hooks.cpp'), '    if (Config::Instance()->EnableDlssInputs.value_or_default() && CheckDllNameW(')
    unit = r'''
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <optional>
#include <queue>
#include <string>
#include <vector>
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define WINAPI
using DWORD=unsigned; using LPCWSTR=const wchar_t*; using HMODULE=void*;
constexpr DWORD FILE_ATTRIBUTE_ARCHIVE=32;
enum class FGOutput {DLSSG, XeFG};
std::filesystem::path fixture;
template<class T>struct Setting {T v;T value()const{return v;}T value_or_default()const{return v;}};
struct State {bool nvngxExists=false;std::optional<std::wstring>nvngxReplacement;FGOutput activeFgOutput=FGOutput::DLSSG;static State&Instance(){static State s;return s;}};
struct Config {Setting<std::wstring>MainDllPath;Setting<bool>DxgiSpoofing{true},StreamlineSpoofing{true},EnableDlssInputs{true},HookOriginalNvngxOnly{false};static Config*Instance(){static Config c;return &c;}};
std::string wstring_to_string(const std::wstring& s){return {s.begin(),s.end()};}
template<class S>void to_lower_in_place(S&s){std::transform(s.begin(),s.end(),s.begin(),[](auto c){return std::tolower(c);});}
struct Util {static std::filesystem::path DllPath(){return fixture/"OptiScaler.dll";}static bool IsSubpath(const std::filesystem::path&,const std::filesystem::path&);static std::optional<std::filesystem::path>FindFilePath(const std::filesystem::path&,const std::filesystem::path&,bool=false);};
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
int main(int argc,char**argv){fixture=argv[1];Config::Instance()->MainDllPath.v=(fixture/"OptiScaler").wstring();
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
    production = dict(SUBPATH=subpath, DISCOVERY=discovery, SELECTOR=selector, GATE=gate, ROUTE=route)
    for key, value in production.items():
        unit = unit.replace('// @' + key + '@', value)
    source = out / 'ngx-bootstrap.cpp'
    source.write_text(unit)
    binary = out / 'ngx-bootstrap'
    subprocess.run(['c++', '-std=c++23', '-fsanitize=undefined', '-fno-sanitize-recover=all', str(source), '-o', str(binary)], check=True)
    manifest = json.loads((root / 'packaging/v155/vendor-lock.json').read_text())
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
    (out / 'results.json').write_text(json.dumps(dict(cases=records, production_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in production.items()}, windows_executed=False, gpu_executed=False, feature_initialized=False), indent=2) + '\n')
    return int(any(r['exit_code'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())
