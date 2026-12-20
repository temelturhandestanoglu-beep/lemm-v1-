"""Exercise the real final-image state transitions together. Device and SDK methods are simulated."""
from pathlib import Path
import subprocess, tempfile
here=Path(__file__).resolve().parent
src=here.parents[1]
op=src/'OptiScaler'
def gettest(name):
    path=src/'tests/lemmylevni2'/name
    scope={'__file__':str(path)}
    exec(path.read_text().split('with tempfile.TemporaryDirectory()')[0],scope)
    return scope
g=gettest('guides221.py')
d=gettest('finaldispatch221.py')
cut=d['cut']
base=d['base_fg']
fg=(op/'framegen/IFGFeature.h').read_text()
prod=(op/'framegen/ffx/FSRFG_Dx12.cpp').read_text()
code=d['code'].split('int main()')[0]
prefix=g['cpp'].split('enum class FGInput')[0]
layout=cut(g['cpp'],'struct Queue {','struct DXGI_SWAP_CHAIN_DESC')
code=prefix+code.replace('enum class FG_Flags','enum FG_Flags').replace('enum FG_ResourceType','enum class FG_ResourceType')
code=code.replace('struct Feature {','enum class FG_ResourceValidity {ValidNow, UntilPresent};\n'+layout+'struct Feature {')
code=code.replace('struct State {','struct FSRFG_Dx12;\nusing IFGFeature_Dx12=FSRFG_Dx12;\nstruct State {\n    FGOutput activeFgOutput=FGOutput::FSRFG;').replace('void* currentFG{};','IFGFeature_Dx12* currentFG{};')
code=code.replace('struct Config {','struct Config {struct {unsigned value_or_default(){return 2;}}FGAllowedFrameAhead;').replace('bool amdFinal221=true;','bool amdFinal221=true;UINT64 fgLastFrame=0;')
def part(s,e):
    return cut(base,s,e).replace('IFGFeature::','').replace('int index)','int index=-1)')
