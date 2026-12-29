"""Independent no-strip holdout for look_cap223. Fixed at seed 792319 before first run.

Three scenes. No injection, depth, temporal noise or game assets. Every scene
starts fresh. Exactly one positive chromatic edit per material per slot call.
"""
from pathlib import Path
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

import origin223 as probe
import look_cap223 as cap
from origin223 import W, H, WEIGHTS, once, sha

SEED = 792319


def scenes():
    rng = np.random.default_rng(SEED)
    y,x = np.indices((H,W))
    for i,shape in enumerate(['inclined','reversed','curved']):
        center = int(rng.integers(43,86))
        slope = rng.uniform(.12,.46) * (-1 if i==1 else 1)
        d = x-center+slope*(y-36)
        if i==2:
            d = d + .014*(y-36)**2
        rgb = np.stack([rng.integers(22,75,3),rng.integers(156,216,3)]).astype('u1')
        image = rgb[((d>=0) ^ (i==1)).astype(int)]
        edit = rng.integers(5,16,(2,3))
        yield shape, image, edit, dict(center=center, slope=slope, rgb=rgb.tolist(), edit512=edit.tolist())


def compile_stage(tmp):
    # Use the same host as origin223. Replace only its synthetic game image.
    probe.fixture(tmp)
    path = tmp/'stage218.inc'
    src = once(path.read_text(), 'Tap* stages;', 'uint8_t hold223[W*H*3];\nTap* stages;')
    src = once(src,'p[0] = p[1] = p[2] = x < 64 ? 40 : 150;', 'std::memcpy(p, hold223+3*(y*W+x), 3);')
    path.write_text(src)
    path = tmp/'check.cpp'
    read = '''    std::ifstream input(argv[4], std::ios::binary);
    input.read(reinterpret_cast<char*>(hold223),sizeof hold223);
    require(input.good(), "bad holdout frame");
    Gpu gpu;'''
    path.write_text(once(path.read_text(),'    Gpu gpu;',read))
    subprocess.run([os.getenv('CXX','g++'),'-std=c++20','-pthread','-O1','-DCAPTURE',
                    '-I',os.getenv('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
                    '-I',probe.CORE,'-I',probe.BASE,'-I',probe.T,
                    'check.cpp','probe.cpp','-l:libvulkan.so.1','-o','hold'],cwd=tmp,check=True)


def execute(tmp, folder, shape, image, edit, info):
    # The stand-in observes only the proxy. It receives no edge coordinates.
    def vec(v):
        return 'vec3('+','.join(map(str,v))+')/512.'
    net = (tmp/'probe.comp').read_text().split('    // A small chromatic')[0]
    net += '    vec3 edit = x.g < .46 ? '+vec(edit[0])+' : '+vec(edit[1])+';\n'
    net += '    imageStore(dst,p,vec4(clamp(x.rgb+edit,0.,1.),x.a));\n}\n'
    (tmp/'material.comp').write_text(net)
    subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3','material.comp','-o','material.spv'],
                   cwd=tmp,check=True)
    (tmp/'game').write_bytes(image.tobytes())
    info.update(stand_in=sha((tmp/'material.spv').read_bytes()),input=sha(image.tobytes()))
    for label in ['spv','capped']:
        dest = folder/(shape+'-'+label)
        prior = None
        for i in range(2):
            p = subprocess.run([tmp/'hold',tmp/'material.spv',tmp/label,dest,tmp/'game'],cwd=tmp,
                               stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            if p.returncode or re.search(r'Validation Error|VUID-|SYNC-HAZARD',p.stdout):
                raise RuntimeError(p.stdout[:4000])
            data = dest.read_bytes()
            if prior is not None and prior!=data:
                raise ValueError('holdout repeat mismatch')
            prior = data
        info[label] = sha(data)
        print(shape,label,info[label],flush=True)


def run_all(tmp, with_renodx=True):
    compile_stage(tmp)
    if with_renodx:
        probe.compile_renodx(tmp)
    meta = cap.compile_test(tmp)
    meta.update(seed=SEED,repeats=2,binary=sha((tmp/'hold').read_bytes()),scenes={})
    for shape,image,edit,info in scenes():
        execute(tmp,tmp,shape,image,edit,info)
        meta['scenes'][shape] = info
    (tmp/'holdout.json').write_text(json.dumps(meta,indent=2)+'\n')


def read(path,image):
    stream = io.BytesIO(path.read_bytes())
    def frame(n):
        raw = stream.read(n*W*H)
        a = np.frombuffer(raw,'<f2' if n==8 else 'u1').reshape(H,W,-1)
        if not np.isfinite(a).all():
            raise ValueError('non-finite holdout pixels')
        return a
    captures = {}
    for p in range(3):
        for dual in (0,1):
            for s in (2,3):
                for i in range(probe.LENGTH):
                    pre = []
                    for slot in ([0,1] if i==0 else [i%2]):
                        if stream.read(1)!=bytes([slot]):
                            raise ValueError('slot')
                        pre += [frame(8),frame(8)]
                    sade,look,game,out = frame(8),frame(8),frame(3),frame(3)
                    if not np.array_equal(image,game):
                        raise ValueError('different source')
                    raw = sha(b''.join(a.tobytes() for a in pre))
                    state = (raw,sha(sade.tobytes()),sha(look.tobytes()),out)
                    captures[p,dual,s,i] = state
                    if raw != captures[0,0,2,i][0] or state[1]!=captures[0,0,s,i][1]:
                        raise ValueError('different network I/O or Sade across profiles')
    if stream.read():
        raise ValueError('trailing bytes')
    return captures


def summary(tmp,folder):
    meta = json.loads((tmp/'holdout.json').read_text())
    rows = []
    for shape,image,_,info in scenes():
        names = ['spv','capped']
        paths = [tmp/(shape+'-'+name) for name in names]
        for name,path in zip(names,paths):
            if sha(path.read_bytes())!=meta['scenes'][shape][name]:
                raise ValueError('capture mismatch')
        old,new = [read(path,image) for path in paths]
        for key,b in old.items():
            p, dual, s, i = key
            trial = new[key]
            if trial[:2]!=b[:2]:
                raise ValueError('network or Sade changed')
            if not dual:
                if b[2]!=trial[2] or b[3].tobytes()!=trial[3].tobytes():
                    raise ValueError('Dual off drift')
                continue
            c = old[p,0,s,i][3]
            mb,db = cap.measure(b[3],c)
            mk,dk = cap.measure(trial[3],c)
            row = dict(scene=shape,profile=p,strength=s,frame=i,newDark=(dk<np.minimum(db,0)).sum(),
                       newWhite=(dk>np.maximum(db,0)).sum(),RGBDrift=np.any(trial[3]!=c,axis=2).sum(),
                       Hratio=mk['H']/mb['H'] if mb['H'] else None,
                       Eratio=mk['E']/mb['E'] if mb['E'] else None)
            row.update({'old_'+k:v for k,v in mb.items()})
            row.update({'cap_'+k:v for k,v in mk.items()})
            rows.append(row)
    with (folder/'hold.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    meta.update(tool=sha(Path(__file__).read_bytes()), csv=sha((folder/'hold.csv').read_bytes()))
    (folder/'hold.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    for key in list(os.environ):
        if key.startswith('NR_'):
            del os.environ[key]
    os.environ['NR_RDX_DIRECT_READBACK']='1'
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        run_all(tmp)
        summary(tmp,Path(sys.argv[1]))
