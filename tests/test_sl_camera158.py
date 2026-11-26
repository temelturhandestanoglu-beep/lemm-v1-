"""Replay non-Unreal Streamline input through the XeFG camera and present boundary."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
runtime = (root / 'tests/xefg_streamline_input_140_runtime.h').read_text()
source = (root / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
body = source[source.index('struct Sl_Inputs::ModernState'):]
runtime = runtime.replace('return !reversed&&!jittered&&!highRes;', 'return !jittered&&!highRes;')
runtime = runtime.replace('void EvaluateStateUnderLock(void*,FG_Constants&){}',
    'bool initInfinite=false; void EvaluateStateUnderLock(void*,FG_Constants& c){initInfinite=(c.flags & FG_Flags::InfiniteDepth)!=0;}')
runtime = runtime.replace('void SetCameraValues(float,float,float,float,float,int i){constantsIndex=i;}',
    'float nearPlane=0,farPlane=0; void SetCameraValues(float n,float f,float,float,float,int i){nearPlane=n;farPlane=f;constantsIndex=i;}')
driver = r"""
int main() {
    XeFG_Dx12 fg;
    Swap chain;
    ID3D12Resource depth, motion;
    Sl_Inputs in;
    in.engineType=sl::EngineType::eCustom;
    State::Instance().currentFG=&fg;
    State::Instance().currentFGSwapchain=&chain;
    in.selectModernViewport(0,true);
    motion.desc.Format=DXGI_FORMAT_R16G16_FLOAT;
    sl::Resource dr{}, mr{};
    dr.native=&depth; mr.native=&motion;
    sl::ResourceTag dt{}, mt{};
    dt.type=sl::kBufferTypeDepth; dt.resource=&dr;
    mt.type=sl::kBufferTypeMotionVectors; mt.resource=&mr;
    dt.lifecycle=mt.lifecycle=sl::eValidUntilPresent;
    unsigned token=0, failures=0;
    for (bool reversed:{false,true}) for(float sign:{-1.f,1.f})
    for(float farPlane:{0.f,500.f,0.f,100.f}) for(bool matrix:{true,false})
    for(bool infScalar:{true,false}) {
        ++token;
        const float n=.125f;
        const bool infinite=farPlane==0;
        sl::Constants c{};
        c.depthInverted=reversed?sl::eTrue:sl::eFalse;
        c.motionVectorsJittered=c.motionVectorsDilated=c.orthographicProjection=c.reset=sl::eFalse;
        c.mvecScale={1.f,1.f};c.jitterOffset={0.f,0.f};
        c.cameraAspectRatio=1.5f;c.cameraFOV=1.f;
        c.cameraNear=matrix?2.f:n;
        c.cameraFar=matrix?5.f:infinite && infScalar?std::numeric_limits<float>::infinity():farPlane;
        for(unsigned i=0;i<4;i++)c.cameraViewToClip[i]={0,0,0,0};
        if(matrix){
            const float z0=reversed?1.f:0.f, z1=1.f-z0;
            const float a=infinite?z1:(z1*farPlane-z0*n)/(farPlane-n);
            c.cameraViewToClip[0].x=1.f;
            c.cameraViewToClip[1].y=2.f;
            c.cameraViewToClip[2].z=a*sign;c.cameraViewToClip[2].w=sign;
            c.cameraViewToClip[3].z=(z0-a)*n;
        }
        bool ok=in.modernConstants(c,token,0);
        ok &= in.modernResource(dt,nullptr,token,0) && in.modernResource(mt,nullptr,token,0);
        in.modernMarkPresent(token);
        fg.Mutex.lock(2);
        ok &= in.modernPresent(&fg);
        FinishNativePresent103(in,fg);fg.Mutex.unlockThis(2);
        ok &= fg.initInfinite==infinite && fg.infinite==infinite;
        ok &= std::abs(fg.nearPlane-n)<.0001f;
        ok &= std::abs(fg.farPlane-(infinite?n+1:farPlane)) < (infinite?.001f:farPlane*.001f);
        failures+=!ok;
    }
    std::cout<<"camera frames="<<token<<" failures="<<failures<<std::endl;
    return failures!=0;
}
"""
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/'camera.cpp'
    path.write_text(runtime.replace('#pragma once','',1)+'\n'+body+'\n'+driver)
    exe=path.with_suffix('')
    subprocess.run(['g++','-std=c++20','-O2','-ffast-math','-pthread','-I',str(root/'tests/sl_native103_shims'),'-I',str(root),str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)

# Run the camera portion of the actual SL1 and SL2 legacy path (used by ANR).
# Stub only the state evaluation and the camera sink.
for legacy in (True, False):
    folder=root/'OptiScaler/inputs/FG'
    legacy_source=(folder/('Streamline_Inputs_Sl1_Dx12.cpp' if legacy else 'Streamline_Inputs.cpp')).read_text()
    begin=legacy_source.index('if (config->FGAsync')
    extract=legacy_source[legacy_source.index('\n',legacy_source.index('FG_Flags::Async;',begin)):
                          legacy_source.index('if (config->FGXeFGDepthInverted',begin)]
    begin=legacy_source.index('if (infiniteDepth)',legacy_source.index('fgOutput->Activate();',begin))
    adjust=legacy_source[begin:legacy_source.index('fgOutput->SetCameraValues',begin)]
    unit=r"""
