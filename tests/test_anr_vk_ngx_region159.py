"""Exercise the Vulkan NGX collector at render-size transitions with independently offset guides."""
from pathlib import Path
import argparse
import subprocess
import tempfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().repo
src=(root/'OptiScaler/inputs/FG/Upscaler_Inputs_Vk.cpp').read_text()
helper=src[src.index('static void SetResource('):src.index('void UpscalerInputsVk::UpscaleStart')]
start=src.index('    SetResource(fg, parameters, NVSDK_NGX_Parameter_MotionVectors')
a=src.rfind('    auto mvWidth',0,start)
if a!=-1 and 'fg->Activate()' not in src[a:start]: start=a
call=src[start:src.index('\n}',start)]
region=root/'OptiScaler/inputs/FG/Upscaler_Inputs.h'
header=region.read_text()
region=header[header.index('template<class Resource>'):header.index('} // namespace UpscalerInputs')] if 'template<class Resource>' in header else ''
source=r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <map>
#include <vector>
enum class FG_ResourceType{Velocity,Depth};
enum class FG_ResourceValidity{ValidNow};
using VkCommandBuffer=void*;
constexpr int NVSDK_NGX_Result_Success=0,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL=4;
const char *NVSDK_NGX_Parameter_MotionVectors="mv",*NVSDK_NGX_Parameter_Depth="z",
 *NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width="w",*NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height="h",
 *NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X="zx",*NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y="zy",
 *NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X="mx",*NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y="my";
struct IFeature{bool low=true;bool LowResMV(){return low;}unsigned RenderWidth(){return 640;}unsigned RenderHeight(){return 360;}
 unsigned TargetWidth(){return 1280;}unsigned TargetHeight(){return 720;}};
using IFeature_Vk=IFeature;
struct Config{struct{bool enabled=false;bool value_or_default(){return enabled;}} FGResourceFlip;static Config* Instance(){static Config c;return &c;}};
struct NVSDK_NGX_Resource_VK{struct{struct{int Image=1,ImageView=2,Format=3;unsigned Width=1920,Height=1080;}ImageViewInfo;}Resource;};
struct NVSDK_NGX_Parameter{
 NVSDK_NGX_Resource_VK image;std::map<const char*,unsigned> values;
 int Get(const char*,void** ptr){*ptr=&image;return 0;}
 int Get(const char* key,unsigned* out)const{auto it=values.find(key);if(it==values.end())return 1;*out=it->second;return 0;}
};
struct VkFGResource{FG_ResourceType type{};int image{},view{},format{},layout{};unsigned width{},height{},imageWidth{},imageHeight{},left{},top{};
 void* cmdBuffer=nullptr;FG_ResourceValidity validity{};};
struct IFGFeature_Vk{std::vector<VkFGResource> sent;bool SetResource(VkFGResource* r){sent.push_back(*r);return true;}};
namespace UpscalerInputs{/* REGION */}
/* HELPER */
void run(IFGFeature_Vk* fg,NVSDK_NGX_Parameter* parameters,IFeature* feature){
    VkCommandBuffer cmdBuffer=fg;
    /* CALL */
}
int main(){
 int active=0,missing=0,mismatch=0,invalid=0,unsafe=0,controls=0;
 for(bool low:{false,true})for(bool flip:{false,true})for(int shape=0;shape<8;++shape){
    IFeature feature{low};NVSDK_NGX_Parameter p;Config::Instance()->FGResourceFlip.enabled=flip;
    auto& v=p.values;
    if(shape==1||shape==2){v["w"]=800;v["h"]=450;}
    if(shape==2||shape==3){v["zx"]=17;v["zy"]=11;v["mx"]=33;v["my"]=5;}
    if(shape==4){v["w"]=0;v["h"]=100;}
    if(shape==5){v["w"]=800;}
    if(shape==6){v["mx"]=UINT32_MAX;v["zx"]=UINT32_MAX;}
    if(shape==7){v["w"]=1921;v["h"]=1080;}
    IFGFeature_Vk fg;run(&fg,&p,&feature);
    for(auto type:{FG_ResourceType::Depth,FG_ResourceType::Velocity}){
        const bool depth=type==FG_ResourceType::Depth;const bool render=depth||low;
        const bool shifted=shape==2||shape==3;
        const unsigned x=shifted?(depth?17:33):0,y=shifted?(depth?11:5):0;
        const bool bad=shape==6||(render&&(shape==4||shape==5||shape==7))||(shifted&&flip);
        const unsigned w=render?(shape==1||shape==2?800:640):1280,h=render?(shape==1||shape==2?450:360):720;
        auto it=std::find_if(fg.sent.begin(),fg.sent.end(),[&](auto& r){return r.type==type;});
        if(bad){++invalid;unsafe+=it!=fg.sent.end();continue;}
        ++active;
        if(it==fg.sent.end()){++missing;continue;}
        const bool wrong=it->left!=x||it->top!=y||it->width!=w||it->height!=h;
        mismatch+=wrong;if(shape==0)controls+=wrong;
    }
 }
 std::printf("valid_guides=%d missing=%d size_or_origin_mismatch=%d static_default_errors=%d invalid_accepted=%d/%d\n",
             active,missing,mismatch,controls,unsafe,invalid);
 return missing||mismatch||unsafe||controls;
}
"""
for key,val in [('/* REGION */',region),('/* HELPER */',helper),('/* CALL */',call)]:
    source=source.replace(key,val)
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'ngx.cpp';exe=path.with_suffix('')
    path.write_text(source)
    subprocess.run(['g++','-std=c++20','-O2',str(path),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
