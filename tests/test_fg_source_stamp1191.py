#!/usr/bin/env python3
"""1.1.9.1: OptiScaler's FG swapchain carries the final-image NR source stamp again.

DX12 final-image NR with frame generation renders on the FG swapchain (FGHooks::FGPresent -> FinalImageFrameGen ->
AmdPresentExperimental::Render). Render takes the NR source from the swapchain's stamp and FollowSource refuses a
source without identity, so an unstamped FG chain gets no NR and no FG guides on any frame. Lemmylevni stamped the
chain in FGHooks::SetFGSwapchain and followed resizes in the FG resize hooks; the 1.1.8 port replaced FG_Hooks.cpp
with OpenNR's and both calls were lost.

The production FGHooks::SetFGSwapchain and the success blocks of hkResizeBuffers / hkResizeBuffers1 run against a fake
DXGI swapchain (private data, GetDesc) with the real DlssNr::LegacyFrame header.
GREEN: after SetFGSwapchain the chain has a source identity and generation (FollowSource's precondition) and an
8-bit chain is known sRGB; a successful resize advances the generation and the stamp matches the new size; a second
SetFGSwapchain keeps the identity. RED (--source with the 1.1.8/1.1.9 file): no source identity.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/hooks/FG_Hooks.cpp')
args = p.parse_args()
src = args.source.read_text(encoding='utf-8')


def block_from(start):
    depth, i = 0, src.index('{', start)
    for j in range(i, len(src)):
        depth += (src[j] == '{') - (src[j] == '}')
        if depth == 0:
            return src[start:j + 1]


set_fg = block_from(src.index('void FGHooks::SetFGSwapchain(IDXGISwapChain* pSwapChain, HWND hWnd)'))
resizes = []
for name, call in (('FGHooks::hkResizeBuffers(', 'result = o_FGSCResizeBuffers('),
                   ('FGHooks::hkResizeBuffers1(', 'result = o_FGSCResizeBuffers1(')):
    fn = src.index(name)
    after = src.index(call, fn)
    resizes.append(block_from(src.index('    if (result == S_OK)\n', after)))

stub = r'''
#pragma once
#include <cstdint>
#include <cstring>
#include <map>
#include <vector>
using HRESULT = long; using UINT = unsigned; using HWND = void*;
#define SUCCEEDED(hr) ((hr) >= 0)
#define FAILED(hr) ((hr) < 0)
constexpr HRESULT S_OK = 0;
struct GUID { uint32_t Data1; uint16_t Data2, Data3; uint8_t Data4[8]; };
inline bool operator<(const GUID& a, const GUID& b) { return std::memcmp(&a, &b, sizeof a) < 0; }
enum DXGI_FORMAT { DXGI_FORMAT_UNKNOWN = 0, DXGI_FORMAT_R10G10B10A2_UNORM = 24, DXGI_FORMAT_R8G8B8A8_UNORM = 28,
                   DXGI_FORMAT_B8G8R8A8_UNORM = 87, DXGI_FORMAT_R16G16B16A16_FLOAT = 10 };
enum DXGI_COLOR_SPACE_TYPE { DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709 = 0 };
struct DXGI_MODE_DESC { UINT Width, Height; DXGI_FORMAT Format; };
struct DXGI_SWAP_CHAIN_DESC { DXGI_MODE_DESC BufferDesc; };
struct IDXGISwapChain {
    std::map<GUID, std::vector<uint8_t>> data; DXGI_SWAP_CHAIN_DESC desc {};
    HRESULT GetPrivateData(const GUID& g, UINT* size, void* out) {
        auto it = data.find(g); if (it == data.end()) return -1;
        if (*size < it->second.size()) return -2; std::memcpy(out, it->second.data(), it->second.size());
        *size = UINT(it->second.size()); return S_OK; }
    HRESULT SetPrivateData(const GUID& g, UINT size, const void* in) {
        auto b = static_cast<const uint8_t*>(in); data[g] = std::vector<uint8_t>(b, b + size); return S_OK; }
    HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* d) { *d = desc; return S_OK; }
};
struct IDXGISwapChain3 : IDXGISwapChain {};
'''

driver = r'''
#include <cstdio>
#include <stdexcept>
#include "dlssnr/backend/LegacyFrameSource.h"
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
struct IFG { int deactivated = 0; void Deactivate() { ++deactivated; } void UpdateTarget() {} };
struct StateT { IDXGISwapChain* currentFGSwapchain = nullptr; IDXGISwapChain* currentSwapchain = nullptr;
                bool fgChanged = false; static StateT& Instance() { static StateT s; return s; } };
#define State StateT
struct FGHooks {
    static inline HWND _hwnd = nullptr; static inline IDXGISwapChain* _dx12InteropPresentSC = nullptr;
    static inline HWND _dx12InteropPresentHwnd = nullptr; static inline int hooked = 0;
    static void HookFGSwapchain(IDXGISwapChain*) { ++hooked; }
    static void SetFGSwapchain(IDXGISwapChain* pSwapChain, HWND hWnd);
};
@@SET@@
static void Resize(int which, IDXGISwapChain* This, HRESULT result, IFG* fg)
{
    if (which == 0) {
@@RESIZE0@@
    } else {
@@RESIZE1@@
    }
}
int main(int, char** argv) {
    namespace L = DlssNr::LegacyFrame;
    const bool green = argv[1][0] == 'g';
    IDXGISwapChain3 chain; chain.desc.BufferDesc = { 2560, 1440, DXGI_FORMAT_R8G8B8A8_UNORM };
    FGHooks::SetFGSwapchain(&chain, HWND(1));
    Require(State::Instance().currentFGSwapchain == &chain && FGHooks::hooked == 1, "SetFGSwapchain still hooks");
    const auto created = L::SwapchainSource(&chain);
    if (!green) {
        Require(!created.identity, "RED: unexpected stamp");
        std::puts("RED: the FG swapchain has no NR source stamp (FollowSource refuses it)"); return 0;
    }
    Require(created.identity && created.generation, "the FG chain has a source identity and generation");
    Require(L::SwapchainSrgb(&chain), "an 8-bit FG chain is known sRGB");
    IFG fg; auto previous = created;
    for (int which = 0; which < 2; ++which) {
        chain.desc.BufferDesc = { 1920u + which, 1080, DXGI_FORMAT_B8G8R8A8_UNORM };
        Resize(which, &chain, S_OK, &fg);
        const auto resized = L::SwapchainSource(&chain);
        Require(resized.identity == created.identity && resized.generation > previous.generation,
                "a successful resize advances the generation of the same source");
        Require(L::SwapchainSrgb(&chain), "the stamp matches the new size and format");
        previous = resized;
        chain.desc.BufferDesc.Width = 800;
        Resize(which, &chain, -5, &fg);
        Require(L::SwapchainSource(&chain) == resized, "a failed resize leaves the stamp alone");
    }
    Require(fg.deactivated == 2, "the resize blocks still run their FG work");
    FGHooks::SetFGSwapchain(&chain, HWND(1));
    Require(L::SwapchainSource(&chain).identity == created.identity, "setting the same chain again keeps its identity");
    std::puts("GREEN: the FG swapchain carries the NR source stamp and follows resizes");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / 'dxgi1_4.h').write_text(stub)
    resize = [r.replace('State::Instance().fgChanged', 'StateT::Instance().fgChanged') for r in resizes]
    cpp = tmp / 'stamp.cpp'
    cpp.write_text(driver.replace('@@SET@@', set_fg).replace('@@RESIZE0@@', resize[0]).replace('@@RESIZE1@@', resize[1]))
    exe = tmp / 'stamp'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-Wno-missing-field-initializers', '-Wno-misleading-indentation', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-I' + str(tmp), '-I' + str(ROOT / 'OptiScaler'), str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
