#!/usr/bin/env python3
"""2.1.15 P2: the motion-texture sharing experiment's decision and life cycle, against a fake driver (no product
code; tests/motion_share215.h).

Checked: each capability that a real driver must report decides the buffer path on its own; over 20,000 frames with
size changes (A -> B -> A -> C), a GPU that runs 0-3 frames behind and stalls for 50 frames once (a timeout), and
abandoned frames (cancellation), no shared texture is released while a value it was handed is not complete, no frame
is handed twice, every frame takes exactly one path, and the handles return to zero; a refused creation and a removed
device fall back to the buffer path for good without leaking.

  python3 motion_share215.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from run import CXX

ROOT = Path(__file__).resolve().parents[2]

TEST = r'''
#include "motion_share215.h"
#include <cstdio>
#include <cstdlib>
#include <map>
#include <random>
#include <vector>

using namespace MotionShare215;

#define CHECK(x) do { if (!(x)) { std::printf("FAIL %s (line %d)\n", #x, __LINE__); std::exit(1); } } while (0)

struct Fake
{
    std::map<uint64_t, uint64_t> lastSubmitted; // generation -> its last handed value
    std::vector<uint64_t> queued;               // values handed, not yet run
    uint64_t completed = 0, lastValue = 0;
    int handles = 0, creates = 0;
    int refuseAt = -1;   // the n-th Create refuses
    bool lost = false;
    bool Create(uint32_t, uint32_t, uint64_t gen)
    {
        if (creates++ == refuseAt)
            return false;
        handles += 2; // the D3D12 texture's NT handle and the Vulkan import
        lastSubmitted[gen] = 0;
        return true;
    }
    void Submit(uint64_t gen, uint64_t value)
    {
        CHECK(value > lastValue); // never the same work twice
        lastValue = value;
        lastSubmitted[gen] = value;
        queued.push_back(value);
    }
    void Release(uint64_t gen)
    {
        CHECK(lastSubmitted.count(gen));
        CHECK(lost || lastSubmitted[gen] <= completed); // nothing in flight is released
        lastSubmitted.erase(gen);
        handles -= 2;
    }
    uint64_t Completed() const { return completed; }
    bool Lost() const { return lost; }
    void Run(size_t n)
    {
        while (n-- && !queued.empty() && !lost)
        {
            completed = queued.front();
            queued.erase(queued.begin());
        }
    }
    void Drain() { Run(queued.size()); }
};

int main()
{
    // Each capability decides on its own.
    {
        Caps ok { true, true, true, true, true, false, true, true, true };
        CHECK(Decide(ok) == Reason::Ok);
        Caps c = ok; c.vulkan = false; CHECK(Decide(c) == Reason::NoVulkan);
        c = ok; c.externalMemoryWin32 = false; CHECK(Decide(c) == Reason::NoExtension);
        c = ok; c.luidMatches = false; CHECK(Decide(c) == Reason::WrongAdapter);
        c = ok; c.luidValid = false; CHECK(Decide(c) == Reason::WrongAdapter);
        c = ok; c.formatImportable = false; CHECK(Decide(c) == Reason::FormatNotImportable);
        c = ok; c.memoryTypeFound = false; CHECK(Decide(c) == Reason::NoMemoryType);
        c = ok; c.fenceImportable = false; CHECK(Decide(c) == Reason::NoFenceInterop);
        c = ok; c.extentFits = false; CHECK(Decide(c) == Reason::TooLarge);
        c = ok; c.dedicatedOnly = true; CHECK(Decide(c) == Reason::Ok);
        Fake f;
        {
            Share<Fake> s(f, Reason::WrongAdapter);
            for (int i = 0; i < 100; ++i)
                CHECK(s.Frame(2560, 1440) == Share<Fake>::Path::Buffer);
        }
        CHECK(f.creates == 0 && f.handles == 0);
        std::printf("PASS decision: each of 8 capabilities sends the motion through the buffer path on its own; an "
                    "unsupported device creates nothing\n");
    }
    // The long loop.
    {
        Fake f;
        std::mt19937 rng(215);
        uint64_t frames = 0, shared = 0, buffer = 0;
        {
            Share<Fake> s(f, Reason::Ok);
            const uint32_t sizes[4][2] = { { 2560, 1440 }, { 1920, 1080 }, { 2560, 1440 }, { 3840, 2160 } };
            for (int i = 0; i < 20000; ++i)
            {
                const auto& z = sizes[(i / 1500) % 4];
                const bool handOff = i % 97 != 0;
                const auto p = s.Frame(z[0], z[1], handOff);
                ++frames;
                ++(p == Share<Fake>::Path::Shared ? shared : buffer);
                // The GPU: 0-3 frames behind, and a 50-frame stall at 7000.
                if (!(i >= 7000 && i < 7050))
                    f.Run(rng() % 3);
                CHECK(f.handles <= 2 * 4); // at most the current generation and a few retired ones
            }
            const auto& c = s.Counters();
            CHECK(c.shared + c.buffer == frames && c.shared == shared);
            CHECK(c.generations == 14 && s.Sharing());
            std::printf("PASS 20000 frames, 14 size generations (A -> B -> A -> C), GPU 0-3 frames behind with a 50-frame "
                        "stall, every 97th frame abandoned: %llu shared, %llu buffer (abandoned), %llu released after "
                        "their last value completed, nothing released in flight, nothing handed twice\n",
                        (unsigned long long) c.shared, (unsigned long long) c.buffer,
                        (unsigned long long) c.released);
        }
        CHECK(f.handles == 0);
        std::printf("PASS the handles return to zero after the session\n");
    }
    // A refused creation (the third generation) and a removed device.
    {
        Fake f;
        f.refuseAt = 2;
        {
            Share<Fake> s(f, Reason::Ok);
            for (int i = 0; i < 600; ++i)
            {
                s.Frame(i < 200 ? 1920 : i < 400 ? 2560 : 1280, i < 200 ? 1080 : i < 400 ? 1440 : 720);
                f.Run(1);
            }
            CHECK(!s.Sharing() && s.Counters().refused == 1 && s.Counters().buffer == 200);
        }
        CHECK(f.handles == 0);
        Fake g;
        {
            Share<Fake> s(g, Reason::Ok);
            for (int i = 0; i < 1000; ++i)
            {
                if (i == 500)
                    g.lost = true;
                const auto p = s.Frame(2560, 1440);
                CHECK(i < 500 ? p == Share<Fake>::Path::Shared : p == Share<Fake>::Path::Buffer);
                g.Run(1);
            }
            CHECK(!s.Sharing());
        }
        CHECK(g.handles == 0);
        std::printf("PASS a refused creation and a removed device fall back to the buffer path for good, no handle "
                    "left\n");
    }
    return 0;
}
'''


def main():
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 'motion_share215.cpp', Path(tmp) / 'motion_share215'
        src.write_text(TEST, encoding='utf-8')
        subprocess.run(CXX + ['-I', str(ROOT / 'tests'), str(src), '-o', str(exe)], check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
    if r.returncode:
        return 1
    print('PASS motion_share215: decision and life cycle of the P2 experiment against a fake driver')
    return 0


if __name__ == '__main__':
    sys.exit(main())
