"""Use the actual Streamline tag adapter and camera submission blocks in a CPU recorder."""
from pathlib import Path
import runpy

fixture = runpy.run_path(str(Path(__file__).with_name("streamline_cronos.py")))
extract = fixture["extract"]
counter = fixture["COUNTER"]
cpp = fixture["CPP"]
# Resolve before both EvaluateState calls. The XeFG far plane still belongs to the
# current ring slot, so a later token must never reinterpret an older slot.
flags = extract("        if (config->FGAsync.value_or_default())", "        if (config->FGXeFGDepthInverted")
camera = extract("        fgOutput->SetCameraValues(frustum.", "        fgOutput->SetJitter(")
setter = counter[counter.index("void IFGFeature::SetCameraValues("):counter.index("void IFGFeature::SetCameraData(")]
assert "CameraProjection::Resolve(" in flags
for output in ("currentFG", "currentVkFG"):
    assert cpp.index(flags) < cpp.index(f"state.{output}->EvaluateState(") < cpp.index(camera)

test = r"""
#include <cmath>
#include <limits>
#include "../../framegen/CameraProjection.h"
namespace sl { enum class Boolean { eFalse,eTrue }; }
struct Camera {
    float _cameraNear[4]{}, _cameraFar[4]{}, _cameraVFov[4]{}, _cameraAspectRatio[4]{}, _meterFactor[4]{};
    int slot=0;
    int GetIndex() const { return slot; }
    void SetCameraValues(float,float,float,float,float,int=-1);
};
@SETTER@
struct Constants {
    Camera stored;
    enum FG_Flags { Async=1, InfiniteDepth=2 };
    bool submit(int slot, float nearValue, float farValue) {
        auto& state=State::Instance();
        (void)state;
        struct { Config::Flag FGAsync; } cfg;
        auto* config=&cfg;
        struct { unsigned flags=0; } fgConstants;
        struct {
            float cameraNear,cameraFar,cameraFOV=1.0f,cameraAspectRatio=1.5f;
            float cameraViewToClip[4][4]{};
            sl::Boolean orthographicProjection=sl::Boolean::eFalse;
        } data{nearValue,farValue};
        @FLAGS@
        auto* fgOutput=&stored;
        stored.slot=slot;
        @CAMERA@
        return fgConstants.flags & InfiniteDepth;
    }
};

int main() {
    auto& s=State::Instance();
    Constants c;
    unsigned wrongCamera=0, wrongOffset=0, badBounds=0, checks=0;
    for (UINT i=0;i<65536;++i) {
        int slot=i%4;
        bool infinite=((i+i/4)%2)==0;
        float z=infinite ? 0.f : 1500.f;
        bool global=c.submit(slot,0.125f,z);
        if (global || c.stored._cameraNear[slot]!=0.125f ||
            c.stored._cameraFar[slot]!=(infinite?std::numeric_limits<float>::infinity():z))
            ++wrongCamera;
        if (i!=0) {
            float expected=(((i-1)+(i-1)/4)%2)==0?std::numeric_limits<float>::infinity():1500.f;
            if (c.stored._cameraFar[(i-1)%4]!=expected) ++wrongCamera;
        }
    }
    s.activeFgOutput=FGOutput::Other;
    // Non-XeFG uses a finite placeholder plus this frame's infinite flag.
    // Exercise both edges, including reuse of the original infinite slot.
    Constants other;
    assert(other.submit(0,0.25f,0.f) && other.stored._cameraFar[0]==1.25f);
    assert(!other.submit(1,0.25f,1200.f) && other.stored._cameraFar[1]==1200.f);
    assert(!other.submit(0,0.25f,1200.f) && other.stored._cameraFar[0]==1200.f);
    assert(other.submit(1,0.25f,0.f) && other.stored._cameraFar[1]==1.25f);
    s.activeFgOutput=FGOutput::XeFG;
    s.currentFG=nullptr;
    s.currentVkFG=&s.fg;
    Constants vk;
    assert(vk.submit(0,0.5f,0.f) && vk.stored._cameraFar[0]==1.5f);
    assert(!vk.submit(1,0.5f,1600.f) && vk.stored._cameraFar[1]==1600.f);
    assert(!vk.submit(0,0.5f,1600.f) && vk.stored._cameraFar[0]==1600.f);
    assert(vk.submit(1,0.5f,0.f) && vk.stored._cameraFar[1]==1.5f);
    s.currentFG=&s.fg;
    s.currentVkFG=nullptr;

    using namespace sl;
    for (auto type : {kBufferTypeDepth,kBufferTypeMotionVectors,kBufferTypeHiResDepth,kBufferTypeLinearDepth}) {
        for (UINT left=0;left<=432;left+=4) for (UINT top=0;top<=240;top+=4) {
            Case t;
            t.d.desc={2560,1440};
            Rect r{2128,1200,left,top};
            bool ok=t.slinput.reportResource({type,&t.r,eValidUntilPresent,r},nullptr,7);
            auto& v=t.fg.last;
            if (!ok || v.left!=left || v.top!=top || v.width!=2128 || v.height!=1200 || v.frameIndex!=3)
                ++wrongOffset;
            ++checks;
        }
        for (auto r : {Rect{2128,1200,433,0},Rect{2128,1200,0,241},Rect{1,1,UINT32_MAX,UINT32_MAX},
                       Rect{2128,1200,0,UINT32_MAX},Rect{0,1200,5,0},Rect{2128,0,0,3}}) {
            Case t;
            t.d.desc={2560,1440};
            if (t.slinput.reportResource({type,&t.r,eOnlyValidNow,r},&t.cmd,1) || t.fg.submitted) ++badBounds;
            else assert(t.tag(1,type)); // a corrected tag for the same token must still work
        }
    }
    std::fprintf(stderr,"SL XeFG camera mismatches=%u, wrong offsets=%u/%u, accepted bad bounds=%u/24\n",
                 wrongCamera,wrongOffset,checks,badBounds);
    if (wrongCamera || wrongOffset || badBounds) return 1;

    Case cronos;
    Rect native{1705,960,0,0};
    assert(cronos.slinput.reportResource({kBufferTypeDepth,&cronos.r,eOnlyValidNow,native},&cronos.cmd,1));
    assert(cronos.fg.last.width==1705 && cronos.fg.last.height==960 && !cronos.fg.last.left && !cronos.fg.last.top);
    cronos.d.desc={1705,960};
    assert(cronos.tag(1,kBufferTypeMotionVectors));
    assert(cronos.fg.last.width==1705);
    cronos.present(1);
    assert(cronos.fg.dispatched==1);
    Case shifted;
    Rect offset{1600,900,4,8};
    assert(shifted.slinput.reportResource({kBufferTypeDepth,&shifted.r,eOnlyValidNow,offset},&shifted.cmd,1));
    assert(shifted.fg.last.left==4 && shifted.fg.last.top==8);
    offset.left=23;
    assert(shifted.slinput.reportResource({kBufferTypeMotionVectors,&shifted.r,eOnlyValidNow,offset},&shifted.cmd,1));
    assert(shifted.fg.last.left==23 && shifted.fg.last.top==8);
    shifted.present(1);
    assert(shifted.fg.dispatched==1);
    Case oldSdk;
    oldSdk.fg.version={1,2,1};
    assert(!oldSdk.slinput.reportResource({kBufferTypeDepth,&oldSdk.r,eOnlyValidNow,offset},&oldSdk.cmd,1));
    assert(oldSdk.tag(1,kBufferTypeDepth));
    Case immediate;
    assert(!immediate.slinput.reportResource({kBufferTypeDepth,&immediate.r,eOnlyValidNow,offset},nullptr,2));
    assert(immediate.fg.submitted==0);
    Case unnumbered;
    assert(unnumbered.slinput.reportResource({kBufferTypeDepth,&unnumbered.r,eOnlyValidNow,offset},&unnumbered.cmd,0));
    assert(unnumbered.fg.last.left==23 && unnumbered.fg.last.top==8);
    for (auto type : {kBufferTypeHUDLessColor,kBufferTypeUIColorAndAlpha,kBufferTypeDepth,kBufferTypeMotionVectors}) {
        Case t;
        if (type==kBufferTypeDepth || type==kBufferTypeMotionVectors) s.activeFgOutput=FGOutput::Other;
        assert(t.slinput.reportResource({type,&t.r,eOnlyValidNow,offset},&t.cmd,1));
        assert(!t.fg.last.top && !t.fg.last.left);
    }
    Case alternate;
    s.activeFgInput=FGInput::Upscaler;
    assert(alternate.slinput.reportResource({kBufferTypeDepth,&alternate.r,eOnlyValidNow,offset},&alternate.cmd,1));
    assert(!alternate.fg.last.top && !alternate.fg.last.left);
    s.activeFgInput=FGInput::DLSSG;
    Case vulkan;
    s.currentFG=nullptr;
    s.currentVkFG=&s.fg;
    assert(vulkan.slinput.reportResource({kBufferTypeDepth,&vulkan.r,eOnlyValidNow,offset},&vulkan.cmd,1));
    assert(!vulkan.fg.submitted);
    std::puts("65536 SL camera slots, shifted tags, 1705/1708 Cronos views and unaffected paths OK");
}
"""
test = test.replace("@SETTER@", setter.replace("IFGFeature::", "Camera::"))
test = test.replace("@FLAGS@", flags).replace("@CAMERA@", camera)
fixture["compile_test"](fixture["source"] + fixture["MAIN"].split("int run(UINT ahead)")[0] + test)
