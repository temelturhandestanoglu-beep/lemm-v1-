"""Replay archived *standard* CC_SILVER_AARDWOLD V3 2.00 RGBA8 results.

The controlled stripe geometry and input pixels are from arastirma/sade-v4/mochi
at 0fd3100e7dde7ee846a47f2370daf38501f117ec (ilkiki/analyze.py sequence,
stripe.py, ilkiki/second.py, depth42/depth.py). No network is evaluated here.
The source Vulkan test uses UNORM8. Converting codes to FP16 via /255 is a
post-filter experiment, not a native FP16 game capture or Silver Optimized.
The two original Actions ZIPs, named by numeric ID, are external inputs.
"""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
# (case, GitHub Actions artifact, archive hash, g2s hash, g2b hash)
CASES = [
    ('warm', 17985033994, 'da773cf0311b1997bcec336b4438882ed29973d188576316552f2c45c3e65946',
     'b22507c0488e72c358d30cebf6eca4059422076ebb4c3635c883d27d25b739d0',
     '4ab120952ca9d1279e37f63c402aa8f804169a411b61a51e10873955f99f2fde'),
    ('cool', 17989329368, 'a3778df28beb00e3164e561702e9a23b7afea00c82a095e66544ebd4ac40e43b',
     '22c6146464e8000c260a6eecd5d12bb1ca4ce10c9daffa77b4a2ac143495b3aa',
     '7b6dbe96c0be9a2fc2445a051cebf8d5a9104a1a4661c8496af81fb9508d1fb9'),
]
PAIR = {
    'renodx_il_sade.spv': '9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea',
    'renodx_il_sade_ga.spv': '78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71'
}
SILVER = '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'


def check(test, detail):
    if not test:
        raise ValueError(detail)


def planes(case, stripe):
    y, x = np.indices((320, 320))
    if case == 'warm':
        rgb = 32 + np.stack([x % 32, y % 32, (x ^ y) % 32], axis=-1)
        ink = (240, 190, 100)
    else:
        k = (x//5 + y//7) % 2
        r = np.where(y<112, 29, np.where(y<208, 83+(x//3+y//9)%16, 125+28*k))
        g = np.where(y<112, 32, np.where(y<208, 67+(x//7+y//3)%16, 98+23*k))
        b = np.where(y<112, 37, np.where(y<208, 48+(x//4+y//4)%8, 73+17*k))
        rgb = np.stack([r,g,b], axis=-1)
        ink = (48, 157, 239)
    def covered(t):
        return stripe & (x >= 32+8*t) & (x < 56+8*t) & (y >= 21) & (y < 300)
    control = ~np.logical_or.reduce([covered(t) for t in range(8)])
    prev = np.zeros_like(control)
    for t in range(8):
        fg = covered(t)
        src = np.full((320,320,4), 255, dtype='u1')
        src[...,:3] = rgb
        src[fg,:3] = ink
        flow = np.zeros((320,320,2), dtype='<f2')
        if t:
            flow[fg,0] = -8
        z = np.where(fg, .25, .75).astype('<f4')
        yield src, flow, z, prev & ~fg, control
        prev = fg


def fp(arr):
    return (arr.astype('f4') / 255).astype('<f2')


def scenes(root=ROOT):
    for case, ident, pin, event_sha, bare_sha in CASES:
        path = Path(root) / f'{ident}.zip'
        check(sha256(path.read_bytes()).hexdigest() == pin, 'artifact hash')
        with ZipFile(path) as z:
            a, b = [json.loads(z.read(d+'/record.json')) for d in ('a','b')]
            for doc in (a,b):
                check(doc['model']=='silver' and doc['weights']==SILVER and doc['pair']==PAIR,
                      'wrong model or V3 shaders')
            for scene, expected in [('stripe', event_sha), ('bare', bare_sha)]:
                key = 'g2'+scene[0]
                for doc in (a,b):
                    check(['v3','2',scene,'normal','gain',key] in doc['jobs'], 'expected V3 2.00')
                    row = doc['blocks'][key]
                    check(row['rgba_sha256']==expected, 'wrong output record')
                    check([m[:4] for m in row['measurements']] ==
                          [[t, 1+(t==0), 153*(1+(t==0)), t] for t in range(8)], 'network schedule')
                    check(row['guide']==[dict(t=t,present=1,bound=0,used=0,path=0)
                                          for t in range(8)], 'depth mode')
                raw = z.read('a/'+key+'.rgba')
                check(sha256(raw).hexdigest()==expected, 'original capture')
                out = np.frombuffer(raw, dtype='u1').reshape(8,320,320,4)
                frames = []
                for t,(src,flow,depth,truth,control) in enumerate(planes(case,scene=='stripe')):
                    check(sha256(depth).hexdigest()==row['depth_frame_sha256'][t], 'depth alignment')
                    check(sha256(out[t]).hexdigest()==row['frame_sha256'][t], 'output alignment')
                    check((out[t,...,3]==255).all(), 'alpha')
                    delta = int(np.any(out[t,:,:,:3]!=src[:,:,:3],axis=-1).sum())
                    check(row['measurements'][t][4:]==[delta,int(out[t,:,:,0].min()),
                                                       int(out[t,:,:,0].max())], 'source alignment')
                    frames.append((bool(t),False,fp(src),fp(out[t]),flow,depth,truth,control))
                yield f'silver_{case}_{scene}',frames


def measure(archive, simulate):
    # Crop after inference only. Check the same ROI in all runs.
    data = dict(scenes(archive))
    report = {}
    for case in ('warm','cool'):
        bare = data['silver_'+case+'_bare']
        stripe = data['silver_'+case+'_stripe']
        goal = np.stack([f[3] for f in bare])[:, :, 4:-4, :3].astype('f4')
        truth = np.stack([f[6] for f in stripe])[:, :, 4:-4]
        second = np.zeros_like(truth)
        second[1:] = truth[:-1]
        control = np.stack([f[7] for f in stripe])[:, :, 4:-4]
        for x in (0,1,2,3):
            frames = [tuple(f[:2])+tuple(a[:,x:x+316] for a in f[2:]) for f in stripe]
            roi = (slice(None),slice(None),slice(4-x,316-x),slice(0,3))
            raw = np.stack([f[3] for f in frames])[roi]
            ref = simulate(frames,1)[roi]
            # All inputs have identical ROI; no extra network invocation.
            if x==0:
                unshifted = ref
            check(np.array_equal(ref,unshifted),'changed 1x1 crop')
            row = report[f'{case}_offset{x}'] = {}
            for step in (0,1,2,4):
                out = raw if step==0 else ref if step==1 else simulate(frames,step)[roi]
                err = np.abs(out.astype('f4')-goal)
                delta = (out!=ref).any(axis=-1)
                row[step] = dict(changed=int(delta.sum()), first_changed=int(delta[truth].sum()),
                    control_changed=int(delta[control].sum()), first_mae=float(err[truth].mean(dtype='f8')),
                    second_mae=float(err[second].mean(dtype='f8')), first_n=int(truth.sum()), second_n=int(second.sum()))
    return report


if __name__=='__main__':
    import sys
    sys.path.insert(0, str(ROOT))
    from oracle import simulate
    results=measure(Path(sys.argv[1]), simulate)
    print(json.dumps(results,indent=2))
