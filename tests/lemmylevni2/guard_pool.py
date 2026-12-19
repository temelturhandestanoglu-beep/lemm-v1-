"""Exercise guard output rotation and short interruptions (live resources, not VRAM)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from run import CXX, cut

guard = (Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h').read_text()
section = cut(guard[guard.index('    ID3D12Resource* RecordSurface('):], '        if (!surface)', '        const UINT stride')
assert section and 'static constexpr UINT kSets = 8,' in guard
idle = guard[guard.index('    void Idle()'):].split('\n};', 1)[0]
assert 'matchFresh' not in guard and 'matchReset' not in guard
assert 'c->SetPipelineState(matchCells.Get());' in guard and 't<3' in guard
assert 'lateSlot = {};' in guard
settings = cut(guard, '    struct Settings', '  private:')
record = guard[guard.index('    ID3D12Resource* RecordOne('):]
prepare = cut(record, '    {', '        const bool hudOn')
selection = cut(record, '        c->SetPipelineState(match ?', '        c->Dispatch((w + 7)')
assert idle and settings and prepare and selection
src = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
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
    Guard *finalMatch=nullptr;
    UINT idle=0;
    void ReleaseTextures() { output.Reset(); }
@IDLE@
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
    bool broken=false, matchFailed=false, sceneFailed=false, changesFailed=false;
    Program sceneApply, matchApply, matchSums, matchCells, changes, matchGrid, history[2], apply{1};
    std::string matchError, changesError;
    int failAt=0, attempts=0, selected=0, result=-1, idle=0;
    static constexpr int DXGI_FORMAT_R32_FLOAT=0, DXGI_FORMAT_R16G16B16A16_FLOAT=1;
    static constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=2;
    int lateSlot=1;
    UINT w=1920, h=1080, viewGeneration=0;
    bool pipeline() { return true; }
    void Build() {}
    void Idle() { ++idle; }
    void ReleaseHistory(bool,bool) {}
    void Size(UINT,UINT) {}
    void ReleaseTextures() {}
    void EnsureHud() {}
    Program step() {
        if (++attempts==failAt) throw std::runtime_error("injected failure");
        return {2};
    }
    Program Compile(std::string entry, const char*, bool=false) { return entry=="Changes" ? Program{3} : step(); }
    Program Make(UINT,UINT,int,int=0) { return step(); }
    void SetPipelineState(int id) { selected=id; }
    int prepareFrame(Settings s)
@PREPARE@
        auto* c=this;
        const bool match=s.levelMatch>0 && !matchFailed && matchApply && matchSums && matchCells && matchGrid;
@SELECT@
        return selected;
    }
};
int main() {
    for(int stage : {1,2,3,4}) { // match apply, grid, cells, allocation
        FaultGuard g;
        g.failAt=stage;
        FaultGuard::Settings s;
        s.levelMatch=1;
        s.halo=s.dither=true;
        s.hud=.5f;
        assert(g.prepareFrame(s)==1 && g.matchFailed && !g.broken);
        assert(g.prepareFrame(s)==1);
        s.halo=s.dither=false;
        s.hud=0;
        assert(g.prepareFrame(s)==g.result && g.idle==1);
        assert(g.attempts==stage && !g.matchError.empty());
        FaultGuard only;
        only.failAt=stage;
        assert(only.prepareFrame(s)==only.result && only.idle==1);
        assert(only.prepareFrame(s)==only.result && only.idle==2);
        assert(only.attempts==stage && !only.broken && only.selected==0);
        s.levelMatch=0;
        s.adaptiveBlack=true;
        assert(only.prepareFrame(s)==2 && only.attempts==stage+1 && !only.sceneFailed);
    }
    {
        FaultGuard legacy;
        legacy.failAt=1;
        FaultGuard::Settings s;
        s.adaptiveBlack=true;
        assert(legacy.prepareFrame(s)==legacy.result && legacy.sceneFailed && !legacy.matchFailed);
        assert(legacy.prepareFrame(s)==legacy.result && legacy.attempts==1);
        s.adaptiveBlack=false;
        s.levelMatch=1;
        assert(legacy.prepareFrame(s)==2 && legacy.attempts==5 && !legacy.matchFailed);
    }
    for (bool legacy : {false,true}) {
        FaultGuard g;
        FaultGuard::Settings s;
        if (legacy) s.adaptiveBlack=true;
        else s.levelMatch=1;
        assert(g.prepareFrame(s)==2 && !g.matchFailed && !g.broken);
        assert(g.attempts==(legacy ? 1 : 4));
        assert(bool(g.sceneApply)==legacy && bool(g.matchApply)!=legacy);
        s.adaptiveBlack=!legacy;
        s.levelMatch=legacy ? 1.f : 0.f;
        assert(g.prepareFrame(s)==2 && g.attempts==5 && g.sceneApply && g.matchApply);
    }
    std::puts("PASS match failure: match apply, grid, cells, allocation; other guards retained, no retry, raw passthrough");
    for (unsigned gap=0; gap<=9; ++gap) {
        Guard g;
        g.use({3840,2160});
        for (unsigned f=0; f<gap; ++f) g.Idle();
        assert(bool(g.output)==(gap<=8));
        assert(g.lateSlot==(gap==0));
        if (gap) assert(!g.hudHistory);
    }
    std::puts("PASS stateless strict match, late descriptors cleared on 1-9 idle frames");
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
                   .replace('@SETTINGS@', settings).replace('@PREPARE@', prepare).replace('@SELECT@', selection),
                   check=True)
    subprocess.run([exe], check=True, timeout=30)
