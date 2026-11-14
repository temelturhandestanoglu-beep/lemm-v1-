"""Build the old and new ANR camera paths into a small 1080p D3D projection oracle."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('old', type=Path)
p.add_argument('new', type=Path)
p.add_argument('--windows', action='store_true')
a = p.parse_args()
old, new = a.old.resolve(), a.new.resolve()
path = 'OptiScaler/inputs/FG/Streamline_Inputs.cpp'
output = (new/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text(encoding='utf-8')
begin = output.index('    float cameraNear =', output.index('bool DLSSG_Common::SetConstants'))
part = output[begin:output.index('    if (_cameraPosition',begin)]
begin = output.index('    {\n        XMMATRIX cameraViewToClip',begin)
part += output[begin:output.index('    constData.cameraAspectRatio',begin)]
prefix = r"""
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
namespace sl {
enum EngineType { eUnreal, eCustom };
constexpr int eFalse=0, eTrue=1;
struct V {float x,y,z,w;};
using float4x4=std::array<V,4>;
}
struct {
  float cameraNear,cameraFar,cameraFOV;
  int depthInverted=0,orthographicProjection=0;
  sl::float4x4 cameraViewToClip;
} data;
auto engineType=sl::EngineType::eCustom;
struct {sl::float4x4 cameraViewToClip,clipToCameraView;} constData;
namespace FG_Flags {constexpr int InfiniteDepth=1;}
bool prevInfinite=false, inf=false,rev=false;
bool IsInvertedDepth(){return rev;}
bool IsInfiniteDepth(){return inf;}
float _cameraNear[1], _cameraFar[1], _cameraVFov[1],_cameraAspectRatio[1];
constexpr int fIndex=0;
void route() {
    struct {int flags=0;} fgConstants;
    // Inputs evaluate the same production depth flag and publish the camera values.
    INPUT_FLAG
    inf=(fgConstants.flags&FG_Flags::InfiniteDepth)!=0;
    INPUT_CAM
    _cameraNear[0]=data.cameraNear;
    _cameraFar[0]=data.cameraFar;
    _cameraVFov[0]=data.cameraFOV;
}
bool project(){
    OUTPUT_CAM
    return true;
}
"""
driver = r"""
int main(int argc,char** argv){
 if(argc!=3) return 2;
 const int sign=std::atoi(argv[1]); rev=std::atoi(argv[2])!=0;
 const double n=.125, finiteFar=50., width=1920., aspect=16./9., focalY=1.5;
 _cameraAspectRatio[0]=float(aspect);
 // FF, FI, II, IF sequences; replay the entire stream once for each policy.
 const std::array<bool,9> modes={false,false,true,true,false,false,true,true,false};
 int counts[4][3]{}, samples=0; // total, invalid and outside one pixel
 for(size_t j=0;j<modes.size();++j){
   const bool infinite=modes[j];
   const double lo=rev?1.:0., hi=1.-lo;
   const double A=infinite?hi:(hi*finiteFar-lo*n)/(finiteFar-n);
   const double B=(lo-A)*n;
   data.cameraViewToClip={}; data.cameraViewToClip[0].x=float(focalY/aspect);
   data.cameraViewToClip[1].y=float(focalY);
   data.cameraViewToClip[2].z=float(A*sign);data.cameraViewToClip[2].w=float(sign);
   data.cameraViewToClip[3].z=float(B);
   data.depthInverted=rev;data.cameraNear=float(n); data.cameraFar=infinite?0.f:float(finiteFar);
   data.cameraFOV=float(2*std::atan(1./focalY));
   route(); constData={};bool ok=project();
   if(!j)continue;
   int group=int(modes[j-1])*2+int(infinite);
   for(double distance:{.5,1.,2.,5.,10.,25.,40.}){
     // The game's source depth for this world point, and the known pixel
     // shift under 0.25 world units of horizontal camera translation.
     const double depth=A+B/distance;
     const double expected=width*.5*(focalY/aspect)*.25/distance;
     // Unproject the game's depth using the actual ANR-bound inverse. Move
     // the reconstructed point sideways in camera space, then reproject it.
     const auto& inv=constData.clipToCameraView;
     const auto& fwd=constData.cameraViewToClip;
     const double eyeZ=depth*inv[2].z+inv[3].z, eyeW=depth*inv[2].w+inv[3].w;
     const double clipW=eyeZ*fwd[2].w+eyeW*fwd[3].w;
     const double delta=width*.5*(.25*eyeW*fwd[0].x)/clipW;
     auto finite=[](double x){return (std::bit_cast<uint64_t>(x)&0x7ff0000000000000ull)!=0x7ff0000000000000ull;};
     const bool valid=ok && finite(delta) && clipW!=0 && eyeW>0;
     ++counts[group][0];++samples;
     if(!valid)++counts[group][1];
     else if(std::abs(delta-expected)>1.)++counts[group][2];
   }
 }
 for(int g=0;g<4;g++)
   std::printf("%d %d %d %d\n",g,counts[g][0],counts[g][1],counts[g][2]);
 return samples==56?0:3;
}
"""
def chunks(source, old_policy):
    flag_start = source.index('\n',source.index('fgConstants.flags |= FG_Flags::Async;'))
    flags = source[flag_start:source.index('if (config->FGXeFGDepthInverted', flag_start)]
    cam_start = source.index('auto loadCameraMatrix' if old_policy else 'if (infiniteDepth)',source.index('fgOutput->Activate();',flag_start))
    cam = source[cam_start:source.index('fgOutput->SetCameraValues',cam_start)]
    if old_policy:
        flags = flags.replace('infiniteDepth','prevInfinite')
        cam = cam.replace('infiniteDepth','prevInfinite')
    return prefix.replace('INPUT_FLAG',flags).replace('INPUT_CAM',cam).replace('OUTPUT_CAM',part)
windows_math='#include <DirectXMath.h>\nusing namespace DirectX;\n'
if not a.windows:
    test = (new/'tests/test_fg_projection158.py').read_text(encoding='utf-8')
    shim = test[test.index('bool XMScalarNearEqual'):test.index('#define LOG_WARN')]
    shim = '#include <array>\n#include <cmath>\nusing XMMATRIX=std::array<float,16>;using XMFLOAT4X4=XMMATRIX;\n'+shim
metric = {}
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    for label,root in [('old',old),('new',new)]:
        file=tmp/(label+'.cpp')
        file.write_text(('#include "OptiScaler/inputs/FG/StreamlineProjection.h"\n' if label=='new' else '')+
            (windows_math if a.windows else shim)+chunks((root/path).read_text(encoding='utf-8'),label=='old')+driver,encoding='utf-8')
        exe=tmp/(label+'.exe')
        args=['cl','/nologo','/O2','/EHsc','/DNDEBUG','/std:c++20','/fp:fast','/I'+str(new),'/Fe:'+str(exe),str(file)] if a.windows else ['g++','-O2','-std=c++20','-I',str(new),str(file),'-o',str(exe)]
        subprocess.run(args,cwd=tmp,check=True)
        rows=[[0,0,0] for _ in range(4)]
        for sign in [-1,1]:
            for rev in [0,1]:
                s=subprocess.check_output([str(exe),str(sign),str(rev)],text=True)
                for line in s.splitlines():
                    g,total,invalid,outside=map(int,line.split())
                    for k,v in enumerate([total,invalid,outside]):rows[g][k]+=v
        metric[label]=dict(zip(['finite_to_finite','finite_to_infinite','infinite_to_finite','infinite_to_infinite'],rows))
print('PROJECTION_METRICS',json.dumps(metric,sort_keys=True))
assert sum(v[1]+v[2] for v in metric['old'].values())>0
assert all(v==[56,0,0] for v in metric['new'].values())
