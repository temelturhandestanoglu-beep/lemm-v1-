"""Compile the actual scene mask and history gates. Accept a 2.1.11 header for the RED run."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

header = (Path(sys.argv[1]) if len(sys.argv) > 1 else
          Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h')
body = header.read_text(encoding='utf-8').split('GoruntuKorumaShader[] =')[1].split('R"(', 1)[1].split(')";')[0]
parts = re.split(r'\)"\s+R"\(', body)
assert max(len(p.encode()) for p in parts) <= 16380
shader = ''.join(parts)


def function(name):
    match = re.search(r'^float ' + name + r'\(.*?^\}', shader, flags=re.M | re.S)
    assert match and shader.count(name + '(') > 1
    return match[0]


if 'float SceneMotionKeep(' in shader:
    gates = function('SceneMotionKeep') + '\n' + function('SceneMaskUpdate')
else:
    assert 'm=e>=5.5/255?min(m+.125,1):m' in shader
    assert 'e+=k*clamp(prior-e,-4./255,4./255)' in shader
    gates = """
float SceneMotionKeep(float,float,float,float,float,float){return 1;}
float SceneMaskUpdate(float m,float edge,bool moving){return moving&&edge>=5.5f?min(m+.125f,1.f):m;}
"""

cpp = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace std;
float smoothstep(float a,float b,float x) {
    float t=clamp((x-a)/(b-a),0.f,1.f);
    return t*t*(3-2*t);
}
""" + function('SceneHistoryWeight') + '\n' + gates + r"""
int main() {
    unsigned failed=0, clean=0;
    float worst=0;
    for(int old=-255; old<=255; ++old)
        for(int now=-255; now<=255; ++now) {
            float a=abs(old), b=abs(now), jump=abs(now-old);
            float k=SceneHistoryWeight(jump,a,b,104,0,true);
            auto retain=[&](float local,float global){
                return SceneMotionKeep(jump,a,b,-float(old*now),local,global);
            };
            assert(retain(0,1)==1 && retain(1,0)==1); // unrelated animation or static camera
            float keep=retain(.75f,.75f);
            assert(isfinite(keep) && keep>=0 && keep<=1);
            if(jump<=2 || a<=2 || old*now>0) {
                assert(keep==1);
                ++clean;
            }
            if (a>=3 && old*now<=0 && jump>=4 && k>0) {
                failed+=keep!=0;
                worst=max(worst,min(jump,4.f)*k*keep);
            }
        }
    for(int t=0;t<=100;++t) {
        float x=t/100.f;
        float k=SceneMotionKeep(4,4,0,0,x,x);
        assert(k>=0 && k<=1);
        if(t) assert(k<=SceneMotionKeep(4,4,0,0,(t-1)/100.f,(t-1)/100.f));
        assert(SceneMotionKeep(4,3,3,-9,x,x)==1); // tint remains aligned
    }
    float hud=0, fog=0;
    for(int i=0;i<80;++i) {
        hud=SceneMaskUpdate(hud,6,true);
        fog=SceneMaskUpdate(fog,i%3==0?120.f:1.f,true);
        assert(hud==min(1.f,(i+1)*.125f));
    }
    assert(SceneMaskUpdate(hud,6,false)==1 && SceneMaskUpdate(hud,4,true)==1);
    float turn=SceneMaskUpdate(hud,0,true), stop=SceneMaskUpdate(hud,0,false);
    printf("Scene212: stale reversal pairs %u, worst %.3f codes, untouched %u, HUD after turn/stop/particles %.3f/%.3f/%.3f\n",
           failed,worst,clean,turn,stop,fog);
    return failed || turn!=0 || stop!=0 || fog!=0;
}
"""
with tempfile.TemporaryDirectory() as directory:
    binary = Path(directory) / 'quality212'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++',
                    '-', '-o', str(binary)], input=cpp, text=True, check=True)
    sys.exit(subprocess.run([binary]).returncode)
