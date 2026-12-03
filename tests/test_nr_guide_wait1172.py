#!/usr/bin/env python3
"""1.1.7.2: the Present wait for the previous NR/guide frame, run from the production source.

The block from `cutDeadline=orderedFg && F5Requested();` to `nrOnlyBusySince=0;` in
OptiScaler/dlssnr/amd/PresentExperimental.h decides, on every Present, whether the
previous frame's NR and guide work has finished, how long the CPU may wait for it and
whether this frame's NR and guides are skipped. The block is extracted unchanged and
compiled against a simulated clock and fence (CPU only, no GPU).

--source selects the PresentExperimental.h to test. --mode red must reproduce the
1.1.7.1 behaviour (exactly the cases in REQUIRED_RED fail); --mode green must pass all.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_RED = {
    'guide frame, default wait, previous frame 20 ms late is processed',
    'guide frame, default wait, previous frame 60 ms late is processed',
    'guide frame, default wait, a GPU hang still stops NR after 4 s',
    'guide frame, cap 4000 restores the full wait',
}

HARNESS = r'''
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <string>
#include <utility>
#include "telemetry/FramePacing.h"
typedef unsigned long DWORD; typedef unsigned long long ULONGLONG; typedef std::uint64_t UINT64;
static std::uint64_t nowNs = 0;           // simulated CPU clock
static std::uint64_t doneAtNs = 0;        // when the previous frame's GPU work completes
static bool hung = false;
static ULONGLONG GetTickCount64() { return nowNs / 1000000u; }
namespace AmdPresentExperimental::MotionEvidence {
@REMAINING@
}
using namespace AmdPresentExperimental;
namespace NC {
enum class Outcome { Off, Stopped, Timeout, QueueBusy, Proceed };
inline std::uint64_t CpuNowNs() { return nowNs; }
struct CpuSpan { std::uint64_t& out; std::uint64_t start = nowNs; ~CpuSpan() { out = (nowNs - start) / 1000; } };
}
namespace Lemmylevni::Diagnostics::HostProgress { enum class Phase { NrFrameWait };
template<class D, class F> auto Call(Phase, D, F&& f) { return f(); } }
namespace Lemmylevni::Measure { enum class Counter { NrTimedOut, NrCapSkip, NrQueueBusy }; inline unsigned counts[3]{};
inline void Count(Counter c) { ++counts[static_cast<int>(c)]; } }
enum class GuideDetail { FramePriorWait, PostFenceRead, FrameFenceRead };
namespace GuideProgress { template<class F> auto Call(GuideDetail, F&& f) { return f(); } }
struct Cfg { struct V { int v; int value_or_default() const { return v; } } NrQueueBudgetMs{-1}, NrPresentWaitCapMs{100}; };
static Cfg cfg;
namespace Config { inline Cfg* Instance() { return &cfg; } }
struct Fence { std::uint64_t serial = 1; std::uint64_t GetCompletedValue() const { return !hung && nowNs >= doneAtNs ? serial : serial - 1; } };
struct Observation { std::uint64_t cpuStartNs = 0, waitUs = 0; std::uintptr_t context = 1; NC::Outcome outcome = NC::Outcome::Proceed; };
struct Owner {
    using namespace_dummy = int;
    bool guides = false, orderedFg = false, f5 = false, cutDeadline = false;
    unsigned liveGuideBudget = 0; std::uint64_t liveGuideStart = 0;
    std::uint64_t serial = 1, postSerial = 0; bool frameSubmissionUnconfirmed = false, postSubmissionUnconfirmed = false;
    Fence fenceObject; Fence* fence = &fenceObject; Fence* postFence = nullptr;
    ULONGLONG nrOnlyBusySince = 0; std::string status; int timedOut = 0;
    Observation observation;
    bool F5Requested() const { return f5; }
    void TimedOut(const char*) { ++timedOut; }
    bool WaitForFrame(DWORD ms) {
        if (!hung && nowNs >= doneAtNs) return true;
        if (!ms) return false;
        const std::uint64_t until = nowNs + std::uint64_t(ms) * 1000000u;
        if (!hung && doneAtNs <= until) { nowNs = doneAtNs; return true; }
        nowNs = until; return false;
    }
    bool Decide() {
        auto& observation = this->observation;
@BLOCK@
        return true;
    }
};
struct Result { bool proceeded; NC::Outcome outcome; double waitedMs; unsigned budget; };
static Result Run(Owner& o, double lateMs) {
    o.observation = {}; o.observation.cpuStartNs = nowNs; o.status.clear();
    doneAtNs = nowNs + std::uint64_t(lateMs * 1e6);
    const auto start = nowNs; const bool ok = o.Decide();
    return { ok, o.observation.outcome, (nowNs - start) / 1e6, o.liveGuideBudget };
}
static int failures = 0;
static void Check(bool ok, const char* name) { std::printf("%s %s\n", ok ? "PASS" : "FAIL", name); if (!ok) ++failures; }
int main() {
    {   Owner o; o.guides = true; auto r = Run(o, 5);
        Check(r.proceeded && r.waitedMs <= 5.01, "guide frame, default wait, previous frame done in 5 ms is processed"); }
    {   Owner o; o.guides = true; auto r = Run(o, 20);
        Check(r.proceeded, "guide frame, default wait, previous frame 20 ms late is processed"); }
    {   Owner o; o.guides = true; o.f5 = true; o.orderedFg = true; auto r = Run(o, 60);
        Check(r.proceeded, "guide frame, default wait, previous frame 60 ms late is processed"); }
    {   Owner o; o.guides = true; auto r = Run(o, 150);
        Check(!r.proceeded && r.outcome == NC::Outcome::QueueBusy && r.waitedMs <= 100.5,
              "guide frame, default wait, beyond the cap the frame is skipped, not waited for indefinitely"); }
    {   cfg.NrQueueBudgetMs.v = 8; Owner o; o.guides = true; auto r = Run(o, 20);
        Check(!r.proceeded && r.outcome == NC::Outcome::QueueBusy && r.waitedMs <= 8.5,
              "guide frame, user limit 8 ms is respected (skip)"); cfg.NrQueueBudgetMs.v = -1; }
    {   cfg.NrPresentWaitCapMs.v = 4000; Owner o; o.guides = true; auto r = Run(o, 300);
        Check(r.proceeded, "guide frame, cap 4000 restores the full wait"); cfg.NrPresentWaitCapMs.v = 100; }
    {   Owner o; auto r = Run(o, 20);
        Check(r.proceeded, "NR-only frame, default wait, previous frame 20 ms late is processed"); }
    {   Owner o; o.guides = true; hung = true; bool stopped = false;
        for (int frame = 0; frame < 200 && !stopped; ++frame) { auto r = Run(o, 0); stopped = r.outcome == NC::Outcome::Timeout; }
        hung = false;
        Check(stopped && o.timedOut == 1, "guide frame, default wait, a GPU hang still stops NR after 4 s"); }
    return failures ? 1 : 0;
}
'''


def extract(text):
    start = text.index('        cutDeadline=orderedFg && F5Requested();')
    end = text.index('        nrOnlyBusySince=0;\n        const bool useLayers', start)
    block = text[start:end]
    remaining = re.search(r'inline unsigned RemainingMs\(.*?\n}\n', (ROOT / 'OptiScaler/dlssnr/amd/MotionEvidence.h').read_text(), re.S)
    return block, remaining.group(0)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--mode', choices=('red', 'green'), required=True)
    p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h')
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    block, remaining = extract(a.source.read_text())
    source = HARNESS.replace('@BLOCK@', block).replace('@REMAINING@', remaining)
    cpp = a.out / f'guide_wait_{a.mode}.cpp'
    cpp.write_text(source)
    binary = a.out / f'guide_wait_{a.mode}'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wno-unused-variable', '-Wno-unused-local-typedefs',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(ROOT / 'OptiScaler'),
                    str(cpp), '-o', str(binary)], check=True)
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    print(run.stdout + run.stderr)
    failed = {line[5:] for line in run.stdout.splitlines() if line.startswith('FAIL ')}
    (a.out / f'{a.mode}.json').write_text(json.dumps({'mode': a.mode, 'source': str(a.source), 'exit': run.returncode,
                                                      'failed': sorted(failed), 'gpu_executed': False}, indent=2) + '\n')
    if a.mode == 'green':
        return run.returncode
    if failed != REQUIRED_RED:
        print('RED mismatch: expected exactly', sorted(REQUIRED_RED), 'got', sorted(failed))
        return 1
    print('RED reproduced')
    return 0


if __name__ == '__main__':
    sys.exit(main())
