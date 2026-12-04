#!/usr/bin/env python3
"""1.1.9.1: "Frame count jumped too much!" is not written on every second present again.

Frames started while nothing dispatches (FG inactive or paused, a frame without guides) meet the resync in
IFGFeature::StartNewFrame every other frame. Lemmylevni 1.1.7 wrote the warning only while FG generates and at most
every 10 s with a count (FgWarningLimiter); the 1.1.8 port (OpenNR's IFGFeature) wrote it on every hit.

The production StartNewFrame, IsActive and IsPaused run on a stand-in class with the real FgWarningLimiter.
GREEN: 600 undispatched frames with FG inactive write no warning; 600 with FG active write one line (the 10 s window)
carrying the count; the resync itself is unchanged (the next dispatch is the next frame). RED (--source with the
1.1.9 file): about 300 warning lines.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/framegen/IFGFeature.cpp')
args = p.parse_args()
src = args.source.read_text(encoding='utf-8')


def function(sig):
    start = src.index(sig)
    depth, i = 0, src.index('{', start)
    for j in range(i, len(src)):
        depth += (src[j] == '{') - (src[j] == '}')
        if depth == 0:
            return src[start:j + 1]


bodies = '\n'.join(function(s) for s in ('UINT64 IFGFeature::StartNewFrame()', 'bool IFGFeature::IsActive()',
                                          'bool IFGFeature::IsPaused()'))

driver = r'''
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <set>
#include <stdexcept>
#include <string>
#include "framegen/FgWarningLimiter.h"
using UINT64 = uint64_t;
static int warnings = 0; static std::string lastWarning;
template <class... A> static void Warn(const char* f, A...) { ++warnings; lastWarning = f; }
#define LOG_WARN(...) Warn(__VA_ARGS__)
#define LOG_DEBUG(...) ((void)0)
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
constexpr int BUFFER_COUNT = 4;
struct IFGFeature {
    UINT64 _frameCount = 0, _lastDispatchedFrame = 0, _targetFrame = 0;
    bool _isActive = false, _waitingNewFrameData = false;
    std::set<int> _resourceReady[BUFFER_COUNT]; bool _waitingExecute[BUFFER_COUNT] {}, _noUi[BUFFER_COUNT] {},
        _noDistortionField[BUFFER_COUNT] {}, _noHudless[BUFFER_COUNT] {};
    int newFrames = 0;
    int GetIndex() { return int(_frameCount % BUFFER_COUNT); }
    void NewFrame() { ++newFrames; }
    UINT64 StartNewFrame(); bool IsActive(); bool IsPaused();
};
@@BODIES@@
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    IFGFeature active; active._isActive = true;
    for (int i = 0; i < 600; ++i) active.StartNewFrame();
    const int activeLines = warnings;
    if (!green) {
        Require(activeLines > 100, "RED: unexpected");
        std::printf("RED: %d warning lines for 600 undispatched frames\n", activeLines); return 0;
    }
    Require(activeLines == 1 && lastWarning.find("count=") != std::string::npos,
            "FG active: one line per 10 s window, with the count");
    Require(active._lastDispatchedFrame >= active._frameCount - 2 && active.newFrames == 600, "resync unchanged");
    warnings = 0;
    IFGFeature inactive;
    for (int i = 0; i < 600; ++i) inactive.StartNewFrame();
    Require(warnings == 0, "FG inactive: no warning");
    IFGFeature paused; paused._isActive = true; paused._targetFrame = 100000;
    for (int i = 0; i < 600; ++i) paused.StartNewFrame();
    Require(warnings == 0, "FG paused: no warning");
    // In step (dispatching each frame): never a resync
    IFGFeature live; live._isActive = true;
    live.StartNewFrame();
    for (int i = 0; i < 100; ++i) { live._lastDispatchedFrame = live._frameCount; live.StartNewFrame(); }
    Require(live._lastDispatchedFrame == live._frameCount - 1, "a dispatching FG is not resynced");
    std::puts("GREEN: frame jump warnings only while FG generates, at most one line per 10 s");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'jump.cpp'
    cpp.write_text(driver.replace('@@BODIES@@', bodies))
    exe = Path(tmp) / 'jump'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-I' + str(ROOT / 'OptiScaler'), str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
