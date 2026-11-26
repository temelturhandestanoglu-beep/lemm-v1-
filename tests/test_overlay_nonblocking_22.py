#!/usr/bin/env python3
"""Run the production DXGI menu entry point with CPU-only COM/render boundaries."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


FIXTURE = r'''
#include <atomic>
#include <cstdlib>
#include <filesystem>
#include <future>
#include <iostream>
#include <mutex>
#include <string>
#include <string_view>
#include <thread>

// Motion diagnostics are disabled in this menu-lock admission fixture.
namespace native::motion_debug {inline int Selected(){return -1;}}

using UINT = unsigned;
using HRESULT = int;
using HWND = unsigned;
constexpr UINT DXGI_PRESENT_TEST = 0x1;
constexpr UINT DXGI_PRESENT_DO_NOT_WAIT = 0x8;
constexpr UINT DXGI_PRESENT_ALLOW_TEARING = 0x200;
constexpr HRESULT S_OK = 0;
#define SUCCEEDED(result) ((result) >= 0)
#define FAILED(result) ((result) < 0)
#define IID_PPV_ARGS(argument) argument
#define SAFE_RELEASE(object) do { if (object) (object)->Release(); } while (false)
#define LOG_DEBUG(...) ((void) 0)

void Check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << message << '\n';
        std::exit(1);
    }
}

std::string trace;
void Record(std::string_view event) {
    if (!trace.empty()) trace += ' ';
    trace += event;
}

// Signal before a real blocking lock attempt, or when the call completes.
// The fixture can hold the mutex through that signal without a timing threshold.
struct ObservedOverlayMutex {
    std::recursive_mutex mutex;
    std::promise<bool> firstMilestone;
    bool reported = false;

    void Report(bool blocked) {
        if (reported) return;
        reported = true;
        firstMilestone.set_value(blocked);
    }
    void lock() {
        Record("menu-lock");
        if (mutex.try_lock()) return;
        Report(true);
        mutex.lock();
    }
    void unlock() { mutex.unlock(); }
} _overlayMutex;

struct IUnknown {
    virtual ~IUnknown() = default;
    template<class Interface> HRESULT QueryInterface(Interface** output) {
        *output = dynamic_cast<Interface*>(this);
        return *output ? S_OK : -1;
    }
    void AddRef() {}
    void Release() {}
};
struct IDXGISwapChain : IUnknown {} swapchain;
struct ID3D10Device : IUnknown {} device10;
struct ID3D11Device : IUnknown {} device11;
struct ID3D11Texture2D : IUnknown {} dx10Frame;
struct ID3D12Resource : IUnknown {} depth;
struct ID3D12Device : IUnknown {} device12;
struct ID3D12CommandQueue : IUnknown {
    HRESULT GetDevice(ID3D12Device** output) { *output = &device12; return S_OK; }
} queue;
struct DXGI_PRESENT_PARAMETERS {};
IUnknown nativeOwner;

namespace Microsoft::WRL {
template<class Interface> struct ComPtr {
    Interface* pointer = nullptr;
    Interface** operator&() { return &pointer; }
    Interface* Get() const { return pointer; }
};
}

enum class SwapchainInteropApi { None, Dx9wDx12, Dx11wDx12 };
enum class FGOutput { None, XeFG };
struct FG {
    bool IsActive() const { return false; }
    bool IsPaused() const { return false; }
};
struct State {
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::None;
    IDXGISwapChain* currentFGSwapchain = nullptr;
    FG* currentFG = nullptr;
    void* currentFeature = nullptr;
    FGOutput activeFgOutput = FGOutput::None;
    bool menuOverlayIsVulkan = false;
    bool isShuttingDown = false;
    static State& Instance() { static State state; return state; }
};
template<class T> struct Setting {
    T value;
    T value_or_default() const { return value; }
};
struct Config {
    Setting<bool> OverlayMenu{true}, DlssNrEnabled{true};
    Setting<int> AmdNrScale{1};
    static Config* Instance() { static Config config; return &config; }
};

bool IsIconic(HWND) { return false; }
namespace Util {
double MillisecondsNow() { return 10.0; }
std::filesystem::path DllPath() { return "OptiScaler.dll"; }
}
namespace FGHooks { bool IsDx12InteropPresentSC(IDXGISwapChain*) { return false; } }
namespace DlssNr {
namespace Backend {
bool PresentRuntimeSupported() { return true; }
// This fixture has no retained provider owner; demand follows its configured NR switch.
bool PresentWorkRequested() { return Config::Instance()->DlssNrEnabled.value_or_default(); }
}
namespace AmdBridge {
struct Settings { int spinDraw = 0; };
Settings SettingsFromConfig(const Config&, int) { return {}; }
}
namespace LegacyFrame {
enum class FrameUse { WithoutFG };
IDXGISwapChain* SwapchainSource(IDXGISwapChain* input) { return input; }
}
}

ID3D11Texture2D* _dx10Target = nullptr;
std::atomic<double> _fgLastOutputMs{0};
std::atomic<unsigned> _fgOutputPresents{0};
double _fgLongestGapMs = 0;
namespace AmdPresentExperimental {
bool IsTarget() { return true; }
void Bypass(IDXGISwapChain* source) {
    Check(source == &swapchain, "bypass changed the source");
    Record("source-bypass");
}
ID3D11Texture2D* Begin10(IDXGISwapChain* source, ID3D10Device* device, ID3D11Device** result) {
    Check(source == &swapchain && device == &device10, "incorrect D3D10 source");
    Record("begin10");
    *result = &device11;
    return &dx10Frame;
}
void End10() {
    Check(_dx10Target == nullptr, "D3D10 recursion target still set at End10");
    Record("end10");
}
void RenderTexture11(ID3D11Texture2D* frame, ID3D11Device* device, const std::filesystem::path&,
                     DlssNr::AmdBridge::Settings, bool, IDXGISwapChain* source) {
    Check(frame == &dx10Frame && device == &device11 && source == &swapchain, "incorrect D3D10 NR input");
    Record("nr10");
}
void Render(IDXGISwapChain* source, ID3D12CommandQueue* commandQueue, const std::filesystem::path&,
            DlssNr::AmdBridge::Settings, void*, bool, bool, DlssNr::LegacyFrame::FrameUse, ID3D12Resource* sceneDepth) {
    Check(source == &swapchain && commandQueue == &queue && sceneDepth == &depth, "incorrect D3D12 NR input");
    Record("nr12");
}
void Render11(IDXGISwapChain* source, ID3D11Device* device, const std::filesystem::path&,
              DlssNr::AmdBridge::Settings) {
    Check(source == &swapchain && device == &device11, "incorrect D3D11 NR input");
    Record("nr11");
}
}
namespace Screenshot {
ID3D11Texture2D* expectedTexture = nullptr;
IUnknown* expectedDevice = nullptr;
void Dxgi(IDXGISwapChain* source, IUnknown* device, ID3D11Texture2D* texture) {
    Check(source == &swapchain && device == expectedDevice && texture == expectedTexture,
          "screenshot input changed");
    Record("source-screenshot");
}
void DxgiMenu(IDXGISwapChain*, IUnknown*, ID3D11Texture2D*) { Record("menu-screenshot"); }
}

namespace overlay_diag {
struct Exit {
    const char* stage;
    Exit(const char* initialStage, IDXGISwapChain*) : stage(initialStage) { Record("menu-diagnostics"); }
};
}
namespace MenuOverlayBase {
bool IsVisible() { return true; }
void Present() { Record("base-menu"); }
HWND Handle() { return 1; }
bool IsInited() { return true; }
void Shutdown() {}
void Init(HWND, bool) {}
void Dx11Ready() {}
void Dx12Ready() {}
}
namespace ImGui {
struct IO { void* BackendRendererUserData = nullptr; };
void* GetCurrentContext() { return nullptr; }
IO GetIO() { return {}; }
}
void ImGui_ImplDX11_Shutdown(bool) {}
bool _heldForResize = false;
bool _dx11Device = false;
bool _dx12Device = false;
bool _isInited = true;
ID3D11Device* g_pd3dDevice = &device11;
ID3D12Device* g_pd3dDeviceParam = &device12;
ID3D12CommandQueue* g_pd3dCommandQueue = &queue;
IUnknown* currentSCCommandQueue = &queue;
struct Generation { IUnknown* source; } generation{&nativeOwner};
Generation* g_menuGeneration = &generation;
bool FinishDeferredMenuCleanup() { Record("menu-cleanup"); return true; }
bool CheckForRealObject(const char*, IUnknown*, IUnknown**) { return false; }
HRESULT PrepareMenuRendererChange(ID3D12CommandQueue*, ID3D12Device*, HWND, IUnknown* source) {
    Check(source == &nativeOwner, "incorrect menu generation owner");
    Record("menu-renderer-change");
    return S_OK;
}
void CleanupRenderTargetDx11(bool) {}
HRESULT CleanupRenderTargetDx12(bool) { return S_OK; }
HRESULT BindMenuGeneration(IUnknown*) { return S_OK; }
void CreateRenderTargetDx11(IDXGISwapChain*) {}
struct ScopedSkipHeapCapture { ~ScopedSkipHeapCapture() {} };
void RenderImGui_DX11(IDXGISwapChain*) { Record("render-menu11"); }
void RenderImGui_DX12(IDXGISwapChain*) { Record("render-menu12"); }

namespace MenuOverlayDx {
void Present(IDXGISwapChain*, UINT, UINT, const DXGI_PRESENT_PARAMETERS*, IUnknown*,
             HWND, bool, IUnknown*, ID3D12Resource* sceneDepth = nullptr);
}
// @PRESENT@

int main(int argc, char** argv) {
    Check(argc == 3, "fixture requires a route and mode");
    const std::string_view route = argv[1];
    const std::string_view mode = argv[2];
    const bool nonblocking = mode.starts_with("nonblocking");
    const bool held = mode != "nonblocking-free";
    const bool probe = mode == "nonblocking-probe";
    UINT flags = nonblocking ? DXGI_PRESENT_DO_NOT_WAIT : 0;
    if (mode == "nonblocking-contended" || mode == "blocking-tearing") flags |= DXGI_PRESENT_ALLOW_TEARING;
    if (probe) flags |= DXGI_PRESENT_TEST;

    IUnknown* device = &queue;
    std::string expectedPrefix;
    std::string expectedSuffix;
    if (route == "d3d10") {
        device = &device10;
        Screenshot::expectedTexture = &dx10Frame;
        Screenshot::expectedDevice = &device11;
        expectedPrefix = "begin10 nr10 source-screenshot";
        expectedSuffix = " end10";
    } else if (route == "d3d11") {
        device = &device11;
        expectedPrefix = "nr11 source-screenshot";
    } else if (route == "bypass") {
        Config::Instance()->DlssNrEnabled.value = false;
        expectedPrefix = "source-bypass source-screenshot";
    } else if (route == "bridge-owned") {
        State::Instance().swapchainInteropApi = SwapchainInteropApi::Dx11wDx12;
        expectedPrefix = "source-screenshot";
    } else if (route == "fg-output") {
        State::Instance().currentFGSwapchain = &swapchain;
        expectedPrefix = "source-screenshot";
    } else {
        Check(route == "d3d12" || route == "menu-off", "unknown route");
        Config::Instance()->OverlayMenu.value = route != "menu-off";
        expectedPrefix = "nr12 source-screenshot";
    }
    if (!Screenshot::expectedDevice) Screenshot::expectedDevice = device;
    if (probe) expectedPrefix.clear();

    auto milestone = _overlayMutex.firstMilestone.get_future();
    if (held) _overlayMutex.mutex.lock();
    std::thread caller([&] {
        MenuOverlayDx::Present(&swapchain, 0, flags, nullptr, device, 1, false, &nativeOwner, &depth);
        _overlayMutex.Report(false);
    });
    const bool blocked = milestone.get();
    if (held) _overlayMutex.mutex.unlock();
    caller.join();

    std::cout << "route=" << route << " flags=" << flags << " blocked_on_overlay_mutex=" << blocked
              << " stages=[" << trace << "]\n";
    Check(blocked == (!nonblocking && route != "menu-off"), "unexpected optional overlay mutex wait");
    if (!nonblocking && route == "menu-off") {
        expectedPrefix += " menu-diagnostics base-menu";
    } else if (!nonblocking) {
        expectedPrefix += " menu-diagnostics menu-lock menu-cleanup menu-renderer-change";
        expectedPrefix += (device == &queue) ? " render-menu12 menu-screenshot" : " render-menu11 menu-screenshot";
    }
    Check(trace == expectedPrefix + expectedSuffix, "unexpected source or menu stage order");
    Check(_fgOutputPresents == (route == "fg-output" ? 1 : 0), "FG output accounting changed");
}
'''

CASES = (
    ("d3d12", "nonblocking-contended"),
    ("d3d12", "nonblocking-free"),
    ("d3d12", "nonblocking-probe"),
    ("d3d12", "blocking"),
    ("d3d12", "blocking-tearing"),
    ("d3d11", "nonblocking-contended"),
    ("d3d10", "nonblocking-contended"),
    ("d3d10", "blocking"),
    ("menu-off", "nonblocking-contended"),
    ("menu-off", "blocking"),
    ("bypass", "nonblocking-contended"),
    ("bridge-owned", "nonblocking-contended"),
    ("fg-output", "nonblocking-contended"),
)


def present_body(source):
    start = source.index("void MenuOverlayDx::Present(")
    following = source.index("void MenuOverlayDx::FinalImageFrameGen(", start)
    return source[start:following].rstrip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = (args.repo / "OptiScaler/menu/menu_overlay_dx.cpp").read_bytes()
    present = present_body(production.decode())
    unit = out / "overlay_nonblocking.cpp"
    unit.write_text(FIXTURE.replace("// @PRESENT@", present))
    binary = out / "overlay_nonblocking"
    command = ["c++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-pthread",
               "-fsanitize=undefined", "-fno-sanitize-recover=all", str(unit), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True, timeout=60)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    rows = []
    if build.returncode:
        print(build.stderr)
    else:
        for route, mode in CASES:
            run = subprocess.run([str(binary), route, mode], capture_output=True, text=True, timeout=10)
            output = run.stdout + run.stderr
            rows.append(dict(route=route, mode=mode, exit_code=run.returncode, output=output))
            (out / f"{route}-{mode}.log").write_text(output)
            print(route, mode, run.returncode, output.strip(), flush=True)

    report = dict(command=command, compile_exit_code=build.returncode, cases=rows,
                  production_sha256=hashlib.sha256(production).hexdigest(),
                  extracted_sha256=hashlib.sha256(present.encode()).hexdigest(),
                  scope="Complete production MenuOverlayDx::Present with controlled graphics boundaries and a real contended CPU mutex",
                  windows_executed=False, gpu_executed=False)
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(build.returncode != 0 or any(row["exit_code"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
