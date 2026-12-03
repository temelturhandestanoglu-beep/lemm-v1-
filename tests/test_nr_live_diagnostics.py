"""Execute production NR input and wait boundaries with resource/clock doubles.

The real assembly and wait call sites are extracted unchanged. No GPU/FPS claim.
"""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PRESENT = ROOT / "OptiScaler/dlssnr/amd/PresentExperimental.h"


class LiveDiagnostics(unittest.TestCase):
    def run_cpp(self, body, expected=0):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "test.cpp"
            binary = Path(directory) / "test"
            source.write_text(body)
            built = subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    "-include", str(ROOT / "tests/present_progress_fixture.h"),
                                    "-I" + str(ROOT), str(source), "-o", str(binary)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, expected, run.stdout + run.stderr)

    def test_legacy_nr_rejects_placeholder_but_preserves_current_depth_and_polarity(self):
        text = PRESENT.read_text()
        start = text.index("        AmdPreSr::Frame f {};")
        end = text.index("        settings.passes =", start)
        self.run_cpp(r'''
#include <cstdio>
#include "OptiScaler/framegen/lifecycle/FrameBundle.h"
struct Resource{};
struct Ptr {Resource* p;Resource* Get(){return p;}};
namespace AmdPreSr {struct Frame {Resource *colour{},*motion{},*depth{};bool depthInverted{},reset{};unsigned width{},height{};FrameLifecycle::FrameIdentity identity{};};}
struct Context {
 Resource image,mv,z;Ptr input{&image},motion{&mv},depth{&z};
 bool lastDepthReal=false,lastFlowValid=false,lastReset=false,lastBridgeReset=true;unsigned width=2560,height=1440;
 struct {unsigned identity=0;}source;
 struct {bool ResetRequired(decltype(source)){return false;}}sourceHistory;
 // Already accepted producer metadata; source admission is tested separately.
 FrameLifecycle::FrameIdentity CurrentFrameIdentity()const{return {11,1,0,7,0};}
 AmdPreSr::Frame Build(bool depthReversed){bool guideReset=false,nrFlowReset=false,nrResetCarry=false,flowValid=true,sceneCut=false;
''' + text[start:end] + r'''
 return f;}
};
int main(){Context c;auto f=c.Build(true);
 if(f.depth || f.depthInverted){std::puts("FAIL synthetic placeholder reached NR as real depth");return 1;}
 c.lastDepthReal=true;f=c.Build(true);
 if(f.depth!=&c.z || !f.depthInverted){std::puts("FAIL real reversed depth was lost");return 1;}
 f=c.Build(false);if(f.depth!=&c.z || f.depthInverted)return 1;
 c.lastDepthReal=false;f=c.Build(false);if(f.depth)return 1;
 std::puts("PASS current real depth survives; absent depth stays absent");}
''')

    def test_current_completion_wait_is_measured_without_extra_waits(self):
        text = PRESENT.read_text()
        start = text.index("        if (!pipelined || guides)", text.index("        bool currentSceneCut=false;"))
        end = text.index("            // Read current cut evidence", start)
        self.run_cpp(r'''
#include <cstdint>
#include <cstdio>
std::uint64_t clockNs=1000000;
namespace NC {std::uint64_t CpuNowNs(){return clockNs;}std::uint64_t ElapsedUs(std::uint64_t start){return (clockNs-start)/1000;}}
struct Context {bool pipelined=false,guides=false,snapshotRecorded=false,orderedFg=false,useF5=false;unsigned waits=0;
 struct {std::uint64_t completionWaitUs=0;bool completionWaited=false;}observation;
 // Keep the actual current-frame completion branch for both NR-only and
 // ordered/unordered FG consumers; the resource and clock boundaries are modeled.
 struct {void Reset(){}}heldBack;
 unsigned frameGrant(){return 0;}bool WaitForFrame(unsigned){++waits;return true;}
 void ReleaseBackBuffer(){++waits;clockNs+=18000000;}
 void Run(){
 // 1.1.7.3: the skip decision precedes this block. Outside the DX12 ordered option it is the 1.1.7.2 rule.
 const bool skipGuideCompletion=orderedFg && useF5;
''' + text[start:end] + r'''
 }} };
int main(){Context c;c.Run();
 if(c.waits!=1 || c.observation.completionWaitUs!=18000 || !c.observation.completionWaited){std::puts("FAIL existing current-frame wait is hidden from telemetry");return 1;}
 Context piped;piped.pipelined=true;piped.Run();
 if(piped.waits || piped.observation.completionWaitUs || piped.observation.completionWaited){std::puts("FAIL pipelined frame gained a wait");return 1;}
 Context unordered;unordered.pipelined=true;unordered.guides=true;unordered.useF5=true;unordered.Run();
 if(unordered.waits!=1 || !unordered.observation.completionWaited){std::puts("FAIL unordered FG lost its completion wait");return 1;}
 Context ordered;ordered.pipelined=true;ordered.guides=true;ordered.orderedFg=true;ordered.useF5=true;ordered.Run();
 if(ordered.waits || ordered.observation.completionWaitUs || ordered.observation.completionWaited){std::puts("FAIL ordered F5 gained an extra completion wait");return 1;}
 Context legacy;legacy.pipelined=true;legacy.guides=true;legacy.orderedFg=true;legacy.Run();
 if(legacy.waits!=1 || !legacy.observation.completionWaited){std::puts("FAIL Legacy FG completion wait changed");return 1;}
 Context snapshot;snapshot.pipelined=true;snapshot.guides=true;snapshot.snapshotRecorded=true;snapshot.Run();
 if(snapshot.waits || snapshot.observation.completionWaitUs || snapshot.observation.completionWaited){std::puts("FAIL recorded snapshot gained a completion wait");return 1;}
 std::puts("PASS one existing current wait measured; pipeline, ordered F5 and snapshots add no wait; unordered and Legacy FG retain their wait");}
''')

    def test_bridge_depth_capture_uses_the_present_queue_without_an_fg_provider(self):
        text = (ROOT / "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp").read_text()
        start = text.index("    ID3D12Resource* realDepth = nullptr;")
        # HF2 wraps the following wait in HostProgress::Call. Preserve the
        # complete capture block and stop at the start of that if statement.
        wait_call = text.index("_WaitDx11ThenDx12()", start)
        end = text.rfind("\n    if (!", start, wait_call) + 1
        self.assertTrue(start < end < wait_call)
        self.run_cpp(r'''
#include <cstdio>
using UINT=unsigned;
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(x) x
struct ID3D12Resource{};struct ID3D12Device{};
template<class T>struct ComPtr {T* p=nullptr;T* Get(){return p;}T** operator&(){return &p;}};
struct Queue {ID3D12Device device;bool fail=false;int GetDevice(ID3D12Device** p){*p=&device;return fail?-1:0;}};
struct FG {Queue q;Queue* GetCommandQueue(){return &q;}};
struct DXGI_SWAP_CHAIN_DESC1 {UINT Width=2560,Height=1440;};
struct Swap {int GetDesc1(DXGI_SWAP_CHAIN_DESC1*){return 0;}};
struct Upscale {UINT RenderWidth(){return 1280;}UINT RenderHeight(){return 720;}};
struct Option {bool value=false;bool value_or_default(){return value;}};
enum class FGInput { Upscaler };
struct State { FGInput activeFgInput=FGInput::Upscaler; static State& Instance(){static State s;return s;} };
struct Config {Option SceneDepth,FGXeFGDepthInverted,DlssNrEnabled{true},LegacyFsrNative,FGEnabled;static Config* Instance(){static Config c;return &c;}};
namespace DlssNr::Backend {bool PresentWorkRequested(){return Config::Instance()->DlssNrEnabled.value;}}
namespace AmdPresentExperimental {bool IsTarget(){return true;}}
struct Dx11DepthCrossing {ID3D12Resource depth;ID3D12Device* observed=nullptr;
 static bool BridgeHost(){return true;}
 ID3D12Resource* Capture(int,int,ID3D12Device* d,UINT,UINT,bool=false){observed=d;return &depth;}
 ID3D12Resource* CaptureView(int,int,ID3D12Device* d,UINT w,UINT h,void*,bool,bool){return Capture(0,0,d,w,h);}};
struct Dx11SceneDepth {struct Frame {void* view=nullptr;bool multisampled=false,reversed=false;};
 static Dx11SceneDepth& Instance(){static Dx11SceneDepth d;return d;}void Follow(int,int,UINT,UINT){}Frame Present(int){return {};}bool Followed(int){return false;}void EndFor(int){}};
struct Wrapper {
 FG fg;FG* _fg=nullptr;Queue plain;Queue* _dx12CommandQueue=&plain;
 Swap swap;Swap* _fgSwapChain=&swap;bool _fgSizeDiffers=false,_upscaleActive=false;Upscale* _upscale=nullptr;
 int _dx11Device5=0,_dx11Context4=0,_dx11Device=0,_dx11Context=0;Dx11DepthCrossing _depthCrossing;
 ID3D12Resource* Capture(){
''' + text[start:end] + r'''
 return realDepth;}
};
int main(){Wrapper w;
 if(w.Capture()!=&w._depthCrossing.depth || w._depthCrossing.observed!=&w.plain.device){std::puts("FAIL NR-only presenter lost current bridge depth");return 1;}
 w._fg=&w.fg;if(w.Capture()!=&w._depthCrossing.depth || w._depthCrossing.observed!=&w.fg.q.device)return 1;
 w._fg=nullptr;w.plain.fail=true;if(w.Capture())return 1;
 w.plain.fail=false;w._fgSizeDiffers=true;if(w.Capture())return 1;
 w._fgSizeDiffers=false;Config::Instance()->DlssNrEnabled.value=false;if(w.Capture())return 1;
 Config::Instance()->LegacyFsrNative.value=true;if(w.Capture()!=&w._depthCrossing.depth)return 1;
 std::puts("PASS plain and FG presenters retain the correct current depth device");}
''')

    def test_nr_only_overlay_forwards_current_depth_without_global_cache(self):
        text = (ROOT / "OptiScaler/menu/menu_overlay_dx.cpp").read_text()
        start = text.index("            AmdPresentExperimental::Render(pSwapChain, queue.Get(),")
        end = text.index(";", start) + 1
        self.run_cpp(r'''
#include <filesystem>
#include <cstdio>
struct Resource{};Resource* observed=nullptr;
namespace Util {std::filesystem::path DllPath(){return "/fixture/x.dll";}}
namespace DlssNr::LegacyFrame {enum class FrameUse{WithoutFG};}
namespace DlssNr::Backend {bool PresentWorkRequested(){return true;}}
namespace AmdPresentExperimental {void Render(int,int,const std::filesystem::path&,int,void*,bool,bool,DlssNr::LegacyFrame::FrameUse,Resource* depth=nullptr){observed=depth;}}
int main(){int pSwapChain=0,settings=0;struct {int Get(){return 0;}}queue;Resource depth;Resource* sceneDepth=&depth;
 (void)sceneDepth;
''' + text[start:end] + r'''
 if(observed!=&depth){std::puts("FAIL NR-only overlay dropped the frame depth argument");return 1;}
 std::puts("PASS NR-only overlay forwards this frame's depth directly");}
''')

    def test_runtime_publishes_actual_stage_facts_only_after_submission(self):
        text = (ROOT / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
        start = text.index("        runtime->reno->record(c, sf, network);")
        end = text.index("        return consumed;", start)
        code = r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include <atomic>
#include <cstdio>
struct Stage {
 struct Facts {bool interleaved=false,il_motion=false,il_depth=false,il_reset=false;} value;
 void record(int,int,int){} const Facts& facts(){return value;}
};
struct Context {
 Stage stage;struct Runtime {Stage* reno;} holder{&stage};Runtime* runtime=&holder;
 DlssNr::MochizukiFast::Telemetry fastTelemetry;
 struct {uint64_t fastAttempt=0;}job;std::atomic<unsigned>dispatches=0;
 void Record(){int c=0,sf=0,network=0;unsigned calls=1;
''' + text[start:end] + r'''
 }
};
int main(){Context c;nr::lemmy_fast::Settings fast;fast.on=false;int runtime;
 auto plan=nr::lemmy_fast::plan(fast,1,&runtime,true);MochizukiNrInfo info{};
 c.job.fastAttempt=c.fastTelemetry.Begin(100,7);c.fastTelemetry.Request(c.job.fastAttempt,fast,3,2);
 c.stage.value={true,true,true,true};c.Record();c.fastTelemetry.CopyTo(info);
 if(info.interleaved_state==MOCHIZUKI_NR_IL_SUBMITTED || info.interleaved_flags)return 1;
 c.fastTelemetry.Submitted(c.job.fastAttempt,plan,3,101,true);c.fastTelemetry.CopyTo(info);
 if(info.interleaved_state!=MOCHIZUKI_NR_IL_SUBMITTED || info.interleaved_flags!=15 || info.fast_real_passes!=3)return 1;
 c.job.fastAttempt=c.fastTelemetry.Begin(102,8);c.fastTelemetry.Request(c.job.fastAttempt,fast,3,2);
 c.stage.value={false,false,false,false};c.Record();c.fastTelemetry.Submitted(c.job.fastAttempt,plan,1,103,true);c.fastTelemetry.CopyTo(info);
 if(info.interleaved_state!=MOCHIZUKI_NR_IL_UNAVAILABLE || info.interleaved_flags)return 1;
 std::puts("PASS runtime copies actual stage facts into the matching submitted attempt");}
'''
        self.run_cpp(code)
        # A real regression in the production call site must be observable.
        broken = code.replace("fastTelemetry.InterleavedRecorded(job.fastAttempt,facts.interleaved,facts.il_motion,facts.il_depth,facts.il_reset);",
                              "(void)facts;")
        self.assertNotEqual(code, broken)
        self.run_cpp(broken, expected=1)


if __name__ == "__main__":
    unittest.main()
