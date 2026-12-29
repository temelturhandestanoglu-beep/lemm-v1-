"""When submission completes during Record's early checks, the admission decision must use the live job."""
import subprocess
import tempfile
from pathlib import Path

src = (Path(__file__).resolve().parents[2]/'OptiScaler/dlssnr/backend/MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
begin = src.index('    bool previousPending = false;')
end = src.index('    // Crucially before EnsureSession:', begin)
gate = src[begin:end]
assert not any(op in gate for op in ('CancelUnsubmitted', 'Retire(', 'Sleep(', 'WaitFor', 'yield(', 'while ('))

header = (Path(__file__).resolve().parents[2]/'OptiScaler/dlssnr/backend/MochizukiBackend.h').read_text()
matches = header[header.index('        bool Matches('):header.index('    } lastFrame;')]
cpp = r'''
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <mutex>
#define LOG_INFO(...) ((void)0)
using ULONGLONG = unsigned long long;
struct ID3D12CommandList{} previous, current;
struct ID3D12Resource{} first, second;
struct Frame {
    ID3D12Resource* colour=&second;
    unsigned width=1705, height=960;
    float jitterX=.25f, jitterY=.5f;
    bool reset=false;
    bool* duplicateEvaluation=nullptr;
    const Frame* evaluationInput=nullptr;
};
namespace AmdPreSr {using ::Frame;}
struct Harness {
    struct LastFrame : Frame { ULONGLONG tick=100, interval=17;
''' + matches + r'''
    } lastFrame;
    Harness() {lastFrame.colour=&first;}
    struct { void *job=&first; ID3D12CommandList *cmd=&previous; } pendingJobInfo;
    std::mutex jobMutex;
    bool repeatLogged=false,haveJitter=true,cancelling=false,ownLists=false;
    int lastReuseGrid=1;
    void* session=this;
    void* migrateTo=nullptr;
    std::atomic<bool> historyResetPending{},exiting{};
    unsigned hostResets=0,runtimeResets=0;
    struct Api {
        unsigned exposureMask=7;
        struct { void (*ResetHistory)(void*)=[](void* p){++static_cast<Harness*>(p)->runtimeResets;}; } table;
    } store,*api=&store;
    void ResetHistoryNow(){++hostResets; haveJitter=false;}
    void SetStatus(const char*){}
    enum Action{NoChange,Submitted,RetireError,Cancelled,Cancelling,Migrate,Exit} action=NoChange;
    // Deterministic interleave after the pending snapshot, before deciding whether to decline the next frame.
    ULONGLONG GetTickCount64() {
        std::lock_guard lock(jobMutex);
        if(action==NoChange)return 4000;
        if(action==Cancelling){cancelling=true;pendingJobInfo.cmd=nullptr;return 4000;}
        pendingJobInfo.job=nullptr;
        pendingJobInfo.cmd=nullptr;
        if(action==Cancelled || action==RetireError)historyResetPending=true;
        if(action==Migrate)migrateTo=&second;
        if(action==Exit)exiting=true;
        return 4000;
    }
    ID3D12Resource* admit(const Frame& frame={}, ID3D12CommandList* cmd=&current){
''' + gate + r'''
        return frame.colour;
    }
};
int main(){
    for(auto event : {Harness::Submitted,Harness::RetireError,Harness::Cancelled}){
        Harness h;h.action=event;
        assert(h.admit()==&second);
        assert(!h.historyResetPending && h.hostResets==(event==Harness::Submitted?0u:1u));
        assert(h.runtimeResets==0 && !h.pendingJobInfo.job);
    }
    for(auto event : {Harness::Migrate,Harness::Cancelling,Harness::Exit,Harness::NoChange}){
        Harness h;h.action=event;
        assert(!h.admit());
        if(event==Harness::NoChange || event==Harness::Cancelling)assert(h.pendingJobInfo.job==&first);
    }
    Harness late;
    for(unsigned i=0;i<1000;i++)assert(!late.admit() && late.pendingJobInfo.job==&first);
    assert(late.runtimeResets==1000);
    Harness same;
    assert(!same.admit({},&previous) && !same.runtimeResets);
    same.action=Harness::Submitted;
    assert(!same.admit(same.lastFrame) && !same.runtimeResets);
    for(int kind=0;kind<3;++kind) {
        Harness trial;
        bool duplicate=false;
        Frame frame;
        if(kind==1)frame.colour=&first;
        frame.duplicateEvaluation=&duplicate;
        assert(!trial.admit(frame,kind==2 ? &previous : &current));
        assert(duplicate==(kind!=0));
        assert(trial.runtimeResets==(kind==0 ? 1u : 0u));
    }
    Harness own;
    own.ownLists=true;own.action=Harness::Submitted;
    assert(!own.admit());
    std::puts("PASS NR overlap: refreshed completed work, resets, migration, lifetime, duplicates, 1000 late lists");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'gate'
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-pthread','-x','c++','-','-o',exe],
                   input=cpp, text=True, check=True)
    subprocess.run([exe],check=True,cwd=tmp)
