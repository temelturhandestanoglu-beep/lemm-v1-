"""Compile actual Nvngx_FFX region setup with test resources; check both DX12 shader paths."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2] / "OptiScaler"
NV = ROOT / "framegen/nvngx"
SHADER = ROOT / "shaders/region_convert"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def shaders(common):
    for suffix in ("", ".filters"):
        project = ET.parse(ROOT / ("OptiScaler.vcxproj" + suffix))
        entries = [e.get("Include") for e in project.iter() if e.tag.endswith("}ClCompile")]
        assert entries.count(r"shaders\region_convert\RegionConvert_Dx12.cpp") == 1
    hlsl = subprocess.check_output(["g++", "-E", "-P", "-x", "c++",
                                    SHADER / "precompile/region_convert.hlsl"], text=True)
    embedded = part(common, "cbuffer Params", ')";')
    compact = lambda src: "".join(re.sub(r"//.*", "", src).split())
    assert compact(embedded) == compact(hlsl)
    code = read(SHADER / "precompile/region_convert_Shader.h")
    dxbc = bytes(int(x, 16) for x in re.findall(r"0x([a-fA-F0-9]{2})", code))
    assert dxbc[:4] == b"DXBC" and int.from_bytes(dxbc[24:28], "little") == len(dxbc)
    assert hashlib.sha256(dxbc).hexdigest() == "6af5612732c3b2c8f9f53d88647c27dacbbf202b96bb40c6b453bcf30cdd1499"
    shader = read(SHADER / "RegionConvert_Dx12.cpp")
    assert "SetupRootSignature(InDevice, 2, 1, 1)" in shader
    assert "auto& constants = _constants[_counter]" in shader
    assert "DeferredRelease::Release(constants)" in shader
    print("PASS Nvngx_FFX project, runtime HLSL and pinned DXBC")


def probe(common):
    src = read(NV / "Nvngx_FFX.cpp")
    header = read(NV / "Nvngx_FFX.h")
    formats = set(re.findall(r"\bFFX_API_SURFACE_FORMAT_[A-Z0-9_]+", src))
    formats.remove("FFX_API_SURFACE_FORMAT_UNKNOWN")
    cpp = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstddef>
#include <string>
#include <unordered_map>
#include <vector>
enum : uint32_t { FFX_API_SURFACE_FORMAT_UNKNOWN,
""" + ",\n".join(sorted(formats)) + "\n};\n" + part(
        common, "enum class RegionConvertMode", "inline static std::string") + part(
        header, "enum class Nvngx_FFX_Input", "struct ffxContext_wrap") + r"""
static_assert(offsetof(RegionConvertParams, mode)==100 && sizeof(RegionConvertParams)==104);
using Input=Nvngx_FFX_Input;
constexpr int NVSDK_NGX_Result_Fail=-1;
struct NVSDK_NGX_Parameter {
    std::unordered_map<std::string,double> values;
    template<typename T> void Get(const std::string& key, T* value) {
        if (values.count(key)) *value=static_cast<T>(values.at(key));
    }
};
struct FfxApiDimensions2D {uint32_t width,height;};
struct FfxApiResource {
    bool resource=false;
    struct { uint32_t width,height,format; } description{};
};
struct Call {Input input; RegionConvertParams params; FfxApiDimensions2D size; uint32_t format;};
std::vector<Call> calls;
bool reject=false;
FfxApiResource ConvertDx12(int,int,Input input,FfxApiResource source,FfxApiResource field,
                           const RegionConvertParams& params,FfxApiDimensions2D size,uint32_t format) {
    assert(source.resource && field.resource==(params.mode!=RegionConvertMode::Copy));
    calls.push_back({input,params,size,format});
    if(reject) return {};
    return {true,{size.width,size.height,format}};
}
template<typename... Args> std::string logText(Args...) { return "discard"; }
""" + part(src, "static int FormatPrecisionGroup", "static FfxApiResource GetResourceDx12") + part(
        src, "struct InputRect", "NVSDK_NGX_Result Nvngx_FFX::D3D12_EvaluateFeature") + r"""
struct Inputs {
    NVSDK_NGX_Parameter p;
    FfxApiResource outputFfx{true,{1920,1080,FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM}};
    FfxApiResource backbuffer=outputFfx, depth{true,{1280,720,0}}, motionVectors=depth, image=outputFfx, distortion{};
    FfxApiResource finalHud{};
    InputRect rect{};
    bool repeated=false, full=false;
    float vx=0,vy=0;
    int run() {
        calls.clear();
        auto* InParameters=&p;
        int InOurHandle=0, InCmdList=0;
        auto getInput=[&](std::string key){return key=="DLSSG.HUDLess" ? image : distortion;};
        std::string problem;
        auto note=[](std::string){};
        auto finish=[&](bool generated){repeated=!generated;};
""" + part(src, "    const InputRect displayRect", "    note(problem);").replace("std::format(", "logText(") + r"""
        vx=velocityScale[0];vy=velocityScale[1];full=displayResVelocity;rect=backbufferRect;finalHud=hudless;
        return 0;
    }
};
int main() {
    Inputs a;
    assert(a.run()==0 && calls.empty() && a.vx==1 && a.vy==1 && !a.full);
    a.motionVectors=a.backbuffer;
    assert(a.run()==0 && calls.empty() && a.full);
    Inputs bars;
    bars.p.values={{"DLSSG.InputBackbufferSubrectBaseY",140},
                   {"DLSSG.InputBackbufferSubrectWidth",1920},{"DLSSG.InputBackbufferSubrectHeight",800}};
    bars.image.description={1920,800,FFX_API_SURFACE_FORMAT_B8G8R8A8_SRGB};
    assert(bars.run()==0 && bars.rect.y==140 && bars.rect.height==800 && calls.size()==1);
    auto c=calls.front();
    assert(c.input==Input::Hudless && c.params.targetOffset[1]==140 && c.params.targetSize[1]==800);
    assert(c.params.sourceOffset[1]==0 && c.size.height==1080 && c.params.encodeSrgb==1);
    assert(c.format==FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM);
    bars.p.values["DLSSG.InputBackbufferSubrectBaseY"]=4294967295u;
    bars.p.values["DLSSG.BackbufferSubrectWidth"]=1920;
    bars.p.values["DLSSG.BackbufferSubrectHeight"]=800;
    bars.p.values["DLSSG.BackbufferSubrectBaseY"]=100;
    assert(bars.run()==0 && bars.rect.y==100 && calls.at(0).params.targetOffset[1]==100);
    bars.p.values["DLSSG.BackbufferSubrectHeight"]=0;
    assert(bars.run()==0 && bars.rect.height==1080 && !bars.finalHud.resource && calls.empty());
    Inputs hdr;
    hdr.backbuffer.description.format=FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT;
    assert(hdr.run()==0 && calls.size()==1 && calls.at(0).format==FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT);
    Inputs crop;
    crop.p.values={{"DLSSG.DepthSubrectBaseX",8},{"DLSSG.DepthSubrectWidth",960},
                   {"DLSSG.DepthSubrectHeight",540},{"DLSSG.MvecScaleX",2},{"DLSSG.MvecScaleY",4}};
    assert(crop.run()==0 && calls.size()==2 && calls[0].params.sourceOffset[0]==8);
    assert(calls[1].size.width==960 && calls[1].size.height==540 && crop.vx==1.5f && crop.vy==3.f);
    Inputs lens;
    lens.distortion={true,{640,360,0}};
    lens.p.values={{"DLSSG.BidirectionalDistortionFieldLowPrecision.IsLowPrecision",1},
                   {"DLSSG.BidirectionalDistortionFieldLowPrecision.Scale",2},
                   {"DLSSG.BidirectionalDistortionFieldLowPrecision.Bias",-0.5},
                   {"DLSSG.MvecScaleX",1280},{"DLSSG.MvecScaleY",360}};
    assert(lens.run()==0 && calls.size()==2 && lens.vx==1 && lens.vy==1);
    const auto d=calls.at(0), v=calls.at(1);
    assert(d.input==Input::Depth && d.params.mode==RegionConvertMode::Distort);
    assert(v.input==Input::Velocity && v.params.mode==RegionConvertMode::DistortVelocity);
    assert(d.params.fieldSize[0]==640 && d.params.fieldScale[1]==1 && v.params.fieldBias[1]==-0.25f);
    assert(v.params.scale[0]==1 && v.params.scale[1]==.5f && !lens.full);
    reject=true;
    assert(lens.run()==NVSDK_NGX_Result_Fail && lens.repeated);
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "ffx_region"
        subprocess.run(["g++", "-std=c++20", "-O2", "-x", "c++", "-", "-o", binary],
                       input=cpp, check=True, text=True)
        subprocess.run([binary], check=True)
    assert "dispatchDesc.generationRect = configureDesc.generationRect;" in src
    assert "dispatchPrepareDesc.motionVectorScale = { velocityScale[0], velocityScale[1] };" in src
    assert "dispatchPrepareDesc.motionVectors = motionVectors;" in src
    assert "dispatchPrepareDesc.depth = depth;" in src
    assert "configureDesc.HUDLessColor = hudless;" in src
    print("PASS Nvngx_FFX fast path, offsets, overflow, black bars, HDR/sRGB, motion scale and distortion")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 1:
        raise SystemExit("python3 -B ffx_region222.py")
    contents = read(SHADER / "RegionConvert_Common.h")
    shaders(contents)
    probe(contents)
