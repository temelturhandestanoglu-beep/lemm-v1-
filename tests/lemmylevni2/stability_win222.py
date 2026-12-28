"""Real Windows loader gates, log append semantics and D3D12 WARP device loss."""
from pathlib import Path
import stat
import subprocess
import tempfile

opti = Path(__file__).resolve().parents[2] / 'OptiScaler'
dll = (opti/'dllmain.cpp').read_text(encoding='utf-8-sig')


def section(start, end):
    begin = dll.index(start)
    return dll[begin:dll.index(end, begin)]


def compile_probe(name, text):
    path = directory / (name + '.cpp')
    path.write_text(text, encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/EHsc', '/W4', '/utf-8', '/O2',
                    '/I'+str(opti), path.name, '/Fe:'+name+'.exe'], cwd=directory, check=True)
    return directory / (name + '.exe')


with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    startup = compile_probe("startup", r'''
#define NOMINMAX
#include <windows.h>
#include <cwchar>
#include <atomic>
#include <cassert>
#include <thread>
#include <vector>
extern "C" {
__declspec(dllexport) const char* D3D12SDKPath = nullptr;
}
HMODULE exeModule = GetModuleHandleW(nullptr);
std::atomic<int> calls {0};
int dx12NamesW;
HMODULE GetDllNameWModule(int*) { return nullptr; }
void RunAgilityUpgrade(HMODULE) { ++calls; }
''' + section('static HANDLE primaryProxy', 'void CheckForExcludedProcess()') +
        section('static std::atomic<bool> deferredAgility', '// Remembers the plugin') + r'''
int main() {
    wchar_t name[64]{};
    std::swprintf(name, 64, L"Local\\OptiScaler-%lu", GetCurrentProcessId());
    HANDLE collision = CreateEventW(nullptr, false, false, name);
    assert(collision && IsSecondCopy() && !primaryProxy);
    CloseHandle(collision);
    assert(!IsSecondCopy() && primaryProxy);
    auto first = primaryProxy;
    assert(IsSecondCopy() && primaryProxy == first);
    CloseHandle(first);
    assert(!IsSecondCopy());
    CloseHandle(primaryProxy);
    assert(!AgilityExportsFilled());
    deferredAgility = true;
    RetryDeferredAgilityUpgrade();
    assert(deferredAgility && calls == 0);
    D3D12SDKPath = "ready";
    std::vector<std::thread> threads;
    for (int i=0;i<24;i++) threads.emplace_back(RetryDeferredAgilityUpgrade);
    for (auto& t:threads) t.join();
    assert(calls == 1 && !deferredAgility);
    exeModule = GetModuleHandleW(L"kernel32.dll");
    assert(AgilityExportsFilled());
}
''')
    subprocess.run([startup], check=True, timeout=30, cwd=temp)
    fault = compile_probe("fault", r'''
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cassert>
#include <string_view>
#include "misc/Fault222.h"
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3d12.lib")
using Microsoft::WRL::ComPtr;
int main(int argc, char** argv) {
    assert(argc == 2);
    std::string_view mode = argv[1];
    HMODULE self = GetModuleHandleW(nullptr);
    Fault222::Start(self);
    assert(Fault222::handler);
    Fault222::journal.Feature(GetTickCount64(), 12, 7, 29, true);
    EXCEPTION_RECORD rec {};
    EXCEPTION_POINTERS p {&rec, nullptr};
    rec.ExceptionCode = EXCEPTION_ACCESS_VIOLATION;
    rec.ExceptionAddress = GetModuleHandleW(L"kernel32.dll");
    assert(Fault222::Observe(&p) == EXCEPTION_CONTINUE_SEARCH);
    if (mode == "exception") {
        rec.ExceptionAddress = self;
        for (int n=0;n<2;n++)
            assert(Fault222::Observe(&p) == EXCEPTION_CONTINUE_SEARCH);
    }
    if (mode == "warp") {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDXGIAdapter1> adapter;
        ComPtr<ID3D12Device5> dev;
        assert(SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))));
        assert(SUCCEEDED(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter))));
        assert(SUCCEEDED(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&dev))));
        Fault222::NoteDevice(dev.Get());
        auto t = Fault222::Birth(dev.Get());
        Fault222::NoteDevice(dev.Get());
        assert(t && t == Fault222::Birth(dev.Get()));
        Fault222::Removed(dev.Get(), S_OK, dev->GetDeviceRemovedReason());
        assert(!Fault222::seenRemoval);
        dev->RemoveDevice();
        auto hr = dev->GetDeviceRemovedReason();
        assert(FAILED(hr));
        Fault222::Removed(dev.Get(), DXGI_ERROR_DEVICE_REMOVED, hr);
        Fault222::Removed(dev.Get(), DXGI_ERROR_DEVICE_REMOVED, hr);
    }
    Fault222::Stop();
    assert(!Fault222::handler);
}
''')

    def run(mode):
        subprocess.run([fault, mode], check=True, timeout=60, cwd=temp)

    log = directory / 'OptiScaler.crash.log'
    run('clean')
    assert not log.exists()
    for prefix in (b'', b'old\r\n'):
        log.write_bytes(prefix)
        run('clean')
        assert log.read_bytes() == prefix
        run('exception')
        raw = log.read_bytes()
        assert raw.startswith(prefix) and raw.count(b'exception=0xc0000005') == 1
        run('clean')
        assert log.read_bytes() == raw
    run('warp')
    raw = log.read_bytes()
    assert raw.count(b'HRESULT=0x887a0005') == 1 and b'GetDeviceRemovedReason=0x887a' in raw
    assert b'api=12 id=29 feature=7' in raw
    log.chmod(stat.S_IREAD)
    try:
        run('exception')
        assert log.read_bytes() == raw
    finally:
        log.chmod(stat.S_IWRITE)
    writers = [subprocess.Popen([fault, 'exception'], cwd=temp) for _ in range(4)]
    assert all(p.wait(timeout=30) == 0 for p in writers)
    assert log.read_bytes().count(b'exception=0xc0000005') == 5
    print('PASS Win32 gates and concurrent retry, clean start, short, read-only and simultaneous logs, WARP removal')
