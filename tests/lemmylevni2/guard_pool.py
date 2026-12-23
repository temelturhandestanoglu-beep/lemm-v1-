"""Exercise guard output rotation and short interruptions (live resources, not VRAM)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from run import CXX, cut

amd = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd'
guard, tone = ((amd / name).read_text(encoding='utf-8-sig') for name in ('GoruntuKoruma.h', 'ToneMatch.h'))
section = cut(guard[guard.index('    ID3D12Resource* RecordSurface('):], '        if (!surface)', '        const UINT stride')
assert section and 'static constexpr UINT kSets = 8,' in guard
idle = guard[guard.index('    void Idle()'):].split('\n};', 1)[0]
assert idle.index('toneMatch->Idle();') < idle.index('IdleGuards();') and 'lateSlot = {};' in idle
settings = cut(guard, '    struct Settings', '  private:')
record = guard[guard.index('    ID3D12Resource* RecordGuards('):]
prepare = cut(record, '    {', '        const bool hudOn')
selection = cut(record, '        c->SetPipelineState(s.Scene() ?', '        c->Dispatch((w + 7)')
# The match has its own object. It runs before the guards' histories, and the guards never see its failure.
order = cut(guard, '    ID3D12Resource* Record(', '    // Root signature 1.0 uses volatile descriptors.')
order = order[order.index('        // The match comes first'):order.rindex('    }')]
assert idle and settings and prepare and selection and 'levelMatch' not in selection
match = cut(tone, '        lateSlot[0] = lateSlot[1] = {};\n        if (failed ||', '        const UINT stride')
match_idle = cut(tone, '    void Idle()', '    bool Failed() const')
assert match and match_idle and 'history' not in tone.split('#include "AmdPreSr.h"')[1].lower().replace('nothing is read', '')
src = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <new>
#include <stdexcept>
#include <string>
using UINT = unsigned;
struct Desc { UINT Width, Height; };
unsigned live = 0, peak = 0, calls = 0;
bool fail = false;
struct Texture {
    Desc desc;
    explicit Texture(Desc d): desc(d) { peak = std::max(peak, ++live); }
    ~Texture() { --live; }
    Desc GetDesc() const { return desc; }
};
struct Resource: std::unique_ptr<Texture> {
    using std::unique_ptr<Texture>::unique_ptr;
    void Reset() { reset(); }
};
Resource Make(UINT w, UINT h, int, int) {
    ++calls;
    if (fail) throw std::bad_alloc();
    return Resource(new Texture({w,h}));
}
struct Guard {
    static constexpr UINT kSets=8;
    UINT set=0, width=0, height=0;
    Resource output, retired[kSets];
    bool surface=false, hudHistory=true;
    int lateSlot=1;
    struct Tone { int idle=0; void Idle() { ++idle; } } tone, *toneMatch=&tone;
    UINT idle=0;
    void ReleaseTextures() { output.Reset(); }
@IDLE@
  public:
    void Build(bool b) { surface=b; }
    void use(Desc dst) {
        const int fp16=0, read=1;
@POOL@
        assert(output && output->desc.Width==dst.Width && output->desc.Height==dst.Height);
        set=(set+1)%kSets;
    }
};
// Execute the production preparation and final shader choice, stubbing only device operations.
struct Program {
    int id=0;
    operator bool() const { return id!=0; }
    void Reset() { id=0; }
    int Get() const { return id; }
};
struct FaultGuard {
@SETTINGS@
    bool broken=false, sceneFailed=false, changesFailed=false;
    Program sceneApply, changes, history[2], apply{1};
    std::string matchError, changesError;
    int failAt=0, attempts=0, selected=0, result=-1, idle=0;
    static constexpr int DXGI_FORMAT_R16G16B16A16_FLOAT=1;
    int lateSlot=1;
    UINT w=1920, h=1080;
    bool pipeline() { return true; }
    void Build() {}
    void IdleGuards() { ++idle; }
    void ReleaseHistory(bool,bool) {}
    void Size(UINT,UINT) {}
    void ReleaseTextures() {}
    void EnsureHud() {}
    Program Compile(std::string entry, const char*, bool=false) {
        if (entry=="Changes") return {3};
        if (++attempts==failAt) throw std::runtime_error("injected failure");
        return {2};
    }
    Program Make(UINT,UINT,int) { return {4}; }
    void SetPipelineState(int id) { selected=id; }
    int prepareFrame(Settings s)
@PREPARE@
        auto* c=this;
@SELECT@
        return selected;
    }
};
// The match in front of the guards: which image they get, and what a failed match leaves.
struct Order {
    using Settings=FaultGuard::Settings;
    struct Tone {
        bool works=true; int idle=0, records=0;
        int Record(int,int,int result,UINT,UINT,float,bool) { ++records; return works ? 100+result : result; }
        void Idle() { ++idle; }
    } tone;
    Tone* toneMatch=nullptr;
    bool ensure=true, scene=false; int seen=0; float strength=0;
    bool EnsureToneMatch() { if (ensure) toneMatch=&tone; return ensure; }
    int RecordGuards(int,int,int result,UINT,UINT,Settings s,bool,bool) {
        seen=result; scene=s.Scene(); strength=s.levelMatch;
        return s.Any() ? result+1000 : result;
    }
    int Record(int c,int frame,int result,UINT w,UINT h,Settings s,bool reset,bool bits10) {
@ORDER@
    }
};
// Production code of ToneMatch::Record before its first command, and its release after idle frames.
struct FaultTone {
    static constexpr UINT kSets=8;
    int lateSlot[2]{};
    bool failed=false, heap=false, output=false;
    std::string error;
    int failAt=0, attempts=0, releases=0;
    UINT idle=0;
    void step() {
        ++attempts;
        if (attempts==failAt) throw std::runtime_error("injected failure");
        if (attempts==-failAt) throw 1;
    }
    void Build() { step(); heap=true; }
    void Size(UINT,UINT) { step(); output=true; }
    void Release() { ++releases; output=false; }
    int Record(int answer,UINT w,UINT h,float strength) {
@MATCH@
        idle=0;
        return answer+100;
    }
@MATCH_IDLE@
};
int main() {
    {
        FaultGuard g;
        g.failAt=1;
        FaultGuard::Settings s;
        s.adaptiveBlack=s.halo=s.dither=true;
        s.hud=.5f;
        assert(g.prepareFrame(s)==1 && g.sceneFailed && !g.broken && !g.matchError.empty());
        assert(g.prepareFrame(s)==1);
        s.halo=s.dither=false;
        s.hud=0;
        assert(g.prepareFrame(s)==g.result && g.idle==1 && g.attempts==1);
        FaultGuard only;
        only.failAt=1;
        assert(only.prepareFrame(s)==only.result && only.idle==1);
        assert(only.prepareFrame(s)==only.result && only.idle==2 && only.attempts==1 && !only.broken && !only.selected);
        FaultGuard works;
        assert(works.prepareFrame(s)==2 && !works.sceneFailed && works.sceneApply);
        s.adaptiveBlack=false;
        s.levelMatch=1;
        assert(works.prepareFrame(s)==works.result && works.idle==1); // the match alone needs no guard program
        s.halo=true;
        assert(works.prepareFrame(s)==1);
    }
    {
        Order o;
        Order::Settings s;
        assert(o.Record(0,0,7,8,8,s,false,false)==7 && !o.toneMatch);
        s.levelMatch=.5f;
        s.adaptiveBlack=s.lightColour=true;
        assert(o.Record(0,0,7,8,8,s,false,false)==107 && o.seen==107 && !o.scene && o.strength==.5f);
        s.halo=true;
        assert(o.Record(0,0,7,8,8,s,false,false)==1107 && o.seen==107 && o.tone.records==2 && !o.tone.idle);
        o.tone.works=false;
        assert(o.Record(0,0,7,8,8,s,false,false)==1007 && o.seen==7 && !o.scene);
        s.levelMatch=0;
        assert(o.Record(0,0,7,8,8,s,false,false)==1007 && o.tone.idle==1 && o.tone.records==3 && o.scene);
        Order none;
        none.ensure=false;
        s.levelMatch=1;
        assert(none.Record(0,0,7,8,8,s,false,false)==1007 && none.seen==7);
    }
    for (int stage : {1,2,-1,-2}) { // programs, textures; a named and an unnamed failure
        FaultTone t;
        t.failAt=stage;
        for (int i=0;i<20;++i) assert(t.Record(7,64,64,1)==7);
        assert(t.failed && !t.output && t.attempts==std::abs(stage) && t.releases==1);
        assert(t.error==(stage>0 ? "injected failure" : "unknown error"));
    }
    for (unsigned gap=0; gap<=9; ++gap) {
        FaultTone t;
        assert(t.Record(7,64,64,.5f)==107 && t.attempts==2);
        for (unsigned f=0; f<gap; ++f) assert(t.Record(7,64,64,0)==7);
        assert(t.output==(gap<=8) && !t.failed && t.heap);
        assert(t.Record(7,64,64,.5f)==107 && t.output);
        assert(t.Record(7,0,64,.5f)==7 && t.Record(7,64,0,.5f)==7);
    }
    std::puts("PASS match failure: programs and textures; other guards retained, no retry, raw passthrough");
    for (unsigned gap=0; gap<=9; ++gap) {
        Guard g;
        g.use({3840,2160});
        for (unsigned f=0; f<gap; ++f) g.Idle();
        assert(bool(g.output)==(gap<=8) && g.tone.idle==int(gap));
        assert(g.lateSlot==(gap==0));
        if (gap) assert(!g.hudHistory);
    }
    std::puts("PASS stateless match, late descriptors cleared on 1-9 idle frames");
    unsigned excessive=0;
    for(unsigned n: {1u,2u,4u,8u,9u,13u}) {
        assert(!live);
        Guard g;
        calls=0;
        for(unsigned i=0;i<50000;++i) g.use({1280+i%n,720+(i%n)%3});
        std::printf("%u sizes, 50000 frames: %u allocations, peak %u\n", n, calls, peak);
        if(n<=9 && calls!=n) ++excessive;
        assert(peak<=9);
    }
    for(unsigned i=0;i<10000;++i) {
        Guard g;
        g.use({1440,810});
        fail=true;
        try { g.use({2560,1440}); return 2; } catch(const std::bad_alloc&) {}
        fail=false;
        assert(g.width==1440 && g.height==810 && g.output);
        g.use({1440,810});
    }
    assert(!live && peak<=9);
    return excessive!=0;
}
"""
with TemporaryDirectory() as d:
    exe = str(Path(d) / 'pool')
    subprocess.run(CXX + ['-no-pie', '-Werror', '-x', 'c++', '-', '-o', exe],
                   text=True, input=src.replace('@POOL@', section).replace('@IDLE@', idle)
                   .replace('@SETTINGS@', settings).replace('@PREPARE@', prepare).replace('@SELECT@', selection)
                   .replace('@ORDER@', order).replace('@MATCH@', match).replace('@MATCH_IDLE@', match_idle),
                   check=True)
    subprocess.run([exe], check=True, timeout=30)
