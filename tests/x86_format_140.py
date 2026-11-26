#!/usr/bin/env python3
"""Run the production x86 wire, host Build/Frame/Run, and DXGI row copy with CPU doubles."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "tools/dx9-x86"


def between(source, start, end):
    start = source.index(start)
    return source[start:source.index(end, start)]


def function(source, start):
    start = source.index(start)
    body = source.index("{", start)
    depth = 1
    for end in range(body + 1, len(source)):
        depth += (source[end] == "{") - (source[end] == "}")
        if depth == 0:
            return source[start:end + 1]
    raise ValueError(start)


HARNESS = r"""
#include <algorithm>
#include <chrono>
#include <framegen/lifecycle/FrameBundle.h>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <optional>
#include <stdexcept>
#include <type_traits>
#include <utility>
#include <vector>

using DWORD = uint32_t;
using UINT = unsigned;
using BYTE = unsigned char;
using BOOL = bool;
using HRESULT = int32_t;
using HANDLE = void*;
using HWND = void*;
using SIZE_T = size_t;
using ULONGLONG = uint64_t;
constexpr BOOL FALSE = false;
constexpr HRESULT S_OK = 0, S_FALSE = 1, E_FAIL = -1;
constexpr HRESULT DXGI_ERROR_DEVICE_REMOVED = -2, DXGI_ERROR_DEVICE_RESET = -3, DXGI_ERROR_DEVICE_HUNG = -4;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING = static_cast<HRESULT>(0x887A000Au);
constexpr DWORD FILE_MAP_READ = 4, INFINITE = UINT32_MAX;
constexpr UINT GA_ROOT = 2, DXGI_MWA_NO_WINDOW_CHANGES = 1, DXGI_MWA_NO_ALT_ENTER = 2;
constexpr UINT DXGI_USAGE_RENDER_TARGET_OUTPUT = 32, DXGI_SCALING_STRETCH = 0;
constexpr UINT DXGI_SWAP_EFFECT_FLIP_DISCARD = 4, DXGI_FEATURE_PRESENT_ALLOW_TEARING = 0;
constexpr UINT DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING = 0x800, DXGI_PRESENT_ALLOW_TEARING = 0x200;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(-1)
#define WINAPI
#define ARRAYSIZE(a) (sizeof(a) / sizeof((a)[0]))
#define IID_PPV_ARGS(p) (p)

bool FAILED(HRESULT hr) { return hr < 0; }
bool SUCCEEDED(HRESULT hr) { return !FAILED(hr); }
bool IsWindow(HWND window) { return window != nullptr; }
HWND GetAncestor(HWND, UINT) { return reinterpret_cast<HWND>(1); }
void CloseHandle(HANDLE) {}
void UnmapViewOfFile(const void*) {}
ULONGLONG GetTickCount64() { return 0; }
using Clock=std::chrono::steady_clock;
double ElapsedMs(Clock::time_point begin){return std::chrono::duration<double,std::milli>(Clock::now()-begin).count();}
unsigned Remaining(uint64_t deadline){return deadline>GetTickCount64()?deadline-GetTickCount64():0;}
void YieldProcessor() {}
void Log(const char*, ...) {}

using Bytes = std::vector<BYTE>;
const void* MapViewOfFile(HANDLE handle, DWORD, DWORD, DWORD, SIZE_T bytes)
{
    auto& section = *static_cast<Bytes*>(handle);
    return bytes <= section.size() ? section.data() : nullptr;
}

enum DXGI_FORMAT : uint32_t
{
    DXGI_FORMAT_UNKNOWN = 0,
    DXGI_FORMAT_R10G10B10A2_UNORM = 24,
    DXGI_FORMAT_R8G8B8A8_UNORM = 28,
    DXGI_FORMAT_R8G8B8A8_UNORM_SRGB = 29,
    DXGI_FORMAT_B8G8R8A8_UNORM = 87,
    DXGI_FORMAT_B8G8R8A8_UNORM_SRGB = 91
};
struct DXGI_SWAP_CHAIN_DESC1
{
    UINT Width = 0, Height = 0;
    DXGI_FORMAT Format = DXGI_FORMAT_UNKNOWN;
    BOOL Stereo = FALSE;
    struct { UINT Count, Quality; } SampleDesc {};
    UINT BufferUsage = 0, BufferCount = 0, Scaling = 0, SwapEffect = 0, AlphaMode = 0, Flags = 0;
};
struct D3D11_TEXTURE2D_DESC { UINT Width, Height; DXGI_FORMAT Format; };

