"""Compile the actual 2.2.2 F5 worker, motion selector and shared Windows pool boundary with counted doubles."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from run import CXX, cut  # noqa: E402

amd = here.parents[1] / 'OptiScaler/dlssnr/amd'
present = (amd / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
engine = cut(present, '    // Lemmylevni 2.0: the motion engine asked for.',
             '    // With neural off only the optical-flow guides are made')
ctor = cut(present, '    Context(ID3D12Device* d, ID3D12CommandQueue* q)', '    ComPtr<ID3D12Resource> Texture(')
assert 'f5->Init(' not in engine, 'F5 still constructs pipelines in Present'
assert ctor.index('F5Ready();') < ctor.index('CreateCommandAllocator('), 'start before the first context setup'
# A skipped clear requires an unconditional total write: compile-time contract for all F5 modes.
flow = (amd / 'F5Flow.cpp').read_text()
shader = flow.split('constexpr const char* kCopyShader = R"(')[1].split(')";')[0]
assert shader.count('if (') == shader.count('return') == 1
assert 'if (p.x >= width || p.y >= height) return;' in shader
assert '[numthreads(8,8,1)]' in shader and 'targetMotion[p.xy] = ok ? v : float2(0, 0);' in shader
record = flow.split('bool F5Flow::Record(')[1]
assert record.count('return true;') == 1
assert record.index('list->Dispatch((width + 7) / 8, (height + 7) / 8, 1);') < record.index('return true;')
for n in range(1, 16385):  # all D3D12 2D resource extents on both axes, including odd resolutions
    assert n <= ((n+7)//8)*8 < n+8

# Reuse the Windows pool test double, including module-pin accounting, and the F5 selector
# harness. Replace only their fake scheduling boundary with the actual 2.2.2 header.
warm = (here / 'warm217.py').read_text()
windows = cut(warm, '#include <atomic>', '@SUPPORT@')
com = cut(warm, 'namespace Microsoft::WRL {', 'namespace LemmyGuardDxbc {')
fixture = (here / 'f5_engine_select.cpp.in').read_text().split('int main()')[0]
fixture = fixture.replace('struct ID3D12Device {};', r'''
#define SUCCEEDED(hr) ((hr) >= 0)
struct ID3D12Device : std::enable_shared_from_this<ID3D12Device> {
    bool removed=false;
    int GetDeviceRemovedReason() {return removed ? -1 : 0;}
};
std::atomic<int> gate{0};
static bool throws=false;
''')
fixture = fixture.replace('        ++inits;', r'''
        CHECK(worker);
        ++inits;
        if (gate==1) {
            gate=2;
            while (gate==2) std::this_thread::yield();
        }
        if (throws) throw std::runtime_error("driver error");
''')
fixture = fixture.replace('struct Ctx\n{', '''}
#include "F5Warm222.h"
namespace AmdPresentExperimental {
struct Ctx
{''')
fixture = fixture.replace(cut(fixture, '    // Only the scheduling boundary', '    bool f5Reported'), '    F5Warm222 f5Warm;\n')
fixture = fixture.replace('++ffxRecords;', 'flowCreated = true; ++ffxRecords;')
fixture = fixture.replace('@RECORD_MOTION@', engine)
assert 'bool Poll(' not in fixture and 'F5Warm222 f5Warm;' in fixture
main = r'''
int main()
{
    auto& selected = Config::Instance()->LegacyFlowEngine.v;
    auto dev=std::make_shared<ID3D12Device>();
    auto launch=[&](bool cold){
        auto c=std::make_unique<Ctx>();
        c->device.p=dev.get();
        c->flowCreated=!cold;
        c->flowFrames=cold ? 0 : 77;
        if(c->F5Requested()) c->F5Ready();
        return c;
    };
    auto idle=[&]{
        CHECK(!queued && !refs && !deferred && !AmdPreSr::Warm217::busy);
        CHECK(dev.use_count()==1);
    };
    Fresh();
    // Live switch: several seconds with the worker held. FidelityFX history remains
    // valid while the game continues to record. No queue duplication or caller wait.
    {
        selected=0;
        auto c=launch(false);
        CHECK(Frame(*c).valid && !queued && !F5Flow::inits);
        selected=1;
        CHECK(Frame(*c).valid && queued);
        gate=1;
        std::thread builder(drain);
        while(gate!=2) std::this_thread::yield();
        for (int i=0; i<100000; ++i) {
            auto r=Frame(*c);
            CHECK(!r.usedF5 && r.valid && !r.justValid && !r.cut && !c->f5);
        }
        CHECK(c->ffxRecords==100002 && !c->motionClears);
        selected=0;
        CHECK(Frame(*c).valid);
        gate=3;
        builder.join();
        CHECK(!Frame(*c).usedF5 && !c->f5);
        // Resize during warmup and re-select after the callback. No second Init.
        c->width=1023; c->height=719;
        selected=1;
        F5Flow::validFromRecord=false;
        auto r=Frame(*c);
        CHECK(r.usedF5 && !r.valid && c->motionClears==1 && c->list.heapSets==1);
        F5Flow::validFromRecord=true;
        ID3D12Resource depth;
        c->depth.p=&depth;
        auto& cfg=*Config::Instance();
        for (int i=0;i<100000;++i) {
            cfg.LegacyFlowCamera.v=bool(i&1);
            cfg.LegacyFlowEdges.v=bool(i&2);
            cfg.LegacyFlowStillHud.v=bool(i&4);
            cfg.LegacyFlowBackground.v=bool(i&8);
            auto* realDepth=(i&16) ? &depth : nullptr;
            auto x=Frame(*c,realDepth);
            CHECK(x.usedF5 && x.valid && x.justValid==(i==0));
            const auto s=F5Flow::lastSettings;
            CHECK(s.camera==bool(i&1) && s.edges==bool(i&2) && s.stillHud==bool(i&4));
            CHECK(s.background==bool(i&8) && F5Flow::lastDepth==realDepth);
        }
        CHECK(c->motionClears==1 && F5Flow::inits==1 && F5Flow::resets==1);
    }
    idle();
    // Cold startup has no live Optical Flow context. Same invalid, zero guide
    // as F5's ordinary first frame. A delayed callback cannot block fallback.
    Fresh();
    {
        ticks=3100;auto c=launch(true);
        CHECK(queued && !F5Flow::inits);
        for(int i=0;i<2000;++i) {
            ticks=3100+i;
            auto r=Frame(*c);
            CHECK(r.usedF5 && !r.valid && !r.justValid && !r.cut && !c->f5);
        }
        CHECK(c->motionClears==2000 && !c->ffxRecords);
        ticks=5100;
        CHECK(!Frame(*c).usedF5 && c->ffxRecords==1);
        drain();
        CHECK(Frame(*c).usedF5 && F5Flow::inits==1);
    }
    idle();
    // Busy gate shared with guard preparation: retry later, never enqueue twice.
    Fresh();
    {
        CHECK(AmdPreSr::Warm217::Submit([]{}));
        auto c=launch(false);
        CHECK(Frame(*c).valid && !F5Flow::inits);
        drain();
        CHECK(!Frame(*c).usedF5 && queued);
        drain();
        CHECK(Frame(*c).usedF5 && F5Flow::inits==1);
    }
    idle();
    // Rejected task, worker failures, device loss either side of publication,
    // and wrong device. The current FFX history remains usable. No retry storm.
    for(int mode=0;mode<7;++mode){
        Fresh();
        submit=mode!=0; pin=mode!=1; throws=mode==2; F5Flow::initOk=mode!=3;
        auto c=launch(false);
        dev->removed=mode==4;
        if(queued) drain();
        if(mode==5) dev->removed=true;
        auto other=std::make_shared<ID3D12Device>();
        if(mode==6) c->device.p=other.get();
        for(int i=0;i<500;++i){
            auto r=Frame(*c);
            CHECK(!r.usedF5 && r.valid && !r.justValid && !r.cut);
        }
        CHECK(warnings==1 && !F5Flow::records && F5Flow::inits<=1);
        CHECK(!c->f5);  // no partial device resources retained on the foreground context
        if(mode==3) CHECK(std::string(c->f5Warm.Error())=="test failure");
        dev->removed=false; submit=pin=true; throws=false;
        c.reset();idle();
    }
    Fresh();
    // Cancellation before queue service does not retain device or call Init.
    for(int i=0;i<5000;++i) {
        auto c=launch(true);
        CHECK(queued && refs==1);
        c.reset();
        CHECK(dev.use_count()==1);
        drain();
        idle();
    }
    CHECK(!F5Flow::inits);
    // Cancellation during a driver's Init: no join on the caller, no early device free.
    for(int i=0;i<100;++i){
        gate=1;
        auto c=launch(true);
        std::thread t(drain);
        while(gate!=2)std::this_thread::yield();
        std::weak_ptr<ID3D12Device> old=dev;
        dev=std::make_shared<ID3D12Device>();
        c.reset();
        CHECK(!old.expired());
        gate=3;
        t.join();
        CHECK(old.expired());
        idle();
    }
    Fresh();
    // Immediate completion before Submit returns must also work.
    immediate=true;
    for(int i=0;i<5000;++i) {
        auto c=launch(true);
        CHECK(c->f5 && Frame(*c).valid && !c->motionClears);
        CHECK(!c->ffxRecords);
        c.reset(); idle();
    }
    CHECK(F5Flow::inits==5000);
    PASS("f5perf222: active/idle warmup, 100000 live fallback + 100000 clear-free, 32 setting/depth masks, 7 faults, 5100 cancellations, 5000 immediate");
}
'''
with TemporaryDirectory() as td:
    td = Path(td)
    (td / 'windows.h').write_text('')
    (td / 'F5Flow.h').write_text('')  # type already supplied by the engine-selection fixture
    (td / 'F5Warm222.h').write_bytes((amd / 'F5Warm222.h').read_bytes())
    source = td / 'motion.cpp'
    source.write_text(windows + com + fixture + main)
    binary = td / 'motion'
    subprocess.run(CXX + ['-pthread', '-I', str(td), '-I', str(amd), '-I', str(here), str(source), '-o', str(binary)],
                   check=True)
    subprocess.run([str(binary)], timeout=35, check=True)
