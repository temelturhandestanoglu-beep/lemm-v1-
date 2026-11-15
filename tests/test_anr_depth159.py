"""Replay SL2 and synthetic tag selection into DLSSG with linear, projected and high-res depth."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().repo
source=(root/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
collector=source[source.index('bool Sl_Inputs::reportResource('):source.index('bool Sl_Inputs::dispatchFG(')]
mapper=source[source.index('static std::optional<FG_ResourceType> GetResourceType('):source.index('bool Sl_Inputs::reportResource(')]
providers=root/'OptiScaler/framegen/dlssg'
dx=(providers/'DLSSG_Dx12.cpp').read_text()
dx=dx[dx.index('case FG_ResourceType::Depth:',dx.index('bool DLSSG_Dx12::SetResource(')):]
dx=dx[:dx.index('break;')]
vk=(providers/'DLSSG_Vk.cpp').read_text()
vk=vk[vk.index('bool DLSSG_Vk::TagResources('):]
vk_start=vk.index('        sl::ResourceTag tag') if '        const auto sdkType' not in vk else vk.index('        const auto sdkType')
vk=vk[vk_start:vk.index('        auto result =')]
def capture(fragment):
    lines=fragment.splitlines()
    for i,line in enumerate(lines):
        if 'res.streamlineDepth' in line:
            return '\n'.join(lines[i-1:i+1]) if 'if (' in lines[i-1] else line
    return ''
source=r"""
#include <cmath>
#include <cstdio>
#include <optional>
#include "external/streamline/sl_core_types.h"
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};
struct Stored{FG_ResourceType type=FG_ResourceType::Depth;std::optional<uint32_t> streamlineDepthType;};
MAPPER
unsigned replay(unsigned declared,bool isVulkan,bool synthetic){
    Stored res;sl::ResourceTag tag{};tag.type=declared;
    const auto type=GetResourceType(tag.type);
    if(!synthetic && type!=FG_ResourceType::Depth)return ~0u;
    if(!synthetic && isVulkan){VK_CAPTURE}
    if(!synthetic && !isVulkan){DX_CAPTURE}
    if(isVulkan){
        auto* resource=&res; const auto type=FG_ResourceType::Depth;
        sl::BufferType bufferType=sl::kBufferTypeDepth;
        sl::Resource slResource{};sl::Extent extent{};
        VK_TAG
        return tag.type;
    }
    auto* fResource=&res;
    sl::ResourceTag resourceTag{};
    switch(FG_ResourceType::Depth){DX_TAG break; default:break;}
    return resourceTag.type;
}
int main(){
    int cases=0,wrong=0,controls=0;
    double maxError=0;
    for(bool vk:{false,true})for(bool reverse:{false,true})
    for(unsigned declared:{sl::kBufferTypeDepth,sl::kBufferTypeLinearDepth,sl::kBufferTypeHiResDepth}){
        const auto sent=replay(declared,vk,false);
        ++cases;wrong+=sent!=declared;
        // At one metre, reverse-Z clip is n/(f-n)*(f-1) while linear depth is 1.
        // A pinhole camera with 24 px*m disparity has 24 / distance px parallax.
        if (declared==sl::kBufferTypeLinearDepth) {
            const double n=.1,f=100,dist=1,raw=1;
            const double decoded=sent==sl::kBufferTypeLinearDepth?raw:n*f/(f-(reverse?1-raw:raw)*(f-n));
            maxError=std::max(maxError,std::abs(24/dist - 24/decoded));
        }
        controls+=replay(declared,vk,true)!=sl::kBufferTypeDepth;
    }
    std::printf("native_depth_cases=%d sdk_type_mismatch=%d synthetic_control_errors=%d "
                "constructed_camera_parallax_max_error_px=%.3f\n",cases,wrong,controls,maxError);
    return wrong||controls;
}
"""
for key,value in [('MAPPER',mapper),('VK_CAPTURE',capture(collector.split('VkFGResource res {};')[1].split('Dx12Resource res {};')[0])),
                  ('DX_CAPTURE',capture(collector.split('Dx12Resource res {};')[1])),('DX_TAG',dx),('VK_TAG',vk)]:
    source=source.replace(key,value)
with tempfile.TemporaryDirectory() as tmp:
    cpp=Path(tmp)/'depth.cpp';exe=cpp.with_suffix('')
    cpp.write_text(source)
    subprocess.run(['g++','-std=c++20','-O2','-I',str(root),str(cpp),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