template<class T> struct ComPtr
{
    T* pointer = nullptr;
    explicit operator bool() const { return pointer != nullptr; }
    T* operator->() const { return pointer; }
    T* Get() const { return pointer; }
    T** operator&() { Reset(); return &pointer; }
    void Reset() { pointer = nullptr; }
    template<class U> HRESULT As(U**) const { return E_FAIL; }
};

void check(bool condition, const char* message)
{
    if (!condition)
        throw std::runtime_error(message);
}

struct ID3D11Texture2D
{
    D3D11_TEXTURE2D_DESC desc {};
    Bytes bytes;
    void GetDesc(D3D11_TEXTURE2D_DESC* out) { *out = desc; }
};
struct ID3D11DepthStencilView {};
struct ID3D11Query {};
struct ID3D11Device
{
    ID3D11Texture2D* offered = nullptr;
    HRESULT OpenSharedResource(HANDLE handle, ID3D11Texture2D** out)
    {
        check(reinterpret_cast<intptr_t>(handle) == -19088744, "shared handle lost 32-bit sign extension");
        *out = offered;
        return offered ? S_OK : E_FAIL;
    }
    HRESULT GetDeviceRemovedReason() { return S_OK; }
};
struct ID3D11DeviceContext
{
    unsigned copies = 0, uploads = 0;
    void CopyResource(ID3D11Texture2D* dest, ID3D11Texture2D* src)
    {
        check(dest->desc.Width == src->desc.Width && dest->desc.Height == src->desc.Height &&
              dest->desc.Format == src->desc.Format, "GPU copy has incompatible texture descriptors");
        dest->bytes = src->bytes;
        ++copies;
    }
    void UpdateSubresource(ID3D11Texture2D* dest, UINT, const void*, const void* source, UINT pitch, UINT)
    {
        dest->bytes.clear();
        auto row = static_cast<const BYTE*>(source);
        for (UINT y = 0; y < dest->desc.Height; ++y, row += pitch)
            dest->bytes.insert(dest->bytes.end(), row, row + 4 * dest->desc.Width);
        ++uploads;
    }
    void OMSetRenderTargets(UINT, const void*, ID3D11DepthStencilView*) {}
    void End(ID3D11Query*) {}
    HRESULT GetData(ID3D11Query*, void*, UINT, UINT) { return S_OK; }
};

struct IUnknown {};
struct IDXGISwapChain1 : IUnknown
{
    DXGI_SWAP_CHAIN_DESC1 desc {};
    ID3D11Texture2D back;
    HRESULT descResult = S_OK, resizeResult = S_OK;
    unsigned resizes = 0, presents = 0;
    void Apply(const DXGI_SWAP_CHAIN_DESC1& request)
    {
        desc = request;
        back = { {desc.Width, desc.Height, desc.Format}, {} };
    }
    HRESULT GetDesc1(DXGI_SWAP_CHAIN_DESC1* out)
    {
        if (SUCCEEDED(descResult))
            *out = desc;
        return descResult;
    }
    HRESULT ResizeBuffers(UINT count, UINT width, UINT height, DXGI_FORMAT format, UINT flags)
    {
        ++resizes;
        if (FAILED(resizeResult))
            return resizeResult;
        if (count != 0 || flags != desc.Flags)
            return E_FAIL;
        auto next = desc;
        next.Width = width;
        next.Height = height;
        if (format != DXGI_FORMAT_UNKNOWN)
            next.Format = format;
        Apply(next);
        return S_OK;
    }
    HRESULT GetBuffer(UINT, ID3D11Texture2D** out) { *out = &back; return S_OK; }
    HRESULT Present(UINT, UINT) { ++presents; return S_OK; }
};
struct IDXGIFactory5
{
    HRESULT CheckFeatureSupport(UINT, BOOL*, UINT) { return E_FAIL; }
};
struct IDXGIFactory2
{
    IDXGISwapChain1* swap;
    HRESULT CreateSwapChainForHwnd(ID3D11Device*, HWND, const DXGI_SWAP_CHAIN_DESC1* desc,
                                   void*, void*, IDXGISwapChain1** out)
    {
        swap->Apply(*desc);
        *out = swap;
        return S_OK;
    }
    void MakeWindowAssociation(HWND, UINT) {}
};

