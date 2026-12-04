#!/usr/bin/env python3
"""1.1.9 (#392 ea527c9a, upstream b7b07d2d1): a half initialised XeFG context is not kept.

The production body of XeFG_Dx12::CreateSwapchainContext (from `auto createResult`) runs against a fake XeFG proxy
and a fake XeLL owner. The callers take a non-null _swapChainContext as created.
GREEN: a failed D3D12CreateContext leaves no handle; no XeLL, or a failed SetLatencyReduction, destroys the context
(the next try starts over) and gives the acquired XeLL back after the destroy; a context XeFG refuses to destroy is
not kept either; success keeps the context and the XeLL. RED (--source with the 1.1.8 file): the half initialised
context stays.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')
fn = src.index('bool XeFG_Dx12::CreateSwapchainContext(ID3D12Device* device)')
start = src.index('    auto createResult = false;', fn)
depth, i = 0, src.index('{', fn)
for j in range(i, len(src)):
    depth += (src[j] == '{') - (src[j] == '}')
    if depth == 0:
        body = src[start:j]
        break

driver = r'''
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string_view>
#define LOG_ERROR(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define DONT_USE_XMX
using UINT = unsigned;
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
namespace magic_enum { template <class T> std::string_view enum_name(T) { return "r"; } }
enum xefg_swapchain_result_t { XEFG_SWAPCHAIN_RESULT_SUCCESS = 0, XEFG_SWAPCHAIN_RESULT_ERROR = 1 };
enum { XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG = 0 };
struct Ctx { int id; };
using xefg_swapchain_handle_t = Ctx*;
using xell_context_handle_t = void*;
struct ID3D12Device {};
static Ctx g_ctx { 1 };
static int g_xell = 0;
struct Fake { bool createOk = true, haveXell = true, linkOk = true, destroyOk = true;
              int destroyed = 0, released = 0, acquired = 0; bool ctxAliveAtRelease = false; bool alive = false; };
static Fake F;
static void xefgLogCallback(const char*, int, void*) {}
namespace XeFGProxy {
using CreateFn = xefg_swapchain_result_t (*)(ID3D12Device*, xefg_swapchain_handle_t*);
inline CreateFn D3D12CreateContext() { return [](ID3D12Device*, xefg_swapchain_handle_t* out) {
    if (!F.createOk) { *out = reinterpret_cast<Ctx*>(0xdead); return XEFG_SWAPCHAIN_RESULT_ERROR; }
    F.alive = true; *out = &g_ctx; return XEFG_SWAPCHAIN_RESULT_SUCCESS; }; }
using LogFn = xefg_swapchain_result_t (*)(xefg_swapchain_handle_t, int, void (*)(const char*, int, void*), void*);
inline LogFn SetLoggingCallback() { return [](xefg_swapchain_handle_t, int, void (*)(const char*, int, void*), void*) {
    return XEFG_SWAPCHAIN_RESULT_SUCCESS; }; }
using LinkFn = xefg_swapchain_result_t (*)(xefg_swapchain_handle_t, xell_context_handle_t);
inline LinkFn SetLatencyReduction() { return [](xefg_swapchain_handle_t, xell_context_handle_t) {
    return F.linkOk ? XEFG_SWAPCHAIN_RESULT_SUCCESS : XEFG_SWAPCHAIN_RESULT_ERROR; }; }
using DestroyFn = xefg_swapchain_result_t (*)(xefg_swapchain_handle_t);
inline DestroyFn Destroy() { return [](xefg_swapchain_handle_t c) {
    Require(c == &g_ctx, "only a real context is destroyed"); ++F.destroyed;
    if (!F.destroyOk) return XEFG_SWAPCHAIN_RESULT_ERROR; F.alive = false; return XEFG_SWAPCHAIN_RESULT_SUCCESS; }; }
}
struct InputCommon {
    static xell_context_handle_t acquire_xefg_xell(ID3D12Device*) {
        if (!F.haveXell) return nullptr; ++F.acquired; return &g_xell; }
    static void release_xefg_xell() { ++F.released; F.ctxAliveAtRelease = F.alive; }
};
struct XeFG { xefg_swapchain_handle_t _swapChainContext = nullptr; bool Create(ID3D12Device* device); };
bool XeFG::Create(ID3D12Device* device)
{
@@BODY@@
}
static XeFG Run(Fake f, bool& ok) { F = f; XeFG x; ID3D12Device d; ok = x.Create(&d); return x; }
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    bool ok = false;
    Fake noXell; noXell.haveXell = false;
    auto x = Run(noXell, ok);
    if (!green) {
        Require(!ok && x._swapChainContext == &g_ctx, "RED: 1.1.8 keeps the context without XeLL");
        std::puts("RED: half initialised XeFG context kept"); return 0;
    }
    Require(!ok && x._swapChainContext == nullptr && F.destroyed == 1 && F.released == 0,
            "no XeLL: the context is destroyed, nothing to give back");
    Fake linkFails; linkFails.linkOk = false;
    x = Run(linkFails, ok);
    Require(!ok && x._swapChainContext == nullptr && F.destroyed == 1, "failed link: the context is destroyed");
    Require(F.acquired == 1 && F.released == 1 && !F.ctxAliveAtRelease, "the XeLL is given back after the destroy");
    Fake refuse; refuse.linkOk = false; refuse.destroyOk = false;
    x = Run(refuse, ok);
    Require(!ok && x._swapChainContext == nullptr && F.released == 1, "a context XeFG keeps is not used");
    Fake createFails; createFails.createOk = false;
    x = Run(createFails, ok);
    Require(!ok && x._swapChainContext == nullptr && F.destroyed == 0, "a failed create leaves no handle");
    x = Run(Fake {}, ok);
    Require(ok && x._swapChainContext == &g_ctx && F.destroyed == 0 && F.released == 0, "success keeps both");
    std::puts("GREEN: a half initialised XeFG context is destroyed, the XeLL given back after it");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'xefg.cpp'
    cpp.write_text(driver.replace('@@BODY@@', body))
    exe = Path(tmp) / 'xefg'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-Wno-unused-but-set-variable', '-Wno-misleading-indentation', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
