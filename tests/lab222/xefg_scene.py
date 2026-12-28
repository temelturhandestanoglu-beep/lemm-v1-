"""CPU-only XeFG sensitivity experiment. Compiles SDK declarations and project excerpts, never loads a DLL."""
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
fg = project / 'framegen/xefg'
cpp = (fg / 'XeFG_Dx12.cpp').read_text(encoding='utf-8')
header = (fg / 'XeFG_Dx12.h').read_text(encoding='utf-8')


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i + len(start))]


# Keep the experiment separate from the product and from the game's input shim.
if ('SetSceneChangeThreshold' in cpp or '"xefgSwapChainSetSceneChangeThreshold", (PVOID) &Ok' not in inputs
        or '"xefgSwapChainSetSceneChangeThreshold"' not in proxy):
    raise ValueError('XeFG integration changed. Recheck the experiment scope.')
start = 'LOG_INFO("XeFG swapchain created");'
init = [cut(start + s, start, '// When forcing XeLL') for s in cpp.split(start)[1:]]
if len(init) != 2 or init[0] != init[1]:
    raise ValueError('Review both swapchain creation paths.')
parts = {
    '@TYPE@': cut(proxy, 'typedef decltype(&xefgSwapChainSetSceneChangeThreshold)', '\n'),
    '@FIELD@': cut(proxy, 'inline static PFN_xefgSwapChainSetSceneChangeThreshold ', '\n'),
    '@GET@': cut(proxy, 'static PFN_xefgSwapChainSetSceneChangeThreshold SetScene', 'static PFN_xefgSwapChainGetPipeline'),
    '@COUNT@': cut(header, 'struct CountChange', 'std::unique_ptr<DI_Dx12>'),
    '@INIT@': init[0],
    '@RESET@': cut(cpp, 'if (!Config::Instance()->FGSkipReset.', '// xefg_swapchain.h documents'),
}
source = r'''
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include <optional>
#include "xefg_swapchain.h"
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define IID_PPV_ARGS(p) p
constexpr auto ok = XEFG_SWAPCHAIN_RESULT_SUCCESS;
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
};
struct Config {
    static Config* Instance() { static Config cfg; return &cfg; }
    struct { bool value = false; bool value_or_default() { return value; } } DlssNrPresent, FGSkipReset;
};
struct Experiment {
    int _framesToInterpolate = 2;
    @COUNT@
    bool applied = false;
    bool init(xefg_swapchain_handle_t _swapChainContext, std::optional<float> choice, bool forceXeLL = false) {
        int intTarget = 2, *swapChain = nullptr;
        auto result = ok;
        applied = false;
        @INIT@
        // Lab proposal only. A fresh chain inherits the provider's settings unless explicitly overridden.
        auto set = XeFGProxy::SetSceneChangeThreshold();
        if (!forceXeLL && choice && std::isfinite(*choice) && *choice >= 0 && *choice <= 1 && set)
            applied = set(_swapChainContext, *choice) == ok;
        return true;
    }
    void frame(bool skip, bool reset, int _guideMisses) {
        Config::Instance()->FGSkipReset.value = skip;
        int fIndex = 0;
        bool _reset[] = {reset};
        xefg_swapchain_frame_constant_data_t constData{};
        @RESET@
        assert(constData.resetHistory == (!skip && (reset || _guideMisses)));
        assert(_countChange.confirmed == 2 && _framesToInterpolate == 2 && !_countNeedsReinit);
    }
};
int main() {
    Experiment x;
    _xefg_swapchain_handle_t h;
    auto& fn = XeFGProxy::_xefgSwapChainSetSceneChangeThreshold;
    assert(!fn && x.init(&h, .9f) && !x.applied);
    fn = &record;
    assert(!x.init(nullptr, .9f));
    assert(x.init(&h, std::nullopt) && !x.applied);
    assert(x.init(&h, .9f, true) && !x.applied);
    using numbers = std::numeric_limits<float>;
    for (float t : {-.01f, 1.01f, numbers::quiet_NaN(), numbers::infinity(), -numbers::infinity()})
        assert(x.init(&h, t) && !x.applied);
    assert(h.calls == 0);
    for (float t : {0.f, .5f, .7f, .9f, 1.f}) {
        h = {}; // Fresh chain, same address
        assert(x.init(&h, t) && x.applied && h.value == t);
        for (int i = 0; i < 1024; ++i)
            x.frame(i & 1, i & 2, i & 4);
        assert(h.calls == 1);
    }
    for (auto rc : {XEFG_SWAPCHAIN_RESULT_ERROR_NOT_IMPLEMENTED, XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT}) {
        h = {};
        h.rc = rc;
        assert(x.init(&h, .9f) && !x.applied);
        for (int i = 0; i < 1024; ++i)
            x.frame(i & 1, i & 2, i & 4);
        assert(h.calls == 1);
    }
    h = {};
    assert(x.init(&h, std::nullopt) && !x.applied && h.calls == 0);
    std::puts("XeFG scene CPU PASS: mock setter, 5 accepted values, 2 rejections, 7168 reset/count checks. No GPU.");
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
        build = ['cl', '/nologo', '/std:c++20', '/EHsc', '/utf-8', '/UNDEBUG', 'scene.cpp']
    else:
        build = [os.environ.get('CXX', 'g++'), '-std=c++20', '-UNDEBUG', 'scene.cpp', '-o', exe]
    subprocess.run(build, cwd=work, check=True)
    subprocess.run([exe], cwd=work, check=True)
