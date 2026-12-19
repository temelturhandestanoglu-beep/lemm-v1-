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
#include <cassert>
#include <atomic>
#include <memory>
#include <mutex>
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
struct FakeApi {
    int EnqueueNetwork(void*, void*, ID3D12CommandQueue* q) { assert(q->calls==1); return mode==2 ? -1 : 0; }
    int (*GetLastError)(char*, unsigned) = [](char* s, unsigned n){
        ++diagnostics; assert(n>=2); s[0] = mode ? 'x' : 0; return 0;
    };
    void Retire(void*,void*) { mode=0; }
};
struct MochizukiBackend {
    using ExecFn = void(*)(ID3D12CommandQueue*, int, ID3D12CommandList**);
    std::mutex jobMutex;
    struct { void* job; } pendingJobInfo { this };
    struct {
        FakeApi table;
        bool controlsSentValid=true;
        struct { unsigned apply_model=1; } controlsSent;
    } runtime, *api=&runtime;
    void* session = this;
    void SetStatus(const char*) {}
    void SubmitOwnLists(ID3D12CommandQueue*, ID3D12CommandList*, ID3D12CommandList*, ExecFn, bool*);
};
""" + backend[backend.index('void MochizukiBackend::SubmitOwnLists('):backend.index(
    'void MochizukiBackend::CancelOwnLists(')] + r"""
void TestFailures() {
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
    b.SubmitOwnLists(&q,nullptr,nullptr,nullptr,nullptr);
    assert(q.calls==2 && before==diagnostics);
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
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-no-pie',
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
