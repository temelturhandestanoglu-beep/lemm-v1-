"""Run the actual cancellation, retirement and drain paths with counted D3D resources and fake queues."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
runtime = root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"
src = (Path(sys.argv[1]) if len(sys.argv) > 1 else runtime).read_text(encoding="utf-8")


def cut(start, end):
    at = src.index(start)
    return src[at:src.index(end, at)]


code = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
using UINT64=uint64_t;
using VkResult=int;
using HRESULT=int;
constexpr int VK_SUCCESS=0, VK_TIMEOUT=1, ERROR_TIMEOUT=258, kDrainWaitMs=2000, kSlots=3, kFallbacks=2;
int HRESULT_FROM_WIN32(int error){return error;}
bool FAILED(int hr){return hr!=0;}
int KindOf(int error){return error;}
struct NrError {
    enum { DeviceLost=7 };
    NrError(int,const char*,int,int=0) {}
};
void VkCheck(int v,const char*) {assert(v==VK_SUCCESS);}
int vkResetFences(int,int,int){return 0;}
UINT64 observed=0;
int queries=0, queryError=0;
int vkGetSemaphoreCounterValue(int,int,UINT64* value){++queries; *value=observed; return queryError;}
struct ID3D12Resource {
    int refs=1;
    void AddRef(){assert(refs>0); ++refs;}
    void Release(){assert(refs>0); --refs;}
};
struct Buffer { ID3D12Resource* resource=nullptr; };
struct FrameBuffers {
    int* releases;
    void Release(int) {assert(++*releases==1);}
};
enum { MZ_NR_OK, MZ_NR_JOB_PREPARED, MZ_NR_JOB_PRODUCER_SUBMITTED, MZ_NR_JOB_CONSUMER_COMPLETE,
       MZ_NR_JOB_NR_COMPLETE, MZ_NR_JOB_RETIRED };
void* JobHandle(uint64_t gen){return reinterpret_cast<void*>(uintptr_t((gen << 1) | 1));}
struct Session {
    std::mutex submitMutex,jobMutex;
    bool resetPending=false, seedRestoredOutput=false;
    struct {int state=0;bool enqueued=false;} job;
    uint64_t jobGen=0;
    @grave@
    @buried@
    // No fixture here retires an eligible float pair. cronos216.py runs the actual cache.
    void DropAlternate() {}
    bool SaveAlternate(FrameBuffers&) {assert(false); return false;}
    struct { int device=1; } vk;
    bool deviceLost=false;
    int fail=0;
    uint64_t retireDuringDrain=0;
    struct Queues { bool waitFailed=false; };
    std::vector<int> producers;
    struct {UINT64 value=0;UINT64 GetCompletedValue() const{return value;}} fence;
    struct To {decltype(Session::fence)* fence;} toVk{&fence};
    struct {int semaphore=0;} fromVk;
    struct MemoryTiming {
        using Clock=std::chrono::steady_clock;
        void End(const char*,Clock::time_point) {}
    } drainTiming;
    int DrainGameQueues(Queues&){
        if(retireDuringDrain)retiredGen=retireDuringDrain;
        return fail==1?1:0;
    }
    int VulkanIdle(int){return fail==2?VK_TIMEOUT:VK_SUCCESS;}
    void ForgetProducers(Queues&){producers.clear();}
    int done=0,fallbackDone=0;
    bool inFlight[3]={},fallbackInFlight[2]={};
    Buffer input,output,motionBuffer,depthBuffer,firstOutput;
    ID3D12Resource *result=nullptr,*firstResult=nullptr;
    @drain@
    @keep@
};
@cancel@
@retire@

struct Set {
    std::array<ID3D12Resource,7> refs;
    void cancel(Session& s, uint64_t id, bool full=true, int state=MZ_NR_JOB_CONSUMER_COMPLETE) {
        s.jobGen=id;
        s.job.state=state;
        s.input.resource=&refs[0];
        s.output.resource=&refs[1];
        s.motionBuffer.resource=&refs[2];
        s.result=&refs[3];
        s.depthBuffer.resource=full?&refs[4]:nullptr;
        s.firstOutput.resource=full?&refs[5]:nullptr;
        s.firstResult=full?&refs[6]:nullptr;
        CancelUnsubmitted(&s, JobHandle(id-1));
        assert(!s.orphaned);
        CancelUnsubmitted(&s, JobHandle(id));
        assert(s.orphaned);
    }
    void bury(Session& s) {
        s.KeepOrphaned();
        s.KeepOrphaned();
        // Retirement can release the geometry's own D3D references before the cancelled copy list is safe.
        for(auto& r:refs)r.Release();
    }
    void capture(Session& s, uint64_t id, bool full=true, int state=MZ_NR_JOB_CONSUMER_COMPLETE) {
        cancel(s,id,full,state);
        bury(s);
    }
    int live() const {
        int n=0;
        for (auto& r:refs) {assert(r.refs==0||r.refs==1);n+=r.refs;}
        return n;
    }
};
void retire(Session& s,uint64_t gen) {
    s.jobGen=gen;
    s.job.enqueued=true;
    s.submittedGen=gen;
    s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
    Retire(&s,JobHandle(gen));
}
// A frame can keep cached depth buffers when an older ABI sends no depth fields.
void depthFrame(bool available) {
    int touches=0;
    struct Counted { int* reads; operator int()const{++*reads;return 7;} };
    struct Info { Counted depth_state,depth_inverted; float motion_scale_y=1; } data{{&touches},{&touches}};
    auto* info=&data;
    using D3D12_RESOURCE_STATES=int;
    [[maybe_unused]] constexpr int DXGI_FORMAT_UNKNOWN=0;
    [[maybe_unused]] struct {int depthFormat=1;} g;
    const int motionH=2;
    int* depth=available?&touches:nullptr;
    struct {float motionScaleY=0;int* depth=nullptr;int depthState=0;bool depthInverted=false;} next;
    @depth@
    assert(touches==(available?2:0) && next.depth==depth);
    assert(next.depthState==(available?7:0) && next.depthInverted==available);
}
int main() {
    int errors=0;
    // Retire without the between callback is not a normal submission or a discarded list.
    {
        Session s;
        Set a;
        s.jobGen=1;
        s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
        s.input.resource=&a.refs[0];
        s.result=&a.refs[3];
        Retire(&s,JobHandle(1));
        assert(s.missingProducer&&s.resetPending&&s.orphaned&&s.untrackedProducer&&!s.retiredGen);
        a.bury(s);
        retire(s,2);
        s.Drain();
        assert(a.live()==2);
        s.FreeGraveyard();
        assert(!a.live());
    }
    // Split failed after RecordInputs, before the host registered its pending list.
    // A can still execute after an unrelated retirement B and a newer cancellation C.
    for(int mode=0;mode<3;++mode){
        Session s;
        Set a,c;
        a.cancel(s,1,true,MZ_NR_JOB_PRODUCER_SUBMITTED);
        if(mode==1){ // A second cancellation on the same geometry cannot restore tracking.
            s.jobGen=2;
            s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
            CancelUnsubmitted(&s,JobHandle(2));
        }
        if(mode==2){ // A successful drain before the geometry changes proves nothing for A.
            retire(s,3);
            s.Drain();
        }
        a.bury(s);
        retire(s,4);
        c.capture(s,5,false);
        s.Drain();
        std::printf("split failure mode %d: delayed A holds %d/7, newest C holds %d/4\n",mode,a.live(),c.live());
        errors+=(a.live()!=7 || c.live()!=4);
        retire(s,6);
        s.Drain();
        errors+=(a.live()!=7 || c.live()!=0);
        s.FreeGraveyard(); // Session's successful shutdown
        assert(s.graveyard.empty()&&!a.live()&&!c.live());
    }
    // Interleave a newer cancellation with an older cancelled list that can now be released.
    {
        Session s;
        Set a,b;
        a.capture(s,1);
        retire(s,2);
        b.capture(s,3,false);
        for(int fail:{1,2}){
            s.fail=fail;
            try { s.Drain(); assert(false); } catch(NrError&) {}
            assert(a.live()>=4 && b.live()==4);
        }
        int protectedCount=a.live();
        s.fail=0;
        s.Drain();
        std::printf("cancelled buffers held %d/7, stale after drain %d, newest %d/4\n",
                    protectedCount,a.live(),b.live());
        errors+=(protectedCount!=7 || a.live()!=0 || b.live()!=4);
        retire(s,4);
        s.Drain();
        assert(!a.live()&&!b.live());
    }
    {
        Session s;
        Set a;
        a.capture(s,1);
        s.retireDuringDrain=2;
        s.Drain(); // a retire observed after the drain began is not proof for this drain
        errors+=a.live()!=7;
        s.Drain();
        assert(!a.live());
    }
    {
        Session s;
        int released=0;
        s.buried.push_back({{&released},10,9});
        observed=10;
        s.fence.value=8;
        for(int i=0;i<100000;++i)s.FreeBuried(false);
        std::printf("100000 pending producer polls, Vulkan queries %d\n",queries);
        errors+=(queries!=0);
        s.fence.value=UINT64_MAX;
        s.FreeBuried(false);
        errors+=(released!=0);
        observed=UINT64_MAX;
        s.fence.value=9;
        s.FreeBuried(false);
        errors+=(released!=0);
        observed=10;
        s.deviceLost=true;
        s.FreeBuried(false);
        errors+=(released!=0);
        s.deviceLost=false;
        s.producers={1,2};
        s.FreeBuried(false);
        errors+=(released!=0);
        s.producers.clear();
        queryError=1;
        s.FreeBuried(false);
        errors+=(released!=0);
        queryError=0;
        observed=9;
        s.FreeBuried(false);
        errors+=(released!=0);
        observed=10;
        s.FreeBuried(false);
        assert(released==1 && s.buried.empty());
    }
    for(int phase:{MZ_NR_JOB_PRODUCER_SUBMITTED,MZ_NR_JOB_NR_COMPLETE,MZ_NR_JOB_CONSUMER_COMPLETE}) {
        Session s;
        Set a;
        s.jobGen=1; s.job.state=MZ_NR_JOB_PREPARED;
        CancelUnsubmitted(&s,JobHandle(1));
        assert(!s.orphaned);
        s.job.enqueued=phase!=MZ_NR_JOB_CONSUMER_COMPLETE;
        a.capture(s,2,true,phase);
        s.Drain();
        assert(a.live()==7);
        retire(s,3);
        s.Drain();
        assert(!a.live());
    }
    if(errors) return 1;
    depthFrame(false);
    depthFrame(true);
    {
        Session s;
        Set groups[2];
        for(uint64_t i=1;i<=100000;++i){
            auto& next=groups[i%2];
            assert(!next.live()||i<=2);
            next=Set{};
            next.capture(s,i*2-1,i%3!=0);
            s.Drain();
            assert(next.live()==(i%3!=0?7:4));
            assert(s.graveyard.size()==1);
            if(i>1)assert(!groups[(i+1)%2].live());
            retire(s,i*2);
        }
        s.FreeGraveyard();
        assert(s.graveyard.empty()&&!groups[0].live()&&!groups[1].live());
    }
    std::puts("PASS memory213: 100000 alternated cancel/drain/retire generations, device loss and partial failures");
}
"""
for marker, a, b in [
    ("depth", "                next.motionScaleY = info->motion_scale_y", "                if (keep)"),
    ("grave", "    uint64_t retiredGen =", "    // The frame's buffers from before"),
    ("buried", "    struct Buried\n", "    // The next frame's buffers"),
    ("drain", "    void Drain()\n", "    void DestroyFences()"),
    ("keep", "    void KeepOrphaned()", "    // The geometry's buffers after"),
    ("cancel", "int32_t CancelUnsubmitted(", "int32_t Poll("),
    ("retire", "int32_t Retire(", "int32_t ResetHistory("),
]:
    code = code.replace("@"+marker+"@", cut(a,b))