#include <cmath>
#include <cstdio>
#include <limits>
#include "external/streamline/sl_core_types.h"
#undef SL_ENUM_OPERATORS_64
#undef SL_ENUM_OPERATORS_32
#include "external/streamline1/sl1_consts.h"
#include "OptiScaler/inputs/FG/StreamlineProjection.h"
bool IsTrue(sl1::Boolean b){return b==sl1::eTrue;}
namespace FG_Flags{constexpr int InfiniteDepth=1;}
int main(){
    int failures=0, cases=0;
    auto engineType=sl::EngineType::eCustom;
    for(bool reversed:{true,false}) for(bool validMatrix:{false,true})
    for(float farPlane:{100.f,0.f,500.f,0.f}){
        CameraType data{};
        data.orthographicProjection=BoolFalse;
        data.depthInverted=reversed?BoolTrue:BoolFalse;
        for(unsigned i=0;i<4;i++) data.cameraViewToClip[i]={0,0,0,0};
        constexpr float n=.125f;
        data.cameraNear=n;data.cameraFar=validMatrix?17.f:farPlane;
        if(validMatrix){
            float z0=reversed?1.f:0.f,z1=1-z0;
            float a=farPlane?(z1*farPlane-z0*n)/(farPlane-n):z1;
            data.cameraViewToClip[0].x=1;data.cameraViewToClip[1].y=2;
            data.cameraViewToClip[2].z=-a;data.cameraViewToClip[2].w=-1;
            data.cameraViewToClip[3].z=(z0-a)*n;
        }
        struct{int flags=0;}fgConstants;
        /* INPUT */
        bool on=fgConstants.flags&FG_Flags::InfiniteDepth;
        failures+=on!=(farPlane==0) || std::abs(data.cameraNear-n)>.0001f ||
                  std::abs(data.cameraFar-(on?n+1:farPlane))>std::max(.001f,farPlane*.001f);
        ++cases;
    }
    std::printf("legacy camera frames=%d failures=%d\n",cases,failures);
    return failures!=0;
}
"""
    ns='sl1' if legacy else 'sl'
    unit=unit.replace('CameraType',ns+'::Constants').replace('BoolTrue',ns+'::eTrue').replace('BoolFalse',ns+'::eFalse')
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'legacy.cpp'
        path.write_text(unit.replace('/* INPUT */',extract+adjust))
        exe=path.with_suffix('')
        subprocess.run(['g++','-std=c++20','-ffast-math','-O2','-I',str(root/'tests/sl_native103_shims'),'-I',str(root),str(path),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
