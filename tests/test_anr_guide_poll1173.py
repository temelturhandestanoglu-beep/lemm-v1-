#!/usr/bin/env python3
"""Replay production ReleaseGuideHold with an observable queue boundary."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red','green'), default='green')
p.add_argument('--source', type=Path, default=ROOT/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp')
a = p.parse_args()
s = a.source.read_text().split('void DLSSG_Dx12::ReleaseGuideHold(bool forceRetry)',1)[1]
body = s[:s.index('\nvoid DLSSG_Dx12::Deactivate()')]
driver = r'''
#include <optional>
#include <cstdint>
static unsigned now=1000, waits=0, signals=0, lastWait=0, frees=0;
static bool complete=false;
unsigned GetTickCount(){return now;}
#define FAILED(x) ((x)<0)
#define LOG_DEBUG(...) ((void)0)
constexpr int S_OK=0;
struct QueueIdle {
    explicit QueueIdle(void* queue):queue(queue){}
    void* Queue()const{return queue;}
    int Wait(int ms){lastWait=ms;++waits;++signals;return complete?0:-1;}
    int Poll(){lastWait=0;++waits;if(!pending){++signals;pending=true;}return complete?0:-1;}
    void* queue; bool pending=false;
};
struct DLSSG_Dx12 {
    struct GuidePresentUpdate {
        explicit GuidePresentUpdate(DLSSG_Dx12&){}
        explicit operator bool()const{return true;}
        bool NativeIdle()const{return true;}
    };
    bool _guideHolding=true,_isActive=true,_waitingNewFrameData=true,_guideRetiring=false,_guideOffConfirmed=false,_guideHoldUsesPoll=true;
    unsigned _guideFreeAttempt=0;
    int q=0;
    void* _gameCommandQueue=&q;
    std::optional<QueueIdle> _guideRetireIdle;
    bool DisableInterpolation(bool){return true;}
    bool FreeGuideResources(){++frees;return true;}
    void ReleaseGuideHold(bool);
};
void DLSSG_Dx12::ReleaseGuideHold(bool forceRetry) BODY
int main(int argc,char**) {
    bool red=argc>1;
    DLSSG_Dx12 anr;
    anr.ReleaseGuideHold(false);
    if(frees || waits!=1 || signals!=1 || lastWait!=(red?50u:0u))return 1;
    now+=249; anr.ReleaseGuideHold(false);
    if(waits!=1 || frees)return 2;
    ++now; anr.ReleaseGuideHold(false);
    if(frees || waits!=2 || signals!=(red?2u:1u))return 3;
    now+=250; complete=true; anr.ReleaseGuideHold(false);
    if(frees!=1 || signals!=(red?3u:1u))return 4;
    return 0;
}
'''
with tempfile.TemporaryDirectory() as directory:
    source=Path(directory)/'probe.cpp'
    exe=source.with_suffix('')
    source.write_text(driver.replace('BODY',body))
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror',str(source),'-o',str(exe)],check=True)
    subprocess.run([str(exe)]+(['red'] if a.mode=='red' else []),check=True)
print('RED reproduced: 50 ms waits and three signals' if a.mode=='red' else
      'GREEN: 0 ms polls, one signal, no free before completion')
