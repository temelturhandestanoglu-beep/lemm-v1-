"""Run both Streamline camera handoffs, the FFX reader and RH reconstruction without a GPU."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "OptiScaler"
def part(path, start, stop):
    source = (root/path).read_text(encoding='utf-8-sig')
    i = source.index(start)
    return source[i:source.index(stop,i)]

code = r"""
#include <framegen/CameraProjection.h>
#include <cassert>
#include <array>
#include <cstdio>
#include <algorithm>
#include <string_view>
using Matrix = std::array<std::array<float,4>,4>;
using CameraProjection::Frustum;
using CameraProjection::Infinity;
using CameraProjection::Finite;
enum class FGOutput { XeFG, Other };
enum class FG_Flags { InfiniteDepth = 1 };
namespace sl { enum class Boolean { eFalse,eTrue }; }
bool IsTrue(sl::Boolean b) { return b==sl::Boolean::eTrue; }
struct State {
    FGOutput activeFgOutput=FGOutput::Other;
    bool currentFG=true;
    static State& Instance() {static State s;return s;}
};
struct Data {
    Matrix cameraViewToClip{};
    sl::Boolean orthographicProjection=sl::Boolean::eFalse;
    float cameraNear=.01f,cameraFar=75000.f,cameraFOV=90.f,cameraAspectRatio=1.6f;
};
struct Output {
    Frustum sent{};
    void SetCameraValues(float n,float f,float v,float,float){sent={n,f,v};}
};
struct Flags { int flags=0; };
int& operator|=(int& flags, FG_Flags bit){return flags|=int(bit);}
struct Record {Frustum slot; bool infinite;};
"""
for index,path in enumerate(('inputs/FG/Streamline_Inputs.cpp','inputs/FG/Streamline_Inputs_Sl1_Dx12.cpp')):
    flags=part(path,'const bool xeCamera = ','if (config->FGXeFGDepthInverted')
    post=part(path,'fgOutput->SetCameraValues(frustum.', 'fgOutput->SetJitter')
    code += 'Record sl'+str(index+1)+'(const Data& data,bool xe){'+r"""
        auto& state=State::Instance();state.activeFgOutput=xe?FGOutput::XeFG:FGOutput::Other;
        Flags fgConstants{};Output out;auto* fgOutput=&out;
    """+flags+post+'return {out.sent,fgConstants.flags!=0};}\n'
code+=r"""
constexpr int NVSDK_NGX_Result_Success=1;
struct Params {
    Data data;
    bool missing=false;
    int Get(std::string_view,void** out) {
        *out=&data.cameraViewToClip;return missing?0:1;
    }
    int Get(std::string_view,std::uint32_t* out) {*out=IsTrue(data.orthographicProjection);return 1;}
    int Get(std::string_view name,float* out) {
        *out=name=="DLSSG.CameraNear"?data.cameraNear:name=="DLSSG.CameraFar"?data.cameraFar:data.cameraFOV;
        return 1;
    }
};
Record ffx(Params p){
    auto* InParameters=&p;
"""+part('framegen/nvngx/Nvngx_FFX.cpp','uint32_t orthographic = 0;', 'ffxCreateBackendDX12Desc backendDesc')+r"""
    return {{frustum.nearPlane,frustum.DispatchFar(false),frustum.verticalFov},depthPlaneInfinite};
}
struct XM {Matrix r{};};
auto XMVectorSetZ(std::array<float,4> row,float z){row[2]=z;return row;}
bool XMScalarNearEqual(float a,float b,float epsilon){return std::abs(a-b)<=epsilon;}
XM XMMatrixPerspectiveFovRH(float angle,float aspect,float z0,float z1){
    assert(Finite(z0)&&Finite(z1)&&z0!=z1);
    XM x;
    x.r[1][1]=1.f/std::tan(angle/2);x.r[0][0]=x.r[1][1]/aspect;
    x.r[2][2]=z1/(z0-z1);x.r[2][3]=-1;x.r[3][2]=x.r[2][2]*z0;
    return x;
}
Matrix rebuild(float cameraNear,float cameraFar,float vFov,bool reverse){
    XM cameraViewToClip;
    float _cameraAspectRatio[]={1.6f};unsigned fIndex=0;
    auto IsInfiniteDepth=[&](){return !Finite(cameraFar);};
    auto IsInvertedDepth=[&](){return reverse;};
"""+part('framegen/dlssg/DLSSG_Common.cpp','const bool infinite = IsInfiniteDepth()', 'clipToCameraView = XMMatrixInverse')+r"""
    }
    return cameraViewToClip.r;
}
// Construct an independent perspective by mapping the two physical distances
// to their requested depth values, using linear interpolation in reciprocal Z.
Matrix project(double n,double f,bool infinite,bool reverse,float sign,float b) {
    const double a=reverse?1.:0., z=1.-a;
    const double slope=(a-z)/(1./n-(infinite?0.:1./f));
    Matrix m{};m[0][0]=1;m[1][1]=b;
    m[2][0]=.03f;m[2][1]=-.13f;
    m[2][2]=float((a-slope/n)*sign);m[2][3]=sign;m[3][2]=float(slope);
    return m;
}
void close(double actual,double expected,double tol=1.e-5){
    assert(std::abs(actual-expected)<=tol*std::max(1.,std::abs(expected)));
}
int main(){
    unsigned checks=0;
    for(float n:{.125f,1.f,4.f})for(float sign:{1.f,-1.f})for(float b:{2.f,-2.f})
    for(bool reverse:{false,true})for(bool infinite:{true,false,true,false}){
        Data d;
        const float f=n*1024.f;
        d.cameraViewToClip=project(n,f,infinite,reverse,sign,b);
        for(auto reader:{sl1,sl2})for(bool xe:{false,true}){
            const auto r=reader(d,xe);
            close(r.slot.nearPlane,n);close(r.slot.verticalFov,2.*std::atan(.5));
            assert(r.infinite==(infinite&&!xe) && r.slot.Infinite()==(infinite&&xe));
            if(!(infinite&&xe))close(r.slot.farPlane,infinite?n+1.f:f,.0001);
            ++checks;
        }
        auto p=ffx({d});
        assert(p.infinite==infinite);close(p.slot.nearPlane,n);
        close(p.slot.farPlane,infinite?n+1.f:f,.0001);
        const Matrix rh=rebuild(n,infinite?Infinity:f,p.slot.verticalFov,reverse);
        for(auto& row:rh) for(float v:row) assert(Finite(v));
        const auto depth=[&](double z){return (-z*rh[2][2]+rh[3][2])/(-z*rh[2][3]);};
        close(depth(n),reverse?1.:0.);close(depth(infinite?1.e15:f),reverse?0.:1.);
        checks+=2;
    }
    const float nan=std::bit_cast<float>(0x7fc00000u);
    for(int invalid=0;invalid<10;++invalid){
        Data d;auto& m=d.cameraViewToClip;
        m=project(2.,60.,false,true,1,1);
        switch(invalid){
        case 0:m={};break;
        case 1:m={};for(int i=0;i<4;++i)m[i][i]=1;break;
        case 2:m[2][3]=0;break;
        case 3:m[3][2]=0;break;
        case 4:m[0][0]=nan;break;
        case 5:m[2][2]=Infinity;break;
        case 6:m[1][1]=0;break;
        case 7:m[3][2]=-m[3][2];break;
        case 8:m[0][2]=.2f;break;
        case 9:d.orthographicProjection=sl::Boolean::eTrue;break;
        }
        d.cameraNear=100;d.cameraFar=.5f;
        for(auto v:{sl1(d,false),sl2(d,false),ffx({d})}){
            close(v.slot.nearPlane,.5);close(v.slot.farPlane,100);close(v.slot.verticalFov,std::numbers::pi/2);
            assert(!v.infinite);++checks;
        }
        // Failure cannot latch off the next valid projection.
        Data valid;valid.cameraViewToClip=project(2,60,false,true,1,1);
        close(sl1(valid,true).slot.nearPlane,2);close(sl2(valid,false).slot.nearPlane,2);
        valid.cameraNear=.2f;valid.cameraFar=45;
        close(ffx({valid,true}).slot.nearPlane,.2);
    }
    for(float f:{0.f,Infinity,nan,std::numeric_limits<float>::max(),1.e8f}){
        auto v=CameraProjection::Resolve(nullptr,false,.1f,f,nan);
        assert(v.Infinite()&&v.DispatchFar(false)>.1f&&Finite(v.DispatchFar(false)));
        close(v.verticalFov,std::numbers::pi/2);++checks;
    }
    assert(checks==611);
    std::printf("PASS camera222 %u projection and fallback checks\n",checks);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'camera'
    for mode in ('-O2','-O3 -ffast-math'):
        subprocess.run([os.getenv('CXX','g++'),'-std=c++20',*mode.split(),'-Wall','-Wextra','-Werror',
                        '-I',root,'-x','c++','-','-o',exe],input=code,text=True,check=True)
        subprocess.run([exe],check=True,timeout=30)
