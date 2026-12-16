"""Exercise the bridge's first unobserved list and its borrowed queue on a mock COM device."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from run import CXX, cut

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
bridge = (parser.parse_args().root / 'OptiScaler/dlssnr/amd/AmdBridge.cpp').read_text(encoding='utf-8')
run = cut(bridge, '    AmdPresentExperimental::ReleaseForUpscaler();', '    // The hook observes this list')
parts = {
    '@HOLDER@': cut(bridge, 'class ConfirmedQueueHolder', 'static AwaitingListTracker'),
    '@ENSURE@': cut(bridge, 'bool EnsureSubmissionHook(', 'AmdPreSr::Settings SettingsFromConfig('),
    '@RUN@': run.partition('\n')[2] if run else None,
}
if not all(parts.values()):
    raise SystemExit('Missing queue acquisition or bootstrap path')

source = r"""
#include <atomic>
#include <cassert>
#include <cstdio>
#include <latch>
#include <mutex>
#include <thread>

#define IID_PPV_ARGS(pp) pp
#define SUCCEEDED(hr) ((hr) >= 0)
#define FAILED(hr) ((hr) < 0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
constexpr int IID_IUnknown = 0;
struct IUnknown {
    int refs = 1;
    void AddRef() { ++refs; }
    void Release() { assert(refs > 0); --refs; }
    void QueryInterface(int, void** out) { AddRef(); *out = this; }
};
using ID3D12Device = IUnknown;
struct ID3D12CommandQueue : IUnknown {
    ID3D12Device* owner;
    explicit ID3D12CommandQueue(ID3D12Device* d) : owner(d) {}
    int GetDevice(ID3D12Device** out) {
        if (!owner) return -1;
        owner->AddRef();
        *out = owner;
        return 0;
    }
};
namespace Microsoft::WRL {
    template<class T> struct ComPtr {
        T* p = nullptr;
        void Attach(T* value) { assert(!p); p = value; }
        ~ComPtr() { if (p) p->Release(); }
        T* Get() const { return p; }
        T* operator->() const { return p; }
        explicit operator bool() const { return p != nullptr; }
    };
}
@HOLDER@
struct State {
    void* currentCommandQueue = nullptr;
    static State& Instance() { static State state; return state; }
};
struct { unsigned count = 0; void Add(int) { ++count; } } s_awaitingTracker;
std::mutex initMutex;
bool submissionHookReady = false;
std::latch entered(1), resume(1);
unsigned attempts = 0;
bool InstallSubmissionHook(ID3D12Device*, ID3D12CommandQueue*) {
    // Hold the first caller inside initialization. A competing installation is a failure.
    if (++attempts == 1) {
        entered.count_down();
        resume.wait();
        return false;
    }
    return submissionHookReady = true;
}
@ENSURE@
struct { int LowPart = 0, HighPart = 0; } adapter, backendAdapter;
std::atomic<bool> backend{true};
bool StartBackend(ID3D12Device*, ID3D12CommandQueue*, int) { return false; }
IUnknown* backendDevice = nullptr;
unsigned lost = 0, used = 0;
bool Run(ID3D12Device* device, ID3D12CommandQueue* q = nullptr) {
    int cmd = 42, active = 1;
    device->AddRef();
    @RUN@
    // A queue can be replaced after lookup but before the final timestamp read.
    s_confirmedRenderQueue.Clear();
    ++used;
    if (!q->refs) ++lost;
    return true;
}
int main() {
    ID3D12Device d, other;
    backendDevice = &d;
    ID3D12CommandQueue fallback(&d), foreign(&other), unavailable(nullptr);
    State::Instance().currentCommandQueue = &fallback;
    std::thread owner([&] { assert(!EnsureSubmissionHook(&fallback)); });
    entered.wait();
    // The first frame must bypass rather than waiting on the owner or installing a second hook.
    Run(&d);
    unsigned duplicates = attempts - 1;
    resume.count_down();
    owner.join();
    Run(&d);  // retry the failed installation
    assert(submissionHookReady && attempts == 2);
    Run(&d);  // no further installation
    for (auto q : {&foreign, &unavailable}) {
        s_confirmedRenderQueue.Set(q);
        Run(&d);
        s_confirmedRenderQueue.Clear();
        assert(q->refs == 1);
    }
    assert(s_awaitingTracker.count == 5 && !used && attempts == 2);
    for (int i = 0; i < 20000; ++i) {
        ID3D12CommandQueue queue(&d);
        s_confirmedRenderQueue.Set(&queue);
        queue.Release(); // only the holder owns a reference at entry
        backend = i % 2 == 0;
        Run(&d);
        s_confirmedRenderQueue.Clear();
        assert(!queue.refs);
    }
    backend = true;
    Run(&d, &fallback);  // a queue supplied by the caller stays borrowed
    assert(used == 10001 && fallback.refs == 1 && d.refs == 1 && other.refs == 1);
    std::printf("queue initialization: duplicate attempts=%u, expired before last use=%u/10000\n", duplicates, lost);
    return duplicates || lost;
}
"""
for key, code in parts.items():
    source = source.replace(key, code)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'queue_init'
    subprocess.run(CXX + ['-Werror', '-pthread', '-no-pie', '-x', 'c++', '-', '-o', str(exe)],
                   check=True, input=source, text=True)
    subprocess.run([str(exe)], check=True, timeout=15)
