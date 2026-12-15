"""Exercise the production menu-input health logger on a CPU with synthetic window state."""
from pathlib import Path
import subprocess
import tempfile

cpp = (Path(__file__).resolve().parents[2] / 'OptiScaler/menu/input/input_system.cpp').read_text('utf-8')
start = cpp.index('\n}', cpp.index('void LogHwndIdentityLocked(')) + 2
end = cpp.index('\nnamespace\n{\nbool ShouldPollVirtualKey(', start)
snapshot = cpp[start:end]

test = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <string_view>
using DWORD = unsigned;
using HWND = void*;
enum class InputAcquisitionMode { None, PolledAbsolute };
struct {
    HWND TargetHwnd{}, InputHwnd{};
    DWORD TargetProcessId{}, InputProcessId{};
    bool Focused{}, MenuVisible{}, WndProcSubclassed{}, ExternalTargetProcess{}, HasExplicitInputHwnd{};
    bool PolledInputActive{}, ExternalVirtualMouseActive{}, ExternalVirtualMouseAuthoritative{};
    bool ExternalLowLevelMouseHookInstalled{}, ExternalRawInputSinkRegistered{}, UseWndProcSubclass{};
    bool ReceivedWindowMessageThisFrame{}, ReceivedQueueMessageThisFrame{}, ReceivedRawInputThisFrame{};
    bool PolledInputUsedThisFrame{};
    InputAcquisitionMode AcquisitionMode{};
} _state;
unsigned missing, subclass, polling, debug, calls;
HWND GetForegroundWindow() { return _state.TargetHwnd; }
DWORD GetWindowThreadProcessId(HWND, DWORD*) { return 0; }
void RefreshInputAcquisitionModeLocked() { ++calls; }
void warn(std::string_view text) {
    if (text.starts_with("external target")) ++missing;
    else if (text.starts_with("InputHwnd is set")) ++subclass;
    else if (text.starts_with("menu input was acquired")) ++polling;
    else assert(false);
}
#define LOG_WARN(msg, ...) warn(msg)
#define LOG_DEBUG(...) ++debug
namespace {
""" + snapshot + r"""
void frames(unsigned n) {
    const auto old = calls;
    for (unsigned i=0;i<n;++i) LogInputHealthSnapshotLocked("EndFrame");
    assert(calls == old + n);
}
int main() {
    int game, other, input;
    _state.TargetHwnd = &game;
    _state.ExternalTargetProcess = true;
    _state.AcquisitionMode = InputAcquisitionMode::PolledAbsolute;
    frames(599);
    assert(!missing);
    frames(1);
    assert(missing == 1);
    for (unsigned i=1;i<404;++i) {
        _state.Focused = i%7 != 0;
        _state.MenuVisible = i%3 != 0;
        frames(600);
    }
    const auto first = missing;
    _state.TargetHwnd = &other;
    frames(117*600);
    std::printf("unchanged route warnings %u / %u\n",first,missing-first);
    std::fflush(stdout);
    assert(first==1 && missing==2);
    assert(debug < 1000);
    _state.TargetProcessId = 22;
    frames(600);
    assert(missing==3);
    _state.ExternalTargetProcess = false;
    frames(600);
    _state.ExternalTargetProcess = true;
    frames(600);
    assert(missing==4);
    _state.InputHwnd = &input;
    _state.UseWndProcSubclass = true;
    _state.MenuVisible = _state.Focused = true;
    frames(12000);
    assert(subclass==1 && !polling);
    _state.WndProcSubclassed = true;
    _state.PolledInputUsedThisFrame = true;
    frames(600*46);
    assert(polling==1);
    _state.PolledInputUsedThisFrame = false;
    frames(3000); // idle alone is not evidence of native input recovery
    _state.PolledInputUsedThisFrame = true;
    frames(1000);
    assert(polling==1);
    for (int i=0;i<6000;++i) {
        _state.ReceivedQueueMessageThisFrame = i%2 != 0;
        frames(1);
    }
    _state.ReceivedQueueMessageThisFrame = false;
    assert(polling==1);
    _state.ReceivedRawInputThisFrame = true;
    frames(1200);
    assert(polling==1);
    _state.ReceivedRawInputThisFrame = false;
    frames(1200);
    assert(polling==2);
    _state.MenuVisible = false;
    frames(1200);
    assert(polling==2);
    _state.MenuVisible = true;
    frames(1200);
    assert(polling==3);
    _state.WndProcSubclassed = false;
    frames(1200);
    assert(subclass==2 && polling==4);
    for (unsigned i=0;i<6000;++i) {
        _state.WndProcSubclassed = !_state.WndProcSubclassed;
        frames(1);
    }
    assert(subclass<=12 && polling<=14); // retain the original rate limit on flapping routes
    _state.WndProcSubclassed = true;
    _state.Focused = false;
    frames(1500);
    const auto before = polling;
    _state.Focused = true;
    frames(1500);
    assert(polling == before + 1);
    _state.InputProcessId = 33;
    frames(1500);
    assert(polling == before + 2);
    std::printf("PASS %u snapshots, recovery, route changes, cooldown and stable debug state\n",calls);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'input_health'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Wno-unused-parameter', '-Wno-unused-but-set-variable',
                    '-Werror', '-O2', '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-x', 'c++', '-', '-o', exe], input=test, text=True, check=True)
    subprocess.run([exe], check=True)
