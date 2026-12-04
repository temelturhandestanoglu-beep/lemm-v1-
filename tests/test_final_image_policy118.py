#!/usr/bin/env python3
"""1.1.8: DX12 final-image frame generation keeps running over withheld guides (OpenNR v0.7.1 policy).

The production tail of MenuOverlayDx::FinalImageFrameGen (from the withheld-guide adoption to the guide tags)
runs against CPU doubles of the FG provider. Cases:

- ready guides: tagged, no reset;
- F5 low confidence with motion and depth: kept on with a reset;
- withheld guides with this frame's own textures (late F5 decision, cut, FFX export rejected for timing): the own
  textures are tagged with a reset, counted as a guide-gap reset, and FG is never deactivated;
- no guide textures at all: the only case that deactivates FG (OpenNR: !ready -> Deactivate);
- OpenFG keeps its history over optical-flow cuts but always resets on a withheld frame;
- frame generation switched off: no new FG frame is started.

GPU work, the SDK and real presentation are not executed.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/menu/menu_overlay_dx.cpp')
args = parser.parse_args()

text = args.source.read_text(encoding='utf-8')
fn = text[text.index('void MenuOverlayDx::FinalImageFrameGen('):]
start = fn.index('    bool resetOnly = false;')
end = fn.index('    // Every 5 s while XeFG runs')
block = fn[start:end]

# No present-time guide gate may come back into the final-image path.
for gone in ('SkipPresentAdmission', 'PauseForMissingHostGuides', 'HostGuidePresentSafe', 'FinalImageRetire',
             'FinalImageHistory'):
    assert gone not in fn[:fn.index('\n}\n')], gone
# The game's own depth still reaches NR's guides (Lemmylevni 1.3.1, kept over OpenNR's body).
head = fn[:start]
assert 'Dx12SceneDepth::Tracker::Instance().Present(' in head and '&sceneDepth);' in head
# Interop, foreign and owner-less presents return before the native NR depth session is touched.
assert head.index('if (state.swapchainInteropApi != SwapchainInteropApi::None || !state.currentFGSwapchain)') < \
    head.index('if (!AmdPresentExperimental::IsTarget()')

driver = r'''
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
using ULONGLONG = unsigned long long; using UINT = unsigned; using UINT64 = unsigned long long; using HRESULT = long;
static bool FAILED(HRESULT h) { return h < 0; }
#define IID_PPV_ARGS(p) (p)
enum D3D12_RESOURCE_STATES { D3D12_RESOURCE_STATE_COMMON };
struct ID3D12Device {}; static ID3D12Device device;
struct ID3D12Resource {}; static ID3D12Resource ownMotion, ownDepth, liveMotion, liveDepth;
namespace Microsoft::WRL { template<class T> struct ComPtr { T* p=nullptr; T* Get() const { return p; } T** operator&() { return &p; } }; }
struct Queue { HRESULT GetDevice(ID3D12Device** d) { *d=&device; return 0; } };
struct Ptr { ID3D12Resource* p=nullptr; ID3D12Resource* Get() const { return p; } explicit operator bool() const { return p; }
             Ptr& operator=(ID3D12Resource* r) { p=r; return *this; } };
struct Guides { Ptr motion, depth, resetOnlyMotion, resetOnlyDepth; bool lowConfidence=false, reset=false; UINT width=1280, height=720; };
enum class FG_ResourceType { Velocity, Depth }; enum class FG_ResourceValidity { UntilPresent };
struct Dx12Resource { FG_ResourceType type{}; ID3D12Resource* resource=nullptr; UINT64 width=0; UINT height=0;
                      D3D12_RESOURCE_STATES state{}; FG_ResourceValidity validity{}; };
namespace FG_Flags { enum { DisplayResolutionMVs=1 }; }
struct FG_Constants { unsigned flags=0; UINT displayWidth=0, displayHeight=0; };
struct Fg {
    bool active=true, paused=false; int starts=0, deactivations=0, evaluations=0; bool reset=false;
    ID3D12Resource *motionTag=nullptr, *depthTag=nullptr;
    void StartNewFrame() { ++starts; } bool IsActive() const { return active; } bool IsPaused() const { return paused; }
    void Deactivate() { active=false; ++deactivations; } void* FrameGenerationContext() { return this; }
    void EvaluateState(ID3D12Device*, FG_Constants) { ++evaluations; }
    UINT64 TargetFrame() { return 0; } UINT64 FrameCount() { return starts; }
    void SetCameraValues(float,float,float,float) {} void SetMVScale(float,float) {} void SetJitter(float,float) {}
    void SetReset(bool r) { reset=r; } void SetInterpolationRect(UINT,UINT) {}
    bool SetResource(Dx12Resource* r) { (r->type==FG_ResourceType::Velocity ? motionTag : depthTag)=r->resource; return true; }
};
namespace AmdPresentExperimental { inline std::string Status() { return {}; } }
namespace Lemmylevni::Measure { enum class Counter { GuideGapReset }; inline int gaps=0; inline void Count(Counter) { ++gaps; } }
static ULONGLONG GetTickCount64() { return 1; }
static int spaced=0; static void SpaceFrameGeneration() { ++spaced; }
struct DXGI_SWAP_CHAIN_DESC { struct { UINT Width=1920, Height=1080; } BufferDesc; };
struct StateT { void* currentFGSwapchain=nullptr; } state;

struct Case { bool ready=false, wantGuides=true, fgEnabled=true, openFg=false, dlssg=false, neural=false; Guides guides; };
static void Run(Case c, Fg* fg) {
    Queue q; Queue* queue=&q; DXGI_SWAP_CHAIN_DESC desc{}; (void)desc;
    bool ready=c.ready; const bool wantGuides=c.wantGuides, fgEnabled=c.fgEnabled, openFg=c.openFg, dlssg=c.dlssg;
    const bool neural=c.neural; (void)neural; Guides guides=c.guides;
    [&] {
@@BLOCK@@
    }();
}
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
int main() {
    {   Fg fg; Case c; c.ready=true; c.guides.motion=&liveMotion; c.guides.depth=&liveDepth; Run(c,&fg);
        Require(fg.starts==1 && !fg.reset && fg.motionTag==&liveMotion && fg.depthTag==&liveDepth && fg.active, "ready guides");
        Require(spaced==1, "XeFG presents are spaced"); }
    {   Fg fg; Case c; c.guides.lowConfidence=true; c.guides.motion=&liveMotion; c.guides.depth=&liveDepth; Run(c,&fg);
        Require(fg.active && fg.reset && fg.starts==1 && fg.motionTag==&liveMotion, "low-confidence F5 kept on with a reset"); }
    {   Fg fg; Case c; c.guides.resetOnlyMotion=&ownMotion; c.guides.resetOnlyDepth=&ownDepth; const int before=Lemmylevni::Measure::gaps;
        Run(c,&fg);
        Require(fg.active && fg.deactivations==0 && fg.reset && fg.motionTag==&ownMotion && fg.depthTag==&ownDepth,
                "withheld guides: own textures with a reset, FG stays on");
        Require(Lemmylevni::Measure::gaps==before+1, "withheld frame counted as a guide-gap reset"); }
    {   Fg fg; Case c; Run(c,&fg);
        Require(!fg.active && fg.deactivations==1 && !fg.motionTag && fg.starts==0, "no guide textures: the only Off"); }
    {   Fg fg; Case c; c.openFg=true; c.ready=true; c.guides.reset=true; c.guides.motion=&liveMotion; c.guides.depth=&liveDepth;
        const int spacedBefore=spaced; Run(c,&fg);
        Require(!fg.reset && spaced==spacedBefore, "OpenFG keeps its history over an optical-flow cut, FFX paces it"); }
    {   Fg fg; Case c; c.openFg=true; c.guides.resetOnlyMotion=&ownMotion; c.guides.resetOnlyDepth=&ownDepth; Run(c,&fg);
        Require(fg.reset && fg.active, "OpenFG resets on a withheld frame"); }
    {   Fg fg; Case c; c.fgEnabled=false; c.wantGuides=false; c.ready=true; c.guides.motion=&liveMotion; c.guides.depth=&liveDepth;
        Run(c,&fg); Require(fg.starts==0, "FG off: no new FG frame"); }
    std::puts("GREEN: DX12 final image keeps FG on over withheld guides; only missing textures switch it off");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'final_image_policy.cpp'
    src.write_text(driver.replace('@@BLOCK@@', block))
    exe = Path(tmp) / 'final_image_policy'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-variable',
                    '-Wno-unused-parameter', '-Wno-unused-function', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
