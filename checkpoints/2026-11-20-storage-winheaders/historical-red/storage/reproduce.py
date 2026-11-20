#!/usr/bin/env python3
"""One copied-DLL data-root probe bound to historical frozen production functions."""
import ast
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / 'lemmylevni-optimized-alias'
OUT = Path(__file__).resolve().parent
REVISION = '7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args], text=True).strip()

assert git('rev-parse', 'HEAD') == REVISION and not git('status', '--porcelain')
assert not (OUT / 'RESULT.json').exists()
runner = REPO / 'tests/test_mochizuki_model_alias20.py'
namespace = runpy.run_path(str(runner))
extract = namespace['function']
parsed = ast.parse(runner.read_text())
main = next(n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
def assigns(node, name):
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
start = next(i for i, n in enumerate(main.body) if assigns(n, 'controls'))
end = next(i for i, n in enumerate(main.body) if assigns(n, 'unit'))
exec(compile(ast.Module(body=main.body[start:end], type_ignores=[]), str(runner), 'exec'), namespace)
prefix = namespace['code'].split('// Compile the Network widget and the two RenderMenu blocks', 1)[0]
runtime = REPO / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
util = REPO / 'OptiScaler/Util.cpp'
menu = REPO / 'OptiScaler/dlssnr/DlssNr_Menu.cpp'
old_util = 'namespace Util {fs::path root; fs::path DllPath(){return root/"OptiScaler.dll";} fs::path ExePath(){return root/"game.exe";}}'
assert prefix.count(old_util) == 1
seams = r'''
using HMODULE = void*;
using LPCWSTR = const wchar_t*;
constexpr DWORD MAX_PATH = 260;
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4;
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT = 2;
namespace fixture {
int hostToken, runtimeToken;
fs::path hostModule, runtimeModule, exeModule;
}
HMODULE dllModule = &fixture::hostToken;
DWORD GetModuleFileNameW(HMODULE module, wchar_t* output, DWORD capacity) {
    const auto& file = !module ? fixture::exeModule :
        module == &fixture::runtimeToken ? fixture::runtimeModule : fixture::hostModule;
    const auto name = file.wstring();
    if (!capacity) return 0;
    const DWORD count = std::min<DWORD>(capacity - 1, static_cast<DWORD>(name.size()));
    std::copy_n(name.data(), count, output); output[count] = 0;
    return name.size() >= capacity ? capacity : count;
}
bool GetModuleHandleExW(DWORD, LPCWSTR, HMODULE* result) { *result = &fixture::runtimeToken; return true; }
// Address-only export seam; no dynamic library or provider ABI is executed.
extern "C" int32_t LmxxfNrGetApi(uint32_t, LmxxfNrApi*) { return 0; }
#define LOG_INFO(...) ((void)0)
namespace Util {
fs::path root;
fs::path DllPath();
fs::path ExePath() { return fixture::exeModule; }
}
@UTIL_DLL_PATH@
'''.replace('@UTIL_DLL_PATH@', extract(util.read_text(), 'std::filesystem::path Util::DllPath()'))
prefix = prefix.replace(old_util, seams)
dirs = r'''
DWORD GetFileAttributesW(const wchar_t* text) { return GetFileAttributesW(fs::path(text).string().c_str()); }
namespace RuntimeRoot {
@DLL_DIRECTORY@
@DATA_DIRECTORY@
}
'''.replace('@DLL_DIRECTORY@', extract(runtime.read_text(), 'std::wstring DllDirectory()')).replace(
    '@DATA_DIRECTORY@', extract(runtime.read_text(), 'std::wstring DataDirectory()'))
# Use the actual menu root expression; the ImGui renderer itself is not run.
menu_line = next(line.strip() for line in menu.read_text().splitlines()
                 if 'static const auto runtimeRoot = Util::DllPath().parent_path();' in line)
probe = r'''
#include "OptiScaler/dlssnr/backend/NrEngineAssets.h"
@ROOT_FUNCTIONS@
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const fs::path sandbox = argv[1];
    if (fs::exists(sandbox)) return 3;
    const auto game = sandbox / "game";
    const auto copied = game / "_storage_";
    fs::create_directories(copied);
    fs::create_directories(game / "dlssnr-amd");
    fixture::hostModule = copied / "OptiScaler.dll";
    fixture::runtimeModule = copied / "MochizukiNrRuntime.dll";
    fixture::exeModule = game / "game.exe";
    for (const auto& name : {fixture::hostModule, fixture::runtimeModule, fixture::exeModule})
        std::ofstream(name) << "module-path sentinel, not a PE image";
    std::ofstream(game / "dlssnr-amd/dlssnr.bin") << "model-presence sentinel, not model weights";
    const auto gameIni = game / "dlssnr-amd.ini";
    const std::string original = "[Network]\r\nModel=OPTIMIZED\r\nReset Warm-up=7\r\nInterleaved Passes=4\r\n";
    std::ofstream(gameIni, std::ios::binary) << original;
    const fs::path runtimeData = RuntimeRoot::DataDirectory();
    @MENU_ROOT@
    const auto hostIni = DlssNr::LemmylevniControls::File();
    const lemmy::FileFixture running{(runtimeData / "dlssnr-amd.ini").string()};
    const auto runtimeBefore = running.Read();
    const auto hostBefore = DlssNr::LemmylevniControls::Read();
    const bool hostOriginal = DlssNr::LemmylevniControls::OriginalModelInstalled();
    const bool hostInt4 = DlssNr::LemmylevniControls::Int4ModelInstalled();
    using namespace DlssNr::Backend::Assets;
    const auto menuChoice = ResolveModelSelection(runtimeRoot, false, false);
    const auto runtimeChoice = ResolveModelSelection(runtimeData, false, false);
    unsigned verifierCalls = 0;
    const bool menuVerified = VerifyMochi(runtimeRoot, menuChoice,
        [&](const auto&, auto, const auto&) { ++verifierCalls; return false; });
    // Existing host-control write path, with only a warm-up edit.
    auto edited = hostBefore;
    edited.warmup = 2;
    const bool wrote = DlssNr::LemmylevniControls::WriteChanges(edited, hostBefore);
    const auto hostAfter = DlssNr::LemmylevniControls::Read();
    const auto runtimeAfter = running.Read();
    std::ifstream live(gameIni, std::ios::binary);
    const std::string gameAfter{std::istreambuf_iterator<char>(live), {}};
    nlohmann::json result{
        {"host_dll_root", Util::DllPath().parent_path().string()},
        {"runtime_dll_root", fs::path(RuntimeRoot::DllDirectory()).string()},
        {"runtime_data_root", runtimeData.string()}, {"menu_root", runtimeRoot.string()},
        {"host_ini", hostIni.string()}, {"runtime_ini", gameIni.string()},
        {"host_before_warmup", hostBefore.warmup}, {"runtime_before_warmup", runtimeBefore.warmup},
        {"host_original_offered", hostOriginal}, {"host_int4_offered", hostInt4},
        {"runtime_original_available", runtimeBefore.oldAvailable},
        {"runtime_optimized_requested", runtimeBefore.optimizedWanted},
        {"menu_model_classic", menuChoice.classic}, {"runtime_model_classic", runtimeChoice.classic},
        {"menu_model_path", menuChoice.base.string()}, {"runtime_model_path", runtimeChoice.base.string()},
        {"menu_verified", menuVerified}, {"hash_verifier_calls", verifierCalls},
        {"host_write_succeeded", wrote}, {"host_ini_created", fs::exists(hostIni)},
        {"host_after_warmup", hostAfter.warmup}, {"runtime_after_warmup", runtimeAfter.warmup},
        {"runtime_ini_bytes_unchanged", gameAfter == original},
        {"module_loaded", false}, {"model_weights_loaded", false}, {"gpu_executed", false}
    };
    std::cout << result.dump() << '\n';
    const bool divergent = runtimeData == game && runtimeRoot == copied && hostIni != gameIni &&
        hostBefore.warmup == 0 && runtimeBefore.warmup == 7 && !hostOriginal && runtimeBefore.oldAvailable &&
        !menuChoice.classic && runtimeChoice.classic && !menuVerified && verifierCalls == 0 &&
        wrote && hostAfter.warmup == 2 && runtimeAfter.warmup == 7 && gameAfter == original;
    return divergent ? 23 : 0;
}
'''.replace('@ROOT_FUNCTIONS@', dirs).replace('@MENU_ROOT@', menu_line)
unit = OUT / 'storage-root-probe.cpp'
unit.write_text(prefix + probe)
exe = OUT / 'storage-root-probe'
command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
           '-Wno-misleading-indentation', '-fsanitize=undefined', '-fno-sanitize-recover=all',
           '-I' + str(REPO), '-I' + str(REPO / 'external/nlohmann'), str(unit), '-o', str(exe)]
