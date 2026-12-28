"""Test Present's delayed reference selection and state transitions. --warp adds D3D12 on Windows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'


def portable(tmp):
    present = (AMD / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    methods = present[present.index('    void ReferenceBarriers('):present.index('    bool FlowReady()')]
    frame = present[present.index('    bool Frame(ID3D12Resource* back'):]
    assert frame.count('MochizukiStabilizerStrength.value_or_default()') == 1
    assert frame.count('MochizukiBoilFilter.value_or_default()') == 1
    assert frame.index('MochizukiStabilizerStrength.') < frame.index('MochizukiBoilFilter.') < frame.index(
        'in.frameReuseEligible && strength <= 0.f && boilStrength <= 0.f &&') < frame.index(
        '!ghost503Requested;') < frame.index(
        'result = mochizuki->Record(') < frame.index('result = boil.Record(') < frame.index('if (strength > 0)')
    assert frame.index('if (!WaitForFrame())') < frame.index('references.Rotate(input)') < frame.index(
        'FlowView(0, input.Get(), format, false);') < frame.index('CopyResource(input.Get(), back)')
    assert frame.index('ReferenceBarriers(D3D12_RESOURCE_STATE_COMMON,') < frame.index(
        'koruma->Record(') < frame.index('ReferenceBarriers(D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,')
    assert 'if (!meterFailed && path.Aligned() && SdrBackBuffer(format))' in frame
    assert 'pair.sdr10 = false;' in frame and 'if (!modified || foveated || !pair.Allowed())' in frame
    assert 'bindLate = guard.lateReference && result != nrAnswer;' in frame
    assert 'bindLate ? &BindReference : nullptr, this' in frame
    assert 'match > 0 && path.CanBindLate() && prepareReference()' in frame
    src = r"""
#include "FrameReferences216.h"
#include <atomic>
#include <cassert>
#include <memory>
#include <cstdio>
namespace DlssNr::Backend {
struct MochizukiBackend {
    struct FrameOrigin { uint64_t currentId, sourceId; uint32_t age; bool valid; };
};
}
using Origin = DlssNr::Backend::MochizukiBackend::FrameOrigin;
using D3D12_RESOURCE_STATES = unsigned;
constexpr unsigned common = 0, readOnly = 1;
std::atomic<uint64_t> guardDelayedAt;
uint64_t GetTickCount64() { return 77; }
struct Image {
    static inline int live = 0;
    Image() { ++live; }
    ~Image() { --live; }
    uint64_t id = 0;
    unsigned state = common;
};
struct Texture {
    std::unique_ptr<Image> p;
    Image* Get() const { return p.get(); }
    explicit operator bool() const { return p != nullptr; }
    void Reset() { p.reset(); }
};
using Ring = LemmySdr::FrameReferences<Texture>;
Texture make() { return Texture{std::make_unique<Image>()}; }
auto size32 = [] { return 32ull << 20; };
struct Guard {
    Image* bound = nullptr;
    void RebindFrame(Image* source) { bound = source; }
};
struct Context {
    Ring references;
    Texture input = make();
    Guard guard, *koruma = &guard;
    struct Cmd { int Get() { return 0; } } cmd;
    void Transition(int, Image* image, unsigned from, unsigned to) {
        assert(image && image != input.Get() && image->state == from);
        image->state = to;
    }
""" + methods + r"""
    void submit(Origin o, uint64_t expected) {
        assert(references.Prepare(size32, make));
        assert(Image::live == 3);
        const bool rotating = references.current != 0;
        assert(references.Rotate(input) == rotating);
        assert(input.Get()->state == common);
        input.Get()->id = o.currentId;
        input.Get()->state = readOnly;
        ReferenceBarriers(common, readOnly);
        for (unsigned i = 0; i < 2; ++i) {
            Image* image = references.previous[i].Get();
            if (references.ids[i]) assert(image->state == readOnly && image->id == references.ids[i]);
            else assert(image->state == common);
        }
        ReferenceBarriers(readOnly, common);
        input.Get()->state = common;
        BindReference(this, o); // list closed, prior to consumer execution
        assert(bool(guard.bound) == bool(expected));
        if (expected) assert(guard.bound->id == expected);
        assert(guardDelayedAt.load() == (expected ? 0 : 77));
    }
};
int main() {
    static_assert(Ring::maxBytes == (64ull << 20));
    for (uint64_t n : {uint64_t(0), (uint64_t(32) << 20) + 1, UINT64_MAX}) {
        Ring r;
        assert(!r.Prepare([=]{ return n; }, []{ assert(false); return make(); }));
        assert(!r.Prepare(size32, make) && Image::live == 0);
    }
    for (int failure : {1, 2}) {
        Ring r;
        int calls = 0;
        assert(!r.Prepare(size32, [&]{ if (++calls == failure) throw 1; return make(); }));
        assert(!r.Prepare(size32, make) && calls == failure && !Image::live);
        r.Reset();
        assert(r.Prepare(size32, make) && Image::live == 2);
        assert(r.Prepare([]() -> uint64_t { assert(false); }, make));
    }
    assert(!Image::live);
    Context c;
    c.submit({1, 0, 0, false}, 0);  // warm-up still saves its source
    c.submit({2, 1, 1, true}, 1);
    c.submit({3, 1, 2, true}, 1);
    c.submit({4, 1, 3, true}, 0);
    c.submit({5, 4, 2, true}, 0);
    c.submit({6, 7, 1, true}, 0);
    c.submit({7, 0, 0, true}, 0);
    c.submit({}, 0); // failed enqueue or no runtime API
    c.submit({8, 7, 1, true}, 0);
    c.submit({10, 8, 2, true}, 0); // missing 9
    c.submit({11, 10, 1, true}, 10);
    c.references.Invalidate();
    c.submit({12, 11, 1, true}, 0);
    c.submit({13, 11, 2, true}, 0);
    c.references.Reset();
    assert(Image::live == 1);
    c.submit({14, 13, 1, true}, 0);
    c.submit({15, 15, 0, true}, 15);
    uint32_t rng = 237;
    for (uint64_t id = 16; id < 100016; ++id) {
        rng = 1664525u * rng + 1013904223u;
        const auto age = rng % 3u;
        c.submit({id, id - age, age, true}, id - age);
    }
    std::puts("PASS references216: 100000 routed frames, missing IDs, warm-up, gaps, reset, barriers, 64 MiB cap");
}
"""
    exe = tmp / 'references216'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(AMD),
                    '-x', 'c++', '-', '-o', str(exe)], input=src, text=True, cwd=tmp, check=True)
    subprocess.run([str(exe)], cwd=tmp, check=True)


def warp(tmp):
    exe = tmp / 'references216.exe'
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                    '/I' + str(AMD), str(ROOT / 'tests/references216_win.cpp'), '/Fe:' + str(exe),
                    '/Fo:' + str(tmp) + os.sep], cwd=tmp, check=True)
    if agility := os.environ.get('WARP214_AGILITY_DIR'):
        shutil.copytree(agility, tmp / 'D3D12')
    subprocess.run([str(exe)], cwd=tmp, check=True, timeout=240)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--warp', action='store_true')
    with TemporaryDirectory() as folder:
        (warp if parser.parse_args().warp else portable)(Path(folder))
