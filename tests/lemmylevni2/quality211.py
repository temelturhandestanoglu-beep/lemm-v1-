"""Compile the scene history weight directly from the shader. Also runs on the 2.1.10 source as a RED control."""
from pathlib import Path
import re
import subprocess
import tempfile

header = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h'
shader = header.read_text(encoding='utf-8').split('GoruntuKorumaShader[] =')[1].lstrip().split('R"(', 1)[1].split(')";')[0]
parts = re.split(r'\)"\s+R"\(', shader)
assert all(len(p.encode("utf-8")) <= 16380 for p in parts), "MSVC C2026 raw string limit"
shader = "".join(parts)
if 'float SceneHistoryWeight(' in shader:
    code = shader[shader.index('float SceneHistoryWeight('):].split('}', 1)[0] + '}'
    assert shader.count('SceneHistoryWeight(') == 2
    assert 'historyOut[id.xy]=float4(e,1)' in shader
else:
    # The old shader gives every still patch the same coefficient until the HUD mask is full.
    assert 'if(still&&hudMix<1.)e+=.85*clamp(historyIn.Load' in shader
    code = 'float SceneHistoryWeight(float,float,float,float,float hud,bool){return hud<1 ? .85f : 0.f;}'
cpp = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace std;
static inline float smoothstep(float lo,float hi,float v) {
    float t = clamp((v-lo)/(hi-lo), 0.f, 1.f);
    return t*t*(3-2*t);
}
""" + code + r"""
int main() {
    // Source does not move locally, but the NR residual flips or disappears.
    unsigned rejected=0, trials=0, quiet=0;
    float worst=0;
    for(int f=0;f<256;++f)
        for(int cur=0;cur<256;++cur)
            for(int old=0;old<256;++old) {
                int gap=abs(cur-old);
                float k=SceneHistoryWeight(float(gap),float(abs(old-f)),float(abs(cur-f)),float(f),0.f,true);
                assert(isfinite(k) && k>=0 && k<=.850001f);
                if (gap>=10) {
                    ++trials;
                    rejected+=k==0;
                    worst=max(worst,k*4.f);
                }
                if(gap<=2 && f>=24) {
                    assert(abs(k-.85f)<1.e-5f);
                    ++quiet;
                }
            }
    printf("Scene211: large residual changes rejected %u/%u, worst stale codes %.3f, small deltas preserved %u\n",
           rejected,trials,worst,quiet);
    if(rejected!=trials || worst>0) return 1;
    for(int f=0;f<=12;++f){
        assert(SceneHistoryWeight(4,4,0,float(f),0,true)==0);
        assert(SceneHistoryWeight(4,4,0,float(f),0,false)>.84f);
    }
    float prev=1;
    for (int i=0;i<=100;++i){
        float k=SceneHistoryWeight(2,1,1,90,i/100.f,true);
        assert(k<prev); prev=k;
    }
    assert(prev==0);
    puts("PASS Scene211: dark recovery, HUD confidence and temporal jump bounds");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'history'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++',
                    '-', '-o', str(exe)], input=cpp, text=True, check=True)
    subprocess.run([exe], check=True)
