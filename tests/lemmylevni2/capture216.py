"""Run the capture request gate and exact RGB file/HTML writer against padded synthetic inputs on Linux."""
import re
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
header = (AMD / 'FrameCapture216.h').read_text(encoding='utf-8')
present = (AMD / 'PresentExperimental.h').read_text(encoding='utf-8')
backend = (AMD.parent / 'backend/MochizukiBackend.cpp').read_text(encoding='utf-8')
interface = (AMD.parent / 'backend/MochizukiBackend.h').read_text(encoding='utf-8')
menu = (ROOT / 'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text(encoding='utf-8')

assert not any(t in header for t in ('WaitForSingleObject', 'SetEventOnCompletion', 'ExecuteCommandLists', '->Signal('))
assert menu.count('LemmyCapture216::Request();') == 1
assert 'if (!modified || foveated || !pair.Allowed())' in present
assert 'input.Get(), runtimeAnswer, back,' in present
assert present.index('Compose(back, backState, result') < present.index('neuralTimer->End(') < present.index('comparison.Record(')
assert present.index('comparison.Record(') < present.index('attempt.BeginSubmit()') < present.index(
    'Check(queue->Signal(fence.Get(), ++serial))') < present.index('attempt.Covered(serial)')
assert 'done == UINT64_MAX' in header and 'done < job->ticket' in header and 'GetDeviceRemovedReason' in header
assert 'FreeLibraryWhenCallbackReturns(instance, j->owner)' in header

code = r"""
#include "FrameCompare216.h"
#include "SceneSdr.h"
#include "../backend/mochizuki_runtime/MochizukiNrControls.h"
#include <cassert>
#include <atomic>
#include <memory>
#include <mutex>
#include <future>
uint64_t now = 10;
uint64_t GetTickCount64() { return now; }
namespace LemmyCapture216 {
""" + header[header.index('enum Status'):header.index('struct Job')] + r"""
// Execute the actual submit, failure cleanup and fence checks. Fake the device and the OS callback only.
using UINT64 = uint64_t;
using LPCWSTR = const wchar_t*;
struct ID3D12Fence { UINT64 done=0; UINT64 GetCompletedValue() { return done; } };
struct Job {
    UINT64 ticket=0; bool networkRan=false; void* owner=nullptr;
    static void Write(Job* j) { delete j; state.store(Saved); }
};
int writes = 0, diagnostics = 0, mode = 0;
constexpr int GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4, MZ_NR_OK=0;
bool GetModuleHandleExW(int, LPCWSTR, void**) { return true; }
bool TrySubmitThreadpoolCallback(void(*callback)(Job*), Job* job, void*) { ++writes; callback(job); return true; }
void FreeLibrary(void*) {}
""" + header[header.index('struct Capture'):header.index('    // Input and composed')] + header[header.index(
    '    void Collect('):header.index('} // namespace LemmyCapture216')] + r"""
struct ID3D12CommandList {};
struct ID3D12CommandQueue {
    int calls=0;
    void ExecuteCommandLists(int, ID3D12CommandList**) { ++calls; }
};
struct ID3D12Resource {};
using ID3D12GraphicsCommandList=ID3D12CommandList;
struct FakeApi {
    int RecordInputs(void*,void*,ID3D12GraphicsCommandList*){ return 0; }
    void CancelUnsubmitted(void*,void*){}
    int EnqueueNetwork(void*, void*, ID3D12CommandQueue* q) { assert(q->calls==1); return mode==2 ? -1 : 0; }
    int (*GetLastError)(char*, unsigned) = [](char* s, unsigned n){
        ++diagnostics; assert(n>=2); s[0] = mode ? 'x' : 0; return 0;
    };
    void Retire(void*,void*) { mode=0; }
};
struct MochizukiBackend {
    using ExecFn = void(*)(ID3D12CommandQueue*, int, ID3D12CommandList**);
    mutable std::mutex jobMutex;
    uint64_t frameId=41;
""" + interface[interface.index('    struct PendingJobInfo'):interface.index('    mutable std::mutex recordMutex')] + r"""
    PendingJobInfo pendingJobInfo;
    bool MayShowDelayed() const;
    ID3D12Resource* RecordProducer(ID3D12GraphicsCommandList*,void*,void*);
    ID3D12Resource resource;
    void prepare(){ assert(RecordProducer(nullptr,this,&resource)==&resource); }
    struct {
        FakeApi table;
        PFN_MochizukiNrGetFrameOrigin getFrameOrigin=nullptr;
        bool controlsSentValid=true;
        MochizukiNrControls controlsSent=[]{ MochizukiNrControls c{}; c.apply_model=1; return c; }();
    } runtime, *api=&runtime;
    void* session = this;
    void SetStatus(const char*) {}
""" + interface[interface.index('    struct FrameOrigin'):interface.index('    // Own lists that will not')] + r"""
};
""" + backend[backend.index('ID3D12Resource* MochizukiBackend::RecordProducer('):backend.index(
    'bool MochizukiBackend::RecordConsumer(')] + backend[backend.index('MochizukiBackend::FrameOrigin MochizukiBackend::ReadOrigin('):backend.index(
    'void MochizukiBackend::CancelOwnLists(')] + r"""
void TestFailures() {
    // A failed SetControls leaves the old accepted values. A later reservation may change those
    // values, but not the snapshot of the queued job. Interleaved is host mode 4, runtime mode 0.
    for (unsigned reuse:{0u,1u}) for(unsigned mode:{0u,1u,2u,3u,4u})
        for(unsigned passes:{0u,1u}) for(unsigned method=0;method<5;++method) {
            MochizukiBackend host;
            assert(host.MayShowDelayed());
            auto& c=host.runtime.controlsSent;
            c.reno_frame_reuse=reuse;
            c.reno_frame_reuse_mode=mode;
            c.reno_passes_mode=passes;
            c.reno_fast_method=method;
            host.prepare();
            const bool delayed=reuse && (mode==0 || mode>=3) && !(passes && method==4);
            c={};
            host.runtime.controlsSentValid=false;
            assert(host.MayShowDelayed()==delayed);
            host.pendingJobInfo={};
            host.prepare();
            assert(host.MayShowDelayed());
        }
    // An uncertain submission deactivates unverified references without waiting on a submitter.
    {
        MochizukiBackend host;
        host.prepare();
        assert(!host.MayShowDelayed());
        std::lock_guard held(host.jobMutex);
        auto conflict=std::async(std::launch::async,[&]{return host.MayShowDelayed();});
        assert(conflict.wait_for(std::chrono::seconds(2))==std::future_status::ready && conflict.get());
    }
    Capture c;
    ID3D12Fence f;
    for (int scenario : {0,1,2,3,4,5}) {
        Request();
        {
            Attempt a{c,&f}; assert(a.active);
            c.job = std::make_unique<Job>();
            ID3D12CommandQueue q;
            MochizukiBackend b;
            mode=scenario<4 ? scenario : 0;
            if (scenario==4) b.runtime.controlsSent.apply_model=0;
            if (scenario==5) b.runtime.controlsSentValid=false;
            if (scenario==3) b.runtime.table.GetLastError=nullptr;
            b.prepare();
            b.runtime.controlsSentValid=false;
            b.SubmitOwnLists(&q,nullptr,nullptr,nullptr,a.BeginSubmit());
            assert(q.calls==2);
            a.Covered(f.done+1);
        }
        c.Collect(&f); assert(c.job && Current()==Saving);
        ++f.done; c.Collect(&f);
        assert(!c.job && Current()==(scenario ? Unsupported : Saved) && writes==1);
    }
    // No diagnostic query on an ordinary frame.
    ID3D12CommandQueue q;
    MochizukiBackend b;
    int before=diagnostics;
    b.runtime.getFrameOrigin=[](void*,void*,MochizukiNrFrameOrigin*){ assert(false); return -1; };
    b.prepare();
    b.SubmitOwnLists(&q,nullptr,nullptr,nullptr,nullptr);
    assert(q.calls==2 && before==diagnostics);
    // The binding must happen exactly once, even on failure, before the consumer runs. A stale job ID,
    // short answer, inconsistent source, missing export or passthrough cannot authorize a comparison.
    for (int scenario=0;scenario<=11;++scenario) {
        ID3D12CommandQueue queue;
        MochizukiBackend host;
        using Origin = MochizukiBackend::FrameOrigin;
        struct Binding { ID3D12CommandQueue* queue; Origin answer; unsigned calls; } binding{&queue,{},0};
        auto bind = [](void* opaque, const Origin& origin) noexcept {
            auto& b=*static_cast<Binding*>(opaque);
            assert(b.queue->calls==1);
            ++b.calls;
            b.answer=origin;
        };
        static int test;
        test=scenario;
        if (scenario!=4)
            host.runtime.getFrameOrigin=[](void*, void*, MochizukiNrFrameOrigin* o){
                assert(o->struct_size==sizeof(*o) && test!=9 && test!=10);
                o->current_id=test==5 ? 40 : test==11 ? 0 : 41;
                o->age=test<=2 ? test : test==6 ? 3 : 0;
                o->source_id=test==3 || test==11 ? 0 : test==7 ? 39 : o->current_id-o->age;
                if (test==8) --o->struct_size;
                return 0;
            };
        host.prepare();
        if (scenario==9) mode=2;
        if (scenario==10) host.pendingJobInfo.job=nullptr;
        if (scenario==11) mode=1;
        bool ran=false;
        host.SubmitOwnLists(&queue,nullptr,nullptr,nullptr,&ran,bind,&binding);
        const auto& o=binding.answer;
        assert(queue.calls==2 && binding.calls==1 && !host.pendingJobInfo.job);
        assert(o.valid==(scenario<=2) && ran==(scenario==0));
        if (o.valid) assert(o.currentId==41 && o.age==unsigned(scenario) && o.sourceId==41-o.age);
        else assert(!o.sourceId && o.currentId==(scenario==3?41:0));
        if (scenario<=8) {
            // Current-input capture cannot use the delayed source, even with successful NR. A missing
            // export on a legacy DLL retains the existing, separately gated aligned capture.
            MochizukiBackend capture;
            capture.runtime.getFrameOrigin=host.runtime.getFrameOrigin;
            ID3D12CommandQueue cq;
            capture.prepare();
            capture.SubmitOwnLists(&cq,nullptr,nullptr,nullptr,&ran);
            assert(cq.calls==2 && ran==(scenario==0 || scenario==4));
        }
    }
    // Observation only. A source is needed even if no capture is active.
    {
        MochizukiBackend host;
        host.runtime.getFrameOrigin=[](void*,void*,MochizukiNrFrameOrigin* o){
            o->current_id=41;o->source_id=40;o->age=1;return 0;};
        host.prepare(); mode=0; ID3D12CommandQueue inspectQueue;
        MochizukiBackend::FrameOrigin observed;
        host.SubmitOwnLists(&inspectQueue,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,&observed);
        assert(observed.valid && observed.sourceId==40 && observed.age==1);
        assert(observed.submitted && observed.clean && !observed.bypass);
        for(int failure : {1,2,3,4}) {
            ID3D12CommandQueue local;
            mode=failure<3 ? failure : 0;
            if(failure==3) host.runtime.getFrameOrigin=nullptr;
            if(failure==4) host.runtime.controlsSent.apply_model=0;
            host.prepare();
            host.SubmitOwnLists(&local,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,&observed);
            if(failure==1 || failure==4) assert(observed.bypass && !observed.clean);
            if(failure==2) assert(!observed.submitted);
            if(failure==3) assert(observed.submitted && !observed.valid);
        }
        mode=0;
    }
    // Close/start signal failure, final signal failure on a live device, device removal during signal.
    for (int scenario : {0,1,2}) {
        Request();
        try {
            Attempt a{c,&f}; assert(a.active);
            c.job = std::make_unique<Job>();
            if (scenario) *a.BeginSubmit()=true;
            if (scenario==2) f.done=UINT64_MAX;
            throw 1;
        } catch (int) {}
        assert(Current()==Error && bool(c.job)==(scenario==1));
        if (scenario==1) {
            ++f.done; c.Collect(&f); assert(c.job && writes==1);
            Request(); f.done=UINT64_MAX; c.Collect(&f);
            assert(!c.job && Current()==Pending); // removal cannot clobber another context's new request
            state.store(Ready); f.done=0;
        }
    }
}
}
int main() {
    using namespace LemmyCapture216;
    TestFailures();
    assert(!Take());
    Request(); now += 2001; assert(!Take() && Current() == Unsupported);
    Request(); assert(Take()); assert(!Take()); Request(); assert(!Take());
    state.store(Saved); Request(); assert(Current() == Pending);
    now += 2001; assert(Current() == Unsupported && !Take());
    for (unsigned mode : {0u,1u,2u,3u}) {
        LemmySdr::ScenePath p{true,false,false,true,true,true,mode,0,0};
        assert(p.Allowed() == (mode==1 || mode==2));
        p.reuse=false; assert(p.Allowed());
        p.hasUpscaler=true; assert(!p.Allowed());
        p.hasUpscaler=false; p.sdr8=false; assert(!p.Allowed());
    }
    // Two rows, odd width, mixed channel order, sentinel alpha and uninitialized-area stand-in.
    uint8_t src[] = {32,32,32,253,100,100,100,253,192,192,192,253,254,254,254,254,
                     255,0,0,253,0,255,0,253,0,0,255,253,254,254,254,254};
    uint8_t nr[] = {22,22,22,253,90,90,90,253,202,202,202,253,254,254,254,254,
                    0,0,255,253,0,255,0,253,255,0,0,253,254,254,254,254};
    Plane p[] = {{src,16,false},{nr,16,true},{src,16,false}};
    assert(!Compare("bad",p,5,2));
    assert(Compare("test",p,3,2));
    assert(!Compare("test",p,3,2));
    assert(Luma(p[0],0,1)==255*2126 && Luma(p[1],0,1)==255*2126);
    assert(Luma(p[0],2,1)==255*722 && Luma(p[1],2,1)==255*722);
}
"""
with tempfile.TemporaryDirectory() as path:
    d = Path(path)
    (d / 'test.cpp').write_text(code, encoding='utf-8')
    subprocess.run(['g++', '-std=c++20', '-pthread', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-no-pie',
                    '-I', str(AMD), 'test.cpp', '-o', 'test.exe'], cwd=d, check=True)
    subprocess.run([str(d / 'test.exe')], cwd=d, check=True)
    assert not (d / 'bad').exists()
    for name in ['oyun', 'nr', 'sonuc']:
        bitmap = (d / 'test' / (name + '.bmp')).read_bytes()
        assert bitmap[:2] == b'BM' and len(bitmap) == 78 and struct.unpack_from('<ii', bitmap, 18) == (3,-2)
        assert bitmap[54:66] == bytes(v for x in ([22,90,202] if name=='nr' else [32,100,192]) for v in [x]*3) + bytes(3)
        assert bitmap[66:] == bytes([0,0,255,0,255,0,255,0,0,0,0,0])
    html = (d / 'test/karsilastir.html').read_text(encoding='utf-8')
    assert '<script' not in html and 'https:' not in html and 'http:' not in html
    assert re.findall(r'<td>(\d+)</td><td>([-.0-9]+)</td><td>([-.0-9]+)</td>', html) == [
        ('2', '-5.00', '0.00'), ('3', '-3.33', '0.00'), ('1', '10.00', '0.00')]
print('PASS capture216: NR success vs fallback, submission failures, fence lifetime, one-shot + expiry, eligibility, mixed BGRA/RGBA, top-down RGB, padding, tone bands, no overwrite')
