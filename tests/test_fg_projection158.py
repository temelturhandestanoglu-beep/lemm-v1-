"""Run the production DLSSG projection block with a portable row-vector math shim."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
args = parser.parse_args()
source = (args.repo / 'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
body = source[source.index('float cameraNear =', source.index('bool DLSSG_Common::SetConstants')):source.index('    const bool hasPose =', source.index('bool DLSSG_Common::SetConstants'))]
start = source.index('    {\n        XMMATRIX cameraViewToClip', source.index('bool DLSSG_Common::SetConstants'))
body += source[start:source.index('    constData.cameraAspectRatio', start)]
fixture = r'''
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
using XMMATRIX=std::array<float,16>;
using XMFLOAT4X4=XMMATRIX;
namespace sl { using float4x4=XMMATRIX; }
struct {XMMATRIX cameraViewToClip,clipToCameraView;} constData;
bool rev,inf;
bool IsInvertedDepth(){return rev;}
bool IsInfiniteDepth(){return inf;}
bool XMScalarNearEqual(float a,float b,float e){return std::abs(a-b)<=e;}
XMMATRIX XMMatrixSet(float a,float b,float c,float d,float e,float f,float g,float h,float i,float j,float k,float l,float m,float n,float o,float p){return {a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p};}
XMMATRIX XMMatrixPerspectiveFovRH(float fov,float aspect,float n,float f){
 float y=1/std::tan(fov/2);return {y/aspect,0,0,0,0,y,0,0,0,0,f/(n-f),-1,0,0,n*(f/(n-f)),0};
}
XMMATRIX XMMatrixInverse(void*,XMMATRIX m){return {1/m[0],0,0,0,0,1/m[5],0,0,0,0,0,1/m[14],0,0,-1,m[10]/m[14]};}
void XMStoreFloat4x4(XMFLOAT4X4* out,XMMATRIX a){*out=a;}
#define LOG_WARN(...) ((void)0)
float _cameraNear[1],_cameraFar[1],_cameraVFov[1],_cameraAspectRatio[1];int fIndex=0;
bool build(){
'''
driver = r'''
return true;
}
int main(){
 int total=0, bad=0, finiteBad=0;
 for(bool inverted:{false,true})for(float n:{0.01f,0.1f,1.f,10.f})
 for(float aspect:{1.f,16.f/9,21.f/9})for(float fov:{0.5f,1.f,2.f})
 for(int convention=0;convention<5;convention++){
  rev=inverted;inf=convention!=0;
  float f=convention==1?0:convention==2?INFINITY:convention==3?n+1.f:1000.f;
  _cameraNear[0]=rev?f:n;_cameraFar[0]=rev?n:f;
  _cameraVFov[0]=fov;_cameraAspectRatio[0]=aspect;
  bool ok=build();
  auto m=constData.cameraViewToClip, inv=constData.clipToCameraView;
  for(int i=0;i<4;i++)for(int j=0;j<4;j++){
    double prod=0;for(int k=0;k<4;k++)prod+=double(m[i*4+k])*inv[k*4+j];
    ok &= std::abs(prod-(i==j))<2e-5;
  }
  for(double d:{double(n),2.*n,10.*n,1000.}){
    double depth=(-d*m[10]+m[14])/(-d*m[11]+m[15]);
    double expected=inf?1.-n/d:f/(f-n)*(1.-n/d);
    ok &= std::abs(depth-(rev?1.-expected:expected))<2e-5;
  }
  ok &= std::abs(m[0]*aspect-1/std::tan(fov/2))<2e-5;
  if(!ok){++bad;if(!inf)++finiteBad;} ++total;
 }
 std::printf("projection_cases=%d failed=%d finite_failures=%d\n",total,bad,finiteBad);
 return bad!=0;
}
'''
with tempfile.TemporaryDirectory() as folder:
    path=Path(folder)/'projection.cpp'
    path.write_text(fixture+body+driver)
    exe=path.with_suffix('')
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Werror',str(path),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
