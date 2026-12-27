"""10-bit Rec.709 profile migration, explicit matching and Frame Reuse eligibility.
The retired scene shader is still requested only by the isolated WARP probe.
Run --cpu on Linux for the actual admission code, native packet fixtures and quantizer bounds.
No game, driver, new shader source or in-product setting is required.
"""
from pathlib import Path
import argparse
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
W, H = 1024, 48
TEN, BLACK, LIGHT, PROBE = 256, 512, 1024, 2048
BOTH = BLACK | LIGHT


def gate():
    # Compile the product colour-space predicate, setting assignments and ScenePath.
    # Terminal Present with no upscaler. Vary Frame Reuse, requested corrections and SDR depth.
    present = (AMD / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    guard = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    assert 'if (!SdrBackBuffer(desc.Format))' in present
    assert 'if (desc.SampleDesc.Count != 1 || desc.MipLevels != 1 || desc.ArraySize != 1 || !SdrBackBuffer(sharedFormat))' in present
    assert 'if (desc.SampleDesc.Count != 1 || !SdrBackBuffer(twin))' in present
    assert 'guard, f.reset' in present
    start = present.index('inline bool SdrBackBuffer(')
    predicate = present[start:present.index('\n}', start)+2]
    start = present.index('            const bool backendMayLag =')
    settings = present[start:present.index('            ID3D12Resource* const nrAnswer = result;', start)]
    start = guard.index('    struct Settings\n')
    fields = guard[start:guard.index('\n    };', start)+7]
    return r"""
#include "SceneSdr.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
namespace DlssNr { namespace Backend {
enum class MochizukiPlace { Legacy, Present };
MochizukiPlace MochizukiPlacementNow() { return MochizukiPlace::Legacy; }
} }
namespace Admission213 {
namespace PresentOutput {
struct { DXGI_FORMAT format; struct { int dxgiColorSpace; bool valid; } space; bool initialSdr = false; } current;
}
struct State {
    void* currentFeature = nullptr;
    static State& Instance() { static State s; return s; }
};
bool IsTarget() { return true; }
template<class T> struct Value { T v{}; T value_or_default() const { return v; } };
struct Config {
    bool LemmyMatchMigrated = false;
    Value<float> MochizukiRenoFastStrength{2.f};
    Value<float> LemmyLevelMatch, LemmyHudGuard, LemmyToneFidelity, LemmyColourFidelity;
    Value<bool> LemmyAdaptiveBlack, LemmyLightColour, LemmyDither, LemmyGuardTemporal, LemmyGuardHalo, MochizukiFrameReuse;
    Value<unsigned> MochizukiRenoFastVariant;
    Value<bool> MochizukiRenoFastSade, MochizukiRenoFastUseExtrapolation;
    Value<unsigned> MochizukiRenoSourceEncoding, MochizukiFrameReuseMode, MochizukiRenoPassesMode, MochizukiRenoFastMethod;
};
""" + predicate + '\n' + fields + r"""
template<class T> bool Select(T& guard, DXGI_FORMAT format, int space, bool temporal, int mode,
                              const Config* profile = nullptr, bool* warning = nullptr,
                              bool referenceVerified = false, bool valid = true, bool mayLag = false, bool* admitted = nullptr,
                              bool dualHaloApplied = false) {
    PresentOutput::current = {format, {space, valid}};
    // The exhaustive settings test checks BOTH admission and the downstream
    // controls, even for synthetic frames now rejected before the guard runs.
    if (admitted) *admitted = SdrBackBuffer(format);
    else if (!SdrBackBuffer(format)) return false;
    struct Backend { bool lag; bool MayShowDelayed() const { return lag; } } backend {mayLag};
    const auto* mochizuki = &backend;
    struct { bool terminalImage = true; } in;
    Config cfg;
    // The historical WARP fixtures are 2.1.15 profiles without an explicit level match.
    cfg.LemmyDither.v = guard.dither;
    cfg.LemmyGuardTemporal.v = temporal;
    cfg.LemmyToneFidelity.v = guard.tone;
    cfg.LemmyColourFidelity.v = guard.colour;
    cfg.LemmyAdaptiveBlack.v = (mode & 512) != 0;
    cfg.LemmyLightColour.v = (mode & 1024) != 0;
    cfg.LemmyMatchMigrated = true;
    if (profile) cfg = *profile;
    guard = {};  // Product starts with an empty Settings for each frame.
    const auto prepareReference = [&]() { return referenceVerified; };
""" + settings + r"""
    if (warning) *warning = guardDelayed;
    return true;
}
void Test() {
    for(int m=0;m<2048;m+=512) for(int t=0;t<=1;++t) for(int tone=0;tone<=1;++tone) {
        for(auto f : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM }) {
            Settings s;
            s.tone = .25f * tone;
            bool eligible = f != DXGI_FORMAT_R10G10B10A2_UNORM;
            assert(Select(s,f,DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709,t!=0,m));
            assert(s.adaptiveBlack == (eligible && (m & 512)));
            assert(s.lightColour == (eligible && (m & 1024)));
            assert(s.levelMatch == 0.f);
            assert(s.temporal == (eligible && t));
            assert(s.tone == .25f * tone);
            if (!eligible) {
                assert(!Select(s,f,DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020,t!=0,m));
                assert(!Select(s,f,DXGI_COLOR_SPACE_RGB_STUDIO_G22_NONE_P709,t!=0,m));
            }
        }
    }
    // Explicit 0 disables both paths. A legacy profile must not start the new shader, even if a stale
    // non-zero value is injected. Only verified frames in the known bidirectional modes can bind late.
    unsigned checked = 0;
    for (auto f : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM })
    for (int mask = 0; mask < 512; ++mask)
    for (unsigned mode : { 0u, 1u, 2u, 3u, 99u })
    for (bool interleaved : {false, true})
    for (float strength : {1.f, 2.f, 2.01f, 3.f, 3.01f})
    for (bool migrated : {false, true})
    for (bool valid : {false, true})
    for (bool verified : {false, true})
    for (bool mayLag : {false, true}) {
        Config c;
        c.LemmyMatchMigrated = migrated;
        c.MochizukiFrameReuse.v = (mask & 1) != 0;
        c.MochizukiFrameReuseMode.v = mode;
        c.MochizukiRenoPassesMode.v = interleaved ? 1u : 0u;
        c.MochizukiRenoFastMethod.v = interleaved ? 4u : 0u;
        c.MochizukiRenoFastStrength.v = strength;
        c.LemmyGuardHalo.v = (mask & 2) != 0;
        c.LemmyLevelMatch.v = (mask & 4) ? .75f : 0.f;
        c.LemmyToneFidelity.v = (mask & 8) ? .35f : 0.f;
        c.LemmyColourFidelity.v = (mask & 16) ? .25f : 0.f;
        c.LemmyHudGuard.v = (mask & 32) ? .45f : 0.f;
        c.LemmyGuardTemporal.v = (mask & 64) != 0;
        c.LemmyAdaptiveBlack.v = (mask & 128) != 0;
        c.LemmyLightColour.v = (mask & 256) != 0;
        const bool ten = f == DXGI_FORMAT_R10G10B10A2_UNORM;
        const bool delayed = (mask & 1) && !interleaved && mode != 1 && mode != 2;
        const bool modern = (mask & 4) && !migrated && (!ten || valid);
        const bool legacy = migrated && ((mask & 24) || (!ten && (mask & 384)));
        const bool requested = (mask & 2) || modern || legacy || (mask & 32) || (!ten && (mask & 64));
        const bool late = delayed && verified && modern && (mode == 0 || mode == 3);
        // A rejected settings change can leave an older, delayed reuse mode active.
        const bool pause = (delayed || mayLag) && !late;
        bool warning = !(pause && requested);
        Settings s;
        bool admitted = ten && !valid;
        assert(Select(s, f, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0, &c, &warning, verified, valid, mayLag, &admitted));
        assert(admitted == (!ten || valid));
        assert(warning == (pause && requested));
        assert(s.halo == (!pause && c.LemmyGuardHalo.v));
        assert(s.sade == (!pause && (mask & 2) && interleaved));
        assert(s.hud == (!pause ? c.LemmyHudGuard.v : 0.f));
        assert(s.temporal == (!pause && !ten && c.LemmyGuardTemporal.v));
        assert(s.lateReference == late);
        assert(s.levelMatch == (!pause && modern ? c.LemmyLevelMatch.v : 0.f));
        const bool compat = !pause && legacy;
        assert(s.tone == (compat ? c.LemmyToneFidelity.v : 0.f));
        assert(s.colour == (compat ? c.LemmyColourFidelity.v : 0.f));
        assert(s.adaptiveBlack == (compat && !ten && c.LemmyAdaptiveBlack.v));
        assert(s.lightColour == (compat && !ten && c.LemmyLightColour.v));
        ++checked;
    }
    for (unsigned encoding : {0u,1u,2u,3u,99u}) {
        Config c;
        c.MochizukiRenoSourceEncoding.v = encoding;
        c.LemmyLevelMatch.v = .5f;
        c.LemmyGuardTemporal.v = true;
        Settings s;
        assert(!Select(s, DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709,
                       false, 0, &c, nullptr, false, false));
        assert(Select(s, DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0, &c));
        assert(s.levelMatch == (encoding <= 1u ? .5f : 0.f) && !s.temporal && !s.tone && !s.colour);
        for (auto space : {DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020, DXGI_COLOR_SPACE_RGB_STUDIO_G22_NONE_P709})
            assert(!Select(s, DXGI_FORMAT_R10G10B10A2_UNORM, space, false, 0, &c));
        // In 2.1.15 source encoding restricted the scene corrections, not the two fidelity strengths.
        c.LemmyMatchMigrated = true;
        c.LemmyToneFidelity.v = .3f;
        c.LemmyColourFidelity.v = .6f;
        c.LemmyAdaptiveBlack.v = c.LemmyLightColour.v = true;
        for (auto f : {DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM}) {
            const bool scene = f != DXGI_FORMAT_R10G10B10A2_UNORM && encoding <= 1u;
            assert(Select(s, f, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0, &c));
            assert(!s.levelMatch && s.tone == .3f && s.colour == .6f);
            assert(s.adaptiveBlack == scene && s.lightColour == scene);
        }
    }
    // Sade's own edge rule: only with the option on, and only while Sade really composes the passes.
    // Bit 2 is the obsolete Sade flag. Both values must give the same answer. The engine
    // clamps a manually entered mode 2 to the same pair as mode 1 (FillMochizukiControls).
    enum class Method { Real, Sade, Extrapolation };
    constexpr Method byProfile[3][2] = {
        {Method::Real, Method::Real},
        {Method::Sade, Method::Extrapolation},
        {Method::Sade, Method::Extrapolation}
    };
    for (int m = 0; m < 32; ++m) for (unsigned passes : {0u, 1u, 2u}) for (bool mayLag : {false, true}) {
        Config c;
        c.LemmyGuardHalo.v = (m & 1) != 0;
        c.MochizukiRenoFastSade.v = (m & 2) != 0;
        c.MochizukiRenoFastUseExtrapolation.v = (m & 4) != 0;
        c.LemmyHudGuard.v = (m & 8) ? .45f : 0.f;
        c.MochizukiRenoPassesMode.v = passes;
        const auto f = (m & 16) ? DXGI_FORMAT_R10G10B10A2_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
        bool warning = false;
        Settings s;
        assert(Select(s, f, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0, &c, &warning, false, true, mayLag));
        assert(s.halo == (!mayLag && (m & 1)));
        const auto method = byProfile[passes][(m & 4) != 0];
        assert(s.sade == (!mayLag && (m & 1) && method == Method::Sade));
        // The inner runtime accepted dual halo on this frame. Do not apply a second
        // halo pass, irrespective of the selected Fast method or input format.
        Settings dual;
        assert(Select(dual, f, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0,
                      &c, &warning, false, true, mayLag, nullptr, true));
        assert(!dual.halo && !dual.sade);
        ++checked;
        ++checked;
        for (unsigned variant : {1u, 2u, 3u, 4u}) {
            c.MochizukiRenoFastVariant.v = variant;
            Settings restored;
            assert(Select(restored, f, DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, false, 0, &c, &warning, false, true, mayLag));
            assert(restored.halo == s.halo && !restored.sade);
            ++checked;
        }
    }
    std::printf("PASS: %u SDR / Frame Reuse selection and delayed-warning cases\n", checked);
}
}
"""


def rule():
    # The CPU build has no D3D12 header: the product's own SadeRuns, cut out of the guard.
    guard = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    start = guard.index('    template <class Options> static bool SadeRuns(')
    return 'namespace AmdPreSr { struct GoruntuKoruma {\n' + guard[start:guard.index('\n    }', start) + 6] + '\n}; }\n'


def harness():
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    def edit(a, b, count=1):
        nonlocal src
        assert src.count(a) == count, a
        src = src.replace(a,b)
    edit('int main(int argc', gate()+'\nint main(int argc')
    edit('    double elapsed = 0;', r"""
    Admission213::Test();
    const bool ten = (mode & 256) != 0;
    const bool probe = (mode & 2048) != 0;
    const auto format = ten ? DXGI_FORMAT_R10G10B10A2_UNORM : DXGI_FORMAT_R8G8B8A8_UNORM;
    if(!Admission213::Select(s,format,DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709,(mode & 2)!=0,mode)) return 42;
    if (ten && (s.Scene() || s.temporal)) return 43;
    if (probe) {
        // Isolated spatial-only test, after the product eligibility test. No 8-bit history on RGB10.
        if (!ten || s.temporal || s.hud > 0 || s.dither) return 44;
        s.adaptiveBlack = (mode & 512) != 0;
        s.lightColour = (mode & 1024) != 0;
    }
    double elapsed = 0;""")
    edit('g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)', 'g.Texture(w, h, format)', 2)
    edit('i == 3), false);', 'i == 3), ten);')
    edit('if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, off, false, false) != answer.Get())',
         '''if (ten && !Admission213::Select(off,format,DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709,true,1536)) return 45;
    if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, off, false, ten) != answer.Get())''')
    return src


def pairs(top):
    x = np.arange(W)
    alpha = 3 if top == 1023 else 255
    def frame(values):
        a = np.empty((H,W,4),dtype=np.int32)
        a[...,:3] = values
        a[...,3] = (np.arange(H)[:,None]+x) % (alpha+1)
        return a

    ramp = np.rint(x*top/1023).astype('i4')
    neutral = frame(ramp[:,None])
    yield neutral, neutral.copy()
    colour = frame(np.stack([ramp, top-ramp, np.roll(ramp, 211)],axis=-1))
    yield colour, colour.copy()
    for delta in [6,-6,-22]:
        a = frame(np.clip(ramp+round(delta*top/255),0,top)[:,None])
        a[...,3] = alpha-a[...,3]
        yield neutral, a
    # Flat black with a small residual and the darkest nonzero sample as a separate control.
    yield frame(0), frame(1)
    yield frame(1), frame(1)
    # Strongly saturated mid-tones with reduced NR chroma. Vary low bits at constant 8-bit source.
    src = frame(np.stack([540+x%144, 332+x%80, 250+x%32],axis=-1)*top//1023)
    nr = src.copy()
    nr[...,:3] = np.rint(.7*src[...,:3]+.3*src[...,:3].mean(axis=-1,keepdims=True))
    yield src, nr


def encode(data, top):
    if top == 255:
        return data.astype('u1')
    r,g,b,a = np.moveaxis(data.astype('<u4'),-1,0)
    packed = r | (g << 10) | (b << 20) | (a << 30)
    for k,shift in enumerate([0,10,20,30]):
        np.testing.assert_array_equal((packed >> shift) & (3 if k==3 else 1023),data[...,k])
    return packed.astype('<u4')


def fixtures():
    for top in [255,1023]:
        data=list(pairs(top))
        for pair in data:
            for image in pair:
                assert encode(image,top).nbytes == W*H*4
        ramp=data[0][0][0,:,0]
        assert len(np.unique(ramp))==top+1
        assert len(np.unique(data[0][0][...,3]))==(4 if top==1023 else 256)
        dec=np.rint((ramp/top).astype('<f2').astype('f')*top)
        np.testing.assert_array_equal(dec,ramp)
    # The spatial filter rounds a final shift to 1/255. Measure that formula alone.
    guard=(AMD/'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
    assert 'round(shift*255.)/255.' in guard and 'bool finalRGB=!(flags&258);' in guard
    offsets=np.arange(-20,21)
    mapped=np.rint(np.rint(offsets*255/1023)*1023/255).astype(int)
    print('SDR10 quantizer only: 41 signed input increments, distinct offsets',len(np.unique(mapped)),
          'max error in RGB10 codes',np.max(np.abs(offsets-mapped)),flush=True)


def run(work,exe,top,mode,legacy=False):
    data=list(pairs(top))
    for i,(a,b) in enumerate(data):
        for tag,img in [('giris',a),('nr',b)]:
            encode(img,top).tofile(work/f'{tag}-{i:03d}.rgba')
        (work/f'cikis-{i:03d}.f16').unlink(missing_ok=True)
    args=['.35','.25','0','0'] if legacy else ['0']*4
    subprocess.run([exe,work,str(W),str(H),str(len(data)),*args,str(mode)],cwd=work,check=True,timeout=120)
    result=np.stack([np.fromfile(work/f'cikis-{i:03d}.f16','<f2').reshape(H,W,4) for i in range(len(data))])
    assert np.isfinite(result).all()
    for i,(_,b) in enumerate(data):
        np.testing.assert_array_equal(np.rint(result[i,...,3].astype('f')*(3 if top==1023 else 255)),b[...,3])
    return result


def report(top,raw,label):
    # FP16 guard readback projected to integer codes. This is not a physical swapchain measurement.
    out=np.rint(raw[...,:3].astype('f')*top).clip(0,top)
    data=list(pairs(top))
    def score(i,region):
        a,b=data[i]
        return '/'.join(f'{np.mean(np.abs(q[...,0][region]-a[...,0][region])):.3f}' for q in [b,out[i]])
    ramp=data[0][0][...,0]
    dark=ramp<top*44/255
    light=ramp>=top*185/255
    curve=out[4,0,:,0][light[0]]
    src=data[7][0][...,:3]
    chroma=np.mean(np.abs(out[7]-src))
    neutral=int(np.count_nonzero(out[0]!=data[0][1][...,:3]))
    colour=int(np.count_nonzero(out[1]!=data[1][1][...,:3]))
    print('SDR10',label,'units',top,'dark lift / crush / highlight MAE before/after',
          score(2,dark),score(3,dark),score(4,light),'black/one',out[5,0,0,0],out[6,0,0,0],
          'unchanged ramp RGB errors gray/colour',neutral,colour,
          'highlight reversals',np.sum(np.diff(curve)<0),'RGB patch MAE',f'{chroma:.3f}',flush=True)
    if top==1023:
        print('SDR10',label,'gray ramp levels',len(np.unique(out[0,...,0])),
              'low two bits changed on identity ramp',np.sum((out[0].astype(int)&3)!=(data[0][0][...,:3]&3)),
              flush=True)


def main(cpu):
    fixtures()
    with TemporaryDirectory() as tmp:
        work=Path(tmp)
        text=harness()
        if cpu:
            code="""#include <initializer_list>
using DXGI_FORMAT = int;
enum { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM,
       DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709, DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020,
       DXGI_COLOR_SPACE_RGB_STUDIO_G22_NONE_P709 };
""" + rule() + gate() + '\nint main() { Admission213::Test(); }'
            subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I'+str(AMD),'-x','c++','-',
                            '-o',work/'gate'],input=code,text=True,check=True)
            subprocess.run([work/'gate'],check=True)
            print('PASS SDR10 CPU: admission and PQ veto, packet, alpha and FP16 ramp fixtures only')
            return
        (work/'probe.cpp').write_text(text,encoding='utf-8')
        subprocess.run(['cl','/nologo','/std:c++20','/O2','/EHsc','/MT','/utf-8','/DNOMINMAX',
                        '/I'+str(ROOT/'tests'),'/I'+str(AMD),'probe.cpp','/Fe:probe.exe'],cwd=work,check=True)
        exe=work/'probe.exe'
        base=run(work,exe,1023,TEN,True)
        gated=run(work,exe,1023,TEN|BOTH|2,True)
        assert base.tobytes()==gated.tobytes()
        report(1023,base,'shipping legacy tone/colour')
        for m in (BLACK,LIGHT,BOTH):
            report(255,run(work,exe,255,m),f'RGB8 scene {m}')
            report(1023,run(work,exe,1023,TEN|PROBE|m),f'LAB ONLY spatial RGB10 {m}')
        print('PASS SDR10 WARP: legacy profile scene/temporal veto, PQ veto, product byte identity and alpha. '
              'LAB ONLY metrics do not assert readiness.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--cpu',action='store_true')
    main(parser.parse_args().cpu)
