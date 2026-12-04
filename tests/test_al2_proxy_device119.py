#!/usr/bin/env python3
"""1.1.9 (#392 18d36a24, upstream 3676706da): the game's Anti-Lag 2 proxy gets the device it is created with.

The production IID_IAmdExtAntiLagApi branch of Amdxc64Hooks::hkAmdExtD3DCreateInterface runs against COM doubles.
GREEN: the proxy holds the ID3D12Device behind pOuter right after the call (before any swapchain set
currentD3D12Device), the device's reference count is unchanged (borrowed), a later call with a new device follows it,
and a pOuter that is no device leaves the proxy's device alone. RED (--source with the 1.1.8 file): no device.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/hooks/Amdxc64_Hooks.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')
start = src.index('    else if (riid == IID_IAmdExtAntiLagApi && giveGameAl2Proxy)')
depth, i = 0, src.index('{', start)
for j in range(i, len(src)):
    depth += (src[j] == '{') - (src[j] == '}')
    if depth == 0:
        block = src[start + len('    else '):j + 1]
        break

driver = r'''
#include <cstdint>
#include <cstdio>
#include <stdexcept>
using HRESULT = long; constexpr HRESULT S_OK = 0; constexpr HRESULT E_NOINTERFACE = -2;
#define SUCCEEDED(hr) ((hr) >= 0)
#define LOG_INFO(...) ((void)0)
#define STDMETHODCALLTYPE
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
struct IID { int id; bool operator==(const IID& o) const { return id == o.id; } };
static const IID IID_IAmdExtAntiLagApi { 7 };
static const IID IID_Device { 12 };
struct IUnknown {
    int refs = 1; bool isDevice = true;
    virtual ~IUnknown() = default;
    unsigned long AddRef() { return ++refs; }
    unsigned long Release() { Require(refs > 0, "over-release"); return --refs; }
    HRESULT QueryInterface(const IID& iid, void** out) {
        *out = nullptr;
        if (iid == IID_Device && isDevice) { AddRef(); *out = this; return S_OK; }
        return E_NOINTERFACE;
    }
};
struct ID3D12Device : IUnknown {};
#define IID_PPV_ARGS(pp) IID_Device, reinterpret_cast<void**>(pp)
struct AmdExtAntiLagApi { ID3D12Device* device = nullptr; };
static AmdExtAntiLagApi* amdExtAntiLagApi = nullptr;
static bool giveGameAl2Proxy = true;
static HRESULT CreateInterface(IUnknown* pOuter, const IID& riid, void** ppvObject)
{
    (void) pOuter;
    @@BLOCK@@
    return E_NOINTERFACE;
}
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    ID3D12Device first; void* out = nullptr;
    Require(CreateInterface(&first, IID_IAmdExtAntiLagApi, &out) == S_OK && out == amdExtAntiLagApi, "proxy returned");
    if (!green) {
        Require(amdExtAntiLagApi->device == nullptr, "RED: 1.1.8 gives the proxy no device");
        std::puts("RED: Anti-Lag 2 proxy starts without a device"); return 0;
    }
    Require(amdExtAntiLagApi->device == &first, "the proxy holds the game's device");
    Require(first.refs == 1, "the device is borrowed, its count unchanged");
    ID3D12Device second;
    Require(CreateInterface(&second, IID_IAmdExtAntiLagApi, &out) == S_OK, "second create");
    Require(amdExtAntiLagApi->device == &second && second.refs == 1, "a later create follows the new device");
    IUnknown notDevice; notDevice.isDevice = false;
    Require(CreateInterface(&notDevice, IID_IAmdExtAntiLagApi, &out) == S_OK, "create with a non-device outer");
    Require(amdExtAntiLagApi->device == &second, "a non-device outer leaves the device alone");
    Require(CreateInterface(nullptr, IID_IAmdExtAntiLagApi, &out) == S_OK, "create with no outer");
    Require(amdExtAntiLagApi->device == &second, "no outer leaves the device alone");
    delete amdExtAntiLagApi;
    std::puts("GREEN: the Anti-Lag 2 proxy gets the device it is created with");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'al2.cpp'
    cpp.write_text(driver.replace('@@BLOCK@@', block))
    exe = Path(tmp) / 'al2'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
