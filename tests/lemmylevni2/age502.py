"""Janblade #502, CPU diagnostic only. Real command list and between-slot code, synthetic clocks."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
nr = root / 'OptiScaler/dlssnr'


def cut(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


backend = (nr/'backend/MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
bridge = (nr/'amd/AmdBridge.cpp').read_text(encoding='utf-8-sig')
present = (nr/'amd/PresentExperimental.h').read_text(encoding='utf-8-sig')
record = cut(backend, 'ID3D12Resource* MochizukiBackend::Record(', '\n}')
submitted = cut(backend, 'void MochizukiBackend::Submitted(', '\n}')
assert 'if (previousPending)' in record and 'previous frame not submitted' in record
assert 'pendingJobInfo.cmd && lists[i] == pendingJobInfo.cmd' in submitted
assert 'pendingJobInfo.cmd != list' in backend and 'ClearPendingEnqueueIf(list, job)' in backend
assert 'f.motion = Resource(params, NVSDK_NGX_Parameter_MotionVectors)' in bridge
assert 'f.depth = Resource(params, NVSDK_NGX_Parameter_Depth)' in bridge
assert 'cmd->CopyResource(depth.Get(), realDepth)' in present and 'mochizuki->SubmitOwnLists(' in present
assert not any(token in backend + bridge + present for token in ('FinishedStale', 'captureEpoch', 'GuideRing'))

# Reuse the established mock device without running or weakening the input217 suite.
model = Path(__file__).with_name('input217.py').read_text(encoding='utf-8')
mocks = cut(model, '#include <algorithm>', 'enum { @PARAMS@')
mocks += cut(model, 'struct IUnknown {', 'struct Param {')
mocks += cut(model, 'struct D3D12_RESOURCE_BARRIER {', '@LOGICAL@')
mocks = mocks.replace('struct ID3D12CommandQueue {', '''constexpr int IID_IUnknown=0;
struct ID3D12CommandQueue {
    void QueryInterface(int, void** out) { *out=nullptr; }''')
logical = (nr/'submission/LogicalList.h').read_text(encoding='utf-8-sig')
cut_src = (nr/'backend/MochizukiEvaluateCut.h').read_text(encoding='utf-8-sig')
cpp = mocks + logical[logical.index('namespace DlssNr::Submission'):] + '\n#include <mutex>\n'
cpp += cut(cut_src, 'using EnqueueNetworkFn', '// QI for ILogicalCommandList')
cpp += cut(cut_src, 'inline uint64_t SetPendingEnqueue(', 'struct EnqueueDiagnostic')
cpp += r"""
#include "dlssnr/backend/Continuity.h"
using namespace DlssNr::Submission;
struct Trace { unsigned recording, close, submit, gpu, present, generation, frame, calls; };
int32_t enqueue(void*, void* job, void*) {
    auto& t = *static_cast<Trace*>(job);
    assert(t.recording<t.close && t.close<t.submit && !t.gpu && !t.calls);
    ++t.calls;
    return 0;
}
void between(ID3D12CommandQueue* queue, void* list) {
    BetweenThunk(queue, static_cast<ID3D12CommandList*>(list), nullptr);
}
int main() {
    unsigned cases=0, oldMiss=0, serial=0, submits=0, cancelled=0;
    for (unsigned fg : {0u,1u,2u,3u}) // off, attached but idle, x2, x3
    for (unsigned lead : {0u,1u,2u,4u,10u})
    for (bool cancel : {false,true})
    for (bool reuse : {false,true}) {
        ID3D12Device device;
        ID3D12GraphicsCommandList a, b;
        ID3D12CommandQueue q;
        LogicalList first, other;
        assert(first.BindProducer(&device,&device.alloc,&a)==S_OK);
        assert(other.BindProducer(&device,&device.alloc,&b)==S_OK);
        assert(first.Split()==S_OK);
        auto ticket=std::make_shared<ReadbackTicket>();
        assert(first.TrackReadback(ticket,&device.ring));
        Trace t {++serial,0,0,0,0,unsigned(first.Generation()),++cases,0};
        const auto reservation=SetPendingEnqueue(&device,&t,enqueue,nullptr,&a,&q);
        assert(reservation && Pending().receipt.load()!=reservation+2);
        assert(other.Close()==S_OK && first.Close()==S_OK);
        t.close=++serial;
        assert(!ticket->Ready(true) && !ticket->Ready(false));
        // A second list is submitted first, in the same presentation interval.
        assert(other.Execute(&q)==S_OK);
        ID3D12CommandList* unrelated=&b;
        ClearPendingEnqueueIfSubmitted(1,&unrelated);
        q.fence->done=q.last;
        assert(!t.calls && Pending().job==&t && !ticket->Ready(true));
        const unsigned perFrame=std::max(1u,fg), atRecord=100;
        const unsigned atSubmit=atRecord+lead*perFrame;
        const unsigned shown=atSubmit+perFrame+(fg==1);
        if(cancel) {
            assert(first.Reset(&device.alloc,nullptr)==S_OK);
            ClearPendingEnqueueIf(&a,&t);
            BetweenThunk(&q,&a,nullptr);
            assert(!t.calls && !ticket->Ready(true) && ticket->Ready(false));
            ++cancelled;
        } else {
            t.submit=++serial;
            assert(first.Execute(&q,between,static_cast<ID3D12CommandList*>(&a))==S_OK);
            assert(Pending().receipt.load()==reservation+2); // submitted but no GetLastError proof
            assert(t.calls==1 && !ticket->Ready(true));
            ++submits;
            if(reuse) {
                q.fence->done=q.last; // closed generation can be replayed
                assert(!ticket->Ready(true));
                assert(first.Execute(&q,between,static_cast<ID3D12CommandList*>(&a))==S_OK);
                assert(t.calls==1);
            }
            assert(first.Reset(&device.alloc,nullptr)==S_OK && !ticket->Ready(true));
            q.fence->done=q.last;
            t.gpu=++serial;
            assert(ticket->Ready(true));
            t.present=++serial;
            assert(t.submit<t.gpu && t.gpu<t.present);
            // #502 arithmetic for contrast only. No such window in the local submit path.
            unsigned window=2*perFrame-1;
            oldMiss += shown-atRecord>window;
            assert(shown-atSubmit <= window+(fg==1));
            assert(shown+window+2-atSubmit > window+(fg==1)); // genuine gap
        }
        assert(first.Generation()==t.generation+1);
        Trace next {++serial,0,0,0,0,unsigned(first.Generation()),t.frame+1000,0};
        SetPendingEnqueue(&device,&next,enqueue,nullptr,&a,&q);
        ClearPendingEnqueueIf(&a,&t); // a late cancellation cannot cancel a new job
        assert(Pending().job==&next);
        ClearPendingEnqueueIf(&a,&next);
        assert(!Pending().job);
        DlssNr::Continuity::SourceWatch watch;
        DlssNr::Continuity::Source source {1,2,2560,1440,10,10,1,false};
        assert(!watch.Changed(source,1000) && !watch.Changed(source,1016));
        source.swapchain=2;
        assert(watch.Changed(source,1032));
        assert(!watch.Changed(source,1281) && watch.Changed(source,1531)); // loading
    }
    assert(submits==40 && cancelled==40 && oldMiss==34);
    std::printf("PASS #502: %u traces, %u submitted once, %u cancelled, %u hypothetical record-age misses\n",
                cases,submits,cancelled,oldMiss);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'age502'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1', '-pthread', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(root/'OptiScaler'),
                    '-x', 'c++', '-', '-o', str(exe)], input=cpp, text=True, check=True)
    subprocess.run([exe], timeout=60, check=True)
