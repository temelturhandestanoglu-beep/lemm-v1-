"""Sade 3.00, yeni kesintisiz CPU kamera dizisi.

python3 -B longrun.py --jobs 2
python3 -B longrun.py --candidate yeni.py --out evidence/longrun-yeni.json

Her çözünürlük, Hz, vekil ve başlama fazında 24 s. Aynı 12 s yolun ilk
geçişinde doğru, ikincisinde kusurlu hareket vektörleri. Bildirilen güven tam.
Karşılaştırma hedefi aynı karede vekilin üç uygulamasıdır. NVIDIA değildir.
Kamera ile taşınan RGB hata farkı gerçek yol ile hesaplanır. Ham ölçüm birimi
8 bit koddur. Ayrı renk adımı sayacı FP16 ardından RGB8 kullanır.
C++ hızlandırması her yol ve olay türünde NumPy uygulamalarıyla denetlenir.
İki ham katkı dışında görüntü geçmişe yazılmaz. Adaya V3 çıktısı verilmez.
"""
import argparse
import ctypes
import hashlib
import itertools
import json
import multiprocessing as mp
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "koruma/quiet"), str(ROOT / "eksen")]
import quiet as q
import axis

SIZES = ((48, 27), (80, 45))
RATES = (30, 45, 60, 90)
METHODS = ("V3", "shield", "arc", "secant", "grad", "firm")
GROUPS = ("rest", "slow", "fast", "stop", "shadow", "decelerate", "flash", "cut", "contrast")
HALF = 12
MARGIN = 6
PATCH = 5
EPS = 1.e-10
INPUTS = ("longrun.py", "model.py", "gradmodel.py", "fitmodel.py", "mixmodel.py",
          "evidence/weights.json", "evidence/gradweights.json", "../eksen/axis.py",
          "../eksen/evidence/fit.json", "../eksen/evidence/joint.json", "../omuz/candidates.py",
          "../koruma/quiet/quiet.py")

