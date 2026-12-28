"""Run x86 Wire and x64 Host::Release/Build against a DXGI test double, without a graphics driver."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from run import CXX, cut

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
root = parser.parse_args().root / 'tools/dx9-x86'
host = (root / 'host.cpp').read_text(encoding='utf-8')
proxy = (root / 'proxy_dxgi.cpp').read_text(encoding='utf-8')
wire = cut(proxy, 'uint32_t Wire(uint32_t format)', '// The DXGI side of the bridge')
release = cut(host, '    void Release()', '    bool Reply(')
build = cut(host, '    Result Build(', '    // Answers the frame')
if not (wire and release and build):
    raise SystemExit('Missing DXGI wire conversion, host release or host rebuild')
source = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
using HWND = void*;
using HANDLE = void*;
using SIZE_T = size_t;
using BOOL = int;
using HRESULT = int;
constexpr BOOL FALSE = 0;
constexpr unsigned DXGI_USAGE_RENDER_TARGET_OUTPUT = 32, DXGI_SCALING_STRETCH = 0,
    DXGI_SWAP_EFFECT_FLIP_DISCARD = 4, DXGI_FEATURE_PRESENT_ALLOW_TEARING = 0,
    DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING = 2048, DXGI_MWA_NO_WINDOW_CHANGES = 1,
    DXGI_MWA_NO_ALT_ENTER = 2, StateHooked = 8, FILE_MAP_READ = 4, GA_ROOT = 2;
bool FAILED(HRESULT hr) { return hr < 0; }
bool SUCCEEDED(HRESULT hr) { return hr >= 0; }
bool IsWindow(HWND w) { return w != nullptr; }
int GetAncestor(HWND, unsigned) { return 1; }
void Log(const char*, ...) {}
#define IID_PPV_ARGS(p) p
enum DXGI_FORMAT : unsigned {
    DXGI_FORMAT_UNKNOWN = 0, DXGI_FORMAT_R10G10B10A2_UNORM = 24,
    DXGI_FORMAT_R8G8B8A8_UNORM = 28, DXGI_FORMAT_R8G8B8A8_UNORM_SRGB = 29,
    DXGI_FORMAT_B8G8R8A8_UNORM = 87, DXGI_FORMAT_B8G8R8A8_UNORM_SRGB = 91
};
@WIRE@
enum class Result { Ready, Failed, Unhooked };
enum class Transport { SharedTexture, SharedMemory };
namespace dx9wire {
struct Build {
    unsigned generation, window, width, height, format, pitch;
    Transport transport;
    uintptr_t handle;
};
}
constexpr unsigned D3D11_REQ_TEXTURE2D_U_OR_V_DIMENSION=16384;
struct DXGI_SWAP_CHAIN_DESC1 {
    unsigned ArraySize=1,MipLevels=1;
    unsigned Width, Height;
    DXGI_FORMAT Format;
    struct { unsigned Count; } SampleDesc;
    unsigned BufferUsage, BufferCount, Scaling, SwapEffect, Flags;
};
using D3D11_TEXTURE2D_DESC = DXGI_SWAP_CHAIN_DESC1;
template<class T> struct ComPtr {
    T* p = nullptr;
    T* Get() { return p; }
    T* operator->() { return p; }
    operator bool() const { return p != nullptr; }
    void Reset() { p = nullptr; }
};
struct Texture {
    D3D11_TEXTURE2D_DESC desc{};
    void GetDesc(D3D11_TEXTURE2D_DESC* out) { *out = desc; }
};
struct Device {
    Texture tex;
    HRESULT OpenSharedResource(HANDLE, ComPtr<Texture>* out) { out->p = &tex; return 0; }
};
struct Swap {
    DXGI_SWAP_CHAIN_DESC1 desc{};
    unsigned attempts = 0;
    bool denyRead = false, denyResize = false, keepFormat = false;
    HRESULT GetDesc1(DXGI_SWAP_CHAIN_DESC1* out) {
        if (denyRead) return -1;
        *out = desc;
        return 0;
    }
    HRESULT ResizeBuffers(unsigned buffers, unsigned w, unsigned h, DXGI_FORMAT fmt, unsigned flags) {
        ++attempts;
        if (denyRead) return -1;
        assert(buffers == 0 && flags == desc.Flags);
        if (denyResize) return -1;
        desc.Width = w;
        desc.Height = h;
        if (!keepFormat && fmt != DXGI_FORMAT_UNKNOWN) desc.Format = fmt;
        return 0;
    }
};
struct IDXGIFactory5 {
    bool allow;
    HRESULT CheckFeatureSupport(unsigned, BOOL* enabled, size_t) { *enabled = allow; return 0; }
};
struct Factory : IDXGIFactory5 {
    Swap chain;
    unsigned creates = 0;
    Factory* operator->() { return this; }
    HRESULT As(ComPtr<IDXGIFactory5>* out) { out->p = this; return 0; }
    HRESULT CreateSwapChainForHwnd(Device*, HWND, DXGI_SWAP_CHAIN_DESC1* desc, void*, void*, ComPtr<Swap>* out) {
        ++creates;
        chain.desc = *desc;
        out->p = &chain;
        return 0;
    }
    void MakeWindowAssociation(HWND, unsigned) {}
};
struct Handle { HANDLE value{}; void reset(HANDLE h = nullptr) { value = h; } };
static unsigned activeViews;
const void* MapViewOfFile(HANDLE h, unsigned, unsigned, unsigned, SIZE_T) { ++activeViews; return h; }
void UnmapViewOfFile(const void*) { assert(activeViews == 1); --activeViews; }
struct Host {
    HWND window = nullptr, surface = nullptr;
    uint32_t (*overlayState)() = nullptr;
    bool dx9Game = false;
    struct Context { void ClearState() { assert(false); } };
    Context* context = nullptr;
    void (*resetHistory)() = nullptr;
    Factory factory{};
    ComPtr<Device> device;
    ComPtr<Swap> swap;
    ComPtr<Texture> shared;
    Handle section;
    const void* view = nullptr;
    dx9wire::Build build{};
    bool built = false, tearing = false;
@RELEASE@
@BUILD@
};
int main() {
    unsigned stages = 0, stale = 0, wrongCalls = 0, badReply = 0;
    constexpr unsigned formats[] = {28, 29, 87, 91, 24, 28};
    constexpr unsigned expected[] = {28, 28, 87, 87, 24, 28};
    assert(Wire(0) == 0);
    for (bool tearing : {false, true}) {
        Host host;
        Device device;
        host.device.p = &device;
        host.factory.allow = tearing;
        auto& chain = host.factory.chain;
        dx9wire::Build req{0, 123, 1280, 720, 28, 5120, Transport::SharedMemory, 1};
        auto rebuild = [&] {
            host.Release(); // Kind::Drop before the game resizes its buffers
            assert(!host.built && !host.shared && !host.section.value && !host.view && !activeViews);
            ++req.generation;
            auto& d = device.tex.desc;
            d.SampleDesc.Count = 1;
            d.Width = req.width;
            d.Height = req.height;
            d.Format = static_cast<DXGI_FORMAT>(req.format);
            return host.Build(req);
        };
        for (unsigned i = 0; i < 12000; ++i) {
            req.transport = (i / 6) % 2 ? Transport::SharedTexture : Transport::SharedMemory;
            req.width = (i / 7) % 2 ? 1920 : 1280;
            req.height = (i / 11) % 2 ? 1080 : 720;
            req.pitch = req.width * 4;
            req.format = Wire(formats[i % 6]);
            assert(req.format == expected[i % 6]);
            const auto& d = chain.desc;
            const bool resize = host.swap && (d.Width != req.width || d.Height != req.height || d.Format != req.format);
            const auto before = chain.attempts;
            assert(rebuild() == Result::Ready && host.built);
            assert(host.factory.creates == 1 && host.build.generation == req.generation);
            assert(host.shared == (req.transport == Transport::SharedTexture));
            assert(activeViews == (req.transport == Transport::SharedMemory));
            assert(d.Flags == (tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0));
            if (d.Width != req.width || d.Height != req.height || d.Format != req.format) ++stale;
            if (chain.attempts != before + resize) ++wrongCalls;
            ++stages;
        }
        req.format = 24;
        const auto attempts = chain.attempts;
        chain.denyRead = true;
        if (rebuild() != Result::Failed || host.built) ++badReply;
        if (chain.attempts != attempts) ++wrongCalls;
        chain.denyRead = false;
        chain.denyResize = true;
        if (rebuild() != Result::Failed || host.built) ++badReply;
        chain.denyResize = false;
        chain.keepFormat = true; // A wrapper returns success but keeps the old target.
        if (rebuild() != Result::Failed || host.built) ++badReply;
        chain.keepFormat = false;
        assert(rebuild() == Result::Ready);
        ++req.window;
        assert(rebuild() == Result::Failed && !host.built);
        host.Release();
        assert(!activeViews && !host.shared);
    }
    std::printf("%u stages, stale descriptors %u, wrong resize counts %u, bad failure replies %u\n",
                stages, stale, wrongCalls, badReply);
    return stale || wrongCalls || badReply;
}
""".replace('@WIRE@', wire).replace('@RELEASE@', release).replace('@BUILD@', build)
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / 'bridge_rebuild'
    subprocess.run(CXX + ['-no-pie', '-Werror', '-x', 'c++', '-', '-o', str(exe)], input=source, text=True, check=True)
    subprocess.run([str(exe)], check=True)
