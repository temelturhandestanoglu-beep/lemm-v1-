"""Exercise actual upscaler camera -> XeFG projection code, without a GPU.

Regression: GetCameraValues uses FSR's swapped near/far convention for
reversed depth, while XeFG's canonical projection validator requires n < f.
Removing the boundary conversion must fail the first reversed-depth case.
"""
from pathlib import Path
import os, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]

def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

camera = function((ROOT/'OptiScaler/inputs/FG/Upscaler_Inputs.cpp').read_text(),
                  'UpscalerInputs::CameraValues UpscalerInputs::GetCameraValues(')
setter = function((ROOT/'OptiScaler/framegen/IFGFeature.cpp').read_text(),
                  'void IFGFeature::SetCameraValues(')
dispatch = (ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
start = dispatch.index('    xefg::Projection projection {};')
end = dispatch.index('    constData.jitterOffsetX', start)
projection = dispatch[start:end]
code = r'''
#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cassert>
#include <cstring>
#include <map>
#include <optional>
#include <iostream>
#include <atomic>
#define LOG_WARN(...) ((void)0)
template<class T> struct Setting {
 T fallback; std::optional<T> value_;
 T value_or_default()const{return value_.value_or(fallback);}
 bool has_value()const{return value_.has_value();} T value()const{return value_.value();}
};
struct Config {
 Setting<bool> FsrUseFsrInputValues{true,{}};
 Setting<float> FsrCameraNear{.1f,{}},FsrCameraFar{100000.f,{}},FsrVerticalFov{60.f,{}},FsrHorizontalFov{0.f,{}};
 static Config* Instance(){static Config c;return &c;}
};
enum class FGInput {Upscaler,DLSSG,FSRFG};
struct State {FGInput activeFgInput=FGInput::Upscaler;float lastFsrCameraNear=0,lastFsrCameraFar=0;
 static State& Instance(){static State s;return s;}};
namespace OptiKeys {enum{FSR_NearPlane,FSR_FarPlane,FSR_CameraFovVertical,FSR_ViewSpaceToMetersFactor};}
constexpr int NVSDK_NGX_Result_Success=0;
struct NVSDK_NGX_Parameter {std::map<int,float> values;
 int Get(int key,float* out)const{auto i=values.find(key);if(i==values.end())return 1;*out=i->second;return 0;}};
struct IFeature {bool inverted=true;bool DepthInverted(){return inverted;}
 float TargetWidth(){return 3840;}float TargetHeight(){return 2160;}};
float GetRadiansFromDeg(float d){return d*3.14159265358979323846f/180.f;}
float GetVerticalFovFromHorizontal(float f,float w,float h){return 2.f*std::atan(std::tan(f/2.f)*h/w);}
namespace UpscalerInputs {struct CameraValues{float cameraNear=0,cameraFar=0,cameraVFov=0,meterFactor=0;};
 CameraValues GetCameraValues(const NVSDK_NGX_Parameter&,IFeature*);}
struct IFGFeature {
 float _cameraNear[1]{},_cameraFar[1]{},_cameraVFov[1]{},_cameraAspectRatio[1]{},_meterFactor[1]{};
 xefg::SlotAdmission _admissionSlots[1]{};
 int GetIndex(){return 0;}
 void SetCameraValues(float,float,float,float,float,int);
 bool Project(xefg::Projection& output){auto& state=State::Instance();(void)state;const int fIndex=0;
 struct {float projectionMatrix[16];}constData{};
 PROJECTION
 std::memcpy(output.data(),constData.projectionMatrix,sizeof(constData.projectionMatrix));return true;
 }
};
CAMERA
SETTER
void require(bool value,const char* name){if(!value){std::cerr<<"FAIL "<<name<<'\n';std::exit(1);}}
void mapping(const xefg::Projection& p,double n,double f,bool reversed){
 auto z=[&](double d){return (d*p[10]+p[14])/d;};
 require(std::abs(z(n)-(reversed?1:0))<1e-5,"near depth endpoint");
 require(std::abs(z(f)-(reversed?0:1))<1e-5,"far depth endpoint");
 require(reversed?z(1)>z(10):z(1)<z(10),"depth direction");
}
int main(){
 unsigned cases=0;
 // Missing FSR keys is the NGX/DLSS path seen in the supplied PBZ log.
 for(bool reversed:{true,false}){
  IFeature feature{reversed};NVSDK_NGX_Parameter parameters;
  auto values=UpscalerInputs::GetCameraValues(parameters,&feature);
  IFGFeature fg;fg.SetCameraValues(values.cameraNear,values.cameraFar,values.cameraVFov,16.f/9,values.meterFactor,-1);
  fg._admissionSlots[0].reversed=reversed;xefg::Projection p{};
  require(fg.Project(p),reversed?"NGX reversed-depth reaches XeFG projection":"NGX forward-depth reaches XeFG projection");
  mapping(p,.1,100000,reversed);++cases;
  // An explicit depth-direction override changes the matrix direction, not physical distances.
  fg._admissionSlots[0].reversed=!reversed;require(fg.Project(p),"depth direction override");mapping(p,.1,100000,!reversed);++cases;
 }
 for(bool swapped:{true,false}){
  IFeature feature{true};NVSDK_NGX_Parameter parameters;
  parameters.values={{OptiKeys::FSR_NearPlane,swapped?1000.f:.25f},
                     {OptiKeys::FSR_FarPlane,swapped?.25f:1000.f},{OptiKeys::FSR_CameraFovVertical,1.1f}};
  auto values=UpscalerInputs::GetCameraValues(parameters,&feature);
  IFGFeature fg;fg.SetCameraValues(values.cameraNear,values.cameraFar,values.cameraVFov,16.f/9,values.meterFactor,-1);
  fg._admissionSlots[0].reversed=true;xefg::Projection p{};
  require(fg.Project(p),"FSR input planes");mapping(p,.25,1000,true);++cases;
 }
 for(auto route:{FGInput::DLSSG,FGInput::FSRFG}){
  State::Instance().activeFgInput=route;IFGFeature fg;xefg::Projection p{};
  fg.SetCameraValues(.1f,1000.f,1.1f,16.f/9,1.f,-1);fg._admissionSlots[0].reversed=true;
  require(fg.Project(p),"native canonical reversed planes unchanged");mapping(p,.1,1000,true);++cases;
  // The DLSSG (Streamline) route swaps the recovered planes for reversed depth and
  // FSR3/FfxApi inputs pass the game's swapped pair: the same physical camera.
  fg.SetCameraValues(1000.f,.1f,1.1f,16.f/9,1.f,-1);
  require(fg.Project(p),"native swapped reversed planes accepted (Black Flag Resynced)");mapping(p,.1,1000,true);++cases;
  fg.SetCameraValues(1800.2305f,.099999994f,1.1f,16.f/9,1.f,-1);
  require(fg.Project(p),"logged Black Flag Resynced pair accepted");mapping(p,.099999994,1800.2305,true);++cases;
 }
 State::Instance().activeFgInput=FGInput::Upscaler;
 for(auto pair:{std::pair{0.f,1000.f},std::pair{-1.f,1000.f},std::pair{1.f,1.f},
               std::pair{std::numeric_limits<float>::quiet_NaN(),1000.f},
               std::pair{1000.f,std::numeric_limits<float>::quiet_NaN()},
               std::pair{1000.f,-1.f},std::pair{0.f,0.f}}){
  for(auto route:{FGInput::Upscaler,FGInput::DLSSG}){
   State::Instance().activeFgInput=route;
   IFGFeature fg;xefg::Projection p{};fg.SetCameraValues(pair.first,pair.second,1.1f,16.f/9,1.f,-1);
   require(!fg.Project(p),"invalid projection still rejected");++cases;
  }
 }
 State::Instance().activeFgInput=FGInput::Upscaler;
 // +inf far plane (either order) is an infinite far plane, not a malformed one.
 for(bool reversed:{true,false})for(bool swapped:{false,true}){
  IFGFeature fg;xefg::Projection p{};const float inf=std::numeric_limits<float>::infinity();
  fg.SetCameraValues(swapped?inf:.1f,swapped?.1f:inf,1.1f,16.f/9,1.f,-1);fg._admissionSlots[0].reversed=reversed;
  require(fg.Project(p),"infinite far plane accepted");
  auto z=[&](double d){return (d*p[10]+p[14])/d;};
  require(std::abs(z(.1)-(reversed?1:0))<1e-5,"infinite: near endpoint");
  require(std::abs(z(1e9)-(reversed?0:1))<1e-4,"infinite: far limit");++cases;
 }
 std::cout<<"PASS "<<cases<<" actual camera producer/setter/projection boundary cases\n";
}
'''.replace('PROJECTION',projection).replace('CAMERA',camera).replace('SETTER',setter)
with tempfile.TemporaryDirectory(prefix='lmv-xefg-projection145-') as d:
    p=Path(d);(p/'probe.cpp').write_text(code)
    for name, flags in [('fast',['-O2','-ffast-math']),('sanitizers',['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'])]:
        subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror',*flags,'-I',str(ROOT),str(p/'probe.cpp'),'-o',str(p/name)],check=True)
        subprocess.run([str(p/name)],check=True,timeout=20,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