#include "wire.inc"
using namespace dx9wire;

struct Pipe
{
    Bytes input;
    size_t offset = 0;
    std::vector<Ack> output;
    void Post(Kind kind, const void* body = nullptr)
    {
        Header header;
        header.kind = kind;
        header.bytes = BodyBytes(kind);
        auto bytes = reinterpret_cast<const BYTE*>(&header);
        input.insert(input.end(), bytes, bytes + sizeof(header));
        if (header.bytes)
        {
            bytes = static_cast<const BYTE*>(body);
            input.insert(input.end(), bytes, bytes + header.bytes);
        }
    }
};
bool Receive(HANDLE h, HANDLE, void* out, uint32_t size, DWORD = IpcTimeoutMs)
{
    auto& pipe = *static_cast<Pipe*>(h);
    if (size > pipe.input.size() - pipe.offset)
        return false;
    std::memcpy(out, pipe.input.data() + pipe.offset, size);
    pipe.offset += size;
    return true;
}
bool Send(HANDLE h, HANDLE, const void* body, uint32_t size)
{
    check(size == sizeof(Ack), "host sent a non-Ack response");
    static_cast<Pipe*>(h)->output.push_back(*static_cast<const Ack*>(body));
    return true;
}

struct Host
{
#include "host-fields.inc"
    bool depthBound = false;
    uint64_t depthFrames = 0;
    ComPtr<ID3D11Texture2D> depthTexture, depthShared;
    ComPtr<ID3D11DepthStencilView> depthView;
    void* depthPacked = nullptr;
    void ReleaseDepth() {}
    void DecodeDepth() {}
    bool Hello(const dx9wire::Hello&) { return true; }
    Result TakeDepth(const dx9wire::Depth&) { return Result::Failed; }
#include "host-methods.inc"
};

#include "proxy-wire.inc"
struct Stage
{
    void* view;
    UINT width, height;
#include "proxy-store.inc"
};

struct Fixture
{
    Bytes memory = Bytes(64);
    Pipe pipe;
    IDXGISwapChain1 swap;
    IDXGIFactory2 factory { &swap };
    ID3D11Texture2D texture;
    ID3D11Device device { &texture };
    ID3D11DeviceContext context;
    Host host;
    Fixture()
    {
        host.pipe.reset(&pipe);
        host.window = reinterpret_cast<HWND>(1);
        host.factory.pointer = &factory;
        host.device.pointer = &device;
        host.context.pointer = &context;
    }
    dx9wire::Build Request(uint64_t generation, DXGI_FORMAT format, UINT width = 2, UINT height = 2) const
    {
        return { generation, reinterpret_cast<uintptr_t>(&memory), width, height,
                 static_cast<uint32_t>(format), width * 4, Transport::SharedMemory, 2 };
    }
    void Start(uint64_t generation = 7)
    {
        check(host.Build(Request(generation, DXGI_FORMAT_B8G8R8A8_UNORM)) == Result::Ready, "initial Build");
        swap.desc.Flags = DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }
};

