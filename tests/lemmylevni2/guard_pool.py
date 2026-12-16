"""Exercise actual guard output rotation on a counting device (live resources, not VRAM)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from run import CXX, cut

guard = (Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h').read_text()
section = cut(guard[guard.index('    ID3D12Resource* RecordSurface('):], '        if (!surface)', '        const UINT stride')
assert section and 'static constexpr UINT kSets = 8,' in guard
src = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <memory>
#include <new>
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
    bool surface=false;
    void Build(bool b) { surface=b; }
    void use(Desc dst) {
        const int fp16=0, read=1;
@POOL@
        assert(output && output->desc.Width==dst.Width && output->desc.Height==dst.Height);
        set=(set+1)%kSets;
    }
};
int main() {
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
                   text=True, input=src.replace('@POOL@', section), check=True)
    subprocess.run([exe], check=True, timeout=30)
