// 1.1.7.1 NR engine handover regression. Drives the real Live::Owner state
// machine with the Daniel gate rules. Built twice:
//   -DLEMMY_BASELINE_117  -> the 1.1.7 gate expressions, copied verbatim from
//                            DanielNrBackend::Quiescent/RetireGeneration (RED)
//   default               -> dlssnr/backend/NrHandover.h (GREEN)
// CPU only; no D3D12, no GPU.
#include "dlssnr/backend/NrLiveSwitch.h"
#include "dlssnr/backend/NrHandover.h"
#include <cstdio>
#include <string>
using namespace DlssNr::Backend;
using H=Handover::State;

#ifdef LEMMY_BASELINE_117
static bool DanielQuiescent(const H& s){ return !s.hasWork && !s.broken && !s.exiting; }
static bool DanielRetired(const H& s){ if(s.hasWork || s.broken || s.exiting)return false; return s.retired && !s.context; }
#else
static bool DanielQuiescent(const H& s){ return Handover::Quiescent(s); }
static bool DanielRetired(const H& s){ return Handover::Retired(s); }
#endif

static int failures=0;
static void Check(bool ok,const std::string& name){ std::printf("%s %s\n",ok?"PASS":"FAIL",name.c_str()); if(!ok)++failures; }

struct World {
    Live::Owner owner; H daniel{}; bool danielExists=false; bool mochiQuiet=true; bool prepareReady=true;
    std::uint64_t generation=0;
    // Mirrors AmdBridge::Evaluate: active Daniel gates the switch through its Quiescent();
    // retirement goes through RetireGeneration().
    bool Frame(Kind kind){
        const auto active=owner.Active();
        const bool settled=mochiQuiet && (active!=Kind::Daniel || (danielExists && DanielQuiescent(daniel)));
        return owner.Advance(Live::Request{kind,generation},settled,
            [&](Kind){ return prepareReady?Live::Preparation::Ready:Live::Preparation::Failed; },
            [&](Kind old){ return old==Kind::Daniel?(!danielExists || DanielRetired(daniel)):true; });
    }
    // Mirrors the Off path: every existing backend must be quiescent.
    bool FrameOff(){
        const bool settled=mochiQuiet && (!danielExists || DanielQuiescent(daniel));
        return owner.Advance(Live::Request{Kind::Off,generation},settled,
            [&](Kind){ return Live::Preparation::Ready; },
            [&](Kind old){ return old==Kind::Daniel?(!danielExists || DanielRetired(daniel)):true; });
    }
    void Publish(){ owner.SubmittedOutput(owner.Epoch(),Live::Request{owner.Active(),generation}); }
    bool Run(Kind kind,int frames){ ++generation; for(int i=0;i<frames;++i){ if(kind==Kind::Off?FrameOff():Frame(kind))return true; } return false; }
};

static World DanielRunning(){
    World w; w.danielExists=true; w.daniel={false,false,false,false,true,true};
    Check(w.Run(Kind::Daniel,4),"setup: Daniel active"); w.Publish(); return w;
}

int main(){
    { // 1. Healthy switch while running.
        auto w=DanielRunning(); w.daniel.context=false; w.daniel.retired=true;
        Check(w.Run(Kind::Mochizuki,4) && w.owner.Active()==Kind::Mochizuki,"healthy Daniel -> Mochizuki");
    }
    { // 2. GPU work not finished: waits, then completes once the fence passes.
        auto w=DanielRunning(); w.daniel.hasWork=true; w.daniel.context=false;
        Check(!w.Run(Kind::Mochizuki,50),"in-flight Daniel work blocks the handover");
        w.daniel.hasWork=false; Check(w.Run(Kind::Mochizuki,4),"handover completes after the work retires");
    }
    { // 3. Paused / menu: no frames reach the owner; switch resumes with frames.
        auto w=DanielRunning(); w.daniel.context=false; ++w.generation;
        w.owner.RequestChanged(Live::Request{Kind::Mochizuki,w.generation});
        Check(w.owner.Draining(),"request recorded without frames");
        Check(w.Frame(Kind::Mochizuki) || w.Frame(Kind::Mochizuki),"handover completes on the first frames after pause");
    }
    { // 4. Daniel failed permanently, no tracked work (destroy call failed): must not freeze NR.
        auto w=DanielRunning(); w.daniel.broken=true; w.daniel.context=true; w.daniel.retired=false;
        Check(w.Run(Kind::Mochizuki,1000) && w.owner.Active()==Kind::Mochizuki,"parked Daniel no longer blocks Daniel -> Mochizuki");
    }
    { // 5. Same failure, user turns NR off: the Off path waits for every existing backend.
        auto w=DanielRunning(); w.daniel.broken=true; w.daniel.context=true; w.daniel.retired=false;
        Check(w.Run(Kind::Off,1000) && w.owner.Active()==Kind::Off,"parked Daniel no longer blocks NR Off");
    }
    { // 6. Device lost: stay blocked, release nothing.
        auto w=DanielRunning(); w.daniel.broken=true; w.daniel.deviceLost=true;
        Check(!w.Run(Kind::Mochizuki,1000),"device loss keeps the handover closed");
    }
    { // 7. Broken with unknown GPU work (signal failed): stay blocked.
        auto w=DanielRunning(); w.daniel.broken=true; w.daniel.hasWork=true;
        Check(!w.Run(Kind::Mochizuki,1000),"unknown in-flight work keeps the handover closed");
    }
    { // 8. Rapid switching: only the newest request wins.
        auto w=DanielRunning(); w.daniel.context=false;
        for(int i=0;i<20;++i){ ++w.generation; w.Frame(i%2?Kind::Mochizuki:Kind::Off); }
        ++w.generation; bool done=false; for(int i=0;i<8 && !done;++i)done=w.Frame(Kind::Mochizuki);
        Check(done && w.owner.Active()==Kind::Mochizuki,"rapid switching settles on the last request");
    }
    { // 9. Failed model preparation: route stays off, later retry succeeds.
        auto w=DanielRunning(); w.daniel.context=false; w.prepareReady=false;
        Check(!w.Run(Kind::Mochizuki,10) && w.owner.Active()==Kind::Off,"failed preparation leaves NR off");
        w.prepareReady=true; Check(w.Frame(Kind::Mochizuki) && w.owner.Active()==Kind::Mochizuki,"preparation retry succeeds");
    }
    std::printf("failures=%d\n",failures);
    return failures?1:0;
}
