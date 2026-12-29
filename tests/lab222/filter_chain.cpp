// Compiled by boil_filter222.py, with the same D3D12 recorder as ghost_cost.py.
// The product code, including both proxy notifications and the actual filter, is inserted at the markers.
#include <memory>
#include <mutex>
#include <random>
#include <thread>
#include "Status222.h"
#include "backend/mochizuki_runtime/MochizukiNrApi.h"
@driver@
using UINT32 = unsigned;
using ULONG = unsigned long;
using ULONGLONG = uint64_t;
using ID3D12CommandAllocator = int;
using ID3D12GraphicsCommandList10 = ID3D12GraphicsCommandList;
#define STDMETHODCALLTYPE
constexpr HRESULT S_FALSE = 1;
template<class... T> void logstub(T&&...){}
#define LOG_INFO(...) logstub(__VA_ARGS__)
#define LOG_WARN(...) logstub(__VA_ARGS__)
#define LOG_ERROR(...) logstub(__VA_ARGS__)
namespace DlssNr::Submission::Hooks {
std::atomic<void (*)(ID3D12CommandList*)> g_onListRecycled {nullptr};
}
namespace Hooks = DlssNr::Submission::Hooks;
namespace Status222 = DlssNr::Status222;
namespace AmdPreSr { using ::Frame; }
namespace LemmyBench222 {
struct Meter { void Reject(UINT64) { assert(false); } } meter;
template<class... T> void ModelResult(T...) {assert(false);}
}
namespace DlssNr::Perf212 {
enum class Stage {Record};
struct Scope { explicit Scope(Stage) {} };
}
namespace DlssNr::Person { int WorkerDummy=0; struct Provider { int Latest(){return 0;} };
Provider Worker(){return {};} }
@boil@
struct Lifetime {
    virtual ULONG Release()=0;
    virtual HRESULT Reset(ID3D12CommandAllocator*, ID3D12PipelineState*)=0;
};
struct Proxy final : ID3D12GraphicsCommandList, Lifetime {
    using ID3D12GraphicsCommandList::ID3D12GraphicsCommandList;
    std::atomic<ULONG> refs{1};
    struct Logical {
        HRESULT result=0;
        HRESULT Reset(int*, ID3D12PipelineState*) { return result; }
        void Reset() {}
        void OnPso(ID3D12PipelineState*) {}
    } logical,contState,resBook,queryBook;
    bool splitIneligible=false;
    const char* splitIneligibleReason=nullptr;
    @notify@
    @release@
    @reset@
};
namespace MochizukiCut {
    @reservation@
    HRESULT TrySplitAtEvaluate(ID3D12GraphicsCommandList*) {return 0;}
    void ArmBetweenSlot(){}
}
bool SameObject(void* x,void* y){return x==y;}
uint64_t clockMs=500;
uint64_t GetTickCount64(){return clockMs;}
struct Stable {
    bool invalid=false;
    unsigned resets=0, kept=0, idle=0;
    ID3D12Resource stable;
    void Invalidate(){invalid=true;++resets;}
    void Idle(){invalid=true;++idle;}
    ID3D12Resource* Record(void*,Frame&,void*,bool continuous,float,float) {
        kept+=continuous && !invalid;invalid=false;return &stable;
    }
};
struct Partition : Stable {
    using Resource=Microsoft::WRL::ComPtr<ID3D12Resource>;
    @person@
    Capture captures[3]{};
    std::mutex captureMutex;
    ID3D12Fence signal;
    Microsoft::WRL::ComPtr<ID3D12Fence> fence{&signal};
    UINT64 fenceValue=0;
    ID3D12Resource* Record(void*,Frame&,void*,ID3D12Resource* result,bool,bool continuous,int,int,uint64_t*) {
        kept+=continuous && !invalid;invalid=false;return result;
    }
    std::string DiagnosticReport(){return {};}
    @personSubmit@
    @personDiscard@
};
namespace DlssNr::AmdBridge {
BoilPass* boil=nullptr;
Partition* person=nullptr;
Stable *stabilizer=nullptr, *edgeGuard=nullptr;
std::atomic<bool> historyBreak{false};
@discard@
}
struct MochizukiBackend;
std::atomic<MochizukiBackend*> g_recycleTarget{};
struct MochizukiBackend {
    @pending@
    @last@
    @probe@
    void InvalidateHistory(){ResetHistoryNow();}
    std::atomic<bool> exiting{},historyResetPending{};
    int lastReuseGrid=1;
    bool haveJitter=true,ownLists=false,refuse=false;
    ID3D12CommandQueue* queue=nullptr;
    unsigned cancelled=0,retired=0,resets=0;
    uint64_t frameId=0;
    void* session=this;
    struct {
        MochizukiNrApi table{};
        std::atomic<bool> discardExposure{};
        bool controlsSentValid=true,anyQueue=true;
        unsigned exposureMask=0;
        struct {bool apply_model=true;} controlsSent;
        int32_t (*retireOnQueue)(void*,void*,ID3D12CommandQueue*)=nullptr;
    } store,*api=&store;
    explicit MochizukiBackend(ID3D12CommandQueue* q):queue(q) {
        api->table.CancelUnsubmitted=[](void* p,void* job) {
            auto& b=*static_cast<MochizukiBackend*>(p);assert(b.pendingJobInfo.job==job);++b.cancelled;return 0;
        };
        api->table.RecordInputs=api->table.RecordOutputs=api->table.EnqueueNetwork=[](void*,void*,void*) {return 0;};
        api->table.Retire=[](void* p,void* job) {
            auto& b=*static_cast<MochizukiBackend*>(p);assert(b.pendingJobInfo.job==job);++b.retired;return 0;
        };
        api->table.ResetHistory=[](void* p) {++static_cast<MochizukiBackend*>(p)->resets;return 0;};
        @route@
    }
    struct FrameOrigin { uint64_t currentId=0,sourceId=0; unsigned age=0; };
    FrameOrigin ReadOrigin() const {assert(false);return {};}
    void SetStatus(const char*){}
    void ResetHistoryNow(){++resets;}
    ID3D12Resource* FirstPass(){assert(false);return nullptr;}
    static void OnListRecycled(ID3D12CommandList*);
    void ListRecycled(ID3D12CommandList*);
    void Submitted(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*);
    ID3D12Resource* FinishRecord(ID3D12GraphicsCommandList*,void*,void*);
    ID3D12Resource* Record(ID3D12GraphicsCommandList* cmd, const Frame& frame, ID3D12Resource* s) {
        @gate@
        MochizukiNrFrameInfo fi{};
        @identity@
        if(refuse)return nullptr;
        if(frame.ghost503Ready)*frame.ghost503Ready=true;
        return FinishRecord(cmd,reinterpret_cast<void*>(uintptr_t(fi.frame_id)),s);
    }
};
@finish@
@retire@
@recycle@
template <class T> struct Setting { T input;T value_or_default() const {return input;} };
struct Trial {
    ID3D12Device device;
    ID3D12CommandQueue q, other;
    Proxy list{&device},second{&device};
    ID3D12Resource rgb,mv,z,nr;
    ID3D12Resource* last=nullptr;
    Frame f{};
    MochizukiBackend backend{&q};
    BoilPass filter{&device,true};
    Stable stable,edge;
    Partition partition;
    struct {Setting<float> MochizukiBoilFilter,MochizukiStabilizerStrength{.5f},MochizukiStabilizerThreshold{1};
            Setting<bool> MochizukiApplyModel{true};} cfg{};
    bool ghost503Enabled=false,stabilizerFailed=false,afterUpscale=false;
    uint64_t runSerial=0,lastPersonSerial=0,lastBoilSerial=0,lastStabilizedSerial=0;
    uint64_t lastPersonTick=0,lastBoilTick=0,lastStabilizedTick=0;
    unsigned visits=0,duplicates=0;
    explicit Trial(unsigned mode=3) {
        using namespace DlssNr::AmdBridge;
        boil=&filter; person=&partition;stabilizer=&stable;edgeGuard=&edge;
        cfg.MochizukiBoilFilter.input=(mode&2)?.2f:0.f;
        ghost503Enabled=mode&1;
        mv.desc.Format=DXGI_FORMAT_R16G16_FLOAT;z.desc.Format=DXGI_FORMAT_R32_FLOAT;
        f.width=1920;f.height=1080;f.colour=&rgb;f.motion=&mv;f.depth=&z;f.jitterX=.25f;
    }
    bool run(Proxy* cmd, bool checkEarly=false) {
        using namespace DlssNr::AmdBridge;
        ++runSerial;
        cmd->visited=0;cmd->slot=unsigned(q.last%8);if(backend.pendingList!=cmd)cmd->last=last;
        cmd->answer=&nr;cmd->input=f.colour;cmd->mv=f.motion;cmd->depth=f.depth;
        Frame in=f;
        bool ghost503Ready=false,duplicate=false;
        in.duplicateEvaluation=&duplicate;
        if(ghost503Enabled)in.ghost503Ready=&ghost503Ready;
        constexpr int NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=1;
        const int flags=1;
        bool mochizuki=true,scaleXKnown=true,scaleYKnown=true,haveFlags=true,displayMotionDeclared=false;
        bool personWanted=true,personReady=true,jitteredMotion=false;
        int personPasses=1,personSettings=0;
        struct {bool keep=false;} continuity;
        uint64_t now=clockMs;
        auto* b=&backend;
        auto* sr=b;
        bool heldGrid=false;
        [[maybe_unused]] bool foveationJitter=true;
        if (checkEarly) {
            @recognize@
        }
        auto* s=&nr;
        ID3D12Resource* replacement=nullptr;
        struct Timer { void End(void*){} } *neuralTimer=nullptr;
        @record@
        [[maybe_unused]] const char* missingReason=nullptr;
        @post@
        {
@stable@
        }
        ++visits;
        return true;
    }
    void submit(Proxy* list, bool complete=true, bool changed=false) {
        using namespace DlssNr::AmdBridge;
        auto* b=&backend;
        ID3D12CommandList* batch[]{list};
        auto* c=batch;
        UINT n=1;
        auto* q=changed?&other:&this->q;
        @submit@
        last=list->last;
        if(complete)device.fence.done=q->last;
    }
};
bool repeat(unsigned mode, unsigned kind) {
    Trial t(mode);
    unsigned kept=0;
    for(unsigned i=0;i<1000;++i) {
        clockMs+=16;
        assert(t.run(&t.list));
        assert(t.backend.pendingJobInfo.inputId==i+1);
        auto job=t.backend.pendingJobInfo.job;
        assert(job && t.backend.pendingList==&t.list);
        kept+=t.list.history;
        auto before=counters;
        if(kind) {
            assert(t.run(kind%2?&t.list:&t.second,kind>=3));
            assert(t.backend.pendingJobInfo.job==job && t.backend.pendingList==&t.list && before==counters);
        }
        t.submit(&t.list);
        assert(!t.backend.pendingList && t.backend.retired==i+1);
    }
    const auto stats=t.filter.GetStats503();
    std::printf("mode=%u repeat=%u kept=%u/1000 serial=%llu observed=%u mask=%u stabilizer=%u\n",
        mode,kind,kept,(unsigned long long)t.runSerial,stats.calls,t.partition.kept,t.stable.kept);
    return t.runSerial==1000 && t.visits==1000 && t.backend.frameId==1000 && !t.backend.resets &&
           kept==(mode?999u:0u) && t.partition.kept==999 && t.stable.kept==999 &&
           !t.partition.idle && !t.stable.idle && stats.calls==((mode&1)?1000u:0u) &&
           stats.history==((mode&1)?999u:0u);
}
bool discarded(bool release) {
    Trial t;
    auto dead=std::make_unique<Proxy>(&t.device);
    t.run(dead.get());
    auto& cap=t.partition.captures[0];
    cap.state=Partition::Capture::Recorded;cap.list=dead.get();
    assert(t.second.Reset(nullptr,nullptr)==0 && t.backend.pendingList==dead.get());
    dead->logical.result=-1;
    assert(dead->Reset(nullptr,nullptr)<0 && t.backend.pendingList==dead.get());
    if(release){
        dead->refs=2;
        assert(dead->Release()==1 && t.backend.pendingList==dead.get());
        assert(!dead.release()->Release());
    } else {
        dead->logical.result=0;
        assert(!dead->Reset(nullptr,nullptr));
    }
    assert(!t.backend.pendingList && !t.backend.pendingJobInfo.job && t.backend.cancelled==1);
    unsigned ready=0;
    for(unsigned i=0;i<1024;++i) {
        clockMs+=16;
        t.run(&t.second);
        ready+=t.filter.Active();
        t.submit(&t.second);
    }
    std::printf("discard=%s ready=%u/1024 signals=%llu mask_idle=%u stable_kept=%u\n",
        release?"Release":"Reset",ready,(unsigned long long)t.q.last,t.partition.idle,t.stable.kept);
    return ready==1024 && t.q.last==1024 && t.stable.kept==1023 && t.partition.kept==1023 &&
           cap.state==Partition::Capture::Free && t.filter.GetStats503().history==1023;
}
int main(int argc,char** argv){
    assert(argc==2);std::setvbuf(stdout,nullptr,_IONBF,0);
    auto seed=unsigned(std::strtoul(argv[1],nullptr,10));
    std::printf("filter chain seed=%u\n",seed);
    bool pass=true;
    for(unsigned mode=0;mode<4;++mode)
        for(unsigned kind=0;kind<5;++kind)pass&=repeat(mode,kind);
    pass&=discarded(false);
    pass&=discarded(true);
    if(!pass)return 1;
}
