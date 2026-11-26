"""Replay the outer D3D12 Present, consumptive Streamline counter and clock at the provider boundary."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
root = parser.parse_args().repo
hooks = (root / 'OptiScaler/hooks/FG_Hooks.cpp').read_text()
common = (root / 'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
common_header = (root / 'OptiScaler/framegen/dlssg/DLSSG_Common.h').read_text()
header = root / 'OptiScaler/framegen/dlssg/PresentedRate.h'

def block(source, marker):
    i = source.index(marker)
    j = source.index('{', i) + 1
    depth = 1
    while depth:
        depth += (source[j] == '{') - (source[j] == '}')
        j += 1
    return source[i:j]

code = r'''
#include <cassert>
#include <cstdio>
#include <optional>
#include <cstdint>
#include <limits>
#include <functional>
#include <utility>
#include <atomic>
#include <framegen/dlssg/GuideFormatState.h>
#include <framegen/dlssg/DLSSGStateQuery103.h>
#include <format>
#include <string>
#if __has_include(<framegen/nvngx/DanielEvaluationHealth.h>)
#include <framegen/nvngx/DanielEvaluationHealth.h>
#endif
#include "sl_dlss_g.h"
#include "sl_reflex.h"
#if __has_include(<framegen/dlssg/DanielOptionsCache.h>)
#include <framegen/dlssg/DanielOptionsCache.h>
#define LMV_OPTIONS_CACHE_S7 1
#endif

#include "telemetry/FrameDropTrace.h"
// @METER@
using Chain = void*;
const int S_OK=0;
enum class FGOutput { DLSSG, XeFG };
enum class FGNvngxReplacement {None,Daniel,Custom};
struct State {FGOutput activeFgOutput=FGOutput::DLSSG;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;std::string activeFgNvngxCustom;int dlssgDetectedInterpolationCount=0;static State& Instance(){static State value;return value;}};
namespace DanielRuntime::Gpu {bool HasCompletedOutput(){return true;}}
namespace DanielRuntime {void SetProviderStatus(const std::string&) {}}
struct ScopedOptiScalerReflex {};
namespace ReflexHooks {bool gameIsSendingMarkers(){return false;}}
namespace Util { double now; double MillisecondsNow(){return now;} }
unsigned logEntries=0;
std::function<void()> duringLog;
template<class... Args> void LogInfo(Args&&...){
    ++logEntries;
    if(duringLog){auto callback=std::exchange(duringLog,{});callback();}
}
#define LOG_INFO(...) LogInfo(__VA_ARGS__)
#define LOG_ERROR(...) ((void)0)
struct FakeSdk {
    static inline bool ok=true, statusOk=true, available=true;
    static inline std::uint32_t pending=0, calls=0;
    static sl::Result Get(const sl::ViewportHandle&, sl::DLSSGState& out, const sl::DLSSGOptions* options){
        assert(options==nullptr); ++calls;
        out.status=statusOk?sl::DLSSGStatus::eOk:sl::DLSSGStatus::eFailReflexNotDetectedAtRuntime;
        out.numFramesActuallyPresented=pending; pending=0;
        return ok?sl::Result::eOk:sl::Result::eErrorFeatureMissing;
    }
};
struct StreamlineProxy {
    static auto DLSSGGetState(){return FakeSdk::available?&FakeSdk::Get:nullptr;}
    static auto DLSSGSetOptions(){return +[](const sl::ViewportHandle&,const sl::DLSSGOptions&){return sl::Result::eOk;};}
    static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return sl::Result::eOk;};}
};
struct Fg { virtual ~Fg()=default; };
struct DLSSG_Common: Fg {
    bool _isActive=true, paused=false,_waitingNewFrameData=false;
    sl::ViewportHandle _viewport{0};
    bool IsPaused(){return paused;}
    PresentedRate _presentedRate;
    // Input ownership is an independent boundary in this telemetry fixture;
    // actual tag/Present/fence joins run in test_ifg_copy_consumers103.py.
    void BeginInputPresent103(std::uint64_t) {}
    bool NeedsInputPresent103(std::uint64_t) const { return false; }
    void CaptureInputPresent103(std::uint64_t, const sl::DLSSGState&) {}
    void EndInputPresent103(std::uint64_t, bool) {}

    std::atomic<bool> _danielOffConfirmed{false};
    std::atomic<bool> _optionsBusy{false};
    std::atomic<unsigned> _pendingDisable{0};
#ifdef LMV_OPTIONS_CACHE_S7
    DlssgOptions::DanielCache _danielOptionsCache;
#endif

    int _framesToInterpolate = -1;
    GuideFormatState _guideFormat;
    bool ApplyOptions(const sl::DLSSGOptions&,bool,uint64_t=0,const DlssgOptions::IdleShutdown* = nullptr);
    bool DisableInterpolation(bool);bool PrepareDanielPresentation();
    bool DanielInterpolationBlocked()const;bool DanielPresentSafe()const;bool CanObservePresentedRate()const;
    // @OBSERVER_DECL@
    // @BEGIN_METHOD@
    std::optional<double> PresentedFps(double now){return _presentedRate.Fps(now);}
};
struct DLSSG_Dx12: DLSSG_Common {};
// @DANIEL_HEALTH@
// @OBSERVER@
void present(Fg* fg,bool finalImageOwned, Chain finalImageChain,Chain current,int result,bool shown=true) {
    Fg* currentFg=fg;
    struct {Fg* currentFG; Chain currentFGSwapchain; FGOutput activeFgOutput=FGOutput::DLSSG;} state{currentFg,current};
    struct {bool value;bool value_or_default()const{return value;}} setting{shown};
    struct {decltype(setting) ShowFps;} settings{setting};auto* config=&settings;
    // @INTERVAL_BEGIN@
    // @HOOK@
    // @INTERVAL_END@
}
int main(){
    DLSSG_Dx12 fg; const Chain sc=&fg; auto read=[&]{return fg.PresentedFps(Util::now);};
    auto submit=[&](double dt,unsigned frames,int hr=0){
        Util::now+=dt; FakeSdk::pending+=frames; present(&fg,true,sc,sc,hr);
    };
    auto known=[&](double want, const char* why){
        auto got=read();if(!got||*got!=want){std::fprintf(stderr,"%s: expected %.1f, got %.1f\n",why,want,got.value_or(-1));std::exit(1);}
    };
    Util::now=100;submit(0,500);assert(!read());  // discard counts from before sampling.
    for(int i=0;i<20;++i)submit(10,i%2?1:2);
    known(150,"mixed 2/1 frames returned by SDK"); // 30 outputs in 200 ms.
    const auto receipt=fg._presentedRate.Sample(Util::now);
    assert(receipt.fps&&*receipt.fps==150&&receipt.atMs==Util::now);
    assert(!fg._presentedRate.Sample(Util::now+501).fps);
    for(int i=0;i<20;++i)submit(10,1);
    known(100,"no generated frames in new window");
    const auto calls=FakeSdk::calls;
    Util::now+=200;present(&fg,false,sc,sc,0);present(&fg,true,sc,nullptr,0);
    assert(FakeSdk::calls==calls);
    Util::now+=501;assert(!read());submit(0,600);assert(!read());
    submit(200,30);known(150,"recovery discards stale counts");
    submit(1,0,1);assert(!read()); // e.g. occluded, positive HRESULT
    submit(1,400);assert(!read());submit(200,20);known(100,"successful present recovery");
    FakeSdk::statusOk=false;submit(200,40);assert(!read());
    FakeSdk::statusOk=true;submit(200,40);assert(!read());submit(200,20);known(100,"new status epoch");
    FakeSdk::ok=false;submit(200,40);assert(!read());
    const auto failedCalls=FakeSdk::calls;
    for(int i=0;i<10;++i)submit(10,1);
    if(FakeSdk::calls!=failedCalls){std::fputs("failed state query retried on every present\n",stderr);return 1;}
    FakeSdk::ok=true;
    submit(200,100);assert(!read());submit(200,0);assert(!read());
    submit(200,UINT32_MAX);assert(!read());submit(200,20);known(100,"recover after implausible count");
    FakeSdk::available=false;submit(200,40);assert(!read());FakeSdk::available=true;
    submit(200,100);assert(!read());submit(200,20);known(100,"new provider sample");
    fg.paused=true;submit(10,1);assert(!read());fg.paused=false;
    submit(10,100);assert(!read());submit(200,20);known(100,"resume discards paused counts");
    Lemmylevni::Telemetry::FrameDrop::Published.SetEnabled(false);
    present(&fg,true,sc,sc,0,false);assert(!read());
    submit(10,100);assert(!read());submit(200,20);known(100,"enable overlay");
    Lemmylevni::Telemetry::FrameDrop::Published.SetEnabled(true);
    Util::now+=200;FakeSdk::pending=20;const auto beforeTrace=FakeSdk::calls;
    present(&fg,true,sc,sc,0,false);known(100,"trace shares existing counter with overlay hidden");
    assert(FakeSdk::calls==beforeTrace+1);
    Util::now-=500;assert(!read());submit(0,400);assert(!read());
    Util::now=std::numeric_limits<double>::quiet_NaN();submit(0,1);assert(!read());
    // Report reservation must precede logging. A second owner Present may
    // complete while the first logger is still writing, without a second log.
    DLSSG_Dx12 reporting;
    Util::now=10000;FakeSdk::pending=1;
    const auto beforeReports=logEntries;
    duringLog=[&]{Util::now+=10;FakeSdk::pending=2;reporting.ObservePresent(true);};
    reporting.ObservePresent(true);
    if(logEntries!=beforeReports+1){std::fputs("overlapping report logged twice inside 10 ms\n",stderr);return 1;}
    std::puts("PASS provider output, warming, single frames, foreign chain, stale/backlog, failed present/status/API, absent export, invalid count, pause, overlay off, clock reset");
}
'''
meter = '#include "framegen/dlssg/PresentedRate.h"' if header.is_file() else '''
struct PresentedRate {std::optional<double> Fps(double){return {};}};
'''
hook_start = '    if (state.activeFgOutput == FGOutput::DLSSG && finalImageOwned'
hook = block(hooks, hook_start) if hook_start in hooks else ''
observer_marker = 'void DLSSG_Common::ObservePresent('
observer = block(common, observer_marker) if observer_marker in common else 'void DLSSG_Common::ObservePresent(bool) {}'
declaration_start = common_header.index('    void ObservePresent(')
declaration = common_header[declaration_start:common_header.index(';',declaration_start)+1]
begin_marker = '    PresentedRate::PresentScope BeginPresentObservation('
begin_method = block(common_header,begin_marker) if begin_marker in common_header else ''
health=''
if 'bool DLSSG_Common::ApplyOptions(' in common:
    health=block(common,'bool DLSSG_Common::ApplyOptions(')+'\n'
if 'bool DLSSG_Common::PrepareDanielPresentation()' in common:
    health+='\n'.join(block(common,signature) for signature in [
        'bool DLSSG_Common::DisableInterpolation(',
        'bool DLSSG_Common::DanielInterpolationBlocked()',
        'bool DLSSG_Common::DanielPresentSafe()',
        'bool DLSSG_Common::CanObservePresentedRate()',
        'bool DLSSG_Common::PrepareDanielPresentation()'])
interval_begin = interval_end = ''
if '    auto* dlssgObservationOwner' in hooks:
    start = hooks.index('    auto* dlssgObservationOwner')
    interval_begin = hooks[start:hooks.index('    HRESULT result;',start)]
    end = hooks.index('    dlssgPresentObservation.End();',start)
    interval_end = hooks[end:hooks.index('\n',end)]
if 'const DlssgOptions::IdleShutdown* idleShutdown' not in common:
    code = code.replace(',const DlssgOptions::IdleShutdown* = nullptr', '')
code = (code.replace('// @METER@', meter).replace('// @OBSERVER@', observer).replace('// @HOOK@', hook)
        .replace('// @DANIEL_HEALTH@',health)
        .replace('// @OBSERVER_DECL@', declaration).replace('// @BEGIN_METHOD@',begin_method)
        .replace('// @INTERVAL_BEGIN@',interval_begin).replace('// @INTERVAL_END@',interval_end))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/'rate.cpp'
    path.write_text(code)
    binary = path.with_suffix('')
    subprocess.run(['c++','-std=c++20','-O1','-ffast-math','-fsanitize=undefined','-fno-sanitize-recover=all',
                    '-include','cstdlib','-I'+str(root/'OptiScaler'),'-I'+str(root/'external/streamline'),
                    '-I'+str(root/'external/nvngx_dlss_sdk'),str(path),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
