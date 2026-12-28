"""Exercise the XeFG format gate, pause and missing-guide paths with a mock provider."""
from pathlib import Path
import subprocess
import sys
import tempfile
from run import CXX, cut

root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[2]
fg = root/'OptiScaler/framegen'
cpp = (fg/'xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8-sig')
header = (fg/'xefg/XeFG_Dx12.h').read_text(encoding='utf-8-sig')
base = (fg/'IFGFeature.cpp').read_text(encoding='utf-8-sig')
dispatch = cpp[cpp.index('bool XeFG_Dx12::Dispatch()'):]
fields = cut(header, '// XeFG continuity', '// LEMMY_HUD213_BEGIN') or ''
parts = {
    '@EVALUATE@': cut(cpp, '    // If FG Enabled from menu', '    state.scChanged = false;'),
    '@GATE@': cut(cpp[cpp.index('if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) ||'):],
                  'if (type == FG_ResourceType::HudlessColor)', 'xefg_swapchain_d3d12_resource_data_t resourceParam'),
    '@GUIDES@': cut(dispatch, '    LOG_DEBUG("_frameCount: {}, willDispatchFrame:', '    auto& state = State::Instance();'),
    '@DEFER@': cut(dispatch, '    if (!_noHudless[fIndex])', '    if (!_noDistortionField[fIndex])'),
    '@RESET@': cut(dispatch, '    if (!Config::Instance()->FGSkipReset', '    // xefg_swapchain.h documents'),
    '@SUCCESS@': cut(dispatch, '    LOG_DEBUG("Result: Ok");', 'void* XeFG_Dx12::FrameGenerationContext()'),
    '@PAUSED@': cut(base, 'bool IFGFeature::IsPaused()', 'bool IFGFeature::IsDispatched()'),
    '@PAUSE@': cut(base, 'void IFGFeature::UpdateTarget()', 'UINT64 IFGFeature::FrameCount()'),
    '@INIT@': cut(cpp, '        LOG_INFO("XeFG context created")', '        result = XeFGProxy::SetLoggingCallback()'),
}
assert all(parts.values()), [key for key, value in parts.items() if not value]
source = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <unordered_map>
#include <optional>
using UINT = unsigned;
using UINT64 = uint64_t;
constexpr int BUFFER_COUNT = 4;
enum DXGI_FORMAT { DXGI_FORMAT_UNKNOWN, A, B, C };
enum class FG_ResourceType { HudlessColor, Depth, Velocity };
enum class FGInput { Upscaler, Other };
enum class FG_ResourceValidity { ValidNow, UntilPresent, UntilPresentFromDispatch };
#define LOG_INFO(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_WARN(...) ((void)0)
namespace Hudfix_Dx11 { void ResetCounters() {} }
namespace Hudfix_Dx12 { void ResetCounters() {} }
struct IFGFeature_Dx12 {};
namespace DlssNr::Events213 {
unsigned contexts=0; void NewContext(){++contexts;}
unsigned submissions;
uint32_t last;
void Submitted(uint32_t id,IFGFeature_Dx12* owner) { assert(owner); last = id; ++submissions; }
}
struct State {
    static State& Instance() { static State s; return s; }
    bool fgChanged = false, scChanged = false, clearCapturedHudlesses = false;
    FGInput activeFgInput = FGInput::Upscaler;
};
struct Config {
    static Config* Instance() { static Config c; return &c; }
    bool active = true;
    bool IsFGEnabled() { return active; }
    struct { bool value = false; bool value_or_default() { return value; } } FGSkipReset;
};
struct Resource {
    DXGI_FORMAT Format;
    FG_ResourceValidity validity=FG_ResourceValidity::UntilPresent;
    int frameIndex=-1;
    Resource* GetResource() { return this; }
    Resource GetDesc() { return *this; }
};
struct Feature : IFGFeature_Dx12 {
    bool _uiComposition = true, _uiFailureReported = true;
    struct {} _debugTag, _debugOnly;
    bool _isActive = true, _generationOff = false, refuse = false;
    UINT64 _frameCount = 1, _targetFrame = 0, targets = 0, releases = 0, destroyed = 0;
    std::unordered_map<FG_ResourceType,bool> _resourceReady[BUFFER_COUNT];
    std::unordered_map<FG_ResourceType,Resource> _frameResources[BUFFER_COUNT];
    bool _noHudless[BUFFER_COUNT]{true,true,true,true};
    bool SetResource(Resource* tag) {
        assert(tag->validity==FG_ResourceValidity::UntilPresentFromDispatch);
        return Tag(tag->frameIndex,tag->Format);
    }
    UINT _reset[BUFFER_COUNT]{};
    void* _fgContext = this;
    int device = 0, fgConstants = 0;
    std::optional<int> _depthInvert;
    struct { int getOwner() const {return 0;} void unlockThis(int){} } Mutex;
    struct { bool resetHistory; } constData{};
    @FIELDS@
    @PAUSED@
    @PAUSE@
    bool IsActive() { return _isActive; }
    void Deactivate() { if(!refuse)_isActive=false; }
    void Disable() { Deactivate(); }
    void Activate() { _isActive=true; }
    void ReleaseResourceCopies() { ++releases; }
    void CreateContext(int,int) { _fgContext=this; }
    void DestroyFGContext() { ++destroyed; _fgContext=nullptr; }
    void Create() {
        @INIT@
    }
    void Evaluate() {
        auto& state=State::Instance();
        @EVALUATE@
        state.scChanged=false;
    }
    bool Tag(int fIndex,DXGI_FORMAT format) {
        if (!IsActive() || IsPaused())return false;
        Resource texture{format};
        auto* fResource=&texture;
        auto type=FG_ResourceType::HudlessColor;
        @GATE@
        return true;
    }
    bool Dispatch(unsigned mask,bool reset=false,bool fail=false) {
        if (!IsActive() || IsPaused())return false;
        const int fIndex=static_cast<int>(_frameCount%4);
        const auto willDispatchFrame=_frameCount;
        const auto frameId=static_cast<uint32_t>(willDispatchFrame);
        auto& tags=_resourceReady[fIndex];
        tags.clear();
        if(mask&1)tags[FG_ResourceType::Depth]=true;
        if(mask&2)tags[FG_ResourceType::Velocity]=true;
        if(mask&4)tags[FG_ResourceType::Velocity]=false;
        _reset[fIndex]=reset;
        @GUIDES@
        @DEFER@
        @RESET@
        if(fail)return false;
        @SUCCESS@
};
int main() {
    using namespace DlssNr::Events213;
    auto& state=State::Instance();
    auto& config=*Config::Instance();
    Feature f;
    f.Create();
    assert(contexts==1 && !f._uiComposition && !f._uiFailureReported);
    for(int i=0;i<4;i++)assert(f.Tag(i,A));
    assert(!f.Tag(1,B) && state.fgChanged);
    f.Evaluate();
    assert(!f.IsActive() && !state.fgChanged && f.IsPaused());
    unsigned paused=0;
    for(int i=0;i<11;i++){++f._frameCount; f.Evaluate(); paused+=f.IsPaused();}
    assert(paused==10 && f.IsActive());
    const auto firstUpdates=f.targets;
    unsigned rejects=0;
    for(int i=0;i<4;i++)rejects+=!f.Tag(i,B);
    assert(!f.Dispatch(1));
    assert(f.Dispatch(3));
    std::printf("post-guard refusals=%u/4, same-pass target writes=%llu, reset after lost velocity=%d\n",
                rejects,(unsigned long long)firstUpdates,int(f.constData.resetHistory));
    std::fflush(stdout);
    assert(rejects==0 && !state.fgChanged && firstUpdates==1 && f.constData.resetHistory);
    assert(last==f._frameCount && submissions==1);
    assert(f.Dispatch(3) && !f.constData.resetHistory);
    // Independent swapchains and slot formats cannot poison each other.
    Feature deferred;
    deferred.Create();
    for(int i=0;i<4;i++)assert(deferred.Tag(i,A));
    auto id=deferred._frameCount%BUFFER_COUNT;
    deferred._noHudless[id]=false;
    deferred._frameResources[id][FG_ResourceType::HudlessColor]={B};
    assert(!deferred.Dispatch(3) && state.fgChanged && submissions==2);
    deferred.Evaluate();
    assert(!deferred.IsActive() && deferred.IsPaused() && !state.fgChanged);
    deferred._frameCount+=11;
    deferred.Evaluate();
    ++deferred._frameCount;
    assert(deferred.Dispatch(3) && submissions==3);
    // A later, independent pause request receives its full 10-frame window.
    state.fgChanged=true;
    deferred.Evaluate();
    deferred._frameCount+=7;
    state.fgChanged=true;
    deferred.Evaluate();
    assert(deferred._targetFrame==deferred._frameCount+10);
    Feature other;
    other.Create();
    for(int i=0;i<4;i++)assert(other.Tag(i,i%2?A:C));
    for(int i=0;i<4;i++)assert(f.Tag(i,B));
    other.Create();
    for(int i=0;i<4;i++)assert(other.Tag(i,B));
    f.refuse=true;
    assert(!f.Tag(0,C));
    f.Evaluate();
    assert(f.IsActive());
    f._frameCount+=11;
    // Deferred hudless tags can only arrive during Dispatch. No new SetResource after refusal:
    // the pending barrier must recover even if no further mismatch notification is possible.
    assert(!f.Dispatch(3));
    f.refuse=false;
    f.Evaluate();
    assert(!f.IsActive() && f.IsPaused());
    f._frameCount+=11;
    f.Evaluate();
    assert(f.Tag(0,C));
    unsigned changes=0;
    for(unsigned k=0;k<20000;k++){
        const auto prev=k%2?A:C;
        const auto next=k%2?C:A;
        for(int i=0;i<BUFFER_COUNT;i++)assert(f.Tag(i,prev));
        unsigned slot=(k*3)%BUFFER_COUNT;
        assert(!f.Tag(slot,next) && state.fgChanged);
        assert(!f.Tag((slot+1)%4,next));
        const auto writes=f.targets;
        f.Evaluate();
        assert(!f.IsActive() && f.targets==writes+1);
        for(int i=0;i<10;i++){
            f._frameCount++; f.Evaluate();
            assert(f.IsPaused() && !f.Tag(i%4,next));
        }
        ++f._frameCount; f.Evaluate();
        assert(f.IsActive() && !f.IsPaused());
        for(int i=0;i<4;i++)assert(f.Tag(i,next));
        ++changes;
    }
    state.fgChanged=state.scChanged=true;
    f.Evaluate();
    assert(f.destroyed==1 && !f._fgContext);
    f.Evaluate();
    assert(f._fgContext && f.IsPaused());
    f._frameCount+=11;
    f.Evaluate();
    assert(f.IsActive());
    config.active=false;
    f.Evaluate();
    assert(!f.IsActive() && f.releases && !f.Dispatch(3));
    config.active=true;
    f.Evaluate();
    bool owed=false;
    unsigned missed=0,recoveries=0;
    f._frameCount=UINT64(UINT32_MAX)-2000;
    for(unsigned k=0;k<1000000;++k){
        ++f._frameCount;
        const unsigned mask=k%97<6?k%6:3;
        const bool missing=mask!=3;
        config.FGSkipReset.value=k%31==1;
        const bool reset=k%23==0, fail=k%67==0;
        const unsigned before=submissions;
        assert(f.Dispatch(mask,reset,fail)==(!missing&&!fail));
        if(missing || fail) {
            if(missing){owed=true; ++missed;}
            assert(before==submissions);
        } else {
            assert(submissions==before+1 && last==uint32_t(f._frameCount));
            assert(f.constData.resetHistory==(!config.FGSkipReset.value&&(reset||owed)));
            recoveries+=owed; owed=false;
        }
        assert(!state.fgChanged && f.IsActive() && !f.IsPaused());
    }
    auto before=submissions;
    f._generationOff=true;
    assert(f.Dispatch(3) && before==submissions);
    std::printf("PASS %u format changes; 1M dispatches: %u missing, %u recoveries, same 10-frame guard, no restart on guide loss\n",changes,missed,recoveries);
}
"""
source=source.replace('@FIELDS@',fields)
for key, value in parts.items():
    text=value.replace('IFGFeature::','')
    if key=='@PAUSE@':
        text=text.replace('_targetFrame = _frameCount + 10;', '++targets; _targetFrame = _frameCount + 10;')
    source=source.replace(key,text)
with tempfile.TemporaryDirectory() as td:
    exe=Path(td)/'fg213'
    subprocess.run(CXX+['-no-pie','-x','c++','-','-o',exe],input=source,text=True,check=True)
    subprocess.run([exe],check=True)
