"""Compile the actual count transaction and toggle, with a scripted XeFG provider and clock."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from run import CXX, cut

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
fg = parser.parse_args().root / 'OptiScaler/framegen'
path = fg / 'xefg'
cpp = (path / 'XeFG_Dx12.cpp').read_text(encoding='utf-8')
header = (path / 'XeFG_Dx12.h').read_text(encoding='utf-8')
base = (fg / 'IFGFeature.cpp').read_text(encoding='utf-8')
start = '    LOG_INFO("XeFG swapchain created");'
init = [cut(start + s, start, '// When forcing XeLL') for s in cpp.split(start)[1:]]
assert len(init) == 2 and init[0] and init[0] == init[1]
parts = {
    '@FIELDS@': cut(header, 'float DynamicTargetFps(', 'std::unique_ptr<DI_Dx12>'),
    '@INIT@': init[0],
    '@ACTIVATE@': cut(cpp, 'void XeFG_Dx12::Activate()', 'auto currentFeature = State::Instance().currentFeature.TryRead();'),
    '@DISABLE@': cut(cpp[cpp.index('void XeFG_Dx12::Deactivate()'):],
                     'xefg_swapchain_result_t result =', '//_lastDispatchedFrame'),
    '@RESOURCE@': cut(cpp, 'bool XeFG_Dx12::SetResource(', '// For late sent SL resources'),
    '@DISPATCH@': cut(cpp, '_dynamicActive = dynamic;', 'if (!_haveHudless.has_value())'),
    '@GET@': cut(base, 'UINT IFGFeature::GetInterpolatedFrameCount()', 'int IFGFeature::GetMaxInterpolationCount()'),
    '@ACTIVE@': cut(base, 'bool IFGFeature::IsActive()', 'void IFGFeature::Disable()'),
    '@TARGET@': cut(base, 'void IFGFeature::UpdateTarget()', 'UINT64 IFGFeature::FrameCount()'),
}
assert all(parts.values())
source = r"""
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <random>
#include "XeFG_DynamicCount.h"
#include "XeFG_DynamicCap.h"
using UINT = unsigned;
using xefg_swapchain_result_t = int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS = 0, XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT = -4;
#define LOG_INFO(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_ERROR(...) (++errors)
#define IID_PPV_ARGS(p) p
struct ScopedSkipSpoofingGlobal { ScopedSkipSpoofingGlobal() {} };
namespace Util {
double now = 0;
int reads = 0;
double MillisecondsNow() { ++reads; return now; }
}
namespace XeFGProxy {
int rc, applied, calls, disables, getResult;
auto D3D12GetSwapChainPtr() { return [](void*, int*) { return getResult; }; }
auto SetEnabled() { return [](void*, bool on) { assert(!on); ++disables; return 0; }; }
auto SetNumInterpolatedFrames() {
    return [](void*, int count) {
        ++calls;
        if (!rc) applied = count;
        else if (rc < 0 && rc != -4) applied = 0;
        return rc;
    };
}
}
struct Config {
    static Config* Instance() { static Config c; return &c; }
    bool IsFGEnabled() const { return true; }
    static constexpr int XeFGMaxInterpolations = 7;
    struct { bool nr = false; bool value_or_default() { return nr; } } DlssNrPresent;
};
enum class FG_ResourceType { UIColor, Color };
struct Dx12Resource { void* resource; FG_ResourceType type; };
struct Feature {
    int _framesToInterpolate = -1, errors = 0, activations = 0, _frameCount = 20, _targetFrame = 0;
    bool _isActive = true, _waitingNewFrameData = false, _generationOff = false, _dynamicActive = false;
    void* _swapChainContext = this;
    XeFG_DynamicCount _dynamicCount;
    XeFG_DynamicCap _dynamicCap;
    struct { bool WAR_xefgRequestFGToggle = false, fgChanged = false; float xefgDynamicCapFps = 0; } state;
    @FIELDS@
    @GET@
    @ACTIVE@
    @TARGET@
    bool IsPaused() { return false; }
    // tests/lab222/xefg_scene.py covers the actual SDK setter.
    void ApplySceneChangeThreshold(void* context) {
        assert(context == _swapChainContext && !_countNeedsReinit);
    }
    bool init(int intTarget, bool nr = false, int result = 0) {
        Config::Instance()->DlssNrPresent.nr = nr;
        int* swapChain = nullptr;
        XeFGProxy::getResult = result;
        @INIT@
        XeFGProxy::applied = intTarget;
        return true;
    }
    @ACTIVATE@
        ++activations;
        _isActive = true;
        _generationOff = false;
    }
    @RESOURCE@
        return true;
    }
    void Deactivate() {
        if (_isActive) {
            @DISABLE@
            _waitingNewFrameData = false;
        }
    }
    bool frame(int targetCount, bool dynamicChange, int result, bool dynamic = false) {
        XeFGProxy::rc = result;
        if (!IsActive()) return false;
        {
            @DISPATCH@
        return true;
    }
};
using namespace XeFGProxy;
int main() {
    int wrong = 0, spurious = 0, good = 0, cases = 0;
    for (bool dyn : {false, true}) for (int from=1; from<=7; ++from) for (int to=1; to<=7; ++to) {
        if (from == to) continue;
        for (int fail=0; fail<=4; ++fail) {
            Feature f;
            assert(f.init(7));
            assert(f.frame(from,true,0,true));
            calls = disables = Util::reads = 0;
            Util::now = 0;
            if (fail == 1) {
                assert(f.frame(to,dyn,-4,dyn));
                wrong += f.GetInterpolatedFrameCount() != unsigned(applied);
                spurious += f._targetFrame != 0 || disables != 0;
                if (wrong || spurious) continue;
            }
            if (!fail) {
                assert(f.frame(to,dyn,0,dyn) && calls == 1 && applied == to);
                assert(!Util::reads && f._targetFrame == (dyn ? 0 : 30) && disables == !dyn);
                ++good;
                continue;
            }
            if (wrong || spurious) continue;
            for (int k=0;k<600;++k) {
                Util::now = k*10;
                if (!f.IsActive()) f.Activate();
                assert(f.frame(to,dyn,k < 100*fail ? -4 : 0,dyn));
                assert(f.GetInterpolatedFrameCount() == unsigned(applied));
                assert(applied == (k < 100*fail ? from : to));
                assert(calls == 1 + std::min(k/100,fail));
                assert(disables == int(k >= 100*fail && !dyn));
            }
            assert(f.errors == 1);
            ++cases;
        }
    }
    std::fprintf(stderr,"accepted=%d mismatches=%d spurious pauses=%d retry scenarios=%d\n",good,wrong,spurious,cases);
    assert(!wrong && !spurious && good == 84 && cases == 336);

    Feature fixed;
    assert(fixed.init(7,true) && fixed.frame(1,false,0));
    fixed.Activate();
    fixed._targetFrame = 0;
    calls = disables = Util::reads = 0;
    for (int i=0;i<1000000;++i) {
        Util::now += 1000.0/30;
        assert(fixed.frame(1,false,-4) && fixed.GetInterpolatedFrameCount()==1);
    }
    assert(!calls && !disables && !Util::reads && !fixed._targetFrame);
    // The same million steady frames at the other cadences in use: 36 FPS x4, 48 FPS x3, 72 FPS x2.
    for (auto [fps, generated] : {std::pair{36,3}, std::pair{48,2}, std::pair{72,1}}) {
        Feature steady;
        assert(steady.init(7,true) && steady.frame(generated,false,0));
        steady.Activate();
        steady._targetFrame = 0;
        calls = disables = Util::reads = 0;
        for (int i=0;i<1000000;++i) {
            Util::now += 1000.0/fps;
            assert(steady.frame(generated,false,-4) && steady.GetInterpolatedFrameCount()==unsigned(generated));
        }
        assert(!calls && !disables && !Util::reads && !steady._targetFrame);
        printf("%dx%d steady=1000000 clocks=0 setters=0 pauses=0\n", fps, generated + 1);
    }
    for (bool nr : {false,true}) {
        Feature f;
        assert(f.init(5,nr));
        calls = disables = 0;
        assert(f.frame(1,false,-4) && f.GetInterpolatedFrameCount()==5 && calls==1);
        assert(f.frame(2,false,-4) && calls==2);
        for (int i=0;i<100;++i) assert(f.frame(1+i%2,false,-4) && calls==2);
        assert(f.frame(3,false,0) && calls==3 && applied==3 && disables==1);
        f.Activate();
        assert(f.init(7,nr) && f.frame(1,true,0,true) && calls==4 && applied==1);
        f._generationOff = true;
        assert(!f.GetInterpolatedFrameCount());
        f._generationOff = false;
        f.state.WAR_xefgRequestFGToggle = true;
        assert(f.frame(4,true,-4,true) && !f.state.WAR_xefgRequestFGToggle && disables==2);
        assert(f.GetInterpolatedFrameCount()==1);
        f.Activate();
        assert(f.init(7,nr) && f.frame(4,true,0,true) && applied==4);
        assert(f.frame(1,true,2,true) && f.GetInterpolatedFrameCount()==4);
        assert(f.frame(2,true,0,true) && applied==2);
    }
    for (bool nr : {false,true}) {
        Feature f;
        assert(f.init(7,nr) && f.frame(1,true,0,true));
        assert(f.frame(3,false,-4) && applied==1);
        assert(f.init(7,nr) && f.frame(1,true,0,true) && applied==1);
        assert(f.frame(3,true,0,true) && applied==3);
    }
    for (int code : {-1,-3,-5,-6,-8,-9,-21,-1000}) for (bool waiting : {false,true}) {
        Feature f;
        assert(f.init(7));
        f._waitingNewFrameData = waiting;
        f._isActive = !waiting;
        f.state.WAR_xefgRequestFGToggle = waiting;
        f.state.xefgDynamicCapFps = 60;
        calls = disables = 0;
        assert(!f.frame(1,false,code));
        assert(!f.IsActive() && !f.GetInterpolatedFrameCount() && !f.state.xefgDynamicCapFps);
        assert(!f.state.WAR_xefgRequestFGToggle && f.state.fgChanged == waiting);
        assert(!f.init(3,false,-3));
        Dx12Resource ui { &f, FG_ResourceType::UIColor };
        assert(!f.SetResource(&ui));
        for (int k=0;k<1000;++k) { f.Activate(); assert(!f.frame(2,false,0)); }
        assert(!f.activations && calls==1 && !disables);
        assert(f.init(7));
        f.Activate();
        assert(f.SetResource(&ui) && f.frame(1,true,0,true) && applied==1 && calls==2);
    }
    int recreations = 0, wrongCount = 0, missed = 0, redundant = 0;
    for (bool nr : {false,true}) for (int oldMax=1;oldMax<=7;++oldMax) for (int first=1;first<=oldMax;++first)
    for (int newMax=1;newMax<=7;++newMax) for (int target=1;target<=newMax;++target) {
        for (int rc : {0,-4,2,-6}) for (bool dyn : {false,true}) for (bool priorRejection : {false,true}) {
            Feature f;
            assert(f.init(oldMax,!nr));
            if (priorRejection && oldMax>1) assert(f.frame(first==1?2:1,true,-4,true));
            assert(f.frame(first,dyn,0,dyn));
            f.Deactivate();
            assert(f.init(newMax,nr));
            f.Activate();
            calls = disables = 0;
            bool ok = f.frame(target,dyn,rc,dyn);
            ++recreations;
            wrongCount += f.GetInterpolatedFrameCount()!=unsigned(applied);
            missed += (!rc && applied!=target) || (rc==-6 && target!=newMax && ok);
            if (!nr && first==newMax && first==target) redundant += calls || disables;
        }
    }
    std::fprintf(stderr,"recreated=%d mismatches=%d missed=%d redundant=%d\n",recreations,wrongCount,missed,redundant);
    assert(recreations==25088 && !wrongCount && !missed && !redundant);
    std::mt19937 rng(2110);
    Feature f;
    assert(f.init(7));
    int resets = 0, rejects = 0;
    for (int i=0;i<3000000;++i) {
        Util::now += 1+rng()%35;
        if (rng()%997==0) {
            assert(f.init(7,true));
            ++resets;
        }
        if (!f.IsActive()) f.Activate();
        const bool dyn = rng()%2;
        const int target = 1 + rng()%7;
        const int result = rng()%13==0 ? -4 : 0;
        const int before = calls, toggle = disables;
        assert(f.frame(target,dyn,result,dyn));
        assert(f.GetInterpolatedFrameCount()==unsigned(applied));
        rejects += result && before!=calls;
        assert(disables-toggle == (!dyn && !result && calls!=before));
    }
    printf("30x2 steady=1000000 clocks=0 setters=0 pauses=0, stress=3000000 resets=%d rejected=%d\n",resets,rejects);
}
"""
for anchor, block in parts.items():
    source = source.replace(anchor, block.replace('IFGFeature::', '').replace('XeFG_Dx12::', ''))
with tempfile.TemporaryDirectory() as d:
    binary = Path(d) / 'test'
    for flags in ([], ['-DDONT_USE_XMX']):
        subprocess.run([*CXX, *flags, '-Werror', '-no-pie', '-I', str(path), '-x', 'c++', '-', '-o', str(binary)],
                       input=source.encode(), check=True)
        subprocess.run([str(binary)], check=True)