# Double precision fast path. All frame generation, proxy models, V3 and reporting
# stay in NumPy. Backward sampling is used only for history and measurement.
NATIVE = r"""
#include <algorithm>
#include <cmath>
#include <vector>
using namespace std;
struct C {double c[3]; double& operator[](int k){return c[k];}};
inline double s(double a,double b,double v){
    double z=clamp((v-a)/(b-a),0.,1.); return z*z*(3.-2.*z);
}
inline double mean(C a){return (a[0]+a[1]+a[2])/3.;}
inline double peak(C a){return max({abs(a[0]),abs(a[1]),abs(a[2])});}
inline double luma(C a){return a[0]*.2126+a[1]*.7152+a[2]*.0722;}
inline double sq(double a){return a*a;}
inline C sample(C *p,int w,int h,double x,double y){
    x=clamp(x,0.,double(w-1));y=clamp(y,0.,double(h-1));
    int j=int(y)*w+int(x),r=j+(int(x)<w-1),v=(int(y)<h-1)*w;
    double u=x-int(x),t=y-int(y); C z;
    for(int k=0;k<3;k++)
        z[k]=(p[j][k]*(1-u)+p[r][k]*u)*(1-t)+(p[j+v][k]*(1-u)+p[r+v][k]*u)*t;
    return z;
}
extern "C" void reproject(int w,int h,C *old,double *mv,C *out){
    int n=w*h;
    for(int i=0;i<n;i++)for(int k=0;k<2;k++)
        out[k*n+i]=sample(old+k*n,w,h,i%w+mv[2*i],i/w+mv[2*i+1]);
}
inline double finish(double base,double v){
    double room=max(0.,(v>0.?1.-base:base)-.6/255.);
    return base+copysign(min({abs(v),room,14./255.,base,1.-base}),v);
}
extern "C" void controls(int w,int h,int slot,C *x,C *p,C *r,C *past,double *mv,double *coef,C *out){
    int n=w*h;
    for(int i=0;i<n;i++){
        C v=x[i],a,b,f,change,curve,err,d,bb,ua,ub,eq,delta,level;
        double noise=0.,power=12./(255.*255.);
        for(int k=0;k<3;k++){
            a[k]=p[i][k]-v[k]; b[k]=r[i][k]-p[i][k]; f[k]=slot?b[k]:a[k];
            change[k]=f[k]-past[i][k];
            noise+=sq(b[k]-a[k]);power+=sq(a[k])+sq(b[k]);
            curve[k]=min(sq(a[k])/max(v[k],6./255.),.5*abs(a[k]));
            err[k]=a[k]+.4*curve[k]-b[k];
            d[k]=.275*a[k]+.5*clamp(err[k],-3./255.,3./255.);
            delta[k]=a[k]+b[k]+d[k];
            bb[k]=a[k]*(1.+a[k]/max(v[k],6./255.));
            ua[k]=slot?b[k]*(1.-a[k]/max(v[k]+a[k],3./255.)):a[k];
            ub[k]=ua[k]*(1.+ua[k]/max(v[k],6./255.));
        }
        double y=(v[0]+2*v[1]+v[2])*.25;
        double spread=max({v[0],v[1],v[2]})-min({v[0],v[1],v[2]});
        double day=s(28./255.,64./255.,y),light=s(24./255.,72./255.,y);
        double blend=max(s(12./255.,24./255.,spread),s(28./255.,52./255.,y));
        double factors[4]={1.,light,noise/power,light*(noise/power)};
        C learned[2];
        for(int k=0;k<3;k++){
            for(int m=0;m<2;m++){
                double z=0.;
                for(int j=0;j<4;j++){
                    double *t=coef+16*m+4*j;
                    z+=factors[j]*(t[0]*a[k]+t[2]*b[k]+(t[1]*mean(a)+t[3]*mean(b)));
                }
                learned[m][k]=z;
                out[(3+m)*n+i][k]=finish(r[i][k],z);
            }
            double base=d[k]-.4375*(delta[k]-mean(delta));
            out[n+i][k]=finish(r[i][k],base+blend*(learned[0][k]-base));
            double miss=b[k]-(a[k]+curve[k]);
            double z=.275*a[k]+.125*curve[k]-.625*miss/(1.+abs(miss*127.5));
            double high=.625*b[k]-.075*a[k]-clamp(.625*(b[k]-a[k]),-1.5/255.,1.5/255.);
            out[2*n+i][k]=finish(r[i][k],z+day*(high-z));
            eq[k]=(-2*a[k]+b[k]-mean(a))/64.;
        }
        // Shield: second-smallest of four neighbouring luma distances.
        int row=i/w,col=i%w;
        int ids[]={((row+h-1)%h)*w+col,((row+1)%h)*w+col,row*w+(col+w-1)%w,row*w+(col+1)%w};
        double low=2.,second=2.;
        for(int j:ids){double g=abs(luma(v)-luma(x[j]));second=min(second,max(low,g));low=min(low,g);}
        double gain=1.-.65*s(.05,.18,second)*day;
        double wgt=(1.-day)*s(3.25/255.,9./255.,spread);
        double bound=min(1.,(1.5/255.)/max(peak(eq),1.e-7));
        double common=(1.-day)*s(.5/255.,2./255.,peak(change));
        if(slot){
            double move=s(.05,.5,max(abs(mv[2*i]),abs(mv[2*i+1])));
            C residual;
            for(int k=0;k<3;k++)residual[k]=b[k]-bb[k];
            double g=s(2.5/255.,4./255.,peak(residual));
            common*=g+move*(1.-g);
        }
        auto high=[](double a,double b){return .625*b-.075*a-clamp(.625*(b-a),-1.5/255.,1.5/255.);};
        for(int k=0;k<3;k++){
            double floor=high(a[k],b[k])*(.5+.5*day);
            double dc=.20*a[k]+.125*mean(a)+.25*mean(b);
            double target=(ua[k]-a[k])+(ub[k]-b[k])+.5*high(ua[k],ub[k]);
            double z=floor+(dc+bound*eq[k]-floor)*wgt;
            level[k]=z+(target-z)*(common*s(.25/255.,1.5/255.,abs(b[k]-bb[k])));
            delta[k]=a[k]+b[k]+level[k];
        }
        for(int k=0;k<3;k++){
            double z=level[k]-(1.-day)*.36*(1.-s(10./255.,20./255.,spread))*(delta[k]-mean(delta));
            out[i][k]=finish(r[i][k],z*gain);
        }
    }
}
// out: per-frame mean squares, peak channel, max coherent patch with top-left,
// max temporal patch with top-left, new rounded opponent steps, V3 still count.
extern "C" void score(int w,int h,int channels,int margin,int side,double dx,double dy,
                      C *rgb,C *goal,C *prev,C *err,C *prior,C *orig,C *before,double *out){
    int n=w*h,pitch=w+1;
    vector<C> I((h+1)*pitch),T(I.size());
    vector<unsigned char> still(n);
    auto code=[](double a){return int(nearbyint(double(_Float16(a))*255.));};
    for(int m=0;m<channels;m++){
        C *e=err+m*n;
        for(int i=0;i<n;i++)for(int k=0;k<3;k++)e[i][k]=255.*(rgb[m*n+i][k]-goal[i][k]);
        double sum=0.,change=0.,color=0.,grad=0.,peak=0.,coh=-1.,step=-1.;
        int at=0,when=0,events=0,quiet=0;
        for(int y=margin;y<h-margin;y++)for(int x=margin;x<w-margin;x++){
            int i=y*w+x,z=(y+1)*pitch+x+1;
            C old=sample(prev+m*n,w,h,x+dx,y+dy);
            color+=sq(e[i][0]-e[i][1])+sq(e[i][2]-e[i][1]);
            for(int k=0;k<3;k++){
                double a=e[i][k],d=a-old[k];
                sum+=a*a; change+=d*d; peak=max(peak,abs(a));
                grad+=sq(a-e[i-1][k])+sq(a-e[i-w][k]);
                I[z][k]=a+I[z-1][k]+I[z-pitch][k]-I[z-1-pitch][k];
                T[z][k]=d+T[z-1][k]+T[z-pitch][k]-T[z-1-pitch][k];
            }
            if(dx==0. && dy==0. && orig[i][0]==before[i][0] && orig[i][1]==before[i][1] && orig[i][2]==before[i][2]){
                int c[3];
                for(int k=0;k<3;k++)c[k]=code(rgb[m*n+i][k])-code(prior[m*n+i][k]);
                int mag=max(abs(c[0]-c[1]),abs(c[2]-c[1]));
                if(!m)still[i]=mag==0;
                if(still[i]){quiet++;events+=mag>1;}
            }
            if(x-margin+1>=side && y-margin+1>=side){
                auto power=[&](const vector<C>& a){
                    double u=0.;
                    for(int k=0;k<3;k++)
                        u+=sq(a[z].c[k]-a[z-side].c[k]-a[z-side*pitch].c[k]+a[z-side*pitch-side].c[k]);
                    return u/(3.*side*side*side*side);
                };
                double a=power(I),b=power(T);
                if(a>coh){coh=a; at=i-(side-1)*(w+1);}
                if(b>step){step=b; when=i-(side-1)*(w+1);}
            }
        }
        double count=(w-2*margin)*(h-2*margin);
        double vals[]={sum/(3*count),change/(3*count),color/(2*count),grad/(6*count),peak,sqrt(coh),
                       double(at%w),double(at/w),sqrt(step),double(when%w),double(when/w),double(events),double(quiet)};
        copy(vals,vals+13,out+13*m);
    }
}
"""


