"""Compile the real meter, panel, worker and divider. No access to the desktop or clipboard."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
opti = root / "OptiScaler"
ui = (opti / "menu/menu_common.cpp").read_text()
audit = (opti / "misc/FrameAudit221.h").read_text()
present = (opti / "dlssnr/amd/PresentExperimental.h").read_text()
assert 'LemmyBench222::Feed(producer, provider, stage, extra, mode)' in audit
assert audit.index("LemmyBench222::Feed") < audit.index("if (!enabled)")
assert 'RenderBenchmark222(ctx);' in ui and 'TickBenchmark222(ctx);' in ui
for api in ('dx', 'dx9', 'vk', 'gl'):
    assert 'LemmyBench222::GamePresent(' in (opti / f'menu/menu_overlay_{api}.cpp').read_text()
assert present.index('Compose(back, backState, result') < present.index('mochizuki->SubmitOwnLists(') < present.index(
    'Divider222::CheckFrame(') < present.index('divider.Submit(') < present.index('Check(queue->Signal(fence.Get(), ++serial))')
backend=(opti/'dlssnr/backend/MochizukiBackend.cpp').read_text()
assert present.index('LemmyBench222::ModelResult(bench') > present.index('mochizuki->SubmitOwnLists(')
assert 'LemmyBench222::ModelReady(bench)' not in (opti/'dlssnr/amd/AmdBridge.cpp').read_text()
assert backend.index('LemmyBench222::ModelResult(observation.bench') > backend.index('retireRc = api->retireOnQueue')
assert (opti/'dlssnr/DlssNr_Menu.cpp').read_text().count('Divider222::Controls();') == 2
vk = (opti / "hooks/Vulkan_Hooks.cpp").read_text()
hook = vk[vk.index("VALIDATE_HOOK(hkvkQueuePresentKHR,"):vk.index("VALIDATE_HOOK(hkvkCreateSwapchainKHR,")]
assert "const bool fgPresent = !dxgiBacked" in hook and "fg->OwnsSwapchain(" in hook
assert hook.index("return FGOutputQueuePresent(") < hook.index("if (fgPresent)")
vk_submit = hook[hook.index("ScopedFGCall fgCall"):hook.index("\n    }", hook.index("ScopedFGCall fgCall"))]
assert "LemmyBench222::meter.Add(" in vk_submit, "native Vulkan never reports OpenFG inputs"
cpp = r'''
#include <misc/Benchmark222.h>
#include <dlssnr/amd/Divider222.h>
#include <cassert>
#include <cmath>
#include <thread>
#include <string>
#include <iostream>
#include <cstring>
#include <cstdlib>
namespace ImGui {
bool SmallButton(const char*) { return false; }
void OpenPopup(const char*) {}
bool BeginPopup(const char*) { return false; }
void EndPopup() {}
void CloseCurrentPopup() {}
void TextUnformatted(const char*,const char* =nullptr) {}
void Separator() {}
void TextDisabled(const char*,...) {}
void Text(const char*,...) {}
bool Button(const char*) { return false; }
}
#include <menu/BenchmarkPanel222.h>
using namespace LemmyBench222;
// Compile the production Vulkan submission block. Replace only the clock and driver.
constexpr int VK_SUCCESS = 0, VK_SUBOPTIMAL_KHR = 1, VK_ERROR_OUT_OF_DATE_KHR = -1;
struct ScopedFGCall { ~ScopedFGCall() {} };
struct PresentInfo { const void* const* pSwapchains; };
struct Driver {
    const char* provider = "OpenFG";
    int queries=0, calls=0, status=VK_SUCCESS;
    bool restart=false;
    const char* Name(){++queries;return provider;}
    int QueuePresent(int, PresentInfo*){
        ++calls;
        if (restart) {
            assert(meter.Finish(nullptr));
            assert(meter.Begin(Source::OpenInput,100));
        }
        return status;
    }
};
int submit(Driver* fg, const void* handle, Tick stamp) {
    const int queue=1;
    PresentInfo localPresentInfo{&handle};
    int result;
    ''' + vk_submit.replace('LemmyBench222::Now()', 'stamp') + r'''
    return result;
}
void vulkan(){
    Driver d;
    Samples results;
    Tick t=100+Settle;
    const auto presentVk=[&]{ t+=10000; assert(submit(&d,&d,t)==d.status); };
    presentVk();
    assert(meter.Begin(Source::Open,100));
    presentVk();
    assert(!d.queries && d.calls==2 && meter.Finish(&results) && !results.run.count);
    assert(meter.Begin(Source::OpenInput,100));
    presentVk();
    d.status=VK_SUBOPTIMAL_KHR;
    presentVk();
    d.status=VK_ERROR_OUT_OF_DATE_KHR;
    presentVk();
    d.status=VK_SUCCESS;
    presentVk();
    d.provider="FSR-FG";
    presentVk();
    d.provider="OpenFG";
    presentVk();
    presentVk();
    assert(meter.Finish(&results) && results.run.count==2 && results.run.unknown==2);
    assert(results.run.dropped==2 && results.run.elapsed==20000 && !results.Summarize().totalFps);
    assert(meter.Begin(Source::OpenInput,100));
    d.restart=true;
    presentVk();
    d.restart=false;
    presentVk();
    assert(meter.Finish(&results) && !results.run.count);
    std::cout<<"PASS native Vulkan OpenFG input, no inferred output, provider fallback, failed and late presents\n";
}
int main(){
    vulkan();
    Meter m; Samples s;
    const auto t=Settle+100;
    assert(!m.Active() && Duration==90000000 && Settle==3000000);
    assert(Identify("X", "sdk")==Source::Off && Identify("XeFG","other")==Source::Off);
    assert(Identify("OpenFG","queue")==Source::Off && Identify("OpenFG","present")==Source::Open);
    assert(Identify("XeFG","sdk")==Source::Xe && Identify("Other","present")==Source::Off);
    assert(Identify("OpenFG","input")==Source::OpenInput);
    assert(!m.Begin(Source::Unavailable,100));
    assert(m.Begin(Source::OpenInput,100));
    m.Add(m.Token(),Source::OpenInput,&m,t,2,0);
    m.Add(m.Token(),Source::Open,&m,t+5000,1,0);
    m.Add(m.Token(),Source::OpenInput,&m,t+10000,2,0);
    assert(m.Finish(&s) && s.run.count==1 && s.run.unknown==1 && !s.Summarize().totalFps);
    assert(m.Begin(Source::Xe,100));
    assert(!m.Begin(Source::Xe,200));
    const Ticket old=m.Token();
    auto add=[&](Source src, const void* who, Tick now, int extra, unsigned mode){
        m.Add(m.Token(),src,who,now,extra,mode);
    };
    for(int i=0;i<3000;++i) add(Source::Xe,&m,t-3000+i,99,3);
    add(Source::Xe,&m,t,2,3);
    for(int i=1;i<=4500;i++) {
        const auto stamp=t+20000LL*i;
        add(Source::Open,&m,stamp,5,6);
        add(Source::Xe,&m,stamp,2,3);
    }
    add(Source::Xe,&m,t+Duration+1,5,6);
    assert(m.Finish(&s));
    auto r=s.Summarize();
    assert(!m.Active() && r.count==4500 && r.generated==9000 && r.unknown==0);
    assert(r.fps==50 && r.totalFps==150 && r.low==50 && r.p99==20000);
    assert(!r.gaps && !r.dropped && !r.changed && r.worst[2].us==20000);
    assert(Text(r).find("150.00 FPS")!=std::string::npos);
    assert(m.Begin(Source::Open,100));
    add(Source::Open,&m,t,3,3);
    auto now=t;
    for(int i=1;i<=200;i++) {
        now+=i==45?213961:i==119?154605:i==148?50000:10000;
        add(Source::Open,&m,now,i==11?-1:1,3);
    }
    assert(m.Finish(&s));
    r=s.Summarize();
    assert(r.count==200 && r.generated==199 && r.unknown==1 && !r.totalFps);
    assert(r.gaps==2 && r.p99==50000);
    assert(std::abs(r.low-2000000./(213961+154605))<1e-8);
    assert(r.worst[0].us==213961 && r.worst[1].us==154605 && r.worst[2].us==50000);
    assert(r.worst[0].end==440000+213961 && Text(r).find("belirsiz")!=std::string::npos);
    assert(m.Begin(Source::Xe,100));
    m.Add(old,Source::Xe,&r,t,2,3);
    add(Source::Xe,&m,t,1,2);
    add(Source::Xe,nullptr,t+10000,1,2);
    add(Source::Xe,&m,t+20000,1,2);
    add(Source::Xe,&r,t+30000,1,2);
    add(Source::Xe,&m,t+40000,1,3);
    add(Source::Xe,&m,t+50000,1,2);
    add(Source::Xe,&m,t+60000,1,2);
    add(Source::Xe,&m,t+4000000,2,2);
    add(Source::Xe,&m,t+99999,1,2);
    assert(m.Finish(&s));
    assert(s.run.dropped==2 && s.run.changed && s.run.count==1 && s.run.breaks==1);
    assert(!s.Summarize().totalFps);
    assert(m.Begin(Source::Base,100));
    for(int i=0;i<=9000;i++) add(Source::Base,&m,t+10000LL*i,0,0);
    assert(m.Finish(&s) && s.Summarize().fps==100 && s.run.count==9000);
    assert(m.Begin(Source::Xe,100,true,true,true));
    add(Source::Xe,&m,t,1,2);
    m.Model(old,t,true,false,1,100,80,0,1);
    assert(!m.Start());
    m.Model(m.Token(),t,true,true,1,100,80,0,1);
    assert(m.Start()==t+Settle);
    for(int i=0;i<=1000;++i) {
        m.Model(m.Token(),t+Settle+10000LL*i,true,true,1,100,80,0,2+i);
        add(Source::Xe,&m,t+Settle+10000LL*i,i%3,1+i%3);
    }
    assert(m.Finish(&s) && s.run.count==1000 && s.run.generated==1000 && !s.run.changed);
    assert(s.Summarize().totalFps==200 && Text(s.Summarize()).find("32 bit")!=std::string::npos);
    assert(m.Begin(Source::Base,100));
    for(unsigned i=0;i<=Capacity+100;++i) add(Source::Base,&m,t+100*i,0,0);
    assert(m.Finish(&s) && s.run.count==Capacity && s.run.dropped==100);
    assert(m.Begin(Source::Xe,100) && m.Finish(&s) && !s.run.count && !s.Summarize().fps);
    for(int i=0;i<8;i++) {
        assert(m.Begin(Source::Open,100));
        std::thread a([&]{for(int n=0;n<50000;n++)add(Source::Open,&m,t+n*100,2,3);});
        std::thread b([&]{for(int n=0;n<50000;n++)add(Source::Open,&m,t+n*100,2,3);});
        a.join(); b.join();
        assert(m.Finish(&s) && s.run.generated==2*s.run.count);
    }
    std::cout<<"PASS exact source/stage, 90s, model warm-up, real/generated, low 1%, P99, top 3, pauses, clock, loss, dynamic, concurrency\n";
    Report invalid{};
    invalid.count=1800; invalid.elapsed=Duration; invalid.fps=20;
    invalid.changed=true;
    assert(Text(invalid).find("Gerçek FPS")==std::string::npos);
    for(unsigned test=0;test<8;test++){
        assert(m.Begin(Source::Base,100,false,false,true));
        auto token=m.Token();
        m.Model(old,200,true,false,1,100,80,0,1);
        m.Reject(token);
        assert(!m.Start());
        m.Model(token,300,true,true,1,100,80,0,1);
        assert(m.Start()==300+Settle);
        m.Model(token,m.Start(),true,true,1,100,80,0,2);
        if(test==1)m.Reject(token);
        else m.Model(token,m.Start()+7,test!=2,false,test==3?2:1,test==4?110:100,test==5?40:80,test==6?1:0,3);
        assert(m.Finish(&s));
        assert(s.run.changed==(test>=1&&test<=6) && s.run.delayed==1);
    }
    // First output followed by silence, or a hole in the middle, is not a valid NR run.
    for(int scenario=0;scenario<4;scenario++) {
        assert(m.Begin(Source::Xe,100,false,false,true));
        m.Model(m.Token(),t,true,false,2,100,80,1,1);
        for(int i=0;i<=9000;++i){
            Tick stamp=t+Settle+10000LL*i;
            if(scenario==0 || (scenario==1 && i<2000) || (scenario==2 && (i<2000 || i>2500)))
                m.Model(m.Token(),stamp,true,i%3==0,2,100,80,1,2+i);
            add(Source::Xe,&m,stamp,1,2);
        }
        assert(m.Finish(&s));
        assert(s.Summarize().usable==(scenario==0));
    }
    // Missing early returns, a sparse heartbeat and repeated identities cannot stand in for NR coverage.
    for(int omit:{0,100,290,301,250,-1,-2,-3,-4}) {
        assert(m.Begin(Source::Xe,100,false,false,true));
        auto token=m.Token();
        m.Model(token,t,true,false,2,100,80,1,1);
        for(int i=0;i<=9000;++i) {
            const Tick stamp=t+Settle+10000LL*i;
            const bool send=omit==250 ? i%250==0 :
                omit==-1 ? i!=0 : omit==-2 ? i!=9000 : i<2000 || i>=2000+omit;
            if(send) m.Model(token,stamp,true,i%3==0,2,100,80,1,2+i-unsigned(omit==-3 && i==3000)+unsigned(omit==-4 && i>=3000));
            add(Source::Xe,&m,stamp,1,2);
        }
        assert(m.Finish(&s));
        auto report=s.Summarize();
        std::printf("NR omitted=%d intervals=%u confirmed=%u usable=%d\n",omit,report.count,report.validModel,report.usable);
        std::fflush(stdout);
        assert(report.count==9000 && report.usable==(omit==0));
        assert((Text(report).find("Gerçek FPS")!=std::string::npos)==(omit==0));
    }
    // Also permit the reverse callback order without inferring the order of the next session.
    assert(m.Begin(Source::Base,100,false,false,true));
    m.Model(m.Token(),t,true,false,2,100,80,1,20);
    for(int i=0;i<=9000;i++){
        Tick stamp=t+Settle+i*10000LL;
        add(Source::Base,&m,stamp,0,0);
        m.Model(m.Token(),stamp,true,true,2,100,80,1,30+i);
    }
    assert(m.Finish(&s) && s.Summarize().usable && s.run.lastInput==9030);
    Setup setup{}; setup.source=Source::Base;
    auto changed=setup;
    changed.ghost=true;assert(changed!=setup);changed=setup;
    changed.boiling=.2f;assert(changed!=setup);changed=setup;
    changed.temporal=true;assert(changed!=setup);changed=setup;
    changed.grid=1;assert(changed!=setup);changed=setup;
    changed.int4=true;assert(changed!=setup);
    panel.phase=Phase::Armed;
    panel.Update(setup,true,100);
    assert(!meter.Active());
    panel.Update(setup,false,200);
    assert(meter.Active() && meter.Start()==200+Settle);
    panel.phase=Phase::Cancelling;
    panel.Update(setup,false,201);
    assert(!meter.Active());
    panel.phase=Phase::Armed;
    panel.Update(setup,false,202);
    setup.height=720;
    panel.Update(setup,false,203);
    panel.Update(setup,false,202+Settle+Duration);
    assert(!meter.Active() && panel.worker.busy && panel.worker.samples.run.changed && !clipboard);
    RunPending();
    assert(!panel.worker.busy && panel.worker.success && !clipboard);
    assert(panel.worker.summary.find("100 ")!=std::string::npos);
    panel.worker.Submit(true,&panel);
    assert(!clipboard); RunPending();
    assert(clipboard==1 && panel.worker.success);
    panel.phase=Phase::Armed;
    panel.Update(setup,false,0); setup.source=Source::Open; panel.Update(setup,false,1000);
    RunPending(); assert(!meter.Active() && panel.worker.samples.run.changed);
    panel.phase=Phase::Armed; setup.neural=true;
    panel.Update(setup,false,0); panel.Update(setup,false,Duration);
    RunPending(); assert(panel.worker.samples.run.waiting && !panel.worker.samples.run.count);
    std::cout<<"PASS menu close/stop/restart, setting change, missing NR, deferred worker + mock clipboard\n";
    using namespace Divider222;
    struct Origin {unsigned currentId=1, sourceId=1, age=0; bool valid=true;} origin;
    assert(!control.Enabled() && !control.Consume());
    control.Set(true,.5f);
    assert(Columns(643,Position(.5f))==322 && !Columns(643,0) && Columns(643,Unit)==643);
    assert(Columns(2560,Position(.5f))==1280 && Columns(3840,Position(.5f))==1920);
    assert(CheckFrame(origin,true,true,true)==Status::Shown);
    assert(CheckFrame(origin,false,true,true)==Status::Unverified);
    assert(CheckFrame(origin,true,false,true)==Status::Geometry);
    assert(CheckFrame(origin,true,true,false)==Status::Colour);
    origin.age=1; origin.currentId=2; assert(CheckFrame(origin,true,true,true)==Status::Reused);
    origin.age=0; assert(CheckFrame(origin,true,true,true)==Status::Unverified);
    const auto ticket=control.Read();
    control.Publish(ticket,Status::Shown); assert(control.Consume() && !control.Consume());
    control.Move(true,true,true,true,320.f,640,480); assert(!control.dragging);
    control.Move(true,false,true,true,320.f,640,480); assert(control.dragging);
    control.Move(true,false,true,false,-1.f,640,480); assert(!control.split);
    control.Move(true,false,true,false,641.f,640,480); assert(control.split==1.f);
    control.Move(false,false,true,false,0,640,480); assert(!control.dragging && control.split==1.f);
    control.Set(false,.5f); control.Set(true,.5f); control.Publish(ticket,Status::Shown);
    assert(!control.Consume()); control.Set(false,.5f);
    std::cout<<"PASS same-frame gate, delayed answer, invalid HDR/crop, 0/50/100, drag, stale menu tickets\n";
}
'''
win = r'''
#pragma once
using HWND=void*; using HMODULE=void*; using HGLOBAL=void*; using SIZE_T=size_t;
using LPCWSTR=const wchar_t*; using PTP_CALLBACK_INSTANCE=void*;
#define CALLBACK
constexpr unsigned CP_UTF8=65001,MB_ERR_INVALID_CHARS=1,GMEM_MOVEABLE=2,CF_UNICODETEXT=13,GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4;
int clipboard=0;
bool IsWindow(HWND w){return !!w;}
int MultiByteToWideChar(unsigned,unsigned,const char*,int,wchar_t*,int){return 64;}
void* GlobalAlloc(unsigned,size_t size){return calloc(1,size);}
void* GlobalLock(void* p){return p;} void GlobalUnlock(void*){}
void GlobalFree(void* p){free(p);}
bool OpenClipboard(HWND){++clipboard;return true;} bool EmptyClipboard(){return true;}
bool SetClipboardData(unsigned,void* p){free(p);return true;} void CloseClipboard(){}
void FreeLibraryWhenCallbackReturns(void*,HMODULE){}
bool GetModuleHandleExW(unsigned,LPCWSTR,HMODULE*){return true;}
HMODULE GetModuleHandleW(LPCWSTR){return nullptr;}
void FreeLibrary(HMODULE){}
void (*pending)(void*,void*)=nullptr;void* job=nullptr;
bool TrySubmitThreadpoolCallback(void (*fn)(void*,void*),void* data,void*){
    assert(!pending); pending=fn; job=data; return true;
}
void RunPending(){assert(pending);pending(nullptr,job);pending=nullptr;}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'bench'
    (Path(tmp)/'windows.h').write_text(win)
    subprocess.run(['g++','-std=c++20','-x','c++','-O2','-Wall','-Wextra','-Wformat-security','-Werror','-pthread','-no-pie',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',tmp,'-I',str(opti),'-','-o',str(exe)],
                    input=cpp,text=True,check=True)
    subprocess.run([exe],check=True,timeout=60)