(OUT / 'commands.json').write_text(json.dumps({'compile':command,'run':[str(exe),str(OUT/'fixture')]},indent=2)+'\n')
built = subprocess.run(command, capture_output=True, text=True)
(OUT / 'compile.log').write_text(built.stdout + built.stderr)
executed = subprocess.run([str(exe),str(OUT/'fixture')], capture_output=True, text=True) if not built.returncode else None
(OUT / 'run.log').write_text(executed.stdout + executed.stderr if executed else '')
observed = json.loads(executed.stdout) if executed and executed.stdout.strip() else None
sources = [runner, REPO/'tests/mochizuki_model_alias20.cpp.in', runtime, util, menu,
    *[REPO/'OptiScaler/dlssnr/backend'/name for name in (
        'LemmylevniControls.h','LemmylevniControls.cpp','LemmylevniControlsSettings.h',
        'MochizukiProfilesMenu.h','MochizukiNamedProfiles.h','MochizukiResultPreset.h','LmxxfBackend.cpp',
        'NrAssetModelSelection.h','NrEngineAssets.h','NrMochiShaderFiles.h','NrCheckedAsset.h',
        'Selector.cpp','NrEngineMenu.h','lmxxf_runtime/LmxxfNrApi.h',
        'mochizuki_runtime/lemmy_settings.hpp','mochizuki_runtime/LemmylevniSettingsCore.h',
        'mochizuki_runtime/LemmylevniSettingsStore.h')],
    REPO/'OptiScaler/dlssnr/amd/AmdBridge.cpp',
    *[REPO/'third_party/mochizuki/windows/src/core'/name for name in ('nr_model_paths.hpp','nr_model_identity.hpp','nr_runtime.cpp')]]