methods=part('int IFGFeature::GetIndex()','int IFGFeature::GetIndexWillBeDispatched()')+part('UINT64 IFGFeature::StartNewFrame()','bool IFGFeature::WaitingExecution(')+part('int IFGFeature::GetDispatchIndex(','bool IFGFeature::IsPaused()')+part('void IFGFeature::SetJitter(','void IFGFeature::SetCameraData(')+part('void IFGFeature::SetFrameTimeDelta(','void IFGFeature::GetInterpolationPos(')+part('void IFGFeature::SetResourceReady(','UINT IFGFeature::GetInterpolatedFrameCount()')
methods+=cut(fg,'float _jitterX[','UINT64 _frameCount =')+cut(fg,'UINT64 _lastDispatchedFrame =','std::atomic<unsigned')+cut(fg,'std::unordered_map<FG_ResourceType, bool> _resourceReady','std::unordered_map<FG_ResourceType, UINT64> _resourceFrame')+cut(fg,'bool _noHudless[','IID streamlineRiid')
methods+=r"""
    void NewFrame(){}
    bool HasResource(FG_ResourceType t,int idx){return IsResourceReady(t,idx);}
    void* FrameGenerationContext(){return _fgContext;}
    int bad=-1;
    bool SetResource(Dx12Resource* r){
        assert(!IsPaused()&&IsActive()&&r->validity==FG_ResourceValidity::UntilPresent);
        assert(r->resource==(r->type==FG_ResourceType::Depth?&depth:&mv));
        if(static_cast<int>(r->type)==bad)return false;
        SetResourceReady(r->type);
        return true;
    }
"""
code=code.replace('bool IsActive(){return _isActive;}',methods).replace('enum class FG_ResourceType { Depth, Velocity }','enum class FG_ResourceType { Depth, Velocity, UIColor, HudlessColor }')
code=code.replace('void Deactivate(){_isActive=false;', 'void Deactivate(){State::Instance().amdGuides221.store(false);_isActive=false;')
code+=cut(g['cpp'],'namespace AmdPresentExperimental {','bool target=true')+'}\n'+cut(g['feed'],'namespace LemmyAmd221','// The DX11 bridge')+'}\n'
code+=r"""
int main(){
    auto& s=State::Instance();auto& c=*Config::Instance();
    FSRFG_Dx12 f;
    f._isActive=false;f._fgContext=nullptr;
    s.currentFG=&f;s.currentFGSwapchain=&f;s.amdGuides221=false;
    AmdPresentExperimental::Guides guides{{&mv},{&depth},1920,1080,false};
    unsigned seed=0x2214409,good=0,issues=0,disabled=0,pauses=0,reset=0,retries=0,drops=0;
    auto rand=[&](){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;};
    unsigned clean=0;
    for(unsigned i=0;i<1000000;i++){
        unsigned action=i<999900?rand()%193:192;
        bool ready=action!=1;
        guides.reset=action==2;
        f.bad=action==3?0:action==4?1:-1;
        if(action==5||action==6){
            guides.width=mv.d.Width=depth.d.Width=guides.width==1920?2560:1920;
            guides.height=mv.d.Height=depth.d.Height=guides.height==1080?1440:1080;
            if(action==6)s.fgChanged=s.scChanged=true;
        }
        if(action==7){s.fgChanged=true;s.scChanged=true;}
        if(action==8&&f._fgContext&&!f._amdRetiring22){s.fgChanged=s.scChanged=true;f.destroyFailures=rand()%3;++retries;}
        if(action==9)c.enabled=false;
        if(action==10||i>=999900)c.enabled=true;
        if(action==11)s.fgChanged=true;
        const bool prev=s.amdGuides221;
        const auto last=f._frameCount;
        double period=action==12?300:action==13?NAN:action==14?0:14;
        const unsigned width=action==15?guides.width+1:guides.width;
        LemmyAmd221::Feed(&f,&queue.device,width,guides.height,c.enabled,ready,guides,period);
        bool invalid=!ready||f.bad>=0||guides.width!=width;
        if(!c.enabled || invalid){assert(!s.amdGuides221);clean=0;if(!c.enabled)disabled++;else issues++;}
        if(f._amdRetiring22||f.IsPaused()){assert(!s.amdGuides221);pauses++;}
        if(action<16||!c.enabled)clean=0;else++clean;
        if(clean>48)assert(s.amdGuides221);
        if(!s.amdGuides221)continue;
        assert(f._frameCount==last+1&&f._isActive&&!f.IsPaused()&&f._fgContext);
        auto frame=f._frameCount;
        if(frame>f._lastDispatchedFrame) f._lastDispatchedFrame=frame-1;
        UINT64 id=0;int index=f.GetDispatchIndex(id);
        assert(id==frame&&index==f.GetIndex());
        assert(f._ftDelta[index]>=1&&f._ftDelta[index]<=100);
        if(!prev||guides.reset||(action>=12&&action<=14))assert(f._reset[index]);
        if(f._reset[index])++reset;
        auto token=f._final221.Begin(id);
        ffxDispatchDescFrameGenerationPrepare input{id,{&mv,{guides.width,guides.height,2}},{&depth,{guides.width,guides.height,1}},{guides.width,guides.height}};
        assert(f.FinalInputs221(input));
        assert(f._final221.Publish(token,id,true,f._reset[index]));
        ffxDispatchDescFrameGeneration params{};
        params.commandList=&f;params.frameID=id;params.presentColor.resource=&mv;params.outputs[0].resource=&depth;
        f.failures=action==16;
        auto calls=f.calls;
        assert(f.DispatchCallback(&params)==f.failures);
        assert(f.calls==calls+1&&params.reset==bool(f._reset[index]));
        if(f.failures){++drops;assert(!params.numGeneratedFrames&&!s.amdGuides221);}
        else ++good;
        params.numGeneratedFrames=1;
        assert(f.DispatchCallback(&params)==0&&!params.numGeneratedFrames&&f.calls==calls+1);
    }
    assert(s.amdGuides221&&clean>=99&&good>100000&&reset>10000&&retries>2000);
    printf("PASS mixed frames 1000000, submitted callbacks %u, bad inputs %u, disabled %u, paused/retiring %u, reset %u, destroy scenarios %u, callback failures %u, last %u frames stable\n",good,issues,disabled,pauses,reset,retries,drops,clean);
}
"""
with tempfile.TemporaryDirectory() as td:
    here=Path(td)
    (here/'joint.cpp').write_text(code)
    exe=here/'joint'
    subprocess.run(['g++','-std=c++20','-O1','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',op,here/'joint.cpp','-o',exe],check=True)
    subprocess.run([exe],check=True)
