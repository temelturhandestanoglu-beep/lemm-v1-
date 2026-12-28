"""Exercise both XeFG initialization sites and the production threshold setter without loading a DLL."""
from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
pin = '8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0'
api = 'inc/xess_fg/xefg_swapchain.h'
digest = '044a461a12f7c932f1129ab51a2776b55b5ee13a0e4db2fe985b2d19cb7e3521'  # LF
project = root / 'OptiScaler'
proxy = (project / 'proxies/XeFG_Proxy.h').read_text(encoding='utf-8')
inputs = (project / 'inputs/FG/XeFG_Inputs_Dx12.h').read_text(encoding='utf-8')
config = (project / 'Config.h').read_text(encoding='utf-8')
fg = project / 'framegen/xefg'
cpp = (fg / 'XeFG_Dx12.cpp').read_text(encoding='utf-8')
header = (fg / 'XeFG_Dx12.h').read_text(encoding='utf-8')


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i + len(start))]


if ('"xefgSwapChainSetSceneChangeThreshold", (PVOID) &Ok' not in inputs
        or '"xefgSwapChainSetSceneChangeThreshold"' not in proxy
        or cpp.count('XeFGProxy::SetSceneChangeThreshold()') != 1
        or cpp.count('ApplySceneChangeThreshold(') != 3):
    raise ValueError('Review output, input shim and setter lifetime.')
start = 'LOG_INFO("XeFG swapchain created");'
init = [cut(start + s, start, '// When forcing XeLL') for s in cpp.split(start)[1:]]
if len(init) != 2 or init[0] != init[1]:
    raise ValueError('Review both swapchain creation paths.')
# Removing only the new call must reproduce the exact 3b4cd40 success path.
old = init[0].replace('    ApplySceneChangeThreshold(_swapChainContext);\n', '')
if sha256(old.encode()).hexdigest() != '2ef3b21b4668be6b412e2a49501a7ba19e76ff78025d8073c46ee4238f9fa442':
    raise ValueError('Baseline XeFG swapchain initialization changed.')
