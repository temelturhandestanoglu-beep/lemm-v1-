#!/usr/bin/env python3
"""Read-only SDK/source audit and idealized sample-age model. No GPU or latency measurement."""
import argparse
import os
import re
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PIN = "8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0"
API = set("""
GetVersion GetProperties TagFrameConstants SetEnabled SetPresentId GetLastPresentStatus
SetLoggingCallback Destroy SetLatencyReduction SetSceneChangeThreshold GetPipelineBuildStatus
SetNumInterpolatedFrames SetUiCompositionState D3D12CreateContext D3D12BuildPipelines
D3D12GetProperties D3D12InitFromSwapChain D3D12InitFromSwapChainDesc D3D12GetSwapChainPtr
D3D12TagFrameResource D3D12SetDescriptorHeap D3D12UpdateExternalHeapOnResize
D3D12GetInitializationParameters EnableDebugFeature
""".split())


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def source(path):
    # Exclude commented-out overrides and examples, notably FSRFG_Dx12.h.
    code = path.read_text(encoding="utf-8-sig")
    return re.sub(r"\s+", "", re.sub(r"/\*.*?\*/|//[^\n]*", "", code, flags=re.S))


def sdk_check(sdk):
    if (ROOT / ".git").exists():
        tree = subprocess.check_output(["git", "ls-tree", "HEAD", "external/xess"], cwd=ROOT, text=True)
        check(tree.split() == ["160000", "commit", PIN, "external/xess"], "review changed XeSS SDK pin")
        print("XeSS gitlink:", PIN)
    else:
        print("No Git metadata: SDK pin not checked")
    headers = (sdk or ROOT / "external/xess") / "inc/xess_fg"
    if sdk is None and not headers.exists():
        print("SDK headers absent: checking the local proxy only (use --sdk-root for header checks)")
        return
    code = "".join(source(headers / f"xefg_swapchain{s}.h") for s in ("", "_d3d12", "_debug"))
    exports = set(re.findall(r"XEFG_SWAPCHAIN_APIxefg_swapchain_result_txefgSwapChain(\w+)\(", code))
    check(exports == API, f"unreviewed XeFG API change: {exports ^ API}")
    callbacks = re.findall(r"\(\*(\w+)\)\(", code)
    check(callbacks == ["xefg_swapchain_app_log_callback_t"], f"review SDK callbacks: {callbacks}")
    print(f"Intel headers: {len(exports)} functions, logging callback only")


def check_product():
    def read(name):
        return source(ROOT / "OptiScaler" / name)

    proxy = read("proxies/XeFG_Proxy.h")
    imports = set(re.findall(r"decltype\(&xefgSwapChain(\w+)\)", proxy))
    check(imports == API, f"review XeFG proxy API change: {imports ^ API}")
    hooks = read("hooks/FG_Hooks.cpp")
    choice = (r"elseif\(State::Instance\(\).activeFgOutput==FGOutput::(\w+)\)"
              r"\{State::Instance\(\).currentFG=new(\w+)_Dx12\(\);\}")
    branches = re.findall(choice, hooks)
    for name in ("XeFG", "Reprojection"):
        check(branches.count((name, name)) == 2, f"review DX12 output selection for {name}")
    check("virtualboolHasReprojection(){returnfalse;}" in read("framegen/IFGFeature.h"), "default gate")
    for path in ("IFGFeature_Dx12.h", "xefg/XeFG_Dx12.h", "ffx/FSRFG_Dx12.h"):
        check("HasReprojection(" not in read("framegen/" + path), f"review reprojection in {path}")
    check("HasReprojection()overridefinal{returntrue;}" in read("framegen/reprojection/Reprojection_Dx12.h"),
          "standalone DX12 reprojection gate")
    xe = read("framegen/xefg/XeFG_Dx12.cpp")
    check(xe.count("XeFGProxy::SetPresentId()(_swapChainContext,frameId)") == 1 and
          "XeFGProxy::TagFrameConstants()(_swapChainContext,frameId,&constData)" in xe and
          "XeFGProxy::SetLatencyReduction()(_swapChainContext,xellContext)" in xe, "XeFG/XeLL input contract")
    for path in ("dlssnr/amd/FgChildPresenter.h", "dlssnr/amd/VulkanPresentExperimental.cpp"):
        code = read(path)
        pos = code.index("XeFGProxy::SetPresentId()(context,id)")
        check(code.index("swap->Present(", pos) < code.index("XeFGProxy::GetLastPresentStatus()(context,", pos),
              f"{path}: review presenter status ordering")
        xe += code
    check(not re.search(r"Reproject|presentCallback|[Ff]rame[Ww]arp", xe), "review new XeFG output path")
    fsr = read("framegen/ffx/FSRFG_Dx12.cpp")
    check("_reprojectionActive=config->FGReprojectionEnabled.value_or_default()&&HasReprojection();" in fsr and
          "if(_reprojectionActive){fgConfig.presentCallbackUserContext=this;fgConfig.presentCallback=" in fsr,
          "review FSR-FG presentation gate")
    check("bool_frameWarp=false;" in read("shaders/reproject/Reproject.h"), "Frame Warp must default off")
    dx = read("shaders/reproject/Reproject_Dx12.cpp")
    init = dx.index("cmdList->CopyResource(currentBuffer,realPresent);")
    bypass = dx.index("if(_frameWarp&&_bypass)", init)
    check(dx.index("returnfalse;", bypass) < dx.index("cmdList->SetPipelineState(_latchPipeline);", init),
          "bypassed frame must not reach the warp")
    wrapper = dx[dx.index("boolReproject_Dx12::Dispatch(IDXGISwapChain3*"):]
    check("if(result){autocurrentBuffer=GetCurrentBuffer();" in wrapper and
          wrapper.count("cmdList->CopyResource(present,currentBuffer);") == 1,
          "review standalone swap chain write guard")
    print("Product: XeFG and reprojection separate, FSR-FG reprojection callback disabled", flush=True)


