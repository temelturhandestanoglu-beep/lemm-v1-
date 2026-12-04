#!/usr/bin/env python3
"""1.1.9 (#419, janblade 031f5079): GameInput.dll is never patched from the present thread.

UpdateGameInputIntegration runs every frame on the present thread (XeFG's presenter thread with frame
generation). GetModuleHandle sees GameInput.dll while the game is still loading it on another thread; the
GameInputCreate detour then hit a code page whose protection was changing (access violation writing
GameInput.dll+0x3880, Kingdom Come: Deliverance II). The hook only fed diagnostic counters.

The production function runs against CPU doubles: early load, late load, a module without the export and
repeated calls. GREEN: no detour transaction is ever opened, the module state is still published.
RED (--source with the 1.1.8 file): the late-loaded module is patched.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/menu/input/input_system_gameinput.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')
body = src[src.index('void UpdateGameInputIntegration()'):]
depth, i = 0, body.index('{')
for j in range(i, len(body)):
    depth += (body[j] == '{') - (body[j] == '}')
    if depth == 0:
        body = body[:j + 1]
        break
hook = ''
if 'HRESULT WINAPI hkGameInputCreate(' in src:
    hook = 'HRESULT WINAPI hkGameInputCreate(void**) { return 0; }\n'

driver = r'''
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <stdexcept>
using HMODULE = void*; using FARPROC = void*; using LONG = long; using PVOID = void*; using HRESULT = long;
#define WINAPI
#define NO_ERROR 0L
#define LOG_WARN(...) ((void)0)
using GameInputCreate_t = HRESULT(WINAPI*)(void**);
static GameInputCreate_t o_GameInputCreate = nullptr;
static int moduleHandle = 1, exportByte = 2;
static bool gameInputLoaded = false, exportPresent = true;
static int transactions = 0, attaches = 0;
static HMODULE GetModuleHandleW(const wchar_t* name) {
    return (gameInputLoaded && name[0] == L'G') ? HMODULE(&moduleHandle) : nullptr; }
namespace KernelBaseProxy { inline auto GetProcAddress_() {
    return +[](HMODULE, const char*) -> FARPROC { return exportPresent ? FARPROC(&exportByte) : nullptr; }; } }
static std::mutex detourMutex; static std::mutex& GetDetourTransactionMutex() { return detourMutex; }
static LONG DetourTransactionBegin() { ++transactions; return 0; }
static LONG DetourUpdateThread(void*) { return 0; }
template <class F> static LONG DetourAttach(PVOID*, F) { ++attaches; return 0; }
static LONG DetourTransactionCommit() { return 0; }
static void* GetCurrentThread() { return nullptr; }
struct StateT { std::mutex Mutex; HMODULE GameInputModule{}, WindowsGamingInputModule{};
    bool GameInputModuleLoaded=false, WindowsGamingInputModuleLoaded=false, GameInputCreateExportFound=false,
         GameInputCreateHookInstalled=false, GameInputCreateHookAttempted=false; };
static StateT _state;
namespace {
constexpr wchar_t GameInputModuleName[] = L"GameInput.dll";
constexpr wchar_t WindowsGamingInputModuleName[] = L"Windows.Gaming.Input.dll";
constexpr char GameInputCreateExportName[] = "GameInputCreate";
HMODULE GetAlreadyLoadedModule(const wchar_t* moduleName) { return GetModuleHandleW(moduleName); }
}
@@HOOK@@
@@BODY@@
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    UpdateGameInputIntegration();                       // early frames: not loaded yet
    Require(!_state.GameInputModuleLoaded && transactions == 0, "nothing loaded, nothing touched");
    gameInputLoaded = true;                              // the game loads GameInput.dll late
    for (int frame = 0; frame < 100; ++frame) UpdateGameInputIntegration();
    Require(_state.GameInputModuleLoaded && _state.GameInputCreateExportFound, "module state still published");
    if (!green) { Require(attaches == 1, "RED: 1.1.8 patches the late-loaded GameInput.dll"); std::puts("RED: late GameInput.dll patched"); return 0; }
    Require(transactions == 0 && attaches == 0, "GameInput.dll must never be patched from the present thread");
    exportPresent = false; UpdateGameInputIntegration();
    Require(!_state.GameInputCreateExportFound && attaches == 0, "missing export handled without a patch");
    std::puts("GREEN: GameInput.dll is observed, never patched");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'gameinput.cpp'
    cpp.write_text(driver.replace('@@HOOK@@', hook).replace('@@BODY@@', body))
    exe = Path(tmp) / 'gameinput'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-function', '-Wno-unused-variable',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