def load_lib(path):
    lib = ctypes.CDLL(str(path))
    array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    for name, args in (("reproject", "iiaaa"), ("controls", "iiiaaaaaaa"), ("score", "iiiiiddaaaaaaaa")):
        fun = getattr(lib, name)
        fun.argtypes = [dict(i=ctypes.c_int, d=ctypes.c_double, a=array)[c] for c in args]
        fun.restype = None
    return lib


def trajectory(t):
    # Physical coordinates in a 48 by 27 field. All event times land on every frame grid.
    move = lambda start, end: min(max(t-start, 0.), end-start)
    u = move(5.6, 6.)
    reverse = move(4., 5.6) + u - u*u/.8
    return (move(.6, 2.2)*np.array([5.3, .7]) + move(2.2, 3.4)*np.array([72., -19.]) +
            reverse*np.array([-16.8, 4.]) + move(6.6, 7.4)*np.array([18., 8.]) +
            move(8., 10.6)*np.array([-41., 12.]))


def group(t):
    if t <= .6: return "rest"
    if t <= 2.2: return "slow"
    if t <= 3.4: return "fast"
    if t <= 4.: return "stop"
    if t <= 5.6: return "shadow"
    if t <= 6.: return "decelerate"
    if t < 6.6: return "flash"
    if t < 7.4: return "slow"
    if t < 8.: return "cut"
    if t <= 10.6: return "contrast"
    if t <= 11.2: return "stop"
    return "rest"


