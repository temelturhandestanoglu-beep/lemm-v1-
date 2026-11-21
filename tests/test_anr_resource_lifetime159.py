"""Exercise SL2 collector lifetime decisions before either backend can retain a resource."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().repo
text=(root/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
start=text.index('    if (tag.lifecycle == sl::eValidUntilEvaluate',text.index('bool Sl_Inputs::reportResource'))
end=text.index('    uint64_t observedSerial;',start) if '    uint64_t observedSerial;' in text[start:] else text.index('    int frameIndex',start)
code=text[start:end]
fixture=r"""
#include <cstdio>
#include <optional>
#include "external/streamline/sl_core_types.h"
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define LOG_WARN(...) ((void)0)
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};
enum class FG_ResourceValidity{ValidNow,UntilPresent};
struct Option{bool enabled{};bool value_or_default(){return enabled;}};
struct Options{Option FGDepthValidNow,FGVelocityValidNow,FGHudlessValidNow;};
struct Output{};
void CheckForFrame(Output*,unsigned){}
std::optional<FG_ResourceType> GetResourceType(sl::BufferType t){return static_cast<FG_ResourceType>(t);}
bool collect(const sl::ResourceTag& tag,void* cmdBuffer,bool ignoreValidUntilEvaluateForFG,
             Options* config,FG_ResourceValidity& observed){
    Output output;auto* fgOutput=&output;unsigned frameId=123;
    /* BODY */
    observed=validity;
    return true;
}
int main(){
    unsigned cases=0,unsafe=0,droppedValid=0,wrongLifetime=0;
    sl::Resource resource{};resource.native=&resource;
    for(auto kind:{FG_ResourceType::Depth,FG_ResourceType::Velocity,FG_ResourceType::HudlessColor,FG_ResourceType::UIColor})
    for(auto life:{sl::eOnlyValidNow,sl::eValidUntilPresent,sl::eValidUntilEvaluate})
    for(bool list:{false,true})for(bool forced:{false,true})for(bool ignore:{false,true}){
        Options config{{forced},{forced},{forced}};
        sl::ResourceTag tag{&resource,static_cast<sl::BufferType>(kind),life};
        FG_ResourceValidity result{};
        const bool effectiveTemporary=life!=sl::eValidUntilPresent||(kind!=FG_ResourceType::UIColor&&forced);
        bool accepted=collect(tag,list?&resource:nullptr,ignore,&config,result);
        const bool expected=!(ignore&&life==sl::eValidUntilEvaluate)&&(list||!effectiveTemporary);
        unsafe+=accepted&&!expected;droppedValid+=!accepted&&expected;
        wrongLifetime+=accepted&&expected&&((result==FG_ResourceValidity::ValidNow)!=effectiveTemporary);
        ++cases;
    }
    std::printf("collector_cases=%u unsafe_temporary_accepts=%u dropped_valid=%u wrong_accepted_lifecycle=%u\n",
                cases,unsafe,droppedValid,wrongLifetime);
    return unsafe||droppedValid||wrongLifetime;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'lifetime.cpp';exe=path.with_suffix('')
    path.write_text(fixture.replace('/* BODY */',code))
    subprocess.run(['g++','-std=c++20','-O2','-I',str(root),str(path),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
