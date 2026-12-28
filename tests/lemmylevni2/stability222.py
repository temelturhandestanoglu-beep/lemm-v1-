"""Compile the actual 2.1.22 startup gates and CPU-side evidence handlers. No GPU."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'


def body(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


def probe(code):
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / 'probe'
        subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
                        '-I', str(opti), '-x', 'c++', '-', '-o', str(exe)],
                       input=code, text=True, check=True, cwd=d)
        subprocess.run([exe], check=True, cwd=d, timeout=60)


dll = (opti/'dllmain.cpp').read_text(encoding='utf-8-sig')
hooks = (opti/'hooks/D3D12_Hooks.cpp').read_text(encoding='utf-8-sig')
assert 'AgilityExportsFilled()' in dll, 'null SDK path reaches D3D12 while the game is unpacking'
assert 'IsSecondCopy()' in dll, 'two proxies can install the same hooks'
assert dll.index('CheckForExcludedProcess();') < dll.index('if (!_passThruMode && IsSecondCopy())') < dll.index('PrepareLogger();')
assert 'CloseHandle(primaryProxy)' in dll
assert 'RetryDeferredAgilityUpgrade();' in body(hooks, 'static HRESULT hkD3D12CreateDevice(', 'DlssNr::Submission::Hooks::NoteDeviceCaller')
assert '*path ? *path :' in dll
probe(r'''
#include <atomic>
#include <cassert>
#include <cwchar>
#include <thread>
#include <vector>
using HANDLE = void*;
constexpr int FALSE = 0, ERROR_ALREADY_EXISTS = 183;
int exeModule, dx12NamesW, mutexCount = 0, lastError = 0;
bool hasExport = true, mutexError = false;
const char* path = nullptr;
const char** GetProcAddress(int, const char*) { return hasExport ? &path : nullptr; }
unsigned long GetCurrentProcessId(){ return 9000; }
int GetLastError(){return lastError;}
HANDLE CreateMutexW(void*,int,const wchar_t* name) {
    assert(std::wcscmp(name, L"Local\\OptiScaler-9000")==0);
    if(mutexError) return nullptr;
    lastError = mutexCount ? ERROR_ALREADY_EXISTS : 0;
    ++mutexCount;
    return &mutexCount;
}
void CloseHandle(HANDLE h){assert(h); --mutexCount;}
std::atomic<int> calls;
void RunAgilityUpgrade(int){++calls;}
int GetDllNameWModule(int*){return 0;}
''' + body(dll, 'static HANDLE primaryProxy', 'void CheckForExcludedProcess()') +
      body(dll, 'static std::atomic<bool> deferredAgility', '// Remembers the plugin') + r'''
int main(){
    mutexError=true; lastError=ERROR_ALREADY_EXISTS;
    assert(!IsSecondCopy());
    mutexError=false;
    assert(!IsSecondCopy() && mutexCount==1);
    auto first=primaryProxy;
    assert(IsSecondCopy() && mutexCount==1);
    CloseHandle(first);
    assert(!IsSecondCopy() && mutexCount==1);
    hasExport=false; assert(AgilityExportsFilled());
    hasExport=true; assert(!AgilityExportsFilled());
    deferredAgility=true;
    RetryDeferredAgilityUpgrade(); assert(calls==0 && deferredAgility);
    path="sdk"; assert(AgilityExportsFilled());
    std::vector<std::thread> threads;
    for(int i=0;i<24;i++) threads.emplace_back(RetryDeferredAgilityUpgrade);
    for(auto& t : threads) t.join();
    assert(calls==1 && !deferredAgility);
}
''')
print('PASS primary and duplicate proxy, stale last error, missing, null and ready Agility path, 24 concurrent retries')