with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "memory"
    subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread", "-no-pie",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                   input=code.encode(), check=True)
    subprocess.run([exe], check=True)

# Simulate BCrypt's incremental calls. Python compares every input byte against a separately generated pack.
# CNG itself is provided by Windows. The fixture also injects failures in each CNG operation.
digest = r"""
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <memory>
#include <string>
#include <vector>
using ULONG=unsigned;
using BCRYPT_HASH_HANDLE=void*;
constexpr int BCRYPT_SHA256_ALG_HANDLE=1;
int fail=0, live=0;
size_t peak=0, total=0;
FILE* trace;
FILE* _wfopen(const char* name,const wchar_t*){return std::fopen(name,"rb");}
int BCryptCreateHash(int,void** ctx,void*,int,void*,int,int) {
    if(fail==1)return -1;
    *ctx=&live; ++live; return 0;
}
int BCryptHashData(void* ctx,unsigned char* data,ULONG bytes,int) {
    assert(ctx==&live && live==1 && bytes);
    if(fail==2 && total)return -1;
    if(bytes>peak)peak=bytes;
    if(!fail)assert(std::fwrite(data,1,bytes,trace)==bytes);
    total+=bytes;
    return 0;
}
int BCryptFinishHash(void* ctx,unsigned char* out,ULONG n,int) {
    assert(ctx==&live && live==1 && n==32);
    if(fail==3)return -1;
    std::memset(out,0xab,n);
    return 0;
}
int BCryptDestroyHash(void* ctx){assert(ctx==&live); --live;return 0;}
@digest@
int main() {
    trace=std::fopen("observed","wb");
    assert(trace);
    assert(WeightFileHash("empty").empty() && live==0);
    assert(WeightFileHash("absent").empty() && live==0);
    for(fail=3;fail>=0;--fail){
        total=0;
        std::string s=WeightFileHash("synthetic");
        assert(!live);
        if(fail)assert(s.empty());
        else {
            assert(s.size()==64 && peak<=65536 && total==32*1024*1024+17);
            for(int i=0;i<64;++i)assert(s[i]==(i%2?'b':'a'));
        }
    }
    assert(!std::fclose(trace));
    std::printf("PASS INT4 readback: %zu bytes covered, largest block %zu bytes, three CNG failures\n",total,peak);
}
"""
# Keep the exact historical converter checks after retiring the two unused builders.
if len(sys.argv) == 1:
    import runpy
    review = runpy.run_path(str(Path(__file__).with_name("timing_review217.py")))
    name = runtime.relative_to(root).as_posix()
    prior = review["undo"](name, src.encode(), review["REVIEW_DRAIN223"][name])
    checked = review["undo"](name, prior, review["REVIEW_AUDIT222"][name])
    current = review["undo"](name, checked, review["REVIEW_FIXES222"][name])
    legacy = review["undo"](name, current, review["REVIEW_222"][name]).decode()
    assert not any(key in src for key in ("MakeInt4Weights(", "MakeSmallOptimizedWeights(", "MakeOptimizedWeights("))
    assert src.count("WeightFileHash(tmp)") == 1 and "written && pinned && WeightFileHash(tmp) != pinned" in src
else:
    legacy = src
assert legacy[legacy.index("static bool MakeInt4Weights("):].count("WeightFileHash(tmp)") == 2, "both INT4 paths must use the bounded readback"
assert legacy.count("WeightFileHash(tmp)") == 3 and "written && pinned && WeightFileHash(tmp) != pinned" in legacy
assert "WeightFileHash(out) == pinned" in src
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    exe=folder/"digest"
    pack=bytes(range(256))*131072+bytes(range(17))
    (folder/"synthetic").write_bytes(pack)
    (folder/"empty").write_bytes(b"")
    digest=digest.replace("@digest@",cut("static std::string WeightFileHash(", "// A network's own weights"))
    subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-no-pie", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe], input=digest.encode(), check=True)
    subprocess.run([exe], check=True, cwd=folder)
    assert (folder/"observed").read_bytes()==pack
