#!/usr/bin/env python3
"""1.1.9 (#408, janblade e9fb8c73): XeLL's device is the real one behind ReShade's proxy in every load order.

The production XeLL::ResolveDevice runs against COM doubles: a ReShade proxy that answers ReShade's
"unwrapped object" IID with the real device (an owned reference), and a plain device that does not.
GREEN: with ReShade loaded by OptiScaler (reshadeModule set) and without it, the real device is selected,
every reference is balanced. RED (--source with the 1.1.8 file): ReShade loaded by OptiScaler keeps the proxy.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/low_latency/low_latency_tech/ll_xell.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')
start = src.index('bool XeLL::ResolveDevice(')
depth, i = 0, src.index('{', start)
for j in range(i, len(src)):
    depth += (src[j] == '{') - (src[j] == '}')
    if depth == 0:
        body = src[start:j + 1]
        break

driver = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
using HRESULT = long; constexpr HRESULT S_OK = 0; using HMODULE = void*;
struct GUID { uint32_t Data1; uint16_t Data2, Data3; uint8_t Data4[8];
              bool operator==(const GUID& o) const { return std::memcmp(this, &o, sizeof o) == 0; } };
struct ID3D12Device;
static GUID IID_ID3D12Device_v { 1, 0, 0, {} };
#define __uuidof(T) IID_##T##_v
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
struct IUnknown {
    int refs = 1; IUnknown* unwrapped = nullptr; bool isDevice = true;
    virtual ~IUnknown() = default;
    unsigned long AddRef() { return ++refs; }
    unsigned long Release() { Require(refs > 0, "over-release"); return --refs; }
    HRESULT QueryInterface(const GUID& iid, void** out) {
        *out = nullptr;
        if (iid == IID_ID3D12Device_v) { if (!isDevice) return -1; AddRef(); *out = this; return S_OK; }
        if (unwrapped && iid.Data1 == 0x7f2c9a11) { unwrapped->AddRef(); *out = unwrapped; return S_OK; }
        return -1;
    }
};
struct ID3D12Device : IUnknown {};
namespace Microsoft::WRL { template <class T> struct ComPtr {
    T* p = nullptr; ~ComPtr() { if (p) p->Release(); }
    T* Get() const { return p; } T** GetAddressOf() { return &p; } void Reset() { if (p) p->Release(); p = nullptr; }
    T* Detach() { T* t = p; p = nullptr; return t; } bool operator!=(std::nullptr_t) const { return p != nullptr; } }; }
static HMODULE reshadeModule = nullptr;
struct XeLL { static bool ResolveDevice(IUnknown* source, ID3D12Device** selected); };
@@BODY@@
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    for (int loadedByOpti = 0; loadedByOpti < 2; ++loadedByOpti) {
        reshadeModule = loadedByOpti ? HMODULE(&loadedByOpti) : nullptr;
        ID3D12Device real; ID3D12Device proxy; proxy.unwrapped = &real;
        ID3D12Device* selected = nullptr;
        Require(XeLL::ResolveDevice(&proxy, &selected), "device resolved");
        if (!green && loadedByOpti) {
            Require(selected == &proxy, "RED: 1.1.8 keeps ReShade's proxy when OptiScaler loaded ReShade");
            std::puts("RED: proxy device kept with ReShade loaded by OptiScaler"); return 0;
        }
        Require(selected == &real, "XeLL must use the real device behind ReShade's proxy");
        selected->Release();
        Require(real.refs == 1 && proxy.refs == 1, "references balanced");
        ID3D12Device plain; ID3D12Device* same = nullptr;
        Require(XeLL::ResolveDevice(&plain, &same) && same == &plain, "a plain device is used as is");
        same->Release(); Require(plain.refs == 1, "plain device references balanced");
    }
    std::puts("GREEN: XeLL resolves the real device behind ReShade's proxy in every load order");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'xell.cpp'
    cpp.write_text(driver.replace('@@BODY@@', body))
    exe = Path(tmp) / 'xell'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-function', '-Wno-unused-variable',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
