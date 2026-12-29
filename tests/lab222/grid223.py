"""Reproduce an unvoted grid change vs the same extent using Present's live vote.

Extend the existing foveation210.cpp fixture, including all original assertions.
The async worker, budget, OS, texture and submission are still simulated. No game timings.
"""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError('tests require assertions')
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
fixture = runpy.run_path(str(root / 'tests/lemmylevni2/foveation210.py'))
src, runtime = fixture['src'], fixture['runtime']
bridge = (root / 'OptiScaler/dlssnr/amd/AmdBridge.cpp').read_text(encoding='utf-8')
assert bridge.index('grid = AmdPreSr::Foveation::MakeGrid') < bridge.index('in = foveation->Warp(') < bridge.index('replacement = b->Record(')
assert '->HoldPresentGrid(' not in bridge
assert 'if (!ownLists || !sessionReady' in fixture['backend']
assert 'b.geometry = std::exchange(geometry, {});' in runtime
assert 'b.result = std::exchange(result, nullptr);' in runtime


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


# The original mocks intentionally abort on the ordinary incompatible replacement.
# Capture just that path in a second executable after running the original unchanged.
src = once(src, 'void RetireGeometry(){assert(false);}', '''
 int drops=0;
 void RetireGeometry(){geometry={}; result=nullptr;}
''')
src = once(src, 'assert(!old && !building && keep==(vk.queue!=vk.buildQueue));', '''
    assert(!building);
    if(old){assert(!keep && !runtime && !result && f);++drops;}
    else assert(keep==(vk.queue!=vk.buildQueue));
''')
src = once(src, 'assert(false);return std::move(runtime);', 'assert(!geometry.width && runtime);return std::move(runtime);')
src = once(src, 'net=buildKey;', 'net=buildKey; result=&texture;')
# Use the real shutdown decision with a controlled finished / timeout signal.
src = '#include <chrono>\n' + once(src, 'struct {void join(){}} builder;', '''
 struct { bool detached=false; void join(){} void detach(){detached=true;} } builder;
 bool abandon=false,builderOwnsSession=false;
 std::chrono::steady_clock::time_point abandonedAt;
 struct {
     bool completes=false;
     bool wait_for(auto&,auto timeout,auto) {
         assert(timeout==std::chrono::milliseconds(2000));
         return completes;
     }
 } buildEnded;
 using HMODULE=void*;
 using LPCWSTR=void*;
 static constexpr unsigned GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,GET_MODULE_HANDLE_EX_FLAG_PIN=1;
 int MochizukiNrGetApi=0;
 void GetModuleHandleExW(unsigned,void*,void**){}
 static ''' + fixture['extract']('constexpr uint32_t kAbandonWaitMs', '\n') +
    fixture['extract']('    bool Abandon()', '    // The builder thread of a session'))
src = once(src, 'int main(){', 'void previous(){') + r"""
int main() {
 using audit222::Driver;
 constexpr UINT w=1856, h=1152;
 for (UINT drs : {0u,1u}) for (int n : {1, 66, 67, 68, 134}) {
    // The synthetic worker completes after n requests. n is an input, not a measured build duration.
    Driver direct({2128,1200},0,1,drs,28);
    assert(direct.request.workWidth==w && direct.request.workHeight==h);
    auto& s=direct.s;
    const auto current=s.runtime.get();
    assert(current && s.result);
    int missed=0, empty=0;
    for (int i=0;i<n;++i) {
       missed+=!s.frame(w,h,false,28,false,34,true);
       empty+=!s.runtime;
    }
    assert(missed==n && empty==n && s.drops==1 && s.launches==1 && !s.output);
    s.done();
    assert(s.frame(w,h,false,28,false,34,true) && s.output==UINT(n+1) && s.installed==1);
    Driver voted({2128,1200},0,1,drs,28);
    auto& p=voted.s;
    const auto running=p.runtime.get();
    for (int i=0;i<n;++i)
        assert(voted.draw() && p.runtime.get()==running && p.output==UINT(i+1) && p.net.width==2128);
    p.done();
    assert(voted.draw() && voted.arrived() && !p.drops && p.output==UINT(n+1));
    std::printf("2128x1200 RGBA8/RG16F -> %ux%u drs=%u simulated_calls=%d direct_missing=%d current_none=%d "
                "present_missing=%u current_source_id=%u\n",w,h,drs,n,missed,empty,voted.missing,p.output);
 }
 // In pre-SR mode the Present host explicitly has no authority to vote.
 Driver sr({2128,1200},0,1,1,28);
 sr.backend.ownLists=false;
 assert(sr.choose() && !sr.s.launches);
 for (unsigned fault=0; fault<10; ++fault) {
    Driver d({2128,1200},0,1,1,28);
    auto& s=d.s;
    if (fault==0) s.known=false;
    if (fault==1) s.budget=1;
    if (fault==2) s.vk.buildQueue=s.vk.queue;
    if (fault==3) s.throwStart=true;
    for (UINT i=1;i<=67;++i) assert(d.draw() && s.output==i && s.net.width==2128);
    if (fault<=3) {assert(!s.launches);continue;}
    if (fault==4) d.request=d.foveationGrid; // A -> B -> A
    if (fault==5) s.buildErrorKind=NrError::OutOfMemory;
    if (fault==6) s.buildErrorKind=NrError::DeviceLost;
    if (fault==7) s.buildErrorKind=NrError::Invalid;
    if (fault>=8) {
        s.buildEnded.completes=(fault==8);
        assert(s.Abandon()==(fault==8) && s.abandon);
        assert(s.builder.detached==(fault==9) && s.builderOwnsSession==(fault==9));
        continue;
    }
    s.done(fault==4 ? 0 : 1);
    if (fault==6) {
        try{d.draw();assert(false);}catch(const NrError&){}
        continue;
    }
    assert(d.draw() && s.output==68 && !s.installed && !s.gridBuild && s.runtime);
    if (fault==4) assert(s.retired==1);
 }
 std::puts("PASS unknown/low headroom, shared queue, failed start, A-B-A, OOM, device loss, build failure, "
           "shutdown completion/timeout (controlled clocks and worker)");
}
"""
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'grid'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-I', str(fixture['root'] / 'backend/mochizuki_runtime'), '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-no-pie', '-x', 'c++', '-', '-o', exe], check=True, input=src, text=True)
    print('grid223 sha256', sha256(src.encode()).hexdigest(), sha256(exe.read_bytes()).hexdigest(), flush=True)
    subprocess.run([exe], check=True)
