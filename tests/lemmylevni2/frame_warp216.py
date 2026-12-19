"""Camera-local calibration, simulated marker lifetime and rejection using the production code."""
from pathlib import Path
import tempfile
import subprocess

root = Path(__file__).resolve().parents[2]
shader = root / 'OptiScaler/shaders/reproject'
source = (shader / 'mouseInputs/InputCollection.cpp').read_text()
read = source[source.index('FrameWarp216::Input InputCollection::readWarpInput'):source.index('InputDelta InputCollection::readDeltaSinceSim')]
cpp = r"""
#include "FrameWarp216.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <shared_mutex>
#include <random>
struct I2 { int32_t x, y; };
struct V4 { float x, y, z, w; };
struct InputCollection {
  std::shared_mutex mutex;
  uint64_t simIds[8]{};
  struct Marker { uint64_t startTimestampNs; } simToPresentDeltas[8]{};
  uint32_t cumulativeX=0, cumulativeY=0;
  I2 simStartCumulative[8]{};
  FrameWarp216::Input readWarpInput(uint64_t frameId);
};
@READ@
struct Camera {
    uint64_t frameId = 20;
    bool hasPrevCamera=true, reset=false, fakeFrame=false, hasMotionVectors=true, lateLatch=true;
    float mvScaleX=1, mvScaleY=-1;
    uint32_t mvWidth=1920, mvHeight=1080, screenWidth=3840, screenHeight=2160;
    float cameraVFov=1, cameraAspectRatio=16.f/9;
    float cameraPosition[3]{},cameraPrevPosition[3]{},cameraRight[3]{},cameraUp[3]{},cameraForward[3]{};
    float cameraPrevRight[3]{},cameraPrevUp[3]{},cameraPrevForward[3]{};
};
struct Params {
    V4 Calibration;
    float PixelAngle, YawSign, PitchSign;
    uint32_t LateLatch;
    I2 MouseDelta, SimStartMouse;
};
int main() {
    InputCollection ring;
    assert(!ring.readWarpInput(1).timestamp);
    ring.simIds[5]=13; ring.simIds[6]=14;
    ring.simToPresentDeltas[5]={10}; ring.simToPresentDeltas[6]={20};
    ring.simStartCumulative[5]={INT32_MAX-1,INT32_MIN};
    ring.simStartCumulative[6]={INT32_MIN+2,INT32_MAX-2};
    ring.cumulativeX=INT32_MAX; ring.cumulativeY=uint32_t(INT32_MIN);
    auto snap=ring.readWarpInput(14);
    assert(snap.timestamp==20 && snap.dx==4 && snap.dy==-3 && snap.x==-3 && snap.y==3);
    assert(!ring.readWarpInput(6).timestamp && !ring.readWarpInput(22).timestamp);
    ring.simIds[5]+=8;
    assert(!ring.readWarpInput(14).timestamp);

    std::mt19937 gen(216);
    int samples=0, rejects=0;
    for (int permutation=0; permutation<6; ++permutation) {
        int i=permutation%3,j=(i+1)%3,k=(i+2)%3;
        if(permutation>=3) std::swap(j,k);
        for (int h : {-1,1}) for (int v : {-1,1}) for (int vertical : {0,1,2}) {
            Camera d;
            const float unit=2*std::atan(std::tan(d.cameraVFov/2)/d.screenHeight);
            FrameWarp216::Input m {1,-1,5,6,7,8,1000000000};
            FrameWarp216::Tracker t;
            Params p{};
            d.cameraPrevRight[i]=d.cameraPrevUp[j]=d.cameraPrevForward[k]=1;
            for (int sample=0;sample<3000;++sample) {
                ++d.frameId;
                m.timestamp+=16000000;
                m.dx=vertical==1 ? 0 : (gen()%2?-1:1)*int(1+gen()%80);
                m.dy=vertical==0 ? 0 : (gen()%2?-1:1)*int(1+gen()%80);
                const double a=unit*m.dx*1.25*h,b=unit*m.dy*.8*v, r=std::hypot(a,b), c=std::cos(r), s=std::sin(r)/r;
                d.cameraRight[i]=float(1-a*a*(1-c)/(r*r)); d.cameraRight[j]=float(-a*b*(1-c)/(r*r)); d.cameraRight[k]=float(-a*s);
                d.cameraUp[i]=d.cameraRight[j]; d.cameraUp[j]=float(1-b*b*(1-c)/(r*r)); d.cameraUp[k]=float(-b*s);
                d.cameraForward[i]=float(a*s); d.cameraForward[j]=float(b*s); d.cameraForward[k]=float(c);
                bool ok=t.Prepare(d,m,m.timestamp+10000,0,p);
                assert(ok==(sample>0));
                if (sample<20) assert(!p.Calibration.x && !p.Calibration.w);
                else {
                    assert(std::abs(p.Calibration.x - (vertical==1?0:1.25*h))<1e-5);
                    assert(std::abs(p.Calibration.w - (vertical==0?0:.8*v))<1e-5);
                    assert(p.Calibration.y==0 && p.Calibration.z==0);
                    assert(p.LateLatch && p.MouseDelta.y==6 && p.SimStartMouse.x==7);
                    assert(p.YawSign>0 && p.YawSign<=.04f && p.PitchSign>0 && p.PitchSign<=.04f);
                }
                ++samples;
            }
            ++d.frameId; m.timestamp+=16000000;
            for(int n=0;n<23;++n) {
                auto trial=t; auto f=d; auto mouse=m; unsigned flip=0; auto now=m.timestamp;
                switch(n) {
                case 0: f.fakeFrame=true; break;
                case 1: f.hasPrevCamera=false; break;
                case 2: f.reset=true; break;
                case 3: ++f.frameId; break;
                case 4: --f.frameId; break;
                case 5: f.screenWidth=0; break;
                case 6: f.screenHeight=1440; break;
                case 7: f.cameraVFov*=.5f; break;
                case 8: f.cameraAspectRatio=0; break;
                case 9: f.cameraVFov=std::numeric_limits<float>::infinity(); break;
                case 10: f.cameraPosition[1]=std::numeric_limits<float>::quiet_NaN(); break;
                case 11: f.cameraPrevRight[i]=0; break;
                case 12: f.cameraForward[k]=-1; break;
                case 13: f.cameraUp[i]=1; break;
                case 14: f.mvWidth=0; break;
                case 15: f.hasMotionVectors=false; break;
                case 16: f.mvScaleY=0; break;
                case 17: mouse.timestamp=0; break;
                case 18: mouse.dx=INT32_MIN; break;
                case 19: mouse.dy=INT32_MAX; break;
                case 20: now+=80000001; break;
                case 21: --now; break;
                case 22: flip=1; break;
                }
                assert(!trial.Prepare(f,mouse,now,flip,p));
                assert(!trial.horizontal.count && !trial.vertical.count);
                ++rejects;
            }
        }
    }
    FrameWarp216::Axis unrelated;
    for (unsigned i=0;i<10000;++i)
        assert(!unrelated.Update(.01f,i%2?.01f:-.01f));
    std::printf("PASS FrameWarp216 %d camera samples, %d discontinuities, uncorrelated input, stale and wrapped ring\n",samples,rejects);
}
""".replace('@READ@', read)
with tempfile.TemporaryDirectory() as temp:
    out = Path(temp)/'check'
    for opt in ['-fno-fast-math','-ffast-math']:
        subprocess.run(['g++','-std=c++20','-no-pie','-O2',opt,'-Wall','-Wextra','-Werror','-pthread',
                        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',shader,'-x','c++','-','-o',out],
                       input=cpp,text=True,check=True)
        subprocess.run([out],check=True)
