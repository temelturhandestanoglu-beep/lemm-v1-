"""Replay game tag extents through SL1 D3D12, SL2 D3D12 and SL2 Vulkan at the DLSSG tag boundary."""
from pathlib import Path
import argparse
import subprocess
import tempfile

def between(code, start, end):
    return code[code.index(start):code.index(end,code.index(start))]

def compile_emitter(root, tmp, main_code):
    fg = root / 'OptiScaler/inputs/FG'
    modern = (fg / 'Streamline_Inputs.cpp').read_text().split('bool Sl_Inputs::reportResource(',1)[1]
    legacy = (fg / 'Streamline_Inputs_Sl1_Dx12.cpp').read_text().split('bool Sl1_Inputs_Dx12::reportCachedResource(',1)[1]
    providers = root / 'OptiScaler/framegen/dlssg'
    vk = (providers / 'DLSSG_Vk.cpp').read_text().split('bool DLSSG_Vk::TagResources(',1)[1]
    dx = (providers / 'DLSSG_Dx12.cpp').read_text().split('bool DLSSG_Dx12::SetResource(',1)[1]

    # Each piece below is the production declaration or the final source fields handed to the SDK.
    extent_end = '    // GetDesc is external' if '    // GetDesc is external' in modern else '    if (type == FG_ResourceType::Velocity)'
    modern_begin = between(modern, '    uint64_t width =', extent_end)
    modern_vk = between(modern, '        res.imageWidth =', '        res.cmdBuffer =')
    modern_dx = between(modern, '        res.width = width;', '        res.state =')
    legacy_dx = between(legacy, '    res.width =', '    res.state =')
    vk_tag = between(vk,'        sl::Extent extent','        extent.height = resource->height;') + '        extent.height = resource->height;'
    dx_tag = between(dx,'        resourceTag.extent.left','        int indexDiff')
    source = """
    #include <algorithm>
    #include <cstdint>
    #include <cstdio>
    #include "external/streamline/sl_core_types.h"
    #undef SL_ENUM_OPERATORS_64
    #undef SL_ENUM_OPERATORS_32
    #include "external/streamline1/sl1_consts.h"
    #include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"

    struct Stored{uint64_t width=0;uint32_t height=0,left=0,top=0,imageWidth=0,imageHeight=0;};
    struct Desc{uint64_t Width;uint32_t Height;};
    bool modern(const sl::ResourceTag& tag,bool isVulkan,Desc desc,Stored& res){
        MODERN_BEGIN
        if(isVulkan){ MODERN_VK } else{ MODERN_DX }
        return true;
    }
    struct Cached{bool hasExtent;sl1::Extent extent;};
    bool legacy(Cached tag,Desc desc,Stored& res){
        LEGACY_DX
        return true;
    }
    sl::Extent send(Stored& input,bool isVulkan){
        auto* resource=&input;auto* fResource=&input;
        if(isVulkan){VULKAN_TAG return extent;}
        sl::ResourceTag resourceTag{};
        DX_TAG
        return resourceTag.extent;
    }
    """

    source += main_code
    for key, code in [('MODERN_BEGIN',modern_begin),('MODERN_DX',modern_dx),('MODERN_VK',modern_vk),
                      ('LEGACY_DX',legacy_dx),('VULKAN_TAG',vk_tag),('DX_TAG',dx_tag)]:
        source = source.replace(key, code)
    cpp = tmp / "tags.cpp"
    binary = cpp.with_suffix("")
    cpp.write_text(source)
    subprocess.run(["g++", "-std=c++20", "-O2", "-I", str(root), str(cpp), "-o", str(binary)], check=True)
    return binary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        binary = compile_emitter(args.repo.resolve(), Path(tmp), r"""
int main(){
    int cases=0, shifted=0, errors=0, unshiftedErrors=0, invalid=0, invalidAccepted=0;
    unsigned maxWrongX=0,maxWrongY=0;
    for(int route:{0,1,2}){
        const bool isVulkan=route==2;
        for(unsigned layout=0;layout<8;++layout){
            const unsigned w=384,h=216;
            const unsigned left=layout==1?24:layout==2?w-1:layout==3?373:layout==4?w:layout==5?UINT32_MAX:0;
            const unsigned top=layout==1?19:layout==2?h-1:layout==3?212:layout==4?h:0;
            const bool explicitRect=layout!=7;
            const unsigned rw=layout==2?1:layout==3?11:layout==6?128:explicitRect?96:0;
            const unsigned rh=layout==2?1:layout==3?4:layout==6?80:explicitRect?64:0;
            Stored stored; bool accepted;
            if(route==0){
                Cached tag{explicitRect,{top,left,rw,rh}};
                accepted=legacy(tag,{w,h},stored);
            }else{
                sl::Resource native{};native.width=w;native.height=h;
                sl::Extent extent{top,left,rw,rh};
                sl::ResourceTag tag{&native,sl::kBufferTypeDepth,sl::eValidUntilPresent,explicitRect?&extent:nullptr};
                accepted=modern(tag,isVulkan,{w,h},stored);
            }
            if(layout==4||layout==5){++invalid;invalidAccepted+=accepted;continue;}
            const sl::Extent expected{top,left,explicitRect?rw:w,explicitRect?rh:h};
            const auto result=send(stored,isVulkan);
            const bool wrong=!accepted||result!=expected;
            if(left||top){++shifted;errors+=wrong;}
            else{unshiftedErrors+=wrong;}
            ++cases;
            if (wrong) {
                maxWrongX=std::max(maxWrongX,expected.left-result.left);
                maxWrongY=std::max(maxWrongY,expected.top-result.top);
            }
        }
    }
    std::printf("valid=%d shifted=%d wrong_shifted=%d wrong_origin_or_unspecified=%d "
                "max_sample_origin_error_px=%ux%u invalid_accepted=%d/%d\n",
                cases,shifted,errors,unshiftedErrors,maxWrongX,maxWrongY,invalidAccepted,invalid);
    return errors||unshiftedErrors||invalidAccepted;
}
""")
        return subprocess.run([binary]).returncode


if __name__ == "__main__":
    raise SystemExit(main())
