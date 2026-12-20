"""Exercise the NR slot acquisition and temporal reset code, including the 2.2.1 baseline.

The mock Vulkan driver counts actual calls to the potentially blocking entry point,
not time spent sleeping. Consecutive real cuts must all reach the next frame.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--ref', help='also usable on an unmodified 2.2.1 checkout for the failing comparison')
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]


def read(name):
    path = 'OptiScaler/dlssnr/backend/' + name
    if args.ref:
        return subprocess.check_output(['git', 'show', f'{args.ref}:{path}'], cwd=root).decode('utf-8-sig')
    return (root / path).read_text(encoding='utf-8-sig')


def cut(source, start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]


runtime = read('mochizuki_runtime/MochizukiNrRuntime.cpp')
host = read('MochizukiBackend.cpp')
header = read('MochizukiBackend.h')
assert 's->resetPending = true;' in cut(runtime, 'int32_t ResetHistory(void* context)', '\n}')
assert 's->resetPending.exchange(false)' in runtime
assert 'next.reset = queuedReset || info->reset || !continuous;' in runtime
assert 'fi.reset = reset ? 1u : 0u;' in host
cpp = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>
using VkDevice = int;
using VkFence = int;
using VkResult = int;
constexpr int VK_SUCCESS=0, VK_NOT_READY=1, VK_TIMEOUT=2, VK_ERROR_DEVICE_LOST=-4, VK_TRUE=1;
unsigned waits=0, polls=0, resets=0, resetCalls=0;
int status=0, onWait=0, resetResult=0;
VkResult vkGetFenceStatus(VkDevice device, VkFence fence){
    assert(device==12 && (fence==37 || fence==43));
    ++polls;
    return status;
}
VkResult vkWaitForFences(VkDevice device, unsigned count, const VkFence* fences, int all, uint64_t timeout){
    assert(device==12 && count==1 && (*fences==37 || *fences==43) && all==1 && timeout==250000000);
    ++waits;
    return status==VK_NOT_READY?onWait:status;
}
VkResult vkResetFences(VkDevice device, unsigned count, const VkFence* fences){
    assert(device==12 && count==1 && (*fences==37 || *fences==43));
    assert(status==VK_SUCCESS || (status==VK_NOT_READY && onWait==VK_SUCCESS));
    ++resets;
    return resetResult;
}
struct NrError{
    enum Kind {Timeout, DeviceLost};
    Kind kind;
    int result;
    NrError(Kind k,const char*,int v):kind(k),result(v){}
};
void VkCheck(int r,const char*){if(r!=VK_SUCCESS) throw NrError(NrError::DeviceLost,"lost",r);}
@SLOT_CONSTANTS@
using HRESULT=int;
constexpr HRESULT S_OK=0, E_OUTOFMEMORY=-2;
bool FAILED(HRESULT hr){return hr<0;}
struct ID3D12CommandQueue {
    unsigned refs=1, drained=0;
    bool fail=false;
    void AddRef(){++refs;}
    void Release(){assert(refs>1);--refs;}
};
struct DrainHarness {
    std::mutex submitMutex;
    ID3D12CommandQueue home, other, failed;
    ID3D12CommandQueue* queue=&home;
    struct Producer {ID3D12CommandQueue* queue=nullptr;} failedProducer;
    std::vector<Producer> producers={{&home}};
    HRESULT DrainD3D12(ID3D12CommandQueue* q){
        assert(q->refs>1);
        ++q->drained;
        return q->fail?-3:S_OK;
    }
    @DRAIN@
    HRESULT drain(){
        Queues all;
        return DrainGameQueues(all);
    }
};
struct Runtime {
    struct {int device=12;} vk;
    struct {int slotTimeoutAt=0;} hooks;
    unsigned slotTimeouts=0;
    unsigned nextSlot=0, nextFallback=0;
    bool inFlight[kSlots]={true}, fallbackInFlight[kFallbacks]={true};
    VkFence done[kSlots]={37}, fallbackDone[kFallbacks]={43};
    void run(int call=1){
        @NETWORK@
    }
    void fallback(){
        auto lost=[](const char*,VkResult r,int){return NrError(NrError::DeviceLost,"lost",r);};
        constexpr int S_OK=0;
        @FALLBACK@
    }
};
constexpr int MZ_NR_OK=0;
struct Session {
    std::atomic<bool> resetPending=false;
};
@RESET_API@
template<class... T> void LOG_ERROR(T...){}
using ID3D12Resource=int;
struct Backend {
    @FIELDS@
    std::atomic<bool> exiting=false, historyResetPending=false;
    std::mutex recordMutex;
    int lastReuseGrid=1;
    void* session=this;
    Session runtime;
    bool fail=false, consumed=false, continuous=true, request=false, failPrepare=false;
    unsigned calls=0;
    struct Api {
        struct Table {
            int (*ResetHistory)(void*)=[](void* ctx){
                auto& b=*static_cast<Backend*>(ctx);
                ++b.calls;
                if(b.fail) return -1;
                return ::ResetHistory(&b.runtime);
            };
            void (*GetLastError)(char*,unsigned)=nullptr;
            int PrepareFrame(void* ptr,int*,int*){
                auto& b=*static_cast<Backend*>(ptr);
                auto* s=&b.runtime;
                struct {bool reset=false;} next, frame{b.request};
                auto* info=&frame;
                bool queuedReset=false,continuous=b.continuous;
                @CONSUME@
                b.consumed=next.reset;
                return b.failPrepare ? -1 : MZ_NR_OK;
            }
        } table;
        unsigned exposureMask=7;
    } data,*api=&data;
    void SetStatus(const char*){}
    @METHODS@
    void decline(){
        std::lock_guard lock(recordMutex);
        @DECLINE@
        assert(!declineFrame("missing"));
    }
    void prepare(){
        std::lock_guard lock(recordMutex);
        @DEFERRED@
        int fi=0,job=0;
        @PREPARE@
        assert(frameRc==(failPrepare?-1:MZ_NR_OK));
    }
};
int main(){
    constexpr unsigned n=100000;
    for(unsigned i=0;i<n;++i){
        Runtime r;
        r.run();
        r.fallback();
        assert(!r.inFlight[0] && !r.fallbackInFlight[0] && !r.slotTimeouts);
    }
    assert(resets==2*n);
    const unsigned completedWaits=waits;
    for(unsigned i=0;i<n;++i){
        Backend b;
        b.haveJitter=true;
        b.RequestReset(true);
        assert(!b.haveJitter && !b.lastReuseGrid && b.runtime.resetPending && b.api->exposureMask==7);
        b.RequestReset(false);
        assert(!b.api->exposureMask && b.runtime.resetPending);
        b.decline();
        b.decline();
        b.prepare();
        assert(b.consumed && !b.runtime.resetPending);
        resetCalls+=b.calls;
    }
    DrainHarness d;
    for(unsigned i=0;i<n;++i){
        assert(d.drain()==S_OK && d.home.refs==1);
    }
    std::printf("completed=%u blocking-entry-calls=%u, pre-frame reset requests=%u API calls=%u, "
                "same-queue transitions=%u drains=%u\n",2*n,completedWaits,4*n,resetCalls,n,d.home.drained);
    if(completedWaits || resetCalls!=n || d.home.drained!=n) return 1;
    d.producers.push_back({&d.other});
    d.failedProducer.queue=&d.failed;
    assert(d.drain()==S_OK && d.home.drained==n+1 && d.other.drained==1 && d.failed.drained==1);
    d.other.fail=true;
    assert(d.drain()==-3 && d.home.drained==n+2 && d.other.drained==2 && d.failed.drained==2);
    d.failedProducer.queue=&d.home;
    d.home.fail=true;
    assert(d.drain()==-3 && d.home.drained==n+3 && d.other.drained==2);
    assert(d.home.refs==1 && d.other.refs==1 && d.failed.refs==1);
    assert(polls==2*n);
    Runtime r;
    status=VK_NOT_READY;
    onWait=VK_SUCCESS;
    r.run();
    r.fallback();
    assert(waits==2 && resets==2*n+2 && !r.inFlight[0] && !r.fallbackInFlight[0]);
    r={};
    onWait=VK_TIMEOUT;
    for(unsigned i=0;i<3;++i){
        try{r.run();assert(false);}catch(NrError e){
            assert(e.kind==(i==2?NrError::DeviceLost:NrError::Timeout));
            assert(e.result==VK_TIMEOUT && r.inFlight[0] && r.slotTimeouts==i+1);
        }
    }
    try{r.fallback();assert(false);}catch(NrError e){assert(e.result==VK_TIMEOUT && r.fallbackInFlight[0]);}
    assert(waits==6 && resets==2*n+2);
    status=VK_ERROR_DEVICE_LOST;
    try{r.run();assert(false);}catch(NrError e){assert(e.result==VK_ERROR_DEVICE_LOST && r.inFlight[0]);}
    try{r.fallback();assert(false);}catch(NrError e){assert(e.result==VK_ERROR_DEVICE_LOST && r.fallbackInFlight[0]);}
    assert(waits==6 && resets==2*n+2);
    status=VK_SUCCESS;
    resetResult=VK_ERROR_DEVICE_LOST;
    try{r.run();assert(false);}catch(NrError e){assert(e.result==VK_ERROR_DEVICE_LOST && r.inFlight[0]);}
    try{r.fallback();assert(false);}catch(NrError e){assert(e.result==VK_ERROR_DEVICE_LOST && r.fallbackInFlight[0]);}
    assert(waits==6 && resets==2*n+4);
    r={};
    r.hooks.slotTimeoutAt=1;
    auto before=polls;
    try{r.run();assert(false);}catch(NrError e){assert(e.kind==NrError::Timeout && r.inFlight[0]);}
    assert(before==polls && waits==6);
    Backend b;
    b.fail=true;
    b.RequestReset(false);
    assert(b.calls==1 && !b.runtime.resetPending);
    b.fail=false;
    b.RequestReset(false);
    assert(b.calls==2 && b.runtime.resetPending);
    b.prepare();
    assert(b.consumed);
    b.prepare();
    assert(!b.consumed);
    // No cooldown. Even a scene change on every real frame is propagated.
    for(unsigned i=0;i<n;++i){
        b.failPrepare=(i%2)==0;
        b.RequestReset(false);
        b.prepare();
        assert(b.consumed && !b.runtime.resetPending && b.calls==i+3);
    }
    b.failPrepare=false;
    {
        std::lock_guard hold(b.recordMutex);
        std::thread caller([&]{b.RequestReset(true);});
        caller.join();
        assert(b.historyResetPending && !b.runtime.resetPending);
    }
    b.prepare();
    assert(!b.historyResetPending && b.consumed && b.calls==n+3);
    for(unsigned i=0;i<n;++i){
        b.request=i&1;
        b.continuous=i&2;
        if(i&4) b.RequestReset(true);
        b.prepare();
        assert(b.consumed==bool((i&4) || b.request || !b.continuous));
    }
    std::puts("PASS unique drains, pending, timeout, lost device, reset failure, repeated cuts, gaps, deferred reset");
}
"""
parts = {
    'SLOT_CONSTANTS': cut(runtime, 'constexpr uint32_t kSlots =', '// A drain'),
    'DRAIN': cut(runtime, '    struct Queues\n', '    // `queues` were drained'),
    'RESET_API': cut(runtime, 'int32_t ResetHistory(void* context)', '\n}')+'\n}',
    'CONSUME': cut(runtime, 'next.reset = s->resetPending.exchange(false);', '\n            }'),
    'NETWORK': cut(runtime, 'const uint32_t slot = nextSlot;', 'nextSlot = (slot + 1)'),
    'FALLBACK': cut(runtime, 'const uint32_t k = nextFallback;', 'if (!fallbackCurrent[k])'),
    'FIELDS': cut(header, 'bool haveJitter =', '// Active extents'),
    'METHODS': cut(host, 'void MochizukiBackend::RequestReset(', 'std::string MochizukiBackend::Status()')
               .replace('void MochizukiBackend::', 'void '),
    'DECLINE': cut(host, 'const auto declineFrame =', 'if (!cmd || !frame.colour)'),
    'DEFERRED': cut(host, 'if (historyResetPending.exchange(false', 'if (sameList)'),
    'PREPARE': cut(host, 'int32_t frameRc = api->table.PrepareFrame(', '// Preflight is advisory.'),
}
# Include the ownership transition immediately before PrepareFrame on builds that implement it.
if 'resetArmed222' in header:
    parts['PREPARE'] = cut(host, 'resetArmed222 = false;\n    int32_t frameRc', '// Preflight is advisory.')
    assert 'resetArmed222 = false;' in cut(host, '    session = ctx;', '    sessionFailures = 0;')
    assert 'resetArmed222 = false;' in cut(host, 'bool MochizukiBackend::Reserve(', 'const int32_t rc = api->table.PrepareFrame')
for key, block in parts.items():
    cpp = cpp.replace('@'+key+'@', block)
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp)
    (path/'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Werror', '-pthread', '-O1', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    'test.cpp', '-o', 'test'], cwd=temp, check=True)
    raise SystemExit(subprocess.run([str(path/'test')], cwd=temp).returncode)
