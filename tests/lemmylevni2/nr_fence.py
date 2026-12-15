"""Exercise the production Present wait on a CPU fence. Run with python3 -B tests/lemmylevni2/nr_fence.py."""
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
wait = cut((root / 'dlssnr/amd/PresentExperimental.h').read_text(encoding='utf-8'),
           '    bool WaitForFrame(', '    void TimedOut(')
if not done or not wait:
    raise SystemExit('Missing FrameComplete or WaitForFrame')
source = r"""
#include <cassert>
#include <cstdint>
namespace Dx12Retirement {
@DONE@
}
struct Context {
    using DWORD = unsigned;
    using HANDLE = void*;
    static constexpr DWORD FALSE = 0, WAIT_OBJECT_0 = 0, WAIT_TIMEOUT = 258;
    static bool SUCCEEDED(int hr) { return hr >= 0; }
    uint64_t serial = 3, completed = 1, onWake = 3;
    unsigned created = 0, closed = 0, waited = 0;
    bool noEvent = false, armFailed = false, timeout = false;
    Context* fence = this;
    uint64_t GetCompletedValue() { return completed; }
    HANDLE CreateEventW(void*, unsigned, unsigned, void*) {
        if (noEvent) return nullptr;
        ++created;
        return this;
    }
    int SetEventOnCompletion(uint64_t n, HANDLE h) {
        assert(h == this && n == serial && !closed);
        return armFailed ? -1 : 0;
    }
    DWORD WaitForSingleObject(HANDLE h, DWORD ms) {
        assert(h == this && !closed && ms == 17);
        ++waited;
        if (timeout) return WAIT_TIMEOUT;
        completed = onWake;
        return WAIT_OBJECT_0;
    }
    void CloseHandle(HANDLE h) { assert(h == this); ++closed; }
    @WAIT@
    void check(bool success, unsigned waits, unsigned handles) {
        const bool result = WaitForFrame(17);
        assert(waited == waits && created == handles && closed == handles);
        assert(result == success);
    }
};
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
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'test'
    subprocess.run(CXX + ['-no-pie', '-x', 'c++', '-', '-o', str(exe)], check=True, text=True,
                   input=source.replace('@DONE@', done).replace('@WAIT@', wait))
    subprocess.run([str(exe)], check=True, timeout=10)
print('PASS: 9 Present fence states, balanced event lifetime, no extra waits')
