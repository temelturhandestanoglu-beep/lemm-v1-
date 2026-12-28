"""Test real BoilFilter gates and queue ownership with a deterministic device and delayed fence."""
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = (root / 'OptiScaler/dlssnr/amd/BoilFilter.h').read_text(encoding='utf-8')


def extract(start, end):
    i = src.index(start)
    return src[i:src.index(end, i + len(start))]


# Pinned OpenNR 4865ca77 HLSL. Changing its result requires another side-by-side lab.
shader = extract('BoilFilterShader[] = R"(', ')";').split('R"(')[1]
assert sha256(shader.encode()).hexdigest() == 'f81b511958faed80ae5bf598f98122a67e18ea4684fd04d6705eb2cb37974d60'
assert src.count('c->Dispatch(') == 2 and 'WaitFor' not in src
assert src.index('if (!Ready(resize, &completed))') < src.index('            Build();')
assert src.index('fresh[Output] = Make') < src.index('std::swap(textures, fresh)')
ghost = (root / 'OptiScaler/dlssnr/amd/Ghost503.h').read_text(encoding='utf-8')
assert ghost.count('cmd->Dispatch(') == 1 and 'WaitFor' not in ghost
assert src.count('GetCompletedValue()') == 1
assert src.index('RecordBoil(c, f, result') < src.index('result = ghost.Record(') < src.index(
    'pending.store(static_cast<ID3D12CommandList*>(c)')
source = r"""
#include <cassert>
#include <cstdint>
#include <bit>
#include <atomic>
#include <limits>
#include <thread>
#include <vector>
using UINT=unsigned;
using UINT64=uint64_t;
struct ID3D12CommandList {};
struct Fence { UINT64 complete=0; UINT64 GetCompletedValue(){return complete;} };
struct ID3D12CommandQueue {
    bool fail=false;
    std::atomic<unsigned> calls{0};
    int Signal(Fence*,UINT64 id) { assert(id==++calls); return fail?-1:0; }
};
#define FAILED(x) ((x)<0)
template<class T> struct Ref {
    T* p=nullptr;
    T* Get() const {return p;}
    T* operator->() const {return p;}
    explicit operator bool() const {return p;}
    void Reset(){p=nullptr;}
    void operator=(T* v){p=v;}
};
constexpr int D3D12_RESOURCE_DIMENSION_TEXTURE2D=3, D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8;
struct D3D12_RESOURCE_DESC {
    int Dimension=3,DepthOrArraySize=1;
    struct {unsigned Count=1;} SampleDesc;
    unsigned Flags=0,Width=2560,Height=1440;
};
struct Filter {
    static constexpr unsigned kSets=8;
    Ref<Fence> fence;
    Ref<ID3D12CommandQueue> owner;
    static constexpr unsigned Output=5;
    Ref<Fence> textures[6];
    std::atomic<bool> invalid{false};
    unsigned idle=0;
    UINT64 lastGhostUse=0;
    bool trackSubmission=true, usedGhost=false, usedHistory503=false;
    struct Ghost { bool set=false; bool allocated() const {return set;} void Retire(){set=false;} } ghost;
""" + extract('    UINT64 submitted = 0;', '    float jitterX') + extract(
    '    static bool Finite(', '    static bool Colour(') + extract(
    '    bool Ready(bool drain,', '    Resource Make(') + extract(
    '    void Submitted(', '    bool GhostActive()') + extract(
    '    void Invalidate()', '};\n} // namespace AmdPreSr') + r"""
    void Begin(ID3D12CommandList& c) {
        assert(Ready(false));
        pending.store(&c,std::memory_order_release);
    }
};
int main() {
    Filter f;
    Fence fence;
    f.fence=&fence;
    for(auto& r:f.textures) r=&fence;
    ID3D12CommandList a,b;
    ID3D12CommandList* batch[]{&a,&b,&a};
    ID3D12CommandQueue q,other;
    for(unsigned n=0;n<1000;++n) {
        f.Begin(a);
        f.Submitted(nullptr,3,batch);
        f.Submitted(&other,1,batch+1);
        assert(!f.Ready(false) && !f.Ready(true) && !other.calls);
        if(n<16) {
            std::vector<std::thread> workers;
            for(unsigned i=0;i<8;++i) workers.emplace_back([&]{f.Submitted(&q,3,batch);});
            for(auto& t:workers) t.join();
        } else f.Submitted(&q,3,batch);
        assert(q.calls==n+1 && !f.Ready(true));
        assert(f.LastCompleted()==fence.complete && !f.GhostTicket());
        f.usedGhost=true;f.lastGhostUse=n+1;
        assert(f.GhostTicket()==n+1 && f.LastCompleted()<f.GhostTicket());
        f.usedGhost=false;
        if(n>=7) {
            assert(!f.Ready(false));
            ++fence.complete;
            assert(f.Ready(false));
        }
    }
    f.ghost.set=true;
    for(unsigned i=0;i<100;++i) f.Idle();
    assert(f.invalid && f.textures[5] && f.ghost.allocated());
    fence.complete=UINT64_MAX;
    assert(!f.Ready(false) && !f.Ready(true));
    fence.complete=1000;
    f.Idle();
    for(auto& r:f.textures) assert(!r);
    assert(f.Ready(true) && !f.ghost.allocated());
    f.Begin(a);
    q.fail=true;
    f.Submitted(&q,1,batch);
    assert(!f.Ready(false) && !f.Ready(true));
    Filter changed;
    changed.fence=&fence; fence.complete=0;
    changed.Begin(a); changed.Submitted(&other,1,batch);
    changed.Begin(a); changed.Submitted(&q,1,batch);
    assert(!changed.Ready(false) && q.calls==1001);
    D3D12_RESOURCE_DESC d;
    assert(f.Fits(d,2560,1440) && !f.Fits(d,2561,1440) && !f.Fits(d,2560,1441) && !f.Fits(d,0,1));
    d.Flags=8; assert(!f.Fits(d,1,1));
    d.Flags=0; d.SampleDesc.Count=2; assert(!f.Fits(d,1,1));
    d.SampleDesc.Count=1; d.DepthOrArraySize=3; assert(!f.Fits(d,1,1));
    d.DepthOrArraySize=1; d.Dimension=2; assert(!f.Fits(d,1,1));
    assert(f.Finite(-1.f) && !f.Finite(std::numeric_limits<float>::quiet_NaN()));
    assert(!f.Finite(std::numeric_limits<float>::infinity()));
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'filter'
    subprocess.run(['g++', '-std=c++20', '-O2', '-ffast-math', '-pthread', '-no-pie', '-Wall', '-Wextra',
                    '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', exe],
                   input=source, text=True, check=True)
    subprocess.run([exe], check=True)
print('PASS BoilFilter source, 1000 queue submissions, delayed and rejected signals, ownership and surface checks')
