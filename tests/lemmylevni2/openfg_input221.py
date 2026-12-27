"""Replay the production output startup, retry gate and per-present latency override without GPU SDKs."""
import os
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[2] / 'OptiScaler/low_latency/input/input_common.cpp').read_text(encoding='utf-8-sig')


def between(first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


startup = between('bool InputCommon::deinit_current_tech()', 'LowLatencyMode InputCommon::default_output(').split('\n}', 1)[1]
retry = between('// An output that couldn', 'if (activeOutput == desiredMode && api == output_api)')
present = between('// Force State can change at any time', '// The output only sleeps while')
cpp = r"""
#include <atomic>
#include <chrono>
#include <cstdio>
#include <memory>
#include <utility>
#define LOG_INFO(...) ((void)0)
enum class LowLatencyMode { None, Auto, XeLL, AntiLag2, Reflex, AntiLagVk, LatencyFlex, FpsLimiter };
enum class ForceReflex { InGame, ForceEnable, ForceDisable };
enum class API { DX12, Vulkan };
namespace sl { enum class DLSSGMode { eOff, eOn, eDynamic }; }
struct State {
    bool openFgActive = true;
    sl::DLSSGMode dlssgLastSetMode = sl::DLSSGMode::eOn;
    int dlssgDetectedInterpolationCount = 1;
    static State& Instance() { static State s; return s; }
};
template<typename T> struct Option {
    T value;
    T value_or_default() const { return value; }
    void set_volatile_value(T v) { value = v; }
};
struct Config {
    Option<ForceReflex> FN_ForceReflex{ForceReflex::InGame};
    Option<LowLatencyMode> LowLatencyOutput{LowLatencyMode::Auto};
    static Config* Instance() { static Config c; return &c; }
};
using IUnknown = int;
bool fail = false, paced = false;
bool xefg_paced() { return paced; }
struct Tech {
    LowLatencyMode mode;
    ForceReflex applied = ForceReflex::InGame;
    bool init(IUnknown*) { return !fail || mode == LowLatencyMode::LatencyFlex; }
    LowLatencyMode get_mode() const { return mode; }
    void set_low_latency_override(ForceReflex value) { applied = value; }
    void set_forced_mode(bool) {}
};
template<LowLatencyMode M> struct Driver : Tech { Driver() : Tech{M} {} };
using enum LowLatencyMode;
namespace InputCommon {
using XeLL = Driver<LowLatencyMode::XeLL>;
using AntiLag2 = Driver<LowLatencyMode::AntiLag2>;
using Reflex = Driver<LowLatencyMode::Reflex>;
using ReflexVk = Reflex;
using AntiLagVk = Driver<LowLatencyMode::AntiLagVk>;
using LatencyFlex = Driver<LowLatencyMode::LatencyFlex>;
using FpsLimiter = Driver<LowLatencyMode::FpsLimiter>;
std::atomic<std::shared_ptr<Tech>> currently_active_tech;
LowLatencyMode failed_output = None, activeOutput = None;
std::chrono::steady_clock::time_point failed_time{};
int delay_deinit = 0;
API output_api{};
void apply_sleep_mode(Tech*) {}
bool init_tech(IUnknown*, API, LowLatencyMode);
}
@STARTUP@
namespace InputCommon {
void tick() {
    auto& state = State::Instance();
    auto current_tech = currently_active_tech.load();
    @PRESENT@
}
LowLatencyMode desired() {
    auto desiredMode = Config::Instance()->LowLatencyOutput.value_or_default();
    if (desiredMode == Auto) desiredMode = LowLatencyMode::AntiLag2;
    @RETRY@
    return desiredMode;
}
}
int main() {
    int errors = 0;
    #define check(expr) do { if (!(expr)) { std::fprintf(stderr, "failed: %s\n", #expr); ++errors; } } while (0)
    using enum ForceReflex;
    using namespace InputCommon;
    auto& s = State::Instance();
    auto& force = Config::Instance()->FN_ForceReflex.value;
    auto& preference = Config::Instance()->LowLatencyOutput.value;
    auto start = [&](LowLatencyMode mode) {
        currently_active_tech.store(nullptr);
        check(init_tech(nullptr, API::DX12, mode));
        return currently_active_tech.load();
    };
    auto tech = start(LowLatencyMode::AntiLag2);
    s.dlssgLastSetMode = sl::DLSSGMode::eDynamic;
    tick();
    check(tech->applied == ForceDisable && force == InGame);
    s.dlssgLastSetMode = sl::DLSSGMode::eOn;
    tick();
    check(tech->applied == InGame);
    s.dlssgDetectedInterpolationCount = 2;
    tick();
    check(tech->applied == InGame);
    force = InGame;
    tech = start(LowLatencyMode::XeLL);
    check(tech->applied == ForceDisable);
    tick();
    check(tech->applied == ForceDisable && force == InGame);
    force = ForceEnable;
    tick();
    check(tech->applied == ForceEnable);
    force = InGame;
    tick();
    check(tech->applied == ForceDisable);
    s.dlssgLastSetMode = sl::DLSSGMode::eOff;
    tick();
    check(tech->applied == InGame);
    force = ForceDisable;
    tick();
    check(tech->applied == ForceDisable);
    s.dlssgLastSetMode = sl::DLSSGMode::eDynamic;
    force = InGame;
    for (auto mode : {LowLatencyMode::Reflex, LowLatencyMode::FpsLimiter}) {
        auto exempt = start(mode);
        tick();
        check(exempt->applied == InGame && force == InGame);
    }
    paced = true;
    tech = start(LowLatencyMode::XeLL);
    tick();
    check(tech->applied == InGame && force == InGame);
    paced = false;
    s.dlssgLastSetMode = sl::DLSSGMode::eOn;
    s.dlssgDetectedInterpolationCount = 1;
    tick();
    for (auto selection : {Auto, LowLatencyMode::AntiLag2, LowLatencyMode::Reflex, LowLatencyMode::XeLL}) {
        preference = selection;
        auto target = selection == Auto ? LowLatencyMode::AntiLag2 : selection;
        fail = true;
        start(target);
        check(activeOutput == LowLatencyMode::LatencyFlex && preference == selection);
        failed_time = std::chrono::steady_clock::now() - std::chrono::seconds(9);
        check(desired() == LowLatencyMode::LatencyFlex);
        fail = false;
        failed_time = std::chrono::steady_clock::now() - std::chrono::seconds(10);
        check(desired() == target);
        start(desired());
        check(activeOutput == target && preference == selection);
    }
    // Outside OpenFG the original guard fires once on entry, then accepts a user change.
    s.openFgActive = false;
    s.dlssgDetectedInterpolationCount = 2;
    tech = start(LowLatencyMode::LatencyFlex);
    check(tech->applied == InGame);
    tick();
    check(tech->applied == ForceDisable && force == ForceDisable);
    force = InGame;
    tick();
    check(tech->applied == InGame);
    if (errors) return 1;
    std::puts("OpenFG input: transient guards, manual choices, exemptions and fallback retry passed");
}
""".replace('@STARTUP@', startup).replace('@PRESENT@', present).replace('@RETRY@', retry)

with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp) / 'test'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O2', '-x', 'c++', '-', '-o', test],
                   input=cpp, text=True, check=True)
    subprocess.run([test], check=True)