unchanged = git('rev-parse','HEAD') == REVISION and not git('status','--porcelain')
report = {'schema':1,'source_revision':REVISION,'source_tree':git('rev-parse','HEAD^{tree}'),
          'source_unchanged':unchanged,'source_sha256':{str(p.relative_to(REPO)):sha(p) for p in sources},
          'compile_exit':built.returncode,'run_exit':executed.returncode if executed else None,
          'expected_divergence_exit':23,'observed':observed,
          'divergence_reproduced':bool(executed and executed.returncode == 23),
          'product_failure_proven':False,
          'scope':'Actual production Util::DllPath, runtime DllDirectory/DataDirectory, host Read/WriteChanges/model presence, runtime File::Read, menu root expression, ResolveModelSelection and VerifyMochi; controlled Win32 module/attribute and file-publish seams, missing-manifest negative validation only; no loader ABI, Windows game, model weights, cryptographic success or GPU execution.',
          'artifacts_sha256':{name:sha(OUT/name) for name in ('reproduce.py','storage-root-probe.cpp','commands.json','compile.log','run.log')}}
(OUT/'RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'compile_exit':report['compile_exit'],'run_exit':report['run_exit'],
                  'divergence_reproduced':report['divergence_reproduced'],'source_unchanged':unchanged,
                  'observed':observed},indent=2))
if built.returncode: print(built.stderr)
raise SystemExit(0 if report['divergence_reproduced'] and unchanged else 1)
