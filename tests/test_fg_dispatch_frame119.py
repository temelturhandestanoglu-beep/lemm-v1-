#!/usr/bin/env python3
"""1.1.9 (#392: janblade 0dbb14ce + 442fbed5, upstream 7c261a8c + 4a7795ae2): one rule picks the next FG frame.

The production IFGFeature::GetIndexWillBeDispatched, GetDispatchIndex and NextDispatchFrame run on a stand-in class.
GREEN: the slot the present callbacks and the HUD fix write to (GetIndexWillBeDispatched) is the slot dispatched next
(GetDispatchIndex) in every case, a skip to the current frame also when only velocity/UI/hudless is tagged there, and
after (re)activation (_lastDispatchedFrame = 0) the first dispatch is the current frame, not frame 1.
RED (--source with the 1.1.8 file): the two disagree / the first dispatch after activation is frame 1.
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
    if sig not in src:
        return ''
    start = src.index(sig)
    depth, i = 0, src.index('{', start)
    for j in range(i, len(src)):
        depth += (src[j] == '{') - (src[j] == '}')
        if depth == 0:
            return src[start:j + 1]


bodies = '\n'.join(function(s) for s in ('int IFGFeature::GetIndexWillBeDispatched()',
                                          'int IFGFeature::GetDispatchIndex(UINT64& willDispatchFrame)',
                                          'UINT64 IFGFeature::NextDispatchFrame()'))

driver = r'''
#include <cstdint>
#include <cstdio>
#include <set>
#include <stdexcept>
#define LOG_DEBUG(...) ((void)0)
using UINT64 = uint64_t;
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
constexpr int BUFFER_COUNT = 4;
enum class FG_ResourceType { Depth, Velocity, UIColor, HudlessColor };
struct Opt { int v; int value_or_default() const { return v; } };
struct Config { Opt FGAllowedFrameAhead { 1 }; static Config* Instance() { static Config c; return &c; } };
struct State { UINT64 fgLastFrame = 0; static State& Instance() { static State s; return s; } };
struct IFGFeature {
    UINT64 _frameCount = 0, _lastDispatchedFrame = 0, _lastFGFrame = 0;
    std::set<std::pair<int, int>> tagged;
    int GetIndex() { return int(_frameCount % BUFFER_COUNT); }
    bool HasResource(FG_ResourceType t, int index = -1) {
        if (index < 0) index = GetIndex(); return tagged.count({ int(t), index }) != 0; }
    int GetIndexWillBeDispatched();
    int GetDispatchIndex(UINT64& willDispatchFrame);
    UINT64 NextDispatchFrame();
};
@@BODIES@@
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    // Behind by more than the allowed frames, only velocity tagged at the current slot
    IFGFeature fg; fg._frameCount = 10; fg._lastDispatchedFrame = 7;
    fg.tagged.insert({ int(FG_ResourceType::Velocity), fg.GetIndex() });
    const int expected = fg.GetIndexWillBeDispatched();
    UINT64 frame = 0; const int dispatched = fg.GetDispatchIndex(frame);
    if (!green) {
        IFGFeature a; a._frameCount = 10; a._lastDispatchedFrame = 0;
        a.tagged.insert({ int(FG_ResourceType::Velocity), a.GetIndex() });
        UINT64 f = 0; a.GetDispatchIndex(f);
        Require(expected != dispatched || f == 1, "RED: 1.1.8 disagrees or starts at frame 1");
        std::puts("RED: write slot and dispatch slot disagree / first dispatch after activation is frame 1"); return 0;
    }
    Require(expected == dispatched && frame == 10, "velocity-only skip: writers and dispatch use the current slot");
    // After (re)activation, nothing tagged yet
    for (UINT64 now : { UINT64(5), UINT64(10), UINT64(123) }) {
        IFGFeature a; a._frameCount = now; a._lastDispatchedFrame = 0;
        const int w = a.GetIndexWillBeDispatched(); UINT64 f = 0; const int d = a.GetDispatchIndex(f);
        Require(f == now && w == d, "first dispatch after activation is the current frame");
    }
    // In step: next frame; already dispatched this frame: -1
    for (UINT64 last = 1; last < 40; ++last)
        for (UINT64 ahead = 0; ahead < 4; ++ahead) {
            IFGFeature a; a._frameCount = last + ahead; a._lastDispatchedFrame = last;
            for (int t = 0; t < 4; ++t) if ((last + ahead + t) % 3 == 0) a.tagged.insert({ t, a.GetIndex() });
            const int w = a.GetIndexWillBeDispatched(); UINT64 f = 0; const int d = a.GetDispatchIndex(f);
            if (ahead == 0) { Require(d == -1, "same frame: nothing to dispatch"); continue; }
            Require(w == d, "GetIndexWillBeDispatched is the slot dispatched next");
            Require(a._lastDispatchedFrame == f && (f == last + 1 || f == last + ahead), "cursor moves to the pick");
        }
    std::puts("GREEN: one rule picks the next FG frame, the current one after activation");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'dispatch.cpp'
    cpp.write_text(driver.replace('@@BODIES@@', bodies))
    exe = Path(tmp) / 'dispatch'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-misleading-indentation',
                    '-Wno-type-limits', '-Wno-sign-compare', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(cpp), '-o',
                    str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
