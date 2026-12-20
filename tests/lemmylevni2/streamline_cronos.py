"""Compile the 2.1.10 Streamline adapter against a four-slot CPU XeFG tag recorder.

No game resources or command lists are retained. The recorder models the provider IDs,
not XeFG output images, timing or GPU execution.
"""
from pathlib import Path
import os
import subprocess
import tempfile

BASE = Path(__file__).resolve().parents[2] / "OptiScaler" / "inputs" / "FG"
CPP = (BASE / "Streamline_Inputs.cpp").read_text(encoding="utf-8-sig")
HEADER = (BASE / "Streamline_Inputs.h").read_text(encoding="utf-8-sig")
COUNTER = (BASE.parents[1] / "framegen" / "IFGFeature.cpp").read_text(encoding="utf-8-sig")
STUBS = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <mutex>
#include <atomic>
#include <optional>
#include <compare>
#include <unordered_map>
#include <cstdio>
#include "XeGuideFrame.h"
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_FUNC(...) ((void)0)
#define BUFFER_COUNT 4
using UINT = uint32_t;
using UINT64 = uint64_t;
enum class FG_ResourceType { Depth, Velocity, HudlessColor, UIColor };
enum class FG_ResourceValidity { ValidNow, UntilPresent };
enum class FGOutput { XeFG, Other };
enum class FGInput { DLSSG, Upscaler };
struct feature_version { UINT major,minor,patch; auto operator<=>(const feature_version&) const = default; };
enum class GameQuirk { IgnoreValidUntilEvaluateForFG };
struct D3D12_RESOURCE_DESC { UINT64 Width=1708; UINT Height=960; };
struct ID3D12Resource { D3D12_RESOURCE_DESC desc{}; D3D12_RESOURCE_DESC GetDesc() const { return desc; } };
using D3D12_RESOURCE_STATES = int;
using ID3D12GraphicsCommandList = int;
using VkImage = void*;
using VkImageView = void*;
using VkCommandBuffer = void*;
using VkFormat = int;
using VkImageLayout = int;
namespace sl {
enum BufferType { kBufferTypeDepth, kBufferTypeHiResDepth, kBufferTypeLinearDepth, kBufferTypeMotionVectors,
                  kBufferTypeHUDLessColor, kBufferTypeUIColorAndAlpha };
enum Lifecycle { eValidUntilPresent, eOnlyValidNow, eValidUntilEvaluate };
enum class EngineType { eCount };
enum class DLSSGMode { eOff };
struct Constants {};
struct Resource { void *native, *view=nullptr; int nativeFormat=0, state=0; UINT width=1708, height=960; };
struct Rect { UINT width=0, height=0, left=0, top=0; explicit operator bool() const { return width && height; } };
struct ResourceTag { BufferType type; Resource* resource; Lifecycle lifecycle=eOnlyValidNow; Rect extent={}; };
}
struct Dx12Resource {
    FG_ResourceType type;
    ID3D12Resource* resource;
    ID3D12GraphicsCommandList* cmdList;
    UINT64 width;
    UINT height;
    D3D12_RESOURCE_STATES state;
    FG_ResourceValidity validity;
    int frameIndex;
    UINT left, top;
};
struct VkFGResource {
    FG_ResourceType type;
    VkImage image; VkImageView view; VkFormat format; VkImageLayout layout;
    UINT width,height,imageWidth,imageHeight; VkCommandBuffer cmdBuffer;
    FG_ResourceValidity validity; int frameIndex;
};
struct Config {
    struct Ahead { UINT64 count=1; UINT64 value_or_default() const { return count; } } FGAllowedFrameAhead;
    struct Flag { bool value_or_default() const { return false; } };
    Flag FGDepthValidNow, FGVelocityValidNow, FGHudlessValidNow, FGXeFGHighResMV, FGDrawUIOverFG, FGXeFGDepthInverted;
    static Config* Instance() { static Config c; return &c; }
    bool IsFGEnabled() const { return true; }
};
struct IFGFeature {
    // Provider tags remain attached to their submitted frame ID even after a local slot is cleared.
    std::unordered_map<FG_ResourceType, bool> _resourceReady[BUFFER_COUNT];
    bool _waitingExecute[BUFFER_COUNT]{},_noUi[BUFFER_COUNT]{},_noDistortionField[BUFFER_COUNT]{},_noHudless[BUFFER_COUNT]{};
    struct Tag { UINT64 id=UINT64_MAX; unsigned accepted=0; };
    Tag ledger[16] {};
    UINT64 _frameCount=0, _lastDispatchedFrame=0, _lastFGFrame=0;
    unsigned repeated=0, missing=0, submitted=0, dispatched=0;
    bool reject=false;
    feature_version version{1,3,1};
    feature_version Version() const { return version; }
    Dx12Resource last{};
    bool IsActive() { return true; }
    bool IsPaused() { return false; }
    bool IsDispatched();
    UINT64 FrameCount();
    UINT64 LastDispatchedFrame();
    void SetFrameCount(UINT64 i);
    int GetIndex();
    int GetIndexWillBeDispatched();
    int GetDispatchIndex(UINT64&);
    UINT64 StartNewFrame();
    void NewFrame() {}
    bool IsResourceReady(FG_ResourceType,int=-1);
    bool HasResource(FG_ResourceType t,int i=-1) { return IsResourceReady(t,i); }
    int readRect=-1, wroteRect=-1;
    void SetInterpolationRect(UINT64,UINT,int i=-1) { wroteRect=i<0?GetIndex():i; }
    void GetInterpolationRect(UINT64&,UINT&,int i=-1) { readRect=i<0?GetIndex():i; }
    void SetMVScale(float,float,int) {}
    void SetReset(bool,int) {}
    bool SetResource(VkFGResource*) { return true; }
    bool SetResource(Dx12Resource* r) {
        ++submitted;
        if (reject) return false;
        last=*r;
        int idx=r->frameIndex;
        assert(idx>=0 && idx<BUFFER_COUNT);
        unsigned bit=1u<<unsigned(r->type);
        // Depth / velocity and ValidNow UI resources are submitted immediately.
        if (r->type==FG_ResourceType::UIColor && r->validity==FG_ResourceValidity::UntilPresent)
            return true;
        if (IsResourceReady(r->type,idx)) return false;
        int delta=(GetIndex()-idx+BUFFER_COUNT)%BUFFER_COUNT;
        UINT64 id=FrameCount()-delta;
        Tag& p=ledger[id%16];
        if (p.id!=id) p={id,0};
        if (p.accepted&bit) { ++repeated; return false; }
        p.accepted|=bit;
        _resourceReady[idx][r->type]=true;
        return true;
    }
    void Present() {
        UINT64 id=0;
        int i=GetDispatchIndex(id);
        if (i<0 || !IsResourceReady(FG_ResourceType::Velocity,i) || !IsResourceReady(FG_ResourceType::Depth,i)) return;
        Tag p=ledger[id%16];
        if (p.id!=id || (p.accepted&3u)!=3u) ++missing;
        else ++dispatched;
    }
};
struct State {
    IFGFeature fg;
    IFGFeature *currentFG=&fg, *currentVkFG=nullptr;
    FGInput activeFgInput=FGInput::DLSSG;
    FGOutput activeFgOutput=FGOutput::XeFG;
    UINT dlssgLastFrame=0, fgLastFrame=0;
    struct Flags { bool operator[](GameQuirk) const { return false; } } gameQuirks;
    static State& Instance() { static State s; return s; }
    IFGFeature* CurrentFG() { return currentFG ? currentFG : currentVkFG; }
};
"""
MAIN = r"""
struct Case {
    Sl_Inputs slinput;
    IFGFeature& fg=State::Instance().fg;
    ID3D12Resource d;
    sl::Resource r{&d};
    int cmd=0;
    Case() { fg={}; State::Instance().activeFgOutput=FGOutput::XeFG; }
    bool tag(UINT frame,sl::BufferType t,sl::Lifecycle life=sl::eOnlyValidNow) {
        return slinput.reportResource({t,&r,life},&cmd,frame);
    }
    void send(UINT frame) {
        tag(frame,sl::kBufferTypeDepth);
        tag(frame,sl::kBufferTypeMotionVectors);
        tag(frame,sl::kBufferTypeUIColorAndAlpha);
    }
    void present(UINT frame) { slinput.markPresent(frame); fg.Present(); }
    void warm() {
        for (UINT i=1;i<=8;i++) { send(i); present(i); }
        assert(fg.dispatched==8 && !fg.missing && !fg.repeated);
    }
};
int run(UINT ahead) {
    Config::Instance()->FGAllowedFrameAhead.count=ahead;
    Case gap;
    gap.warm();
    gap.send(10); // SL token 9 was skipped; data already tagged before the present marker.
    gap.present(10);
    auto gapState=gap.fg;
    Case late;
    late.warm();
    late.send(9);
    late.slinput.markPresent(8); // repeated late marker must not recycle the ID of frame 9
    late.send(10);
    late.present(10);
    auto lateState=late.fg;
    Case empty;
    empty.warm();
    empty.present(9); // no SL data; do not dispatch on old slot 1.
    auto emptyState=empty.fg;
    Case expired;
    expired.warm();
    bool oldUI=expired.tag(1,sl::kBufferTypeUIColorAndAlpha);
    std::printf("skipped-token missing=%u, late-marker retags=%u, empty-present missing=%u, expired UI=%d\n",
                gapState.missing,lateState.repeated,emptyState.missing,int(oldUI));
    if (gapState.missing || gapState.dispatched!=9 || lateState.repeated || emptyState.missing || oldUI)
        return 1;

    Case replay;
    replay.warm();
    unsigned before=replay.fg.submitted;
    assert(!replay.tag(8,sl::kBufferTypeUIColorAndAlpha));
    assert(!replay.tag(7,sl::kBufferTypeDepth));
    assert(replay.fg.submitted==before);
    assert(replay.tag(9,sl::kBufferTypeUIColorAndAlpha,sl::eValidUntilPresent));
    assert(replay.tag(9,sl::kBufferTypeUIColorAndAlpha));
    assert(!replay.tag(9,sl::kBufferTypeUIColorAndAlpha));
    assert(replay.fg.submitted==before+2);
    assert(replay.tag(9,sl::kBufferTypeDepth));
    replay.fg.reject=true;
    assert(!replay.tag(9,sl::kBufferTypeMotionVectors));
    replay.fg.reject=false;
    assert(replay.tag(9,sl::kBufferTypeMotionVectors));
    replay.present(9);
    assert(replay.fg.dispatched==9);
    assert(replay.tag(10,sl::kBufferTypeDepth));
    replay.present(10);
    assert(replay.fg.dispatched==9); // no fabricated vector
    replay.send(11); replay.present(11);
    assert(replay.fg.dispatched==10 && !replay.fg.missing);
    Case regular;
    UINT id=5914;
    unsigned count=0;
    for (UINT i=1; i<=100000; ++i) {
        id+=1+i%7;
        if (i%17==0) { regular.present(id); continue; }
        assert(regular.tag(id,sl::kBufferTypeDepth));
        if (i%3==0) regular.slinput.markPresent(id-1);
        assert(regular.tag(id,sl::kBufferTypeMotionVectors));
        assert(regular.tag(id,sl::kBufferTypeUIColorAndAlpha));
        regular.present(id); ++count;
    }
    assert(regular.fg.dispatched==count && !regular.fg.missing && !regular.fg.repeated);
    Case pending;
    pending.warm();
    assert(pending.tag(9,sl::kBufferTypeDepth));
    assert(pending.tag(10,sl::kBufferTypeDepth));
    assert(pending.tag(9,sl::kBufferTypeUIColorAndAlpha));
    assert(pending.fg.readRect==1 && pending.fg.wroteRect==1);
    assert(pending.tag(9,sl::kBufferTypeMotionVectors));
    assert(pending.tag(10,sl::kBufferTypeMotionVectors));
    assert(pending.tag(10,sl::kBufferTypeUIColorAndAlpha));
    assert(pending.fg.readRect==2 && pending.fg.wroteRect==2);
    pending.present(9); pending.present(10);
    assert(pending.fg.dispatched==(ahead==1?9u:10u));
    assert(!pending.fg.missing && !pending.fg.repeated);
    Case mixed;
    mixed.warm();
    mixed.send(0);
    mixed.present(9);
    assert(mixed.fg.dispatched==9 && !mixed.fg.missing && !mixed.fg.repeated);
    Case other;
    State::Instance().activeFgOutput=FGOutput::Other;
    other.slinput.markPresent(9876);
    assert(other.fg.FrameCount()==9876);
    other.slinput.markPresent(9875);
    assert(other.fg.FrameCount()==9875);
    std::printf("ahead=%u, 100000 markers OK, %u complete, recovery and non-XeFG path OK\n",ahead,count);
    return 0;
}
int main() {
    for (UINT ahead=1; ahead<=3; ++ahead)
        if (run(ahead)!=0) return 1;
}
"""


def extract(start, end):
    first = CPP.index(start)
    return CPP[first:CPP.index(end, first)]


source = "\n".join([
    STUBS, HEADER[HEADER.index("class IFGFeature;"):],
    COUNTER[COUNTER.index("int IFGFeature::GetIndex()"):COUNTER.index("bool IFGFeature::WaitingExecution")],
    COUNTER[COUNTER.index("int IFGFeature::GetDispatchIndex"):COUNTER.index("bool IFGFeature::IsActive")],
    COUNTER[COUNTER.index("bool IFGFeature::IsDispatched"):COUNTER.index("bool IFGFeature::IsLowResMV")],
    COUNTER[COUNTER.index("void IFGFeature::SetFrameCount"):COUNTER.index("void IFGFeature::SetJitter")],
    COUNTER[COUNTER.index("UINT64 IFGFeature::FrameCount"):COUNTER.index("UINT64 IFGFeature::TargetFrame")],
    extract("void Sl_Inputs::CheckForFrame(", "bool Sl_Inputs::setConstants("),
    CPP[CPP.index("static std::optional<FG_ResourceType> GetResourceType("):],
])


def compile_test(program):
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "streamline_cronos"
        args = [os.getenv("CXX", "g++"), "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                "-Wno-sign-compare", "-Wno-type-limits", "-I", str(BASE), "-x", "c++", "-", "-o", str(target)]
        if os.getenv("SANITIZE") == "1":
            args.extend(["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
        subprocess.run(args, input=program.encode(), check=True)
        subprocess.run([str(target)], check=True)


if __name__ == "__main__":
    compile_test(source + MAIN)
