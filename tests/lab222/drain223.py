"""Exercise the real pressure-path wait policy using memory213's counted resources.
Win32, COM and Vulkan returns are controlled, never a physical timing measurement.
"""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError('assertions required')
if len(sys.argv) != 1:
    raise RuntimeError('run without arguments from the repository root')
base = runpy.run_path(str(Path.cwd() / 'tests/lemmylevni2/memory213.py'))
cut = base['cut']
code = base['code'].split('int main() {', 1)[0]


def replace(first, after, new):
    global code
    start = code.index(first)
    end = code.index(after, start)
    code = code[:start] + new + code[end:]


replace('using VkResult=int;', 'UINT64 observed=', r"""
#include <latch>
#include <thread>
enum VkResult {VK_SUCCESS=0,VK_TIMEOUT=2,VK_ERROR_DEVICE_LOST=-4,VK_ERROR_OUT_OF_HOST_MEMORY=-1,
               VK_ERROR_OUT_OF_DEVICE_MEMORY=-2};
using HRESULT=int32_t;
using HANDLE=int*;
using VkFence=int;
constexpr int S_OK=0, FALSE=0, D3D12_FENCE_FLAG_NONE=0, ERROR_TIMEOUT=1460;
constexpr int E_OUTOFMEMORY=int32_t(0x8007000eu),E_INVALIDARG=int32_t(0x80070057u);
constexpr int DXGI_ERROR_DEVICE_REMOVED=int32_t(0x887a0005u),DXGI_ERROR_DEVICE_RESET=int32_t(0x887a0007u),
              DXGI_ERROR_DEVICE_HUNG=int32_t(0x887a0006u);
constexpr unsigned ERROR_INVALID_HANDLE=6,ERROR_GEN_FAILURE=31;
constexpr unsigned WAIT_OBJECT_0=0,WAIT_TIMEOUT=258,WAIT_FAILED=0xffffffffu;
int HRESULT_FROM_WIN32(int error){return int32_t(0x80070000u|unsigned(error));}
bool FAILED(int hr){return hr<0;}
bool SUCCEEDED(int hr){return hr>=0;}
#define IID_PPV_ARGS(f) f
enum Case{Ok,NoFence,NoEvent,SignalLost,RegisterError,TimedOut,FailedWait,EmptyError,TimelineTimeout,
          FenceTimeout,DeviceLost,Blocked};
struct Monitor {
    Case mode=Ok;
    unsigned lastError=0;
    int fences=0,events=0,queue=0,count=0,signals=0,timelines=0,fenceWaits=0,resets=0;
    unsigned expected=30000;
} m;
std::latch started{1},resume{1};
struct ID3D12Fence{
    HRESULT SetEventOnCompletion(int value,HANDLE ev){
        assert(value==1 && ev==&m.events);
        return m.mode==RegisterError?E_INVALIDARG:S_OK;
    }
    void Release(){assert(--m.fences==0);delete this;}
};
struct Device {
    HRESULT CreateFence(int v,int flags,ID3D12Fence** f){
        assert(v==0 && flags==0);
        if(m.mode==NoFence)return E_OUTOFMEMORY;
        ++m.fences;
        *f=new ID3D12Fence;
        return S_OK;
    }
} fake;
HANDLE CreateEventW(void*,int,int,void*){
    if(m.mode==NoEvent)return nullptr;
    assert(++m.events==1);
    return &m.events;
}
unsigned GetLastError(){return m.lastError;}
void CloseHandle(HANDLE ev){assert(ev==&m.events && --m.events==0);m.lastError=0;}
unsigned WaitForSingleObject(HANDLE ev,unsigned ms){
    assert(ev==&m.events && ms==m.expected && m.queue==m.count+1);
    ++m.count;
    if(m.queue==2){
        if(m.mode==TimedOut)return WAIT_TIMEOUT;
        if(m.mode==FailedWait || m.mode==EmptyError){
            m.lastError=m.mode==FailedWait?ERROR_INVALID_HANDLE:0;
            return WAIT_FAILED;
        }
        if(m.mode==Blocked){started.count_down();resume.wait();}
    }
    return WAIT_OBJECT_0;
}
struct IUnknown {
    int refs=1;
    void AddRef(){assert(refs>0);++refs;}
    void Release(){assert(--refs>=0);}
};
struct ID3D12CommandQueue: IUnknown {
    int id;
    explicit ID3D12CommandQueue(int n):id(n){}
    HRESULT Signal(ID3D12Fence* f,int n){
        assert(f && n==1 && refs>=2 && ++m.signals==id);
        m.queue=id;
        return m.mode==SignalLost?DXGI_ERROR_DEVICE_REMOVED:S_OK;
    }
};
IUnknown* Identity(ID3D12CommandQueue* q){q->AddRef();return q;}
constexpr int VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO=1,VK_TRUE=1;
struct VkSemaphoreWaitInfo {
    int type;
    int semaphoreCount=0;
    int* pSemaphores=nullptr;
    const uint64_t* pValues=nullptr;
};
VkResult vkWaitSemaphores(int,const VkSemaphoreWaitInfo* wi,uint64_t ns){
    assert(m.count==3 && wi->semaphoreCount==1 && *wi->pValues==19 && ns==2000000000);
    ++m.timelines;
    return m.mode==TimelineTimeout?VK_TIMEOUT:m.mode==DeviceLost?VK_ERROR_DEVICE_LOST:VK_SUCCESS;
}
VkResult vkWaitForFences(int,int count,VkFence* pending,int all,uint64_t ns){
    assert(m.timelines==1 && count==3 && all==1 && ns==2000000000);
    assert(pending[0]==1 && pending[1]==3 && pending[2]==5);
    ++m.fenceWaits;
    return m.mode==FenceTimeout?VK_TIMEOUT:VK_SUCCESS;
}
void VkCheck(int v,const char*) {assert(v==VK_SUCCESS);}
int vkResetFences(int,int count,int*){assert(count==3 || count==2);++m.resets;return 0;}
""" + cut('constexpr uint32_t kSlots =', '\n') + '\n' +
    cut('constexpr uint32_t kFallbacks =', '\n') + '\n' +
    cut('constexpr uint32_t kDrainWaitMs =', '\n') + '\n' +
    cut('struct NrError :', "// Any exception's kind") +
    cut('struct Producer\n', '// The frames handed to the Vulkan side'))
