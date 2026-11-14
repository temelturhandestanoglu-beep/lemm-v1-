"""Check Streamline temporal matrices across frame tags, ring reuse and invalid game data."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / 'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
assert 'ResolveTemporalCamera' in source, 'SetConstants does not resolve same-frame temporal matrices'
modern = (root / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
assert 'viewport == 0 && frameId != 0 && frameId == _currentFrameId' in modern
assert 'SetTemporalCamera(fgOutput->FrameCount(), data.clipToPrevClip, data.prevClipToClip)' in modern
legacy = (root / 'OptiScaler/inputs/FG/Streamline_Inputs_Sl1_Dx12.cpp').read_text()
setter = legacy[legacy.index('bool Sl1_Inputs_Dx12::setConstants'):legacy.index('bool Sl1_Inputs_Dx12::applyConstants')]
assert 'frameIndex != 0 && id == 0' in setter
assert 'SetTemporalCamera(frameIndex, constants.clipToPrevClip, constants.prevClipToClip)' in setter
assert legacy.count('SetTemporalCamera(') == 1
assert 'ResolveTemporalCamera' in source[source.index('bool DLSSG_Common::SetConstants'):]
assert 'ClearTemporalCamera' in source[source.index('void DLSSG_Common::Deactivate'):source.index('void DLSSG_Common::PauseAfterError')]
driver = r"""
#include "OptiScaler/framegen/dlssg/TemporalCamera.h"
#include <cassert>
#include <cstdio>
#include <limits>
struct Row {float x,y,z,w;};
struct Matrix {Row row[4];};
const Matrix one{{{1,0,0,0},{0,1,0,0},{0,0,1,0},{0,0,0,1}}};
int main(){
    using TemporalCamera::Frame; using TemporalCamera::Save; using TemporalCamera::Resolve;
    Matrix cur=one, prev=one, actual{}, inverse{};
    cur.row[3].x=0.125f;prev.row[3].x=-0.125f;
    Frame slot{};
    const auto verify=[&](uint64_t frame,bool reset,bool active,bool expectGame){
        actual=one;inverse=one;
        actual.row[3].x=42;inverse.row[3].x=17; // Previously prepared fallback must survive a rejected input.
        Resolve(slot,frame,reset,active,actual,inverse);
        assert(actual.row[3].x==(expectGame?.125f:42.f));
        assert(inverse.row[3].x==(expectGame?-.125f:17.f));
        assert(actual.row[0].x==1 && actual.row[1].y==1 && actual.row[2].z==1 && actual.row[3].w==1);
        assert(inverse.row[0].x==1 && inverse.row[1].y==1 && inverse.row[2].z==1 && inverse.row[3].w==1);
    };
    unsigned checks=0;
    for(uint64_t stamp: {uint64_t{0},uint64_t{7},uint64_t{4294967297}}){
        Save(slot,stamp,cur,prev);
        for(bool reset:{false,true})for(bool active:{false,true})for(unsigned delta:{0,1,4}){
            verify(stamp+delta,reset,active,!reset&&active&&delta==0);++checks;
        }
        for(float invalid:{std::numeric_limits<float>::max(),std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN(),-std::numeric_limits<float>::infinity()}){
            for(bool badForward:{false,true}){
                Matrix a=cur,b=prev;(badForward?a:b).row[0].x=invalid;
                Save(slot,stamp,a,b);verify(stamp,false,true,false);++checks;
            }
        }
        Matrix zero{};Save(slot,stamp,zero,zero);verify(stamp,false,true,false);++checks;
        Save(slot,stamp,cur,prev);slot=Frame{};verify(stamp,false,true,false);++checks;
    }
    std::printf("temporal_camera_cases=%u failures=0\n",checks);
}
"""
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / 'test.cpp'
    path.write_text(driver)
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Werror', '-O2', '-ffast-math', '-I', str(root), str(path), '-o', str(path.with_suffix(''))], check=True)
    subprocess.run([str(path.with_suffix(''))], check=True)