parts = {
    '@TYPE@': cut(proxy, 'typedef decltype(&xefgSwapChainSetSceneChangeThreshold)', '\n'),
    '@FIELD@': cut(proxy, 'inline static PFN_xefgSwapChainSetSceneChangeThreshold ', '\n'),
    '@GET@': cut(proxy, 'static PFN_xefgSwapChainSetSceneChangeThreshold SetScene', 'static PFN_xefgSwapChainGetPipeline'),
    '@OPTION@': cut(config, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    '@COUNT@': cut(header, 'struct CountChange', 'std::unique_ptr<DI_Dx12>'),
    '@SET@': cut(cpp, 'static void ApplySceneChangeThreshold(', 'bool XeFG_Dx12::CreateSwapchainInternal('),
    '@OLD@': old,
    '@INIT@': init[0],
    '@RESET@': cut(cpp, 'if (!Config::Instance()->FGSkipReset.', '// xefg_swapchain.h documents'),
    '@DESTROY@': cut(cpp, 'bool XeFG_Dx12::DestroySwapchainContext()', 'xefg_swapchain_d3d12_resource_data_t XeFG_Dx12::GetResourceData').replace('XeFG_Dx12::', ''),
}
source = r'''
#include <cassert>
#include <concepts>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include <optional>
#include <string>
#include <thread>
#include "xefg_swapchain.h"
#include "XeFG_SceneThreshold.h"
#define LOG_DEBUG(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) (++warnings)
#define IID_PPV_ARGS(p) p
constexpr auto ok = XEFG_SWAPCHAIN_RESULT_SUCCESS;
int warnings = 0;
struct _xefg_swapchain_handle_t {
    int calls = 0;
    float value = -1;
    xefg_swapchain_result_t rc = ok;
};
xefg_swapchain_result_t record(xefg_swapchain_handle_t h, float t) {
    ++h->calls;
    h->value = t;
    return h->rc;
}
@TYPE@
struct XeFGProxy {
    @FIELD@
    @GET@
    static auto D3D12GetSwapChainPtr() { return [](auto h, int*) { return h ? ok : XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_CONTEXT; }; }
    static auto Destroy() { return [](auto h) { return h->rc; }; }
};
enum class FGOutput { XeFG, FSRFG };
enum class FGInput { Upscaler, ForceXeLL };
enum class SwapchainInteropApi { Native, Dx9wDx12 };
struct State {
    static State& Instance() { static State s; return s; }
    FGOutput activeFgOutput = FGOutput::XeFG;
    FGInput activeFgInput = FGInput::Upscaler;
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::Native;
    bool isShuttingDown = false;
    void* currentFGSwapchain = nullptr;
};
namespace InputCommon { void release_xefg_xell() {} }
@OPTION@
struct Config {
    static Config* Instance() { static Config cfg; return &cfg; }
    CustomOptional<float, NoDefault> XeFGSceneChangeThreshold;
    CustomOptional<bool> DlssNrPresent{false}, FGSkipReset{false}, ForceXeLL{false};
};
@SET@
struct Feature {
    int _framesToInterpolate = 2;
    xefg_swapchain_handle_t _swapChainContext = nullptr;
    @COUNT@
    @DESTROY@
    bool init(xefg_swapchain_handle_t context, std::optional<float> choice, bool legacy = false) {
        _swapChainContext = context;
        Config::Instance()->XeFGSceneChangeThreshold = choice;
        int intTarget = 2, *swapChain = nullptr;
        auto result = ok;
        if (legacy) { @OLD@ }
        else { @INIT@ }
        return true;
    }
    void frame(bool skip, bool reset, int _guideMisses) {
        Config::Instance()->FGSkipReset = skip;
        int fIndex = 0;
        bool _reset[] = {reset};
        xefg_swapchain_frame_constant_data_t constData{};
        @RESET@
        assert(constData.resetHistory == (!skip && (reset || _guideMisses)));
        assert(_countChange.confirmed == 2 && _framesToInterpolate == 2 && !_countNeedsReinit);
    }
};
int main() {
    using namespace XeFGScene;
    Feature x;
    _xefg_swapchain_handle_t h;
    auto& fn = XeFGProxy::_xefgSwapChainSetSceneChangeThreshold;
    assert(!fn && Current().status == Status::Automatic);
    assert(x.init(&h, std::nullopt) && warnings == 0);
    assert(x.init(&h, .9f) && Current().status == Status::Unsupported && warnings == 1);
    fn = &record;
    assert(!x.init(nullptr, .9f));
    assert(x.init(&h, std::nullopt) && Current().status == Status::Automatic);
    assert(x.init(&h, .9f, true) && h.calls == 0); // pre-change initialization
    assert(x.init(&h, .9f) && h.calls == 1 && Current().status == Status::Applied);
    h.rc = XEFG_SWAPCHAIN_RESULT_ERROR_POINTER_STILL_IN_USE;
    assert(x.DestroySwapchainContext() && Current().status == Status::Applied && x._swapChainContext == &h);
    h.rc = ok;
    assert(x.DestroySwapchainContext() && Current().status == Status::Automatic && !x._swapChainContext);
    h = {};
    State::Instance().activeFgInput = FGInput::ForceXeLL;
    assert(x.init(&h, .9f) && Current().status == Status::Automatic);
    State::Instance().activeFgInput = FGInput::Upscaler;
    Config::Instance()->ForceXeLL = true;
    assert(x.init(&h, .9f) && Current().status == Status::Automatic);
    Config::Instance()->ForceXeLL = false;
    State::Instance().activeFgOutput = FGOutput::FSRFG;
    assert(x.init(&h, .9f) && Current().status == Status::Automatic);
    State::Instance().activeFgOutput = FGOutput::XeFG;
    assert(warnings == 1);
    using numbers = std::numeric_limits<float>;
    for (float t : {-.01f, 1.01f, numbers::quiet_NaN(), numbers::infinity(), -numbers::infinity()})
        assert(x.init(&h, t) && Current().status == Status::Rejected);
    assert(h.calls == 0 && warnings == 6);
    for (float t : {0.f, .5f, .7f, .9f, 1.f}) {
        h = {}; // New chain reusing the same address
        assert(x.init(&h, t) && Current().status == Status::Applied && Current().value == t && h.value == t);
        Config::Instance()->XeFGSceneChangeThreshold.reset();
        for (int i = 0; i < 1024; ++i)
            x.frame(i & 1, i & 2, i & 4);
        assert(h.calls == 1 && Current().status == Status::Applied && Current().value == t);
    }
    for (auto rc : {XEFG_SWAPCHAIN_RESULT_ERROR_NOT_IMPLEMENTED, XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED,
                    XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT, XEFG_SWAPCHAIN_RESULT_ERROR_DEVICE,
                    XEFG_SWAPCHAIN_RESULT_WARNING_OLD_DRIVER}) {
        h = {};
        h.rc = rc;
        auto expected = (rc == XEFG_SWAPCHAIN_RESULT_ERROR_NOT_IMPLEMENTED ||
                         rc == XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED) ? Status::Unsupported : Status::Rejected;
        assert(x.init(&h, .9f) && Current().status == expected && Current().value == .9f);
        for (int i = 0; i < 1024; ++i)
            x.frame(i & 1, i & 2, i & 4);
        assert(h.calls == 1);
    }
    h = {};
    assert(x.init(&h, std::nullopt) && Current().status == Status::Automatic && h.calls == 0 && warnings == 11);
    std::thread writer([] {
        for (int i = 0; i < 100000; ++i) {
            Publish({Status::Applied, .5f});
            Publish({Status::Rejected, .9f});
        }
    });
    for (int i = 0; i < 100000; ++i) {
        const auto s = Current();
        assert((s.status == Status::Automatic && s.value == 0.f) || (s.status == Status::Applied && s.value == .5f) ||
               (s.status == Status::Rejected && s.value == .9f));
    }
    writer.join();
    std::puts("XeFG CPU PASS: original/explicit/default calls 0/1/0, 5 values, 5 SDK failures, 10240 reset/count checks. No GPU.");
}
'''
for key, value in parts.items():
    source = source.replace(key, value)

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    local = root / 'external/xess' / api
    sdk = work / 'xefg_swapchain.h'
    if local.is_file():
        shutil.copyfile(local, sdk)
    else:
        subprocess.run(['curl', '-fsSL', '--max-time', '60', '--retry', '3', '-o', sdk,
                        f'https://raw.githubusercontent.com/intel/xess/{pin}/{api}'], check=True)
    if sha256(sdk.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != digest:
        raise ValueError('Unexpected XeFG SDK header')
    (work / 'scene.cpp').write_text(source, encoding='utf-8')
    exe = work / ('scene.exe' if os.name == 'nt' else 'scene')
    if os.name == 'nt' and shutil.which('cl'):
        build = ['cl', '/nologo', '/std:c++20', '/EHsc', '/utf-8', '/O2', '/fp:fast', '/UNDEBUG', '/I' + str(fg), 'scene.cpp']
    else:
        build = [os.environ.get('CXX', 'g++'), '-std=c++20', '-UNDEBUG', '-O2', '-ffast-math', '-pthread',
                 '-I', fg, 'scene.cpp', '-o', exe]
    subprocess.run(build, cwd=work, check=True)
    subprocess.run([exe], cwd=work, check=True)
