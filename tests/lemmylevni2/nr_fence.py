"""Exercise production Present wait, timeout recovery and disabled NR retirement on a CPU fence."""
from pathlib import Path
import subprocess
import tempfile
import argparse

from run import CXX, cut

ap = argparse.ArgumentParser()
ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
root = ap.parse_args().root / 'OptiScaler'
done = cut((root / 'upscalers/Dx12Retirement.h').read_text(encoding='utf-8'),
           'inline bool FrameComplete(', '} // namespace Dx12Retirement')
present = (root / 'dlssnr/amd/PresentExperimental.h').read_text(encoding='utf-8')
wait = cut(present, '    bool WaitForFrame(', '    Context(ID3D12Device* d, ID3D12CommandQueue* q)')
retire = cut(present, 'inline void ReleaseDisabledPresent()', 'inline void ReleaseForUpscaler()')
takeover = cut(present, 'inline void ReleaseForUpscaler()', '// The motion and depth last handed to XeFG')
claim = cut(present, '            if (takeoverPending.load(', '            result = mochizuki->Record(') or cut(
    present, '            holdsNetwork = true;', '            result = mochizuki->Record(')
if not done or not wait or not retire or not takeover or not claim:
    raise SystemExit('Missing Present wait, recovery or retirement code')
source = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>
namespace DlssNr::Perf212 {
enum class Stage { Wait };
struct Scope { explicit Scope(Stage) {} };
}
namespace Dx12Retirement {
@DONE@
}
std::string status;
template<class... T> void Log(T&&...) {}
#define LOG_WARN Log
#define LOG_INFO Log
struct Item {
    unsigned invalidated = 0;
    void Invalidate() { ++invalidated; }
    void InvalidateHistory() { ++invalidated; }
    void Reset() {}
    int GetAdapterLuid() { return 1; }
};
struct Resource : std::unique_ptr<Item> {
    Resource(): std::unique_ptr<Item>(new Item) {}
    void Reset() { reset(); }
};
struct Context {
    struct { void Cancel(const char*) {} } gridWatch;
    using DWORD = unsigned;
    using HANDLE = void*;
    static constexpr DWORD FALSE = 0, WAIT_OBJECT_0 = 0, WAIT_TIMEOUT = 258;
    static bool SUCCEEDED(int hr) { return hr >= 0; }
    uint64_t serial = 3, completed = 1, onWake = 3;
    unsigned created = 0, closed = 0, waited = 0;
    uint64_t onSecond = 0;
    unsigned polls = 0, arms = 0;
    bool noEvent = false, armFailed = false, timeout = false;
    bool stopped = false, timedOut = false, stableLast = true, lastFlowValid = true;
    bool flowCreated = true, sceneReadbackPending = true, f5WasValid = true;
    bool depthHalf = true; // 2.1.14: the synthetic depth holds 0.5 until ResetSize
    unsigned width = 2560, height = 1440, flowFrames = 99;
    int flowContext = 0, format = 1;
    static constexpr int DXGI_FORMAT_UNKNOWN = 0;
    uint64_t retiredUntil = 0, olderUntil = 0;
    Resource olderGuides[2];
    Resource heldBack, device, mochizuki, koruma, stabilizer, foveation, neuralTimer, meter;
    Item references;
    struct {
        unsigned invalidated=0, released=0;
        void Invalidate(){++invalidated;}
        void Release(){++released;}
    } boil;
    Resource f5, flowInput, flowSparse, flowScd, flowHeld, flowScdReadback, input, output, motion, depth, retired[2];
    void OptiFfxOpticalflowContextDestroy(int*) {}
    Context* fence = this;
    struct { void Removed() {} } comparison;
    void CollectComparison() { assert(completed != UINT64_MAX && completed >= serial); }
    uint64_t GetCompletedValue() { if (++polls == 2 && onSecond) completed = onSecond; return completed; }
    HANDLE CreateEventW(void*, unsigned, unsigned, void*) {
        if (noEvent) return nullptr;
        ++created;
        return this;
    }
    int SetEventOnCompletion(uint64_t n, HANDLE h) {
        assert(h == this && n == serial && created == closed + 1);
        ++arms;
        return armFailed ? -1 : 0;
    }
    DWORD WaitForSingleObject(HANDLE h, DWORD ms) {
        assert(h == this && created == closed + 1 && ms == budget);
        ++waited;
        if (timeout) return WAIT_TIMEOUT;
        completed = onWake;
        return WAIT_OBJECT_0;
    }
    void CloseHandle(HANDLE h) { assert(h == this); ++closed; }
    DWORD budget = 17;
    @WAIT@
    void check(bool success, unsigned waits, unsigned handles) {
        const bool result = WaitForFrame(17);
        assert(closed == handles - (success && handles ? 1 : 0));
        ClearCompletion();
        assert(waited == waits && created == handles && closed == handles);
        assert(result == success);
    }
};
std::mutex mutex;
std::vector<Context*> contexts;
std::atomic<bool> holdsNetwork = true;
std::atomic<bool> takeoverPending = false;
Context* context = nullptr;
struct Bridge { Context* engine; };
Bridge* bridge11 = nullptr;
struct Lock { std::lock_guard<std::mutex> work {mutex}; };
namespace DlssNr::Backend {
    enum class MochizukiPlace { Present, BeforeSr };
    MochizukiPlace current = MochizukiPlace::BeforeSr;
    MochizukiPlace MochizukiPlacementNow() { return current; }
}
uint64_t GetTickCount64() { return 1234; }
bool runtimeLoaded = true, pin = true;
using HMODULE = void*;
constexpr int GET_MODULE_HANDLE_EX_FLAG_PIN = 1;
bool GetModuleHandleExW(int, const wchar_t*, HMODULE*) { return pin; }
struct State {
    bool currentFeature = true, isShuttingDown = false;
    static State& Instance() { static State state; return state; }
};
struct Config {
    struct { bool enabled = false; bool value_or_default() const { return enabled; } } DlssNrEnabled;
    static Config* Instance() { static Config config; return &config; }
};
namespace DlssNr::AmdBridge {
    bool Exiting() { return false; }
    int LocalVram(int) { return 0; }
}
namespace DeferredRelease {
    unsigned calls = 0;
    template<class F> void Enqueue(F fn) { ++calls; fn(); }
}
@RETIRE@
@TAKEOVER@
int main() {
    // D3D12 device removal also wakes the event by signalling all fences to UINT64_MAX.
    Context removed; removed.onWake = UINT64_MAX; removed.check(false, 1, 1);
    Context early; early.onWake = 2; early.check(false, 1, 1);
    Context normal; normal.check(true, 1, 1);
    Context ahead; ahead.onWake = 4; ahead.check(true, 1, 1);
    Context ready; ready.completed = 3; ready.check(true, 0, 0);
    Context lost; lost.completed = UINT64_MAX; lost.check(false, 0, 0);
    Context timeout; timeout.timeout = true; timeout.check(false, 1, 1);
    Context noEvent; noEvent.noEvent = true; noEvent.check(false, 0, 0);
    Context failed; failed.armFailed = true; failed.check(false, 0, 1);

    // Re-arming a consumed auto-reset event must never bypass the serial or change the timeout.
    Context reuse;
    for (unsigned i=0;i<1000000;i++) {
        reuse.onWake = ++reuse.serial;
        assert(reuse.WaitForFrame(17));
    }
    std::printf("1M waits, created=%u, closed=%u, armed=%u\n", reuse.created, reuse.closed, reuse.arms);
    assert(reuse.waited==1000000 && reuse.arms==1000000 && reuse.created==1 && reuse.closed==0);
    ++reuse.serial;
    reuse.timeout=true;
    assert(!reuse.WaitForFrame(17) && reuse.closed==1);
    reuse.timeout=false;
    reuse.onWake=++reuse.serial;
    assert(reuse.WaitForFrame(17) && reuse.created==2);
    reuse.armFailed=true;
    ++reuse.serial;
    assert(!reuse.WaitForFrame(17) && reuse.created==reuse.closed);
    Context raced; raced.onSecond = 3;
    raced.check(true,0,1);
    assert(!raced.arms);
    Context racedLost; racedLost.onSecond = UINT64_MAX;
    racedLost.check(false,0,1);
    assert(!racedLost.arms);
    // If no resize was requested, retain the same textures and flow but start fresh neural history.
    Context c;
    c.timeout = true;
    c.ReleaseBackBuffer(17);
    assert(c.stopped && c.timedOut && c.heldBack);
    assert(!c.Resume() && c.heldBack && !c.mochizuki->invalidated);
    c.completed = c.serial;
    assert(c.Resume() && !c.stopped && !c.timedOut && !c.heldBack);
    assert(c.Resume() && c.waited == 1 && c.created == c.closed);
    assert(c.input && c.width == 2560 && c.motion && c.flowFrames == 99);
    assert(c.references.invalidated == 1 && c.boil.invalidated == 1 && !c.boil.released);
    bool stale = c.stableLast || c.lastFlowValid || c.mochizuki->invalidated != 1 ||
                 c.stabilizer->invalidated != 1 || c.koruma->invalidated != 1;
    if (stale) std::puts("FAIL: old NR history survived timeout recovery");
    Context resize;
    resize.timeout = true;
    resize.budget = 4000;
    resize.BeforeResize();
    assert(resize.resizeMissed && !resize.Resume() && resize.input);
    resize.completed = resize.serial;
    assert(resize.Resume() && !resize.input && !resize.width && !resize.resizeMissed);
    assert(!resize.motion && resize.retired[0] && resize.retiredUntil == resize.serial + 2);
    assert(!resize.depthHalf); // a new depth texture is cleared again (2.1.14)
    assert(resize.references.invalidated == 1 && resize.boil.invalidated == 1 && !resize.boil.released);
    assert(resize.mochizuki->invalidated == 1 && resize.stabilizer->invalidated == 1);
    // Repeated one-submit resizes must retain BOTH motion/depth pairs until two new frames complete.
    for (int i = 0; i < 6000; ++i) {
        auto* liveMotion = resize.retired[0].get();
        auto* liveDepth = resize.retired[1].get();
        assert(liveMotion && liveDepth);
        resize.completed = ++resize.serial;
        resize.motion.reset(new Item);
        resize.depth.reset(new Item);
        auto* justMotion = resize.motion.get();
        auto* justDepth = resize.depth.get();
        resize.BeforeResize();
        assert(resize.olderGuides[0].get() == liveMotion && resize.olderGuides[1].get() == liveDepth);
        assert(resize.retired[0].get() == justMotion && resize.retired[1].get() == justDepth);
        assert(resize.olderUntil == resize.serial + 1 && resize.retiredUntil == resize.serial + 2);
        assert(resize.waited == 1);
    }
    // The next resize is the first notification after the fence completed.
    Context retry;
    retry.timeout = true;
    retry.budget = 4000;
    retry.BeforeResize();
    retry.completed = retry.serial;
    retry.BeforeResize();
    assert(!retry.stopped && !retry.resizeMissed && retry.waited == 1 && !retry.input);
    bool repeated = retry.mochizuki->invalidated != 1 || retry.koruma->invalidated != 1;
    if (repeated) std::puts("FAIL: repeated history reset on deferred resize");

    // Native DX12 with an upscaler. Disabled NR receives no Frame call to resume a timed-out context.
    Context disabled, fatal, removedDevice;
    disabled.TimedOut("pending");
    fatal.stopped = true;
    fatal.completed = fatal.serial;
    removedDevice.TimedOut("pending");
    removedDevice.completed = UINT64_MAX;
    assert(!removedDevice.Resume());
    contexts = { &disabled, &fatal, &removedDevice };
    for (int i = 0; i < 10000; ++i) ReleaseDisabledPresent();
    assert(disabled.mochizuki && disabled.heldBack && holdsNetwork && runtimeLoaded);
    assert(!disabled.boil.released && !removedDevice.boil.released);
    disabled.completed = disabled.serial;
    pin = false;
    ReleaseDisabledPresent();
    assert(disabled.mochizuki);
    pin = true;
    State::Instance().currentFeature = false;
    ReleaseDisabledPresent();
    assert(disabled.mochizuki);
    State::Instance().currentFeature = true;
    Config::Instance()->DlssNrEnabled.enabled = true;
    ReleaseDisabledPresent();
    assert(disabled.mochizuki);
    Config::Instance()->DlssNrEnabled.enabled = false;
    ReleaseDisabledPresent();
    assert(fatal.mochizuki && removedDevice.mochizuki && holdsNetwork && runtimeLoaded);
    contexts = { &disabled };
    for (int i = 0; i < 10000; ++i) ReleaseDisabledPresent();
    assert(!disabled.waited && !fatal.waited && !removedDevice.waited);
    assert(disabled.boil.released == 1 && !removedDevice.boil.released);
    bool pinned = disabled.mochizuki || disabled.heldBack || holdsNetwork || runtimeLoaded ||
                  DeferredRelease::calls != 1;
    if (pinned) std::puts("FAIL: completed timeout held disabled NR resources");
    assert(disabled.Resume());
    // First hand-off may use the existing wait. No second wait, even for duplicate context aliases.
    using namespace DlssNr::Backend;
    unsigned leaked = 0, earlyDrop = 0, extraWait = 0;
    for (unsigned i = 0; i < 30000; ++i) {
        Context old;
        old.budget = 4000;
        old.timeout = true;
        runtimeLoaded = true;
        holdsNetwork = true;
        takeoverPending = false;
        Bridge bridge {&old};
        contexts = i % 3 == 0 ? std::vector<Context*>{&old} : std::vector<Context*>{};
        context = i % 3 == 2 ? nullptr : &old;
        bridge11 = i % 3 == 2 ? &bridge : nullptr;
        if (i % 5 == 0) old.completed = old.serial;
        ReleaseForUpscaler();
        if (i % 5 == 0) {
            assert(!old.mochizuki && !runtimeLoaded && !holdsNetwork && !old.waited);
            continue;
        }
        for (int k = 0; k < 12; ++k) ReleaseForUpscaler();
        if (!old.mochizuki || !old.heldBack) ++earlyDrop;
        if (old.waited != 1 || old.closed != 1) ++extraWait;
        old.completed = old.serial;
        switch (i % 5) {
        case 1: break;
        case 2:
            old.completed = UINT64_MAX;
            ReleaseForUpscaler();
            if (!old.mochizuki) ++earlyDrop;
            continue;
        case 3:
            current = MochizukiPlace::Present;
            ReleaseForUpscaler();
            if (!old.mochizuki) ++earlyDrop;
            @CLAIM@
            assert(!takeoverPending);
            current = MochizukiPlace::BeforeSr;
            break;
        case 4:
            pin = false;
            ReleaseForUpscaler();
            if (!old.mochizuki) ++earlyDrop;
            pin = true;
            break;
        }
        ReleaseForUpscaler();
        if (old.mochizuki || old.heldBack || runtimeLoaded || holdsNetwork || takeoverPending) ++leaked;
        if (old.waited != 1) ++extraWait;
        ReleaseForUpscaler();
    }
    std::printf("30000 takeovers: retained after completion=%u, early releases=%u, extra waits=%u\n",
                leaked, earlyDrop, extraWait);
    if (leaked || earlyDrop || extraWait) return 1;
    // A native Present can be disabled between a timed-out hand-off from another API and its retry.
    // That Present owns only the listed contexts. It must not forget or destroy the outstanding owner.
    for (unsigned i = 0; i < 12000; ++i) {
        Context native, other;
        native.completed = native.serial;
        other.budget = 4000;
        other.timeout = true;
        Bridge external {&other};
        contexts = {&native};
        context = i % 2 ? &native : &other;
        bridge11 = i % 2 ? &external : nullptr;
        holdsNetwork = runtimeLoaded = true;
        takeoverPending = false;
        current = MochizukiPlace::BeforeSr;
        Config::Instance()->DlssNrEnabled.enabled = true;
        ReleaseForUpscaler();
        assert(takeoverPending && !native.mochizuki && other.waited == 1);
        current = MochizukiPlace::Present;
        Config::Instance()->DlssNrEnabled.enabled = false;
        if (i % 3 == 0) other.completed = other.serial;
        if (i % 3 == 1) other.completed = UINT64_MAX;
        ReleaseDisabledPresent();
        assert(other.mochizuki && takeoverPending && holdsNetwork && runtimeLoaded && other.waited == 1);
        current = MochizukiPlace::BeforeSr;
        Config::Instance()->DlssNrEnabled.enabled = true;
        ReleaseForUpscaler();
        if (i % 3 != 0) assert(other.mochizuki && takeoverPending && other.waited == 1);
        if (i % 3 == 1) continue; // removed device
        other.completed = other.serial;
        ReleaseForUpscaler();
        assert(!other.mochizuki && !takeoverPending && !holdsNetwork && !runtimeLoaded && other.waited == 1);
    }
    std::puts("PASS 12000 mixed Present hand-offs: unlisted owners preserved, no second wait");
    return stale || repeated || pinned;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    if 'DlssNr::Status222' in wait:
        source = '#include <dlssnr/Status222.h>\n' + source
    exe = Path(tmp) / 'test'
    subprocess.run(CXX + ['-I', str(root), '-no-pie', '-x', 'c++', '-', '-o', str(exe)], check=True, text=True,
                   input=source.replace('@DONE@', done).replace('@WAIT@', wait).replace('@RETIRE@', retire)
                       .replace('@TAKEOVER@', takeover).replace('@CLAIM@', claim))
    subprocess.run([str(exe)], check=True, timeout=10)
print('PASS: 9 Present fence states, same-size and missed-resize recovery, disabled NR retirement, no added waits')

# Invalid timing data is not a frame cost. A failed read must not affect the next sample.
src = (root / 'gpu_time/GpuTime_Dx12.cpp').read_text(encoding='utf-8')
begin = src.index('std::optional<double> GpuTime_Dx12::ReadGpuTime')
read = src[begin:src.index('\n}',begin)+2]
source = r"""
#include <array>
#include <cstdint>
#include <cstdio>
#include <optional>
#define LOG_WARN(...) ((void) 0)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
using UINT64=uint64_t;
struct D3D12_RANGE { size_t begin,end; };
struct ID3D12CommandQueue {
    int fail=0;
    UINT64 freq=1000000;
    int GetTimestampFrequency(UINT64* f) { *f=freq; return fail; }
};
struct Buffer {
    int fail=0,mapped=0,unmapped=0;
    UINT64 ticks[6]{ 0,0,100,4100,0,0 };
    int Map(unsigned,D3D12_RANGE*,void** dst){
        if (fail) return fail;
        *dst=ticks;
        ++mapped;
        return 0;
    }
    void Unmap(unsigned,D3D12_RANGE*) { ++unmapped; }
};
struct ID3D12Fence { UINT64 GetCompletedValue() { return 0; } };
struct GpuTime_Dx12 {
    static constexpr int QUERY_BUFFER_COUNT = 3;
    // 2.1.15: the completion bookkeeping ReadGpuTime keeps; no fence is given here (2.1.14's behaviour).
    enum class Completion { Unknown, Done, Pending, Missing };
    struct Counters { UINT64 reads = 0, done = 0, pending = 0, missing = 0, unknown = 0; };
    std::array<ID3D12Fence*, 3> _fences{};
    std::array<UINT64, 3> _fenceValues{};
    Completion _lastCompletion = Completion::Unknown;
    bool _coversAll = false;
    Counters _counters{};
    int _currentFrameIndex=0;
    bool _init=true;
    int* _queryHeap=&_currentFrameIndex;
    Buffer b;
    Buffer* _readbackBuffer=&b;
    std::array<bool,3> _trigger{false,true,false};
    std::optional<double> ReadGpuTime(ID3D12CommandQueue* commandQueue);
};
@READ@
int main(){
    unsigned reported=0,unbalanced=0,stale=0;
    for(int j=0;j<10000;++j){
        GpuTime_Dx12 t;
        ID3D12CommandQueue q;
        switch (j%5) {
            case 0: break;
            case 1: t.b.fail=-1; break;
            case 2: q.fail=-1; break;
            case 3: q.freq=0; break;
            case 4: t.b.ticks[3]=9; break;
        }
        auto ms=t.ReadGpuTime(&q);
        if (j%5==0 && (!ms || *ms!=4.)) return 2;
        if (j%5 && ms) ++reported;
        if (t.b.mapped!=t.b.unmapped) ++unbalanced;
        if (t._trigger[1]) ++stale;
        t.b.fail = q.fail = 0;
        q.freq = 1000000;
        t.b.ticks[3] = 4100;
        if (t.ReadGpuTime(&q)) ++stale;
        t._trigger[1] = true;
        if (t.ReadGpuTime(&q) != 4.0) return 3;
    }
    std::printf("10000 reads: invalid samples accepted=%u, unbalanced maps=%u, stale=%u\n",reported,unbalanced,stale);
    return (reported||unbalanced||stale) ? 1 : 0;
}
""".replace('@READ@',read)
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'gpu_time'
    subprocess.run(CXX + ['-no-pie', '-Werror', '-x', 'c++', '-', '-o', str(exe)], input=source, text=True, check=True)
    subprocess.run([str(exe)], check=True)