using Test = void(*)();
int main()
{
    const std::pair<const char*, Test> cases[] {
        {"HELLO and lifecycle session require both actual core exports", [] {
            for(unsigned mask=0;mask!=4;++mask)
            {
                Fixture f;
                if(mask&1) f.host.beginFrame=+[](const FrameLifecycle::FrameIdentity*,UINT)->BOOL {return true;};
                if(mask&2) f.host.endFrame=+[] {};
                dx9wire::Hello hello;
                const Session session{81};
                f.pipe.Post(Kind::Hello,&hello);
                f.pipe.Post(Kind::LifecycleSession,&session);
                f.pipe.Post(Kind::Quit);
                const int code=f.host.Run();
                check(!f.pipe.output.empty(),"missing HELLO reply");
                check(bool(f.pipe.output[0].reserved&HostLifecycleFrame)==(mask==3),"wrong capability mask");
                check((code==0)==(mask==3) && bool(f.host.session)==(mask==3),"unsupported scope accepted");
            }
        }},
        {"same extent, format and generation skips resize", [] {
            Fixture f;
            f.Start();
            f.host.Release();
            check(f.host.Build(f.Request(7, DXGI_FORMAT_B8G8R8A8_UNORM)) == Result::Ready, "equivalent Build");
            check(f.swap.resizes == 0, "equivalent Build resized");
        }},
        {"same-size BGRA to RGBA", [] {
            Fixture f;
            f.Start();
            check(f.host.Build(f.Request(7, DXGI_FORMAT_R8G8B8A8_UNORM)) == Result::Ready, "RGBA Build");
            check(f.swap.resizes == 1 && f.swap.desc.Format == DXGI_FORMAT_R8G8B8A8_UNORM,
                  "same-size format change left the host in BGRA");
        }},
        {"new extent with the same format and generation", [] {
            Fixture f;
            f.Start();
            check(f.host.Build(f.Request(7, DXGI_FORMAT_B8G8R8A8_UNORM, 4, 3)) == Result::Ready, "extent Build");
            check(f.swap.resizes == 1 && f.swap.desc.Width == 4 && f.swap.desc.Height == 3,
                  "extent-only change did not resize");
        }},
        {"new extent and RGB10", [] {
            Fixture f;
            f.Start();
            check(f.host.Build(f.Request(8, DXGI_FORMAT_R10G10B10A2_UNORM, 4, 3)) == Result::Ready, "RGB10 Build");
            check(f.swap.resizes == 1 && f.swap.desc.Width == 4 && f.swap.desc.Height == 3 &&
                  f.swap.desc.Format == DXGI_FORMAT_R10G10B10A2_UNORM, "resize did not adopt extent and RGB10");
        }},
        {"GetDesc1 failure rejects Build before resize", [] {
            Fixture f;
            f.Start();
            f.swap.descResult = E_FAIL;
            check(f.host.Build(f.Request(8, DXGI_FORMAT_B8G8R8A8_UNORM)) == Result::Failed && !f.host.built &&
                  f.swap.resizes == 0, "failed GetDesc1 admitted stage or entered ResizeBuffers");
        }},
        {"ResizeBuffers failure rejects Build", [] {
            Fixture f;
            f.Start();
            f.swap.resizeResult = E_FAIL;
            check(f.host.Build(f.Request(8, DXGI_FORMAT_R8G8B8A8_UNORM, 4, 3)) == Result::Failed &&
                  !f.host.built && f.swap.resizes == 1, "failed resize admitted stage");
        }},
        {"Drop and same-shape producer generation cross the resize boundary", [] {
            Fixture f;
            f.Start();
            const auto request = f.Request(8, DXGI_FORMAT_B8G8R8A8_UNORM);
            dx9wire::Frame frame;
            frame.generation = 8;
            f.pipe.Post(Kind::Drop);
            f.pipe.Post(Kind::Build, &request);
            f.pipe.Post(Kind::Frame, &frame);
            f.pipe.Post(Kind::Quit);
            check(f.host.Run() == 0 && f.pipe.output.size() == 4, "generation transition did not run");
            const auto& ack = f.pipe.output;
            check(ack[0].generation == 7 && ack[1].result == Result::Ready && ack[1].generation == 8 &&
                  ack[2].result == Result::Presented && ack[2].generation == 8, "generation-matched Acks");
            check(f.swap.resizes == 1 && f.swap.presents == 1, "new generation did not resize once before Present");
        }},
        {"failed generation is acknowledged and remains unaccepted for retry", [] {
            Fixture f;
            f.Start();
            auto request = f.Request(8, DXGI_FORMAT_B8G8R8A8_UNORM);
            dx9wire::Frame frame;
            frame.generation = 8;
            f.swap.resizeResult = E_FAIL;
            f.pipe.Post(Kind::Drop);
            f.pipe.Post(Kind::Build, &request);
            f.pipe.Post(Kind::Frame, &frame);
            f.pipe.Post(Kind::Quit);
            check(f.host.Run() == 0 && f.pipe.output.size() == 4, "failed transition did not run");
            const auto& ack = f.pipe.output;
            check(ack[1].result == Result::Failed && ack[1].generation == 8 &&
                  ack[2].result == Result::Failed && ack[2].generation == 8 && f.swap.presents == 0,
                  "failed generation Ack or frame admission is incorrect");
            f.swap.resizeResult = S_OK;
            check(f.host.Build(request) == Result::Ready && f.swap.resizes == 2, "retry skipped generation resize");
        }},
        {"shared-memory layout and GPU copy follow the negotiated formats", [] {
            Fixture memory, gpu;
            const struct {
                DXGI_FORMAT source, negotiated;
                std::array<BYTE, 4> texel;
            } formats[] {
                {DXGI_FORMAT_B8G8R8A8_UNORM_SRGB, DXGI_FORMAT_B8G8R8A8_UNORM, {0xa0, 0x30, 0x10, 0xff}},
                {DXGI_FORMAT_R8G8B8A8_UNORM_SRGB, DXGI_FORMAT_R8G8B8A8_UNORM, {0x10, 0x30, 0xa0, 0xff}},
                {DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM, {0x55, 0xa9, 0xba, 0xba}}
            };
            uint64_t generation = 0;
            for (const auto& format : formats)
            {
                ++generation;
                const auto negotiated = static_cast<DXGI_FORMAT>(Wire(format.source));
                check(negotiated == format.negotiated, "proxy negotiated the wrong wire format");
                // In BGRA/RGBA the fixture encodes R=0x10, G=0x30, B=0xa0, A=0xff.
                // The RGB10 texel packs R=341, G=682, B=939, A=2 from low to high bits.
                const auto& p = format.texel;
                const Bytes staging {p[0], p[1], p[2], p[3], 1, 2, 3, 4, 0xee, 0xee, 0xee, 0xee,
                                     5, 6, 7, 8, p[0], p[1], p[2], p[3], 0xee, 0xee, 0xee, 0xee};
                const Bytes expected {p[0], p[1], p[2], p[3], 1, 2, 3, 4, 5, 6, 7, 8, p[0], p[1], p[2], p[3]};
                Stage {memory.memory.data(), 2, 2}.Store(staging.data(), 12);
                check(memory.host.Build(memory.Request(generation, negotiated)) == Result::Ready, "memory Build");
                dx9wire::Frame frame;
                frame.generation = generation;
                check(memory.host.Frame(frame) && memory.pipe.output.back().result == Result::Presented &&
                      memory.swap.back.desc.Format == format.negotiated && memory.swap.back.bytes == expected,
                      "host upload changed byte order, retained row padding or used the wrong format");

                auto request = gpu.Request(generation, negotiated);
                request.transport = Transport::SharedTexture;
                request.handle = 0xfedcba98;
                gpu.texture = {{2, 2, format.negotiated}, expected};
                check(gpu.host.Build(request) == Result::Ready, "GPU Build");
                check(gpu.host.Frame(frame) && gpu.pipe.output.back().result == Result::Presented &&
                      gpu.swap.back.bytes == expected, "GPU copy did not deliver the negotiated texels");
            }
            check(memory.context.uploads == 3 && gpu.context.copies == 3, "wrong transport was used");
            auto mismatched = gpu.Request(4, DXGI_FORMAT_B8G8R8A8_UNORM);
            mismatched.transport = Transport::SharedTexture;
            mismatched.handle = 0xfedcba98;
            check(gpu.host.Build(mismatched) == Result::Failed && !gpu.host.built && gpu.swap.resizes == 2,
                  "host resized for a shared texture with the wrong format");
        }}
    };

    unsigned failures = 0;
    for (const auto& [name, run] : cases)
    {
        try
        {
            run();
            std::printf("PASS %s\n", name);
        }
        catch (const std::exception& error)
        {
            std::fprintf(stderr, "FAIL %s: %s\n", name, error.what());
            ++failures;
        }
    }
    return failures ? 1 : 0;
}
"""


def main():
    host = (BRIDGE / "host.cpp").read_text()
    wire = (BRIDGE / "dx9_wire.h").read_text()
    proxy = (BRIDGE / "proxy_dxgi.cpp").read_text()
    fragments = {
        "harness.cpp": HARNESS,
        "wire.inc": between(wire, "namespace dx9wire", "inline uint64_t Deadline(") + "}\n",
        "host-fields.inc": between(host, "    Handle pipe, game;", "    // The game's scene depth"),
        "host-methods.inc": "\n".join(function(host, start) for start in (
            "    void Release()", "    bool Reply(", "    Result Build(",
            "    bool Frame(", "    int Run()",
        )),
        "proxy-wire.inc": function(proxy, "uint32_t Wire("),
        "proxy-store.inc": function(proxy, "        void Store("),
    }
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        for name, source in fragments.items():
            (temp / name).write_text(source)
        exe = temp / "x86-format"
        subprocess.run([
            os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-g", "-fshort-wchar",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-no-pie",
            "-I"+str(ROOT/"OptiScaler"), str(temp / "harness.cpp"), "-o", str(exe),
        ], check=True)
        return subprocess.run([exe], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
