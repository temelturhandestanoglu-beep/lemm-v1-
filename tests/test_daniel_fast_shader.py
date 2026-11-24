#!/usr/bin/env python3
"""Run the production four-stage HLSL and compare with an independent NumPy oracle."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import numpy as np

root = Path(__file__).resolve().parents[1]
weights = np.array([1, 4, 6, 4, 1]) / 16
lms = np.array([[.4122214708,.5363325363,.0514459929], [.2119034982,.6806995451,.1073969566],
                [.0883024619,.2817188376,.6299787005]])
lab = np.array([[.2104542553,.793617785,-.0040720468], [1.9779984951,-2.428592205,.4505937099],
                [.0259040371,.7827717662,-.808675766]])
def tolab(x):
    x = np.maximum(x, 0)
    rgb = np.where(x <= .04045, x / 12.92, ((x+.055)/1.055)**2.4)
    return np.cbrt(rgb @ lms.T) @ lab.T

def tolinear(x):
    return ((x @ np.linalg.inv(lab).T)**3) @ np.linalg.inv(lms).T

def window(a, radius, fn):
    h,w=a.shape[:2]
    return np.array([[fn(a[max(0,y-radius):y+radius+1,max(0,x-radius):x+radius+1])
                      for x in range(w)] for y in range(h)])

def reference(p, n, gain):
    h,w = p.shape[:2]
    X, O = tolab(p[:,:,:3]), tolab(n[:,:,:3])
    I = X[:,:,0]
    d = O[:,:,0]-I
    border = np.pad(d,2,mode='edge')
    fine = (d - sum(weights[j]*weights[i]*border[j:j+h,i:i+w] for j in range(5) for i in range(5))).astype('f2').astype(float)
    moments = np.stack([I,I*I,d,I*d], axis=2)
    cells = np.array([[moments[y:y+4,x:x+4].mean(axis=(0,1)) for x in range(0,w,4)] for y in range(0,h,4)])
    m = window(cells,4,lambda v:v.mean(axis=(0,1)))
    a = (m[:,:,3]-m[:,:,0]*m[:,:,2])/(np.maximum(0,m[:,:,1]-m[:,:,0]**2)+.001)
    co = window(np.stack([a,m[:,:,2]-a*m[:,:,0]],axis=2),4,lambda v:v.mean(axis=(0,1)))
    qh,qw = a.shape
    localmin = window(O[:,:,0].astype('f2').astype(float),1,np.min)
    out = n.copy()
    def soft(anchor, extra):
        a = np.clip(anchor,.0001,.9999)
        return a*np.exp(extra/a) if extra<0 else 1-(1-a)*np.exp(-extra/(1-a))
    def gamut(x):
        return (x>=-1e-6).all() and (x<=1.000001).all()
    for y,x in np.ndindex(h,w):
        if not ((n[y,x,:3]>=0)&(n[y,x,:3]<=1)).all(): continue
        u,v=np.clip([(x+.5)/4-.5,(y+.5)/4-.5],0,[qw-1,qh-1])
        j,i=int(v),int(u)
        u,v=u-i,v-j
        ab=sum((v if b else 1-v)*(u if c else 1-u)*co[min(j+b,qh-1),min(i+c,qw-1)] for b,c in np.ndindex(2,2))
        B=ab[0]*I[y,x]+ab[1]
        F=fine[y,x]
        amp=1.075*B+1.3125*F+1.3375*(d[y,x]-B-F)
        anchor=O[y,x,0]; chroma=O[y,x,1:]; delta=chroma-X[y,x,1:]
        rel=np.linalg.norm(delta)/(np.linalg.norm(X[y,x,1:])+.01)/2
        s=np.clip((anchor-.4)/.25,0,1)
        fl=.6*s*s*(3-2*s); f=fl+(1-fl)/(1+rel*rel)
        def at(t):
            L=soft(anchor,(t-1)*amp)
            adj=(t-1)/(1+((t-1)/.8125)**4)**.25
            ab=(chroma+adj*f*delta)*min(1,(L/max(anchor,.0001))**.1875)
            if np.linalg.norm(chroma)>.005 and np.linalg.norm(ab)>1e-6:
                angle=.225*np.arctan2(ab[0]*chroma[1]-ab[1]*chroma[0],ab@chroma)
                ab=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])@ab
            return np.r_[L,ab]
        t=gain
        if not gamut(tolinear(at(t))):
            lo,hi=1.,t
            for _ in range(12):
                mid=(lo+hi)/2
                if gamut(tolinear(at(mid))): lo=mid
                else: hi=mid
            t=lo
        shaped=at(t); rgb=tolinear(shaped)
        shaped[0]=max(shaped[0],min(soft(anchor,(t-1)*(amp-.3125*F)),localmin[y,x]))
        guarded=tolinear(shaped)
        if gamut(guarded): rgb=guarded
        if gamut(rgb):
            rgb=np.clip(rgb,0,1)
            out[y,x,:3]=np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return out.astype('f2'),cells

def gamut_boundaries():
    # Replay the 771x433 palette frame from the SDR stress sweep. The generator
    # drew one float32 source before replacing it with its high-saturation palette.
    rng = np.random.Generator(np.random.PCG64(238520))
    shape = (433, 771, 4)
    rng.random(shape, dtype=np.float32)
    palette = np.array([0, 2**-24, 2**-14, 1/1024, .00313, .04045, .125, .5, .99, .9995, 1], dtype='f2')
    source = rng.choice(palette, shape)
    model = rng.random(shape).astype('f2')
    assert hashlib.sha256(source.astype('<f2').tobytes()).hexdigest() == '0689e1fb8cac888a6f06b93d526c137996c36324f297c0cb02bbcc979ee7bf3f'
    assert hashlib.sha256(model.astype('<f2').tobytes()).hexdigest() == '9efcca15db30d621578748ed0401960349fd940d11e509dc2e2a40ac987790d0'
    # Quarter-grid aligned crops include all neighbors of the measured pixel.
    # At strengths 2/4.125 the previous port chose one gamut interval too high.
    # At strength 8 it chose one too low.
    for x, y, w, h, gain, px, py in (
        (688, 368, 83, 65, 1.77, 736, 418),
        (0, 212, 80, 96, 3.0125, 32, 260),
        (308, 88, 100, 100, 5.26, 359, 138),
    ):
        yield source[y:y+h,x:x+w], model[y:y+h,x:x+w], gain, (py-y,px-x)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--mochi-spv',type=Path,required=True,
                        help='Packaged Mochizuki runtime directory with st_prep_direct16, st_box, st_apply_direct16')
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
    shader=root/'OptiScaler/dlssnr/backend/DanielFast.hlsl'
    dxc=os.environ['LEMMYLEVNI_DXC']
    def run(*cmd):
        print(' '.join(map(str,cmd)),flush=True)
        subprocess.run(list(map(str,cmd)),check=True,env={**os.environ,'VK_ICD_FILENAMES':os.environ['LEMMYLEVNI_VULKAN_ICD']})
    stages=('Prep','Coefficients','Mean','Apply')
    for stage in stages:
        run(dxc,'-T','cs_6_0','-E',stage,shader,'-Fo',out/(stage+'.dxil'))
        run(dxc,'-spirv','-fspv-use-unknown-image-format','-fvk-u-shift',8,0,'-fvk-b-shift',10,0,
            '-T','cs_6_0','-E',stage,shader,'-Fo',out/(stage+'.spv'))
    run('c++','-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/daniel_fast_vulkan.cpp',
        '-Wl,-l:libvulkan.so.1','-o',out/'run')
    run('c++','-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/daniel_fast_mochi_compare.cpp',
        '-Wl,-l:libvulkan.so.1','-o',out/'mochi')
    def dispatch_pair(source, model, gain):
        h, w = source.shape[:2]
        source.tofile(out/'source')
        model.tofile(out/'model')
        for stage in stages: run(out/'run', out, w, h, gain, stage)
        for stage in stages: run(out/'mochi', out, args.mochi_spv, w, h, gain, stage)
        actual = np.fromfile(out/'output', 'f2').reshape(model.shape)
        mochi = np.fromfile(out/'mochi-output', 'f2').reshape(model.shape)
        np.testing.assert_array_equal(actual[:,:,3].view('u2'), model[:,:,3].view('u2'))
        np.testing.assert_array_equal(np.fromfile(out/'fine','f2'), np.fromfile(out/'mochi-fine','f2'))
        return actual, mochi

    for w,h,gain in [(1,1,1.77),(3,2,2.065),(37,11,1.77),(73,19,3.81)]:
        rng=np.random.default_rng(428)
        p=rng.uniform(.01,.99,(h,w,4)).astype('f2')
        n=np.clip(p+rng.normal(0,.12,p.shape),0,1).astype('f2')
        n[0,-1,3]=.25
        if w>1:n[0,-1,0]=1.125
        actual,mochi=dispatch_pair(p,n,gain)
        expected,cells=reference(p.astype(float),n.astype(float),gain)
        np.testing.assert_allclose(np.fromfile(out/'moments','f4').reshape(cells.shape),cells,atol=.00001)
        # Direct reference gets one FP16 unit near unit white. The double oracle
        # also crosses different gamut-search branches near a channel boundary.
        np.testing.assert_allclose(actual,mochi,atol=2**-10,rtol=0)
        np.testing.assert_allclose(actual,expected,atol=2**-9,rtol=0)
        print('PASS',w,h,gain,'Mochi_max',np.max(np.abs(actual-mochi)),
              'Mochi_vs_double',np.max(np.abs(mochi-expected)),
              'port_vs_double',np.max(np.abs(actual-expected)),flush=True)
    failures = []
    for source, model, gain, pixel in gamut_boundaries():
        actual, mochi = dispatch_pair(source, model, gain)
        difference = np.abs(actual[:,:,:3].astype('f4') - mochi[:,:,:3].astype('f4'))
        maximum = float(difference.max())
        print('gamut crop', source.shape[:2], 'gain', gain, 'pixel_max', float(difference[pixel].max()),
              'crop_max', maximum, flush=True)
        if not np.all(difference <= 2**-10):
            failures.append((gain, pixel, maximum))
    if failures:
        raise AssertionError(f'Gamut crop exceeds original Mochi tolerance: {failures}')

if __name__=='__main__':
    main()