def scene(t, grid, offset):
    u, v = grid[0] + offset[0], grid[1] + offset[1]
    # Analytic high frequency wall with chromatic slats and subpixel glints.
    grain = 1.9*np.sin(1.43*u + 1.65*v) + 2.2*np.cos(1.9*v - .43*u)
    edge = ((u + 2.7*np.sin(.37*v)) % 11 < .81)
    vein = np.exp(-((np.mod(1.3*u-.74*v, 8.)-3.4)/.41)**2)
    y = 17. + grain + 9.*(np.sin(.18*u + .48*v) > .1)
    if t < 7.4:
        x = y[..., None] + [3., 0., -2.] + edge[..., None]*[79., 24., 7.] + vein[..., None]*[4., 26., 51.]
        if 4. < t <= 5.6:
            light = np.clip(.5 + .24*(u - 92. - (t-4.)*32.), 0., 1.)
            x *= (.35 + .65*light)[..., None]
        if 6.2 <= t < 6.4:
            x += (u + .32*v > 89.)[..., None] * [157., 195., 217.]
    else:
        tile = np.sin(.53*u+.92*v) + np.cos(.7*u-.31*v)
        x = 2.4*y[..., None] + (tile > .45)[..., None]*[154., 33., 62.]
        x += edge[..., None]*[6., 112., 145.] + vein[..., None]*[109., 101., 83.]
    return np.ascontiguousarray(np.rint(np.clip(x, 0., 255.))/255.)


def transport(z, mv):
    # Independent NumPy reference for the two-dimensional backward lookup.
    h, w = z.shape[:2]
    r, c = np.indices((h, w))
    x, y = (c+mv[..., 0]).clip(0., w-1.), (r+mv[..., 1]).clip(0., h-1.)
    i, j = x.astype(int), y.astype(int)
    a, b = (x-i)[..., None], (y-j)[..., None]
    right, down = np.minimum(i+1, w-1), np.minimum(j+1, h-1)
    return ((z[j, i]*(1-a) + z[j, right]*a)*(1-b) + (z[down, i]*(1-a) + z[down, right]*a)*b)


def check_scores(row, current, old, motion, valid):
    core = np.s_[MARGIN:-MARGIN, MARGIN:-MARGIN]
    for i, now in enumerate(current):
        e = now[core]
        d = (now-transport(old[i], motion))[core]
        expected = [np.mean(e**2), np.mean(d**2), np.mean((e[..., [0, 2]] - e[..., 1:2])**2),
                    .5*sum(np.mean((now-np.roll(now, 1, a))[core]**2) for a in (0, 1)), abs(e).max()]
        np.testing.assert_allclose(row[i, :5], expected, atol=1.e-8, rtol=1.e-12)
        for k, mat in ((5, e), (8, d)):
            if k == 8 and not valid:
                continue
            patches = np.lib.stride_tricks.sliding_window_view(mat, (PATCH, PATCH), (0, 1)).mean((-2, -1))
            rms = np.sqrt(np.mean(patches**2, axis=-1))
            x, y = row[i, k+1:k+3].astype(int)-MARGIN
            np.testing.assert_allclose(row[i, k], [rms.max(), rms[y, x]], atol=1.e-9, rtol=0.)


def summary(records, ids):
    rows = records[ids]
    fields = ("rgb", "temporal", "chroma", "gradient")
    rms = np.sqrt(np.nanmean(rows[:, :, :4], axis=0))
    out = dict(n=len(ids), temporal_n=int(np.isfinite(rows[:, 0, 1]).sum()),
               **{name: rms[:, i].tolist() for i, name in enumerate(fields)},
               new_over1=rows[:, :, 11].sum(0).astype(int).tolist(), stable=int(rows[:, 0, 12].sum()))
    for name, col in (("frame", 0), ("temporal_frame", 1), ("pixel", 4), ("patch", 5), ("temporal_patch", 8)):
        m = np.nanargmax(rows[:, :, col], axis=0)
        worst = rows[m, np.arange(len(m)), col]
        out[name] = (np.sqrt(worst) if col in (0, 1) else worst).tolist()
        out[name+"_t"] = ids[m].tolist()
        if col in (5, 8):
            out[name+"_xy"] = rows[m, np.arange(len(m)), col+1:col+3].astype(int).tolist()
    return out


