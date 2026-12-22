"""Compile the DX11 post-create branch against small COM identity fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    src = (root / "OptiScaler/hooks/D3D11_Hooks.cpp").read_text(encoding="utf-8-sig")
    entry = src.index("VALIDATE_HOOK(hkD3D11CreateDeviceAndSwapChain,")
    helpers = src[src.index("\n}", src.index("static HRESULT hkD3D11CreateDevice(")) + 2:entry]
    start = src.index("    if (result == S_OK && pSwapChainDesc", entry)
    code = src[start:src.index("    if (result == S_OK && ppDevice", start)]
    fixture = r"""
#include <cassert>
#include <cstdio>
#define LOG_DEBUG(...)
#define LOG_INFO(...)
#define IID_PPV_ARGS(p) p
constexpr int S_OK = 0;
int wraps;
struct IUnknown { virtual ~IUnknown() = default; };
struct WrappedIDXGISwapChain4;
struct Dx11wDx12SC;
struct IDXGISwapChain : IUnknown {
    int refs = 1;
    virtual int QueryInterface(WrappedIDXGISwapChain4**) { return -1; }
    virtual int QueryInterface(Dx11wDx12SC**) { return -1; }
    void Release() { --refs; }
};
struct WrappedIDXGISwapChain4 : IDXGISwapChain {
    WrappedIDXGISwapChain4() = default;
    WrappedIDXGISwapChain4(IDXGISwapChain*, IUnknown*, int, int, bool) { ++wraps; }
    int QueryInterface(WrappedIDXGISwapChain4** p) override { ++refs; *p = this; return S_OK; }
};
struct Dx11wDx12SC : IDXGISwapChain {
    int QueryInterface(Dx11wDx12SC** p) override { ++refs; *p = this; return S_OK; }
};
struct State {
    IDXGISwapChain *currentSwapchain, *currentWrappedSwapchain, *currentRealSwapchain;
    float screenWidth, screenHeight;
    static State& Instance() { static State s; return s; }
};
namespace Util {
bool CheckForRealObject(const char*, IUnknown*, IUnknown**) { return false; }
}
struct Desc { struct { int Width = 1280, Height = 720; } BufferDesc; int OutputWindow = 1, Flags = 0; };
"""
    run = r"""
int main() {
    int failures = 0;
    for (int kind = 0; kind < 6; ++kind) {
        IUnknown dev, *device = &dev, **ppDevice = &device;
        IDXGISwapChain real, other, proxy;
        WrappedIDXGISwapChain4 wrapped;
        Dx11wDx12SC interop;
        // A factory wrapper may be current (0,1), or returned while the
        // tracked window is another chain (2,3). 4 = raw. 5 = ENB proxy.
        IDXGISwapChain* candidate = kind == 4 ? &real : kind == 5 ? &proxy :
            kind % 2 ? static_cast<IDXGISwapChain*>(&interop) : static_cast<IDXGISwapChain*>(&wrapped);
        auto& state = State::Instance();
        state.currentWrappedSwapchain = kind < 2 ? candidate : &other;
        state.currentRealSwapchain = &real;
        wraps = 0;
        IDXGISwapChain* returned = candidate;
        auto ppSwapChain = &returned;
        Desc desc;
        auto pSwapChainDesc = &desc;
        const int result = S_OK;
        const bool wrappedInside = kind < 2 || kind == 5;
        if (kind == 5) state.currentWrappedSwapchain = &wrapped;
"""
    check = r"""
        const bool ok = (kind == 4 ? wraps == 1 && returned != candidate : wraps == 0 && returned == candidate) &&
                        candidate->refs == 1 && (kind == 5 || state.currentRealSwapchain == &real);
        if (!ok) {
            std::fprintf(stderr, "case=%d extra wraps=%d real identity preserved=%d refs=%d\n",
                         kind, wraps, state.currentRealSwapchain == &real, candidate->refs);
            ++failures;
        }
        if (returned != candidate) delete returned;
    }
    return failures;
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "factory-wrapper"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                       input=fixture + helpers + run + code + check, text=True, check=True)
        subprocess.run([exe], check=True)
    print("PASS 6 DX11 wrapper and reference-count cases")


if __name__ == "__main__":
    main()
