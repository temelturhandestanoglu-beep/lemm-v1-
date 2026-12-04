#!/usr/bin/env python3
"""1.1.8: withheld guides keep XeMFG/ANR running with a reset instead of Off/On (OpenNR policy).

BO2 at 4K with NR (logs of 2026-12-03): the GPU fell behind, F5 withheld a frame's guides
every few frames (late decision or cut) and the D3D11 bridge switched the provider Off and
On again each time: about 15 ANR Off/On switches in 5 s, XeMFG flip metering re-created
10 times in 7 s, Present 80-140 ms at every switch.

RED  (--source = 1.1.7.2 bridge): the production decision block switches Off on every gap.
GREEN (this tree): any run of withheld frames keeps FG on with a reset (as OpenNR never switches
FG off over guide quality); a cross-queue reader or a frame without its own textures still take
the Off path.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp')
args = p.parse_args()

text = args.source.read_text(encoding='utf-8')
has_gap = '        const bool guidesUsable = ready ||' in text
if args.mode == 'green':
    assert has_gap, 'the bridge has no short-gap decision'
    start = text.index('        const bool guidesUsable = ready ||')
else:
    assert not has_gap, 'RED source already has the 1.1.7.3 decision'
    start = text.index('        const bool usable = ready || (guides.lowConfidence && guides.motion && guides.depth);')
end = text.index('        const bool interpolationReset', start)
block = text[start:end]
if args.mode == 'red':
    block += '        const bool resetOnly = false;\n'

driver = r'''
#include <cstdint>
#include <cstdio>
#include <stdexcept>
struct ID3D12CommandQueue {} producer, foreign;
struct Tex {};
struct Ptr { Tex* p=nullptr; explicit operator bool() const { return p!=nullptr; } };
struct Guides { struct { struct { std::uint64_t sampleSerial=0; } confidence; } estimate;
                Ptr motion, depth, resetOnlyMotion, resetOnlyDepth; bool lowConfidence=false, reset=false, bridgeReset=false; };
struct Fg { bool active=true, paused=false; ID3D12CommandQueue* q=&producer;
            bool IsActive() const { return active; } bool IsPaused() const { return paused; }
            ID3D12CommandQueue* GetCommandQueue() const { return q; } };
struct XeReader : Fg { ID3D12CommandQueue* r=&producer; ID3D12CommandQueue* GuideReadQueue(void*) { return r; } };
struct Opt { bool v=true; bool value_or_default() const { return v; } };
struct ConfigT { Opt FGEnabled; bool IsFGEnabled() const { return true; } };
static ConfigT cfg;
struct Config { static ConfigT* Instance() { return &cfg; } };
struct StateT { bool fgChanged=false, isShuttingDown=false; };
static StateT st;
struct State { static StateT& Instance() { return st; } };
namespace Lemmylevni::Measure { enum class Counter { GuideGapReset }; static unsigned gaps=0;
    inline void Count(Counter) { ++gaps; } }
static std::uint64_t nowMs=0;
static std::uint64_t GetTickCount64() { return nowMs; }
static Tex tex;

struct Bridge {
    Fg fgObject; Fg* _fg=&fgObject; void* _fgSwapChain=nullptr; bool fgOn=true; // 1.1.8: FG (or OpenFG) switch
    XeReader reader; XeReader* xeReader=nullptr; ID3D12CommandQueue* fgReadQueue=nullptr;
    // Returns true when the provider keeps generating on this frame (no Off switch).
    bool Frame(bool ready, bool ownTextures, std::uint64_t sampleSerial, bool& reset) {
        fgOn = Config::Instance()->FGEnabled.value_or_default(); // the bridge reads [FrameGen] Enabled (or OpenFG's)
        Guides guides; guides.estimate.confidence.sampleSerial=sampleSerial;
        if (ready) { guides.motion.p=guides.depth.p=&tex; }
        else if (ownTextures) { guides.resetOnlyMotion.p=guides.resetOnlyDepth.p=&tex; }
@@BLOCK@@
        // The tag block below the decision resets the provider from guides.reset/bridgeReset.
        reset = resetOnly && guides.reset && guides.bridgeReset && guides.motion && guides.depth;
        if (resetOnly && !reset) throw std::runtime_error("reset-only frame without reset flags or textures");
        return usable;
    }
};

static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }

// Count Off switches over a frame pattern: 'r' usable, 'g' withheld with own textures.
static unsigned Offs(Bridge& b, const char* pattern, unsigned frameMs, unsigned* resets=nullptr) {
    unsigned offs=0; bool on=true;
    for (const char* c=pattern; *c; ++c) {
        nowMs += frameMs; bool reset=false;
        const bool keeps=b.Frame(*c=='r', *c=='g', 0, reset);
        if (resets && reset) ++*resets;
        if (on && !keeps) ++offs;
        on = keeps;
    }
    return offs;
}

int main(int argc, char** argv) {
    const bool green = argc > 1 && argv[1][0] == 'g';
    // BO2 4K: ~30 fps base, single or double withheld frames between usable runs.
    const char* bo2 = "rrrrgrrrggrrrrrgrrrgrrrrrrggrrrgrrrrgrrrrrrgrrgrrrrrgrrrggrrrr";
    {
        Bridge b; unsigned resets=0;
        const unsigned offs=Offs(b, bo2, 33, &resets);
        std::printf("short gaps: Off switches=%u reset frames=%u\n", offs, resets);
        if (green) { Require(offs==0, "short gaps still switch the provider Off");
                     Require(resets==14, "every withheld frame must carry an interpolation reset"); }
        else Require(offs>=10, "RED model did not reproduce the Off/On storm");
    }
    if (!green) { std::puts("RED: 1.1.7.2 switches FG Off on every withheld frame"); return 0; }
    {
        // A sustained gap (40 frames, 1.3 s): still no Off; every frame carries a reset (OpenNR policy).
        Bridge b; unsigned resets=0;
        std::string_view longGap = "rrrrggggggggggggggggggggggggggggggggggggggggrrrr";
        std::string pattern(longGap);
        const unsigned offs=Offs(b, pattern.c_str(), 33, &resets);
        std::printf("long gap: Off switches=%u reset frames=%u\n", offs, resets);
        Require(offs==0, "a sustained gap switched frame generation Off");
        Require(resets==40, "every withheld frame of a sustained gap must carry a reset");
    }
    {
        // No own textures: Off as before.
        Bridge b; Require(Offs(b, "rrrxrrr", 33)==1, "a frame without its own textures must not be tagged");
    }
    {
        // XeFG reading on a different queue than NR's producer: not tagged (no cross-queue ordering for it).
        Bridge b; b._fg=&b.reader; b.xeReader=&b.reader; b.fgReadQueue=&foreign; b.reader.r=&foreign;
        bool reset=false; nowMs+=33;
        Require(!b.Frame(false, true, 7, reset) && !reset, "cross-queue reader was given reset-only guides");
    }
    {
        // Same-queue XeFG reader with an ordered sample: tagged with a reset.
        Bridge b; b._fg=&b.reader; b.xeReader=&b.reader; b.fgReadQueue=&producer;
        bool reset=false; nowMs+=33;
        Require(b.Frame(false, true, 7, reset) && reset, "same-queue XeFG reader lost the short-gap hold");
    }
    {
        // Frame generation switched off in the menu: no reset-only frames.
        Bridge b; cfg.FGEnabled.v=false; bool reset=false; nowMs+=33;
        Require(!b.Frame(false, true, 0, reset) && !reset, "reset-only frames with frame generation off");
        cfg.FGEnabled.v=true;
    }
    std::puts("GREEN: withheld guides keep FG on with a reset; only missing textures switch Off");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'guide_gap.cpp'
    body = driver.replace('@@BLOCK@@', block)
    if 'string_view' in body:
        body = '#include <string>\n#include <string_view>\n' + body
    src.write_text(body)
    exe = Path(tmp) / 'guide_gap'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-variable',
                    '-Wno-unused-parameter', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-I', str(ROOT / 'OptiScaler'), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)

if args.mode == 'green':
    bridge = text
    decision = bridge[start:]
    assert decision.index('guides.reset = guides.bridgeReset = true;') < decision.index('const bool interpolationReset'), \
        'the reset must be set before the bridge derives interpolationReset'
    tag = bridge[bridge.index('if (usable && readerMatches'):]
    tag = tag[:tag.index('    // The game-facing DX11 swapchain is never presented in this wrapper.')]
    # 1.1.8 (OpenNR feeding): a withheld frame always resets; OpenFG keeps its history over optical-flow cuts
    assert '_fg->SetReset((interpolationReset && !openFg) || resetOnly);' in tag
    assert 'resource.resource = guides.motion.Get();' in tag and 'resource.resource = guides.depth.Get();' in tag
    # Only a frame with no guide textures at all switches FG off (OpenNR: !ready -> Deactivate)
    assert '            if (!usable && _fg->IsActive())\n                _fg->Deactivate();' in bridge
    # No present-time guide-safety gate is left that could switch FG off and on
    for gone in ('PauseForMissingHostGuides', 'SkipPresentAdmission', 'HostGuidePresentSafe', 'DanielPresentSafe',
                 'PrepareDanielPresentation'):
        assert gone not in bridge, gone
    present = (ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text(encoding='utf-8')
    keep = 'if(!guides->motion && ownMotion && ownDepth){guides->resetOnlyMotion=ownMotion;guides->resetOnlyDepth=ownDepth;}'
    assert present.count(keep) == 2, 'both F5 export sites must keep this frame\'s own textures for a reset'
    assert 'exported.receiptStatus==Rejection::ProducerPending)){resetOnlyMotion=motion;resetOnlyDepth=depth;}' in present, \
        'an FFX export rejected for timing (BO2 4K, provider=ffx) must keep its own pair for a reset'
    assert 'kısa kılavuz boşluğu FG açık=' in present
    host = (ROOT / 'tools/dx9-x86/host.cpp').read_text(encoding='utf-8')
    assert 'hr == DXGI_ERROR_WAS_STILL_DRAWING && attempt < 100' in host, 'dx9 host still gives up on a busy resize'
    print('GREEN: tagging, telemetry and dx9 host resize retry checked')
