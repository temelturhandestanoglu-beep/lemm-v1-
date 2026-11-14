"""Replay Streamline motion constants before the first tag, on resizing, and after ring reuse."""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
cpp = (root / 'OptiScaler/framegen/dlssg/DLSSG_Common.cpp').read_text()
inputs = (root / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
assert re.search(r'SetMVScale\(data.mvecScale.x \* mvsWidth, data.mvecScale.y \* mvsHeight\)', inputs)
driver = """
#include <cmath>
#include <cstdio>
#include <limits>
#include "OptiScaler/framegen/dlssg/TemporalCamera.h"
int main(){
    unsigned cases=0, failures=0;
    const auto check=[&](float a,float b,float x,float y){++cases;failures+=a!=x||b!=y;};
    for (unsigned width:{640u,1280u,1920u,2560u,3840u}) {
        for(unsigned last:{0u,width/2,width,width*2}){
            for(float scale:{1.f,-1.f,0.5f,1.f/float(width)}){
                float x=scale*last/width, y=-scale*last/width;
                TemporalCamera::Frame slot{};
                // SAVE
                // RESOLVE
                check(x,y,scale,-scale);
            }
        }
    }
    // BOUNDARIES
    std::printf("scale cases=%u failures=%u\\n",cases,failures);return failures!=0;
}
"""
assert 'TemporalCamera::ResolveMotionScale(' in cpp
common_header = (root/'OptiScaler/framegen/dlssg/DLSSG_Common.h').read_text()
assert 'TemporalCamera::SaveMotionScale(slot, frame, motionScaleX, motionScaleY)' in common_header
for name, variable in [('Streamline_Inputs.cpp', 'data'), ('Streamline_Inputs_Sl1_Dx12.cpp', 'constants')]:
    text = (root/'OptiScaler/inputs/FG'/name).read_text()
    assert re.search(r'SetTemporalCamera\([^;]+?' + variable + r'\.mvecScale\.x,\s*' + variable + r'\.mvecScale\.y\);', text)
driver = driver.replace('// SAVE','TemporalCamera::SaveMotionScale(slot,9,scale,-scale);')
driver = driver.replace('// RESOLVE','TemporalCamera::ResolveMotionScale(slot,9,true,x,y);')
driver = driver.replace('// BOUNDARIES', """
    TemporalCamera::Frame slot{};
    for (float bad:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity(),std::numeric_limits<float>::max()}) {
        for(bool swap:{true,false}){
            TemporalCamera::SaveMotionScale(slot,1,2,3);
            TemporalCamera::SaveMotionScale(slot,5,swap?bad:1.f,swap?1.f:bad);
            for(auto stamp:{1ULL,5ULL}){
                float x=42,y=-17;
                TemporalCamera::ResolveMotionScale(slot,stamp,true,x,y);
                check(x,y,42,-17);
            }
        }
    }
    for(auto stamp:{1ULL,5ULL,4294967297ULL}){
        for(bool owner:{false,true}){
            float x=42,y=-17;
            TemporalCamera::SaveMotionScale(slot,4294967297ULL,-1,0);
            TemporalCamera::ResolveMotionScale(slot,stamp,owner,x,y);
            const bool match=stamp==4294967297ULL && owner;
            check(x,y,match?-1.f:42.f,match?0.f:-17.f);
        }
    }
""")
with tempfile.TemporaryDirectory() as temp:
    path = Path(temp)/'scale.cpp'
    path.write_text(driver)
    subprocess.run(['g++','-std=c++20','-ffast-math','-Wall','-Werror','-Wno-unused-variable','-O2','-I',str(root),str(path),'-o',str(path.with_suffix(''))],check=True)
    subprocess.run([str(path.with_suffix(''))],check=True)