def worker(job):
    libfile, candidates, w, h, rate, op, phase = job
    lib = load_lib(libfile)
    extras = [runpy.run_path(path)["batch"] for path in candidates]
    plain, mixed, fitted = (runpy.run_path(str(HERE/f))["batch"] for f in ("model.py", "mixmodel.py", "gradmodel.py"))
    weights = json.loads((HERE/"evidence/gradweights.json").read_text())
    coef = np.array([weights[k]["coef"] for k in ("grad", "firm")], dtype=float)
    assert coef.shape == (2, 4, 4)
    scale = w/48.
    r, c = np.indices((h, w))
    grid = ((c+.5)/scale, (r+.5)/scale)
    duration = HALF*rate
    offsets = np.stack([trajectory(i/rate) for i in range(duration)])
    shifts = np.diff(offsets, axis=0, prepend=offsets[:1])*scale
    assert np.max(abs(shifts)) < MARGIN-1
    tile = (c//7 + 3*(r//5)) % 5
    trust = np.ones((h, w))
    age = np.zeros((h, w))
    seen, names = set(), []
    state = None
    groups = []
    for i in range(2*duration):
        degraded = i >= duration
        j = i % duration
        t = j/rate
        tag = group(t)
        groups.append(tag)
        x = scene(t, grid, offsets[j])
        exact = shifts[j]
        mv = np.empty((h, w, 2))
        mv[:] = exact
        if degraded:
            # Persistent dropped tiles, coarse vectors elsewhere and two-frame lag on a band.
            mv[:] = np.rint(2.*exact)/2.
            mv[tile == 0] = 0.
            mv[tile == 1] = shifts[max(j-2, 0)]
            mv[tile == 2] *= .6
        slot = (i+phase)%2
        first = q.model(x, op)
        two = q.model(first, op)
        goal = q.model(two, op)
        verify = (degraded, tag, slot) not in seen or t in (6.2, 6.4, 7.4)
        if state is None:
            moved = np.stack((first-x, two-first))
        else:
            moved = np.empty_like(state)
            lib.reproject(w, h, state, mv, moved)
            if verify:
                for old, now in zip(state, moved):
                    np.testing.assert_allclose(transport(old, mv), now, atol=EPS, rtol=0.)
        other, past = moved[1-slot], moved[slot]
        p = np.clip(x+other, 0., 1.) if slot else first
        b = q.model(p, op) if slot else np.clip(p+other, 0., 1.)
        state = moved.copy()
        state[slot] = b-p if slot else p-x
        arg = (x, p, b, None, slot, other, past, trust, age, mv)
        for a in arg:
            if isinstance(a, np.ndarray):
                a.flags.writeable = False
        additional = {}
        for fn in extras:
            out = fn(arg)
            assert out and not (set(out) & (set(METHODS) | set(additional)))
            if verify:
                fake = fn((*arg[:3], np.full_like(x, .021), *arg[4:]))
                for k in out:
                    np.testing.assert_array_equal(out[k], fake[k])
            additional.update(out)
        if not names:
            names = [*METHODS, *additional]
            shape = (len(names), h, w, 3)
            records = np.empty((2*duration, len(names), 13))
            previous, prior, before = np.zeros(shape), np.zeros(shape), np.zeros_like(x)
        assert names == [*METHODS, *additional]
        rgb = np.empty(shape)
        lib.controls(w, h, slot, x, p, b, past, mv, coef, rgb[1:6])
        for k, z in enumerate(additional.values(), 6):
            assert z.shape == x.shape
            rgb[k] = z
        rgb[0] = b + q.boost(x, p, b)
        assert np.isfinite(rgb).all() and rgb.min() >= -EPS and rgb.max() <= 1.+EPS
        error = np.empty_like(rgb)
        lib.score(w, h, len(names), MARGIN, PATCH, *exact, rgb, goal, previous, error, prior, x, before, records[i])
        if verify:
            check = dict(shield=axis.batch(arg)["shield"], arc=mixed(arg)["arc"], secant=plain(arg)["secant"],
                         **fitted(arg))
            for n, name in enumerate(METHODS[1:], 1):
                np.testing.assert_allclose(rgb[n], check[name], atol=EPS, rtol=0., err_msg=name)
            truth = np.broadcast_to(exact, mv.shape)
            check_scores(records[i], error, previous, truth, t != 7.4)
            if not exact.any():
                def opponent(z):
                    z = np.rint(z[:, MARGIN:-MARGIN, MARGIN:-MARGIN].astype(np.float16).astype(float)*255.)
                    return z[..., [0, 2]] - z[..., 1:2]
                steps = np.max(abs(opponent(rgb)-opponent(prior)), axis=-1)
                quiet = ((x == before).all(-1)[MARGIN:-MARGIN, MARGIN:-MARGIN] & (steps[0] == 0.))
                np.testing.assert_array_equal(((steps > 1.) & quiet).sum((1, 2)), records[i, :, 11])
                assert (records[i, :, 12] == quiet.sum()).all()
            seen.add((degraded, tag, slot))
        if t == 7.4:
            # There is no physical correspondence across a cut.
            records[i, :, [1, 8]] = np.nan
            records[i, :, 11:] = 0.
        before, prior, previous = x, rgb, error
    assert len(seen) == len(GROUPS)*4
    results = {}
    for split, start in (("exact", 0), ("degraded", duration)):
        # Same exclusion in both passes. No state is cleared between them.
        indices = np.arange(start+rate//5, start+duration)
        for tag in (*GROUPS, "all"):
            ids = indices if tag == "all" else indices[np.array(groups)[indices] == tag]
            results[split+"/"+tag] = summary(records, ids)
    key = f"{w}x{h}/{rate}/{op}/{phase}"
    print(key, names, "RMS degraded", np.round(results["degraded/all"]["rgb"], 4), flush=True)
    return key, names, results


def aggregate(cases):
    stats = {}
    for tag in next(iter(cases.values())):
        group = stats[tag] = {}
        for field in ("rgb", "temporal", "chroma", "gradient", "frame", "temporal_frame", "pixel",
                      "patch", "temporal_patch", "new_over1"):
            v = np.asarray([s[tag][field] for s in cases.values()])
            diff = v-v[:, :1]
            worst = np.argmax(v, axis=0)
            loc = list(cases)
            group[field] = dict(mean=v.mean(0).tolist(), worse=(diff > EPS).sum(0).tolist(),
                                worst_delta=diff.max(0).tolist(), delta_case=[loc[j] for j in diff.argmax(0)],
                                max=v.max(0).tolist(), case=[loc[j] for j in worst])
    return stats


def digests(paths):
    files = {k: HERE/k for k in INPUTS}
    files.update({f"candidate/{i}/{p.name}": p for i, p in enumerate(paths)})
    return {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, nargs="+", default=[])
    parser.add_argument("--out", type=Path, default=HERE/"evidence/longrun.json")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=2)
    a = parser.parse_args()
    if not __debug__:
        parser.error("Doğrulamalar için Python -O kullanmayın")
    files = [p.resolve() for p in a.candidate]
    hashes = digests(files)
    with tempfile.TemporaryDirectory() as folder:
        library = Path(folder)/"motion.so"
        cmd = ["g++", "-std=c++17", "-O3", "-ffp-contract=off", "-fno-strict-aliasing",
               "-shared", "-fPIC", "-x", "c++", "-", "-o", str(library)]
        subprocess.run(cmd, input=NATIVE, text=True, check=True)
        tasks = [(str(library), [str(p) for p in files], *size, hz, op, phase)
                 for size, hz, op, phase in itertools.product(SIZES, RATES, q.MODELS, (0, 1))]
        with mp.get_context("spawn").Pool(a.jobs) as pool:
            runs = pool.map(worker, tasks, chunksize=1)
    cases = {k: v for k, _, v in runs}
    assert len(cases) == 32 and all(n == runs[0][1] for _, n, _ in runs)
    assert hashes == digests(files)
    result = dict(names=runs[0][1], seconds_per_case=2*HALF, frames=sum(2*HALF*t[4] for t in tasks),
                  scope="CPU 3.00, synthetic, 3 sequential proxy runs as target, no hardware timings",
                  fields="RMS in raw 8-bit units, gradient uses both axes, patch = RMS of signed 5x5 channel means",
                  index="zero-based frame and top-left x,y; exclude first 0.2s of each half, cut excluded only from temporal RMS",
                  camera="same 12s path twice; full confidence, unflagged degraded motion in second half",
                  new_over1="FP16 to RGB8, static camera and source pixel, V3 opponent step zero, candidate exceeds one code",
                  sha256=hashes, numpy=np.__version__, cases=cases, groups=aggregate(cases))
    a.out.parent.mkdir(exist_ok=True, parents=True)
    a.out.write_text(json.dumps(result, allow_nan=False, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    main()
