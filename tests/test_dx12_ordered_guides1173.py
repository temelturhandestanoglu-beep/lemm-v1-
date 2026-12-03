#!/usr/bin/env python3
"""Compile the production final-image queue selection and Render handoff."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT/'OptiScaler/menu/menu_overlay_dx.cpp')
args = p.parse_args()
text = args.source.read_text().split('void MenuOverlayDx::FinalImageFrameGen(', 1)[1]
call_start = text.index('ready = AmdPresentExperimental::Render(')
call_end = text.index(';', call_start) + 1
if args.mode == 'red':
    assert 'neural, false,' in text[call_start:call_end]
    block = text[call_start:call_end]
else:
    start = text.index('const bool orderedRequested')
    block = text[start:call_end]

driver = r'''
#include <atomic>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <string_view>
#include "dlssnr/amd/FinalImageGuideReadScope.h"
struct ID3D12CommandQueue {} game, foreign;
struct Provider { virtual ~Provider()=default; };
struct XeFG_Dx12: Provider {
    ID3D12CommandQueue* read = &game;
    ID3D12CommandQueue* GuideReadQueue(void*) { return read; }
};
struct DLSSG_Dx12: Provider {
    bool hold = false;
    bool GuideHoldActive() const { return hold; }
};
enum class FGNvngxReplacement { Daniel, Custom, Other };
struct Opt { bool yes=false; bool value_or_default() const { return yes; } };
struct Config { Opt NrDx12OrderedGuides, FGResourceFlip; };
struct State { FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Custom;
               std::string_view activeFgNvngxCustom="Apex Neural Rendering FG"; bool isShuttingDown=false; };
namespace Util { std::filesystem::path DllPath() {return "/fixture";} }
namespace FrameLifecycle { struct FrameIdentity {}; }
namespace DlssNr::LegacyFrame { enum class FrameUse { Automatic }; }
static std::atomic_bool leased=false;
static bool pipelinedArg=false;
static ID3D12CommandQueue* readerArg=nullptr;
static const char* reported=nullptr;
namespace AmdPresentExperimental {
bool Render(void*, ID3D12CommandQueue*, std::filesystem::path, int, int*, bool, bool pipelined,
            DlssNr::LegacyFrame::FrameUse, void*, int*, bool, int*, FrameLifecycle::FrameIdentity={},
            void* = nullptr, ID3D12CommandQueue* read=nullptr, GuideReadLease* lease=nullptr, bool=false,
            bool=false) {
    pipelinedArg=pipelined;readerArg=read;
    if (lease) lease->Acquire(leased);
    return true;
}
}
#define LOG_INFO(...) ((void)0)
void frame(Config config, State state, Provider* fg, bool dlssg, bool owned) {
    using namespace AmdPresentExperimental;
    auto* sourceLease=owned?fg:nullptr;
    GuideReadLease storage;
    auto* finalImageLease=&storage;
    auto* queue=&game;
    void* fgSwapChain=&game;
    bool wantGuides=true, neural=true, ready=false;
    int guides=0, settings=0, layer=0, sceneDepth=0;
    (void)config; (void)state; (void)sourceLease; (void)dlssg; (void)finalImageLease;
    BLOCK
    (void)ready;
    REPORT
    if (readerArg && !leased.load()) std::abort();
}
int main() {
    XeFG_Dx12 x; DLSSG_Dx12 a; Config c; State s;
    frame(c,s,&x,false,true);
    if (pipelinedArg || readerArg || leased) return 2;
    puts("PASS option off");
    c.NrDx12OrderedGuides.yes=true;
    #if EXPECT_GREEN
    using AmdPresentExperimental::FinalImageGuideReadScope;
    {
        FinalImageGuideReadScope outer(true);
        auto* lease=FinalImageGuideReadScope::Current();
        if(!lease) return 12;
        lease->Acquire(leased);
        {
            FinalImageGuideReadScope nested(true);
            if(FinalImageGuideReadScope::Current() || !leased) return 13;
        }
        if(FinalImageGuideReadScope::Current()!=lease || !leased) return 14;
    }
    if(leased || FinalImageGuideReadScope::Current()) return 15;
    #endif
    unsigned failures=0;
    auto check=[&](const char* name,Provider* f,bool dlssg,bool owner,bool on,const char* reason) {
        reported=nullptr;
        frame(c,s,f,dlssg,owner);
        bool ok=pipelinedArg==on && readerArg==(on?&game:nullptr) && !leased &&
            ((!reason && !reported) || (reason && reported && std::strcmp(reason,reported)==0));
        std::printf("%s %s\n",ok?"PASS":"FAIL",name);
        failures+=!ok;
    };
    check("XeFG", &x,false,true,true,nullptr);
    check("ANR", &a,true,true,true,nullptr);
    s.activeFgNvngx=FGNvngxReplacement::Daniel;
    check("Daniel", &a,true,true,false,"daniel-out-of-scope");
    s.activeFgNvngx=FGNvngxReplacement::Custom;
    c.FGResourceFlip.yes=true;
    check("flip", &a,true,true,false,"resource-flip");
    c.FGResourceFlip.yes=false;
    a.hold=true;
    check("hold", &a,true,true,false,"anr-guide-hold");
    a.hold=false;
    x.read=nullptr;
    check("no reader", &x,false,true,false,"xefg-reader-unavailable");
    x.read=&foreign;
    check("different queue", &x,false,true,false,"queue-mismatch");
    check("unowned", &x,false,false,false,"source-lease-unavailable");
    return failures;
}
'''
with tempfile.TemporaryDirectory() as folder:
    source = Path(folder)/'probe.cpp'
    exe = source.with_suffix('')
    source.write_text(driver.replace('BLOCK', block).replace('EXPECT_GREEN',str(int(args.mode=='green'))).replace(
        'REPORT', 'reported=orderedFallback;' if args.mode == 'green' else ''))
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(ROOT/'OptiScaler'),
                    str(source),'-o',str(exe)],check=True)
    result = subprocess.run([str(exe)]).returncode
raise SystemExit(0 if result == (8 if args.mode == 'red' else 0) else 1)