def check_gate():
    """Compile the actual constructor and dispatch guards, with mock descriptors and environment."""
    opti = ROOT / "OptiScaler"
    state = (opti / "State.h").read_text(encoding="utf-8-sig")
    code = (opti / "shaders/reproject/Reproject_Dx12.cpp").read_text(encoding="utf-8-sig")
    start = code.index("wchar_t flag[2]")
    ctor = code[start:code.index("if (_frameWarp)", start)]
    start = code.index("if (!_init", code.index("bool Reproject_Dx12::Dispatch(ID3D12GraphicsCommandList"))
    dispatch = code[start:code.index("ScopedGpuTime_Dx12", start)]
    test = r"""
#include <cassert>
#include <cstdint>
#include <cwchar>
#include <cstdio>
#include <initializer_list>
@ENUMS@
struct State {
    FGInput activeFgInput;
    FGOutput activeFgOutput;
    static State& Instance() { static State s; return s; }
};
const wchar_t* env;
unsigned GetEnvironmentVariableW(const wchar_t* key, wchar_t* out, unsigned size) {
    assert(!std::wcscmp(key, L"LEMMY_FRAME_WARP"));
    if (!env) return 0;
    auto n = std::wcslen(env);
    if (n >= size) return n + 1;
    std::wcscpy(out, env);
    return n;
}
bool requested() {
    bool _frameWarp = false;
    @CTOR@
    return _frameWarp;
}
enum { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_R16G16B16A16_FLOAT, DXGI_FORMAT_R10G10B10A2_UNORM };
struct Texture {
    unsigned Width = 3840, Height = 2160, DepthOrArraySize = 1, Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    struct { unsigned Count = 1; } SampleDesc;
    Texture GetDesc() const { return *this; }
};
bool CompareResourceFormats(unsigned a, unsigned b) { return a == b; }
bool allowed(bool fakePresent, bool velocity) {
    // The standalone shader is already initialized. The user can change output at run time.
    bool _init = true, _device = true, cmdList = true, _frameWarp = true, _bypass = false;
    Texture color, sceneTexture, zTexture;
    auto realPresent = &color, hudless = &sceneTexture, depth = &zTexture;
    struct { unsigned ScreenWidth=3840, ScreenHeight=2160, DepthWidth=3840, DepthHeight=2160; } params;
    @DISPATCH@
    return true;
}
int main() {
    const wchar_t* values[] = {nullptr, L"", L"0", L"1", L"10", L"01", L"1 ", L"true"};
    unsigned setups = 0, calls = 0;
    for (auto in : {@INPUTS@}) for (auto out : {@OUTPUTS@}) {
        State::Instance() = {in, out};
        bool correct = in == FGInput::DLSSG && out == FGOutput::Reprojection;
        for (auto value : values) {
            env = value;
            assert(requested() == (correct && value && !std::wcscmp(value, L"1")));
            ++setups;
        }
        for (bool fake : {false, true}) for (bool velocity : {false, true}) {
            assert(allowed(fake, velocity) == (correct && !fake && velocity));
            ++calls;
        }
    }
    std::printf("DX12 guards: %u initializations, %u dispatch decisions checked\n", setups, calls);
}
"""
    enums = []
    for kind, tag in (("FGInput", "@INPUTS@"), ("FGOutput", "@OUTPUTS@")):
        start = state.index("enum class " + kind + " ")
        enum = state[start:state.index("};", start) + 2]
        enums.append(enum)
        names = re.findall(r"^\s*(\w+)\s*,?\s*$", re.sub(r"//[^\n]*", "", enum), re.M)
        check("XeFG" in names and "DLSSG" in names, f"missing {kind} cases")
        test = test.replace(tag, ", ".join(kind + "::" + name for name in names))
    test = test.replace("@ENUMS@", "\n".join(enums)).replace("@CTOR@", ctor).replace("@DISPATCH@", dispatch)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "gate"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-x", "c++", "-", "-o", exe],
                       input=test, text=True, check=True)
        subprocess.run([exe], check=True)


def timing(hz):
    """Compare a shared sample with one sample per output at perfectly even spacing."""
    check(hz > 0, "refresh rate must be positive")
    step = Fraction(1000, hz)
    print(f"{hz} Hz | multiplier | rendered FPS | mean / last extra sample age (ms)")
    for n in range(2, 7):
        slots = [i * step for i in range(n)]
        ages = [t - slots[0] for t in slots]
        mean = sum(ages) / n
        check(ages[-1] == (n - 1) * step == 2 * mean, "sample reuse interval")
        check(slots[-1] + step == Fraction(1000 * n, hz), "render interval")
        # A single skipped interpolation batch breaks a fixed modulo-N counter.
        batches = [n, 1, n]
        actual = [slot for count in batches for slot in range(count)]
        guessed = [i % n for i in range(len(actual))]
        check(actual[:n] == guessed[:n] and all(a != b for a, b in zip(actual[-n:], guessed[-n:])),
              "all slots after an original-only batch must expose the bad modulo-N assumption")
        print(f"{n}x  {hz/n:6.1f} FPS  {float(mean):5.2f} / {float(ages[-1]):5.2f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, help="XeSS checkout containing inc/xess_fg")
    parser.add_argument("--hz", type=int, default=144)
    args = parser.parse_args()
    sdk_check(args.sdk_root)
    check_product()
    check_gate()
    timing(args.hz)