replace('    int fail=0;', '    struct {UINT64 value=', r"""
    bool atExit=false,lastProducerListed=true;
    Device* device=&fake;
    ID3D12CommandQueue* queue{};
    std::vector<Producer> producers;
    Producer failedProducer;
    std::atomic<uint64_t> lastFinished{19};
    VkFence done[kSlots]={1,2,3},fallbackDone[kFallbacks]={4,5};
""")
replace('    int DrainGameQueues(', '    bool inFlight[3]=', cut('    HRESULT DrainD3D12(', '    // Only allocation, drain') +
        cut('    VkResult WaitInFlight(', '    // fromVk at `value`'))
code += r"""
int main(){
    unsigned wrong=0;
    const char* names[]={"ok","no_fence","no_event","signal_lost","register_error","wait_timeout",
                         "wait_failed","empty_error","timeline_timeout","fence_timeout","device_lost","blocked"};
    for(int exiting=0;exiting<=1;++exiting)for(int test=Ok;test<=(exiting?DeviceLost:Blocked);++test){
        m={};
        m.mode=Case(test);
        m.expected=exiting?2000:30000;
        ID3D12CommandQueue primary(1),first(2),second(3);
        Session s;
        s.atExit=exiting;
        s.queue=&primary;
        s.producers.push_back(Producer::Of(&first));
        s.producers.push_back(Producer::Of(&second));
        s.inFlight[0]=s.inFlight[2]=s.fallbackInFlight[1]=true;
        Set retained;
        retained.capture(s,1);
        retire(s,2);
        assert(retained.live()==7);
        NrError::Kind kind=NrError::Other;
        int hr=0;
        bool success=false;
        auto drain=[&]{
            try{s.Drain();success=true;}
            catch(const NrError& e){kind=e.kind;hr=e.hr;}
        };
        long heldUs=0;
        if(test==Blocked){
            std::thread caller(drain);
            started.wait();
            auto start=std::chrono::steady_clock::now();
            std::this_thread::sleep_for(std::chrono::milliseconds(25));
            assert(!success && retained.live()==7 && first.refs==4 && second.refs==4 &&
                   m.events==1 && m.fences==1 && !m.timelines && !m.fenceWaits && !m.resets);
            heldUs=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count();
            resume.count_down();
            caller.join();
        }else drain();
        assert(!m.events && !m.fences && primary.refs==1);
        assert(success==(test==Ok || test==Blocked));
        if(test==NoFence || test==NoEvent)assert(kind==NrError::OutOfMemory && m.count==0);
        if(test==RegisterError)assert(kind==NrError::Invalid && m.count==0);
        if(test==TimedOut || test==FailedWait || test==EmptyError){
            assert(kind==NrError::DeviceLost && FAILED(hr) && m.count==2);
            auto code=test==TimedOut?ERROR_TIMEOUT:test==FailedWait?ERROR_INVALID_HANDLE:ERROR_GEN_FAILURE;
            wrong+=hr!=HRESULT_FROM_WIN32(code);
        }
        if(test==SignalLost || test==DeviceLost)assert(kind==NrError::DeviceLost);
        if(test==TimelineTimeout || test==FenceTimeout)assert(kind==NrError::Timeout);
        assert(m.timelines==int(success || test==TimelineTimeout || test==FenceTimeout || test==DeviceLost));
        assert(m.fenceWaits==int(success || test==FenceTimeout));
        assert(m.resets==2*int(success));
        assert(retained.live()==(success?0:7) && first.refs==(success?1:3) && second.refs==first.refs);
        assert(s.inFlight[0]==!success && s.inFlight[2]==!success && s.fallbackInFlight[1]==!success);
        assert(s.producers.size()==(success?0u:2u) && s.lastProducerListed==!success);
        std::printf("exit=%d case=%s d3d_waits=%d per_wait_ms=%u vk_timeline=%d vk_fences=%d result=%s "
                    "hr=%08x resources_live=%d producer_refs=%d caller_held_us=%ld\n",exiting,names[test],
                    m.count,m.count?m.expected:0,m.timelines,m.fenceWaits,success?"complete":KindName(kind),
                    unsigned(hr),retained.live(),first.refs+second.refs,heldUs);
        // End the fixture after recording failure state. No work remains on the fake queues.
        s.FreeGraveyard();
        for(auto& p:s.producers)p.Release();
        assert(first.refs==1 && second.refs==1 && retained.live()==0);
    }
    std::printf("%s controlled_drains=23 unexpected_hresult=%u\n",wrong?"FAIL":"PASS",wrong);
    return wrong?1:0;
}
"""

