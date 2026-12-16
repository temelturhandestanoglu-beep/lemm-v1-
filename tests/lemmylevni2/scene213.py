"""Isolated moving object and rotating particle. Pass a 2.1.12 header as the RED control."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

header = (Path(sys.argv[1]) if len(sys.argv) > 1 else
          Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h')
body = header.read_text(encoding='utf-8').split('GoruntuKorumaShader[] =')[1].split('R"(', 1)[1].split(')";')[0]
parts = re.split(r'\)"\s+R"\(', body)
assert max(len(x.encode()) for x in parts) <= 16380
shader = ''.join(parts)


def gate(fn):
    match = re.search(r'^float ' + fn + r'\(.*?^\}', shader, flags=re.M | re.S)
    assert match and shader.count(fn + '(') > 1, fn
    return match[0]


if 'float SceneMotionEvidence213(' in shader:
    assert 'SceneStableEdge213(edge,oldEdge)' in shader
    assert 'SceneMotionEvidence213(activeShare,localActivity,nearChanges)' in shader
    gates = gate('SceneMotionEvidence213') + '\n' + gate('SceneStableEdge213')
else:
    assert 'peak=max(peak,MaxRGB211(abs(n-f)))' in shader and 'SceneLocalMotion(id.xy),activeShare)' in shader
    gates = """
float SceneMotionEvidence213(float share,float,float) {return share;}
float SceneStableEdge213(float current,float) {return current;}
"""

cpp = r"""
#include <algorithm>
#include <cmath>
#include <cassert>
#include <cstdio>
using namespace std;
float smoothstep(float a,float b,float f) {
    float x=clamp((f-a)/(b-a),0.f,1.f);
    return x*x*(3-2*x);
}
""" + gate('SceneHistoryWeight') + '\n' + gate('SceneMotionKeep') + '\n' + gate('SceneMaskUpdate') + '\n' + gates + r"""
int main() {
    unsigned stale=0, quiet=0, particle=0, strokes=0;
    float worst=0;
    for (int a=-255; a<=255; ++a) for (int b=-255; b<=255; ++b) {
        float old=abs(a), now=abs(b), jump=abs(a-b);
        auto keep=[&](float global,float local,float ring) {
            float share=SceneMotionEvidence213(global,local,ring);
            assert(share>=global && share<=1.f);
            return SceneMotionKeep(jump,old,now,-float(a*b),local,share);
        };
        float local=keep(.08f,.9f,3);
        for (int n=0;n<=2;++n) assert(keep(.08f,.9f,float(n))==1);
        assert(keep(.08f,.2f,4)==1);
        assert(keep(.5f,.9f,4)==SceneMotionKeep(jump,old,now,-float(a*b),.9f,.5f));
        if (jump<=2 || old<=2 || a*b>0) {assert(local==1); ++quiet;}
        float weight=SceneHistoryWeight(jump,old,now,104,0,true);
        if (old>=3 && a*b<=0 && jump>=4 && weight>0) {
            stale+=local!=0;
            worst=max(worst,min(jump,4.f)*weight*local);
        }
    }
    for(int level=6;level<=255;++level) {
        float fog=0,hud=0;
        for (int t=0;t<2048;++t) {
            // A particle moves among the four neighbours of a fixed fog pixel.
            float peak=0;
            for (int j=0;j<4;++j) {
                float now=j==t%4?float(level):0.f;
                float prev=j==(t+3)%4?float(level):0.f;
                peak=max(peak,SceneStableEdge213(now, prev));
            }
            fog=SceneMaskUpdate(fog,peak,true);
            particle+=fog>.5f;
            float current=t>7 && t%3==0?4.f:float(level);
            hud=SceneMaskUpdate(hud,SceneStableEdge213(current,float(level)),true);
            assert(hud==min((t+1)*.125f,1.f));
            ++strokes;
        }
        assert(SceneMaskUpdate(1,SceneStableEdge213(4,4),false)==1);
    }
    printf("Scene213: local stale=%u worst=%.3f unchanged=%u, false particle mask=%u, stable strokes=%u\n",
           stale,worst,quiet,particle,strokes);
    return stale||particle;
}
"""
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'scene213'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++',
                    '-', '-o', str(exe)], input=cpp, text=True, check=True)
    sys.exit(subprocess.run([exe]).returncode)
