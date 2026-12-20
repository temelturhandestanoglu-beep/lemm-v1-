"""SDR halo + level match. Compile the actual scalar gates; optionally compare moving D3D12 WARP output."""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
HEADER = ROOT / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h'


def scalar(tmp):
    text = HEADER.read_text(encoding='utf-8-sig')
    body = text.split('GoruntuKorumaShader[] =', 1)[1].split('R"(', 1)[1].split(')";', 1)[0]
    parts = re.split(r'\)"\s+R"\(', body)
    assert max(len(p.encode()) for p in parts) <= 16380
    shader = ''.join(parts)
    gates = []
    for name in ('Recovery217', 'Retention217', 'Detail217', 'Black217'):
        match = re.search(r'^float ' + name + r'\(.*?^\}', shader, flags=re.M | re.S)
        assert match and shader.count(name + '(') == (4 if name == 'Detail217' else 2), name
        gates.append(match[0])
    assert 's.halo && !bits10 ? strength : 0.f' in text
    assert 's.detail217 && !bits10 && s.halo && combined > 0.f' in text
    assert '(flags&16384)!=0&&Black217(' in shader
    present = (HEADER.parent / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    assert 'fastStrength > 2.f && fastStrength <= 3.f' in ' '.join(present.split())
    assert 'guard.levelMatch > 0 && guard.halo && sdr8 && !backendMayLag' in present
    assert shader.index('historyOut[id.xy]=float4(e,1)') < shader.index('e=Restore217(') < shader.index('e+=(n-.5)')
    code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace std;
float smoothstep(float a, float b, float x) {
    float t = clamp((x-a)/(b-a), 0.f, 1.f);
    return t*t*(3-2*t);
}
""" + '\n'.join(gates) + r"""
int main() {
    unsigned evaluated=0, moving=0, untouched=0;
    for(int source=0;source<256;++source) for(int nr=0;nr<256;++nr) {
        float error=source-nr;
        for(float chroma:{0.f,3.f,5.f,10.f,60.f}) for(float mismatch:{0.f,3.f,7.f,25.f}){
            float k=Recovery217(float(source),error,chroma,max(abs(error),chroma),mismatch);
            assert(isfinite(k)&&k>=0&&k<=1);
            assert(k*max(abs(error),chroma)<=28.001f);
            if(mismatch>=7 || (chroma==0 && error==0))assert(k==0);
            if(chroma==0 && source>=64 && (source<=155 || nr>source))assert(k==0);
            if(chroma==0 && source<=30)assert(k*abs(error)<=5.001f);
            ++evaluated;
        }
    }
    for (int y:{204,210,212,218}) for (int delta:{25,27,44,49}) {
        float scale=Recovery217(float(y),float(delta),0.f,float(delta),0.f);
        assert(round(scale*delta)>=14 && round(scale*delta)<=28);
    }
    assert(Recovery217(22,4,0,4,0)>.5f && Recovery217(9,-5,0,5,0)>.5f);
    assert(Recovery217(128,0,10,10,0)>.25f);
    for(int old=-255;old<=255;++old) for(int cur=-255;cur<=255;++cur) {
        float jump=abs(old-cur), a=abs(old), b=abs(cur);
        auto hold=[&](float active,float halo) { return Retention217(jump,a,b,-float(old*cur),active,halo); };
        float k=hold(3,0);
        assert(k>=0 && k<=1 && hold(0,0)==1);
        if(jump<=2 || a<=2 || old*cur>0) { assert(k==1); ++untouched; }
        if(jump>=5 && a>=4 && old*cur<=0){ assert(k==0); ++moving; }
    }
    assert(Retention217(8,10,2,-20,0,12)==0);
    unsigned fine=0;
    for(int f=-255; f<=255; ++f) for(int a=-255; a<=255; ++a) {
        const bool veto=Detail217(float(f),float(a))>0;
        assert(veto==(abs(f)<=4 && f*a>0 && f!=a));
        assert(veto==(Detail217(-float(f),-float(a))>0));
        fine += veto;
    }
    for(int k=0;k<=4;++k) for(int s=0;s<256;++s) for(int a=0;a<256;++a) {
        const bool recover=Black217(float(k),float(s),float(a),float(a),0.f)>0;
        assert(recover==(k==4 && s==0 && a<=5));
        assert(!Black217(float(k),float(s),float(a),float(a),1.f));
        assert(!Black217(float(k),float(s),float(a),6.f,0.f));
    }
    printf("PASS SDR217: %u symmetric detail vetoes, 983040 black threshold cases\n",fine);
    printf("PASS SDR217: %u recovery gates, %u moving reversals, %u preserved cases\n",
           evaluated,moving,untouched);
}
"""
    exe = tmp / 'quality'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-x', 'c++', '-', '-o', str(exe)],
                   input=code, text=True, check=True)
    subprocess.run([exe], check=True)


def warp(tmp):
    import numpy as np
    sys.path.insert(0, str(ROOT / 'arastirma/renk/seviye-esleme'))
    import warp216
    exe = warp216.compile_harness(tmp)
    h, w = 67, 97
    pairs = []
    # One fixed pixel vetoes the common offset. A moving lamp, near-black detail, a coloured surface,
    # a single-pixel glint and a recovered flat patch all occupy the same image.
    for index, x in enumerate((0, 2, 4, 6, 4, 2, 0)):
        f = np.full((h, w, 3), 94, np.uint8)
        a = f.copy()
        f[4:24, 8+x:37+x], a[4:24, 8+x:37+x] = 211, 167
        f[35:60, 8+x:37+x], a[35:60, 8+x:37+x] = 10, 15
        f[4:24, 52+x:84+x], a[4:24, 52+x:84+x] = [155, 122, 105], [145, 122, 115]
        f[43, 73], a[43, 73] = 230, 185
        if index == 0:
            # The centre has a false lift in frame zero. The source stays still inside a 5x5
            # area while motion at radius three uncovers the original background.
            a[47, 49] = 100
            for y, x0 in ((44, 49), (50, 49), (47, 46), (47, 52)):
                f[y, x0] = a[y, x0] = 112
        pairs.append((f, a))
    warp216.write_inputs(tmp, pairs)
    def read(strength):
        out = warp216.run_one(exe, tmp, w, h, 8 | 2, strength, len(pairs), 0)
        return [np.rint(o[..., :3].astype(np.float32)*255).astype(np.int32) for o in out]
    before, after = read(0), read(1)
    assert np.all(before[1][47, 49] > 94) and np.all(after[1][47, 49] == 94)
    for (f, a), b, c in zip(pairs, before, after, strict=True):
        assert np.all((c[8:20, 18:30] >= 182) & (c[8:20, 18:30] <= 196))
        assert np.all((c[40:55, 17:30] >= 10) & (c[40:55, 17:30] <= 13))
        assert np.all(c[10, 64] > [145, 121, 104]) and c[10, 64, 2] < 115
        assert np.array_equal(c[43, 73], b[43, 73])
        assert np.array_equal(c[32, 0], f[32, 0])
        correct = (f == a).all(-1)
        assert np.array_equal(c[correct], f[correct])
    print('PASS WARP: mixed-scene highlights, black, colour, glint and two-way motion')


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        (warp if '--warp' in sys.argv else scalar)(Path(folder))
