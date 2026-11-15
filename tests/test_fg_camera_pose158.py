"""Exercise the world-space camera that reaches ANR and XeFG across origin crossings and missing data."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument('--native', action='store_true', help='use Windows SDK DirectXMath and MSVC')
args = parser.parse_args()
root = args.repo.resolve()
anr = (root/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text(encoding='utf-8')
anr = anr.split('cameraFar = std::numeric_limits<float>::infinity();', 1)[1].split('}', 1)[1]
anr = anr.split('    constData.jitterOffset.x', 1)[0].split('    {\n        XMMATRIX cameraViewToClip', 1)[0]
xefg = (root/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8')
xefg = xefg.split('xefg_swapchain_frame_constant_data_t constData = {};', 1)[1].split('xefg::Projection projection', 1)[0]

portable = r"""
struct XMFLOAT3 {float x,y,z;};
struct XMVECTOR {float x,y,z,w;};
struct XMMATRIX {XMVECTOR r[4];};
using XMFLOAT4X4=XMMATRIX;
XMVECTOR XMLoadFloat3(const XMFLOAT3* v){return {v->x,v->y,v->z,0};}
XMVECTOR XMVectorSet(float x,float y,float z,float w){return {x,y,z,w};}
XMVECTOR XMVector3Cross(XMVECTOR a,XMVECTOR b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x,0};}
XMVECTOR XMVector3Dot(XMVECTOR a,XMVECTOR b){return {a.x*b.x+a.y*b.y+a.z*b.z,0,0,0};}
float XMVectorGetX(XMVECTOR v){return v.x;}
float XMVectorGetY(XMVECTOR v){return v.y;}
float XMVectorGetZ(XMVECTOR v){return v.z;}
XMMATRIX XMMatrixIdentity(){return {{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};}
void XMStoreFloat4x4(XMFLOAT4X4* dst,XMMATRIX m){*dst=m;}
"""
common = r"""
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#if __has_include("OptiScaler/framegen/CameraPose.h")
#include "OptiScaler/framegen/CameraPose.h"
#endif
#include "external/streamline/sl_core_types.h"
"""
driver = r"""
float _cameraPosition[1][3],_cameraRight[1][3],_cameraUp[1][3],_cameraForward[1][3];
constexpr int fIndex=0;
enum class FGInput {Upscaler,DLSSG};
struct {FGInput activeFgInput=FGInput::DLSSG;} state;
sl::Constants anrCamera(){sl::Constants constData{}; ANR_BODY
return constData;}
bool xeCamera(std::array<float,16>& view){struct {float viewMatrix[16];}constData{}; XE_BODY
std::memcpy(view.data(),constData.viewMatrix,sizeof(view));return true;}

int main(){
    int cases=0, anrFailures=0, xeFailures=0;
    using Triple=std::array<float,3>;
    const auto write=[](float (&to)[1][3],Triple from){std::memcpy(to[0],from.data(),sizeof(to[0]));};
    const auto equal=[](sl::float3 v,Triple t){return v.x==t[0]&&v.y==t[1]&&v.z==t[2];};
    // Alternating poses include a valid rotated camera at the origin, missing SDK
    // components, a parallel basis, and an intact next frame after each bad pose.
    for(bool synthetic:{false,true}) for(int sign:{-1,1}) for(int index=0;index<18;index++){
        const int defect=(index%2==0)?0:(index+1)/2;
        const bool origin=index%4==0;
        Triple pos=origin?Triple{0,0,0}:Triple{2,-3,4};
        Triple right={0,0,float(sign)},up={1,0,0},forward={0,1,0};
        const float missing=std::numeric_limits<float>::max();
        switch(defect){
        case 1:pos[0]=missing;break;
        case 2:right[2]=missing;break;
        case 3:pos[2]=std::numeric_limits<float>::infinity();break;
        case 4:up[0]=std::numeric_limits<float>::quiet_NaN();break;
        case 5:forward=right;break;
        case 6:pos[1]=-missing;break;
        case 7:up={0,0,0};break;
        case 8:right={0,0,0};break;
        case 9:pos={0,0,0};right=up=forward={0,0,0};break;
        }
        write(_cameraPosition,pos);write(_cameraRight,right);write(_cameraUp,up);write(_cameraForward,forward);
        state.activeFgInput=synthetic?FGInput::Upscaler:FGInput::DLSSG;
        const bool valid=defect==0;
        const auto c=anrCamera();
        bool anrOk=valid?(equal(c.cameraPos,pos)&&equal(c.cameraRight,right)&&equal(c.cameraUp,up)&&equal(c.cameraFwd,forward)):
            (equal(c.cameraPos,{0,0,0})&&equal(c.cameraRight,{0,1,0})&&equal(c.cameraUp,{0,0,1})&&equal(c.cameraFwd,{1,0,0}));
        // The pre-existing neutral lens and temporal matrices at the world origin are
        // still required when the game has not supplied a matching temporal pair.
        if (origin || !valid) {
            for (const auto* matrix : {&c.clipToLensClip, &c.clipToPrevClip, &c.prevClipToClip})
                for (unsigned i=0;i<4;++i) {
                    const auto row=(*matrix)[i];
                    anrOk &= row.x==(i==0) && row.y==(i==1) && row.z==(i==2) && row.w==(i==3);
                }
        }
        std::array<float,16> view{};
        const bool sent=xeCamera(view);
        const std::array<float,16> expected={0,1,0,0,0,0,1,0,float(sign),0,0,0,-float(sign)*pos[2],-pos[0],-pos[1],1};
        const std::array<float,16> identity={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
        const bool xeOk=valid?(sent&&view==expected):synthetic?(sent&&view==identity):!sent;
        anrFailures+=!anrOk;xeFailures+=!xeOk;++cases;
    }
    std::printf("pose cases per provider=%d anr_failures=%d xefg_failures=%d\n",cases,anrFailures,xeFailures);
    return anrFailures||xeFailures;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    cpp=tmp/'camera.cpp'
    exe=tmp/'camera.exe'
    cpp.write_text(common+('#include <DirectXMath.h>\nusing namespace DirectX;\n' if args.native else portable)+
                   driver.replace('ANR_BODY',anr).replace('XE_BODY',xefg),encoding='utf-8')
    command=(['cl','/nologo','/std:c++20','/O2','/EHsc','/fp:fast','/I'+str(root),str(cpp),'/Fe:'+str(exe)] if args.native
             else ['g++','-std=c++20','-O2','-ffast-math','-I',str(root),str(cpp),'-o',str(exe)])
    subprocess.run(command,cwd=tmp,check=True)
    raise SystemExit(subprocess.run([str(exe)],cwd=tmp).returncode)