# Diagnostic only. Preserve the terminal handling of unknown queue completion and
# the original timeout policy. Pass a wait error out separately from API failures.
diagnostic = code
for old,new in [
    ('HRESULT DrainD3D12(ID3D12CommandQueue* q)', 'HRESULT DrainD3D12(ID3D12CommandQueue* q, bool& waitFailed)'),
    ('std::vector<ID3D12CommandQueue*> list;', 'std::vector<ID3D12CommandQueue*> list;\n        bool waitFailed = false;'),
    ('DrainD3D12(q); FAILED(hr)', 'DrainD3D12(q, queues.waitFailed); FAILED(hr)'),
    ('throw NrError(hr == HRESULT_FROM_WIN32(ERROR_TIMEOUT) ?',
     'throw NrError(queues.waitFailed || hr == HRESULT_FROM_WIN32(ERROR_TIMEOUT) ?'),
    ("""if (SUCCEEDED(hr) && WaitForSingleObject(ev, atExit ? kDrainWaitMs : 30000) != WAIT_OBJECT_0)
            hr = HRESULT_FROM_WIN32(ERROR_TIMEOUT);""", """if (SUCCEEDED(hr))
        {
            const auto wait = WaitForSingleObject(ev, atExit ? kDrainWaitMs : 30000);
            if (wait == WAIT_TIMEOUT)
                hr = HRESULT_FROM_WIN32(ERROR_TIMEOUT);
            else if (wait != WAIT_OBJECT_0)
            {
                const auto error = wait == WAIT_FAILED ? GetLastError() : ERROR_GEN_FAILURE;
                waitFailed = true;
                hr = HRESULT_FROM_WIN32(error ? error : ERROR_GEN_FAILURE);
            }
        }"""),
]:
    if diagnostic.count(old) != 1:
        raise RuntimeError('source moved, review diagnostic: ' + old)
    diagnostic = diagnostic.replace(old,new)

with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'drain223'
    cxx = os.environ.get('CXX', 'g++')
    print('test',sha256(Path(__file__).read_bytes()).hexdigest())
    print('runtime',sha256(base['src'].encode()).hexdigest())
    for arm, source, expected in [('product',code,1),('test_only',diagnostic,0)]:
        subprocess.run([cxx, '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', exe],
                       check=True, input=source, text=True)
        for name, raw in [('fixture',source.encode()),('binary',exe.read_bytes())]:
            print('drain223', cxx, arm, name, sha256(raw).hexdigest(), flush=True)
        result = subprocess.run([exe], capture_output=True, text=True)
        print(result.stdout,end='')
        if result.stderr:
            print(result.stderr,file=sys.stderr)
        assert result.returncode==expected and not result.stderr and result.stdout.count('exit=')==23
        assert result.stdout.endswith('unexpected_hresult='+('4' if expected else '0')+'\n')
    print('PASS red product and green diagnostic-only controls')
