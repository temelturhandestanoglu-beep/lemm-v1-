"""Local Vulkan V3 diagnostic. Only the scratch display write exports observations."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
FAST = ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
CORE = ROOT/'third_party/mochizuki/windows/src/core'
SCENES = ('object_depth','object_plain','shadow_depth','shadow_plain')
MASKS = ('both','centre','around')
LEVELS = (0,1,20)
SIZE = 11*8*4*4


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def call(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def probe(source):
    # No new image access. The two slow loops already have e and the five comparisons.
    def edit(a,b,n=1):
        nonlocal source
        assert source.count(a)==n, a
        source=source.replace(a,b)
    edit('float g_here = 0.0,', 'int contact_flags = 0, contact_motion = 0;\nfloat g_here = 0.0,')
    edit('    float fits = 0.0;', '''    contact_flags = (now_at(g_place[0]).a >= 0.999 ? 1 : 0)
                    + (usable_around(3u,p) > 0.998 ? 2 : 0) + (usable ? 4 : 0);
    float fits = 0.0;''')
    old='change = max(change, max(e.r, max(e.g, e.b)));'
    edit(old, old+''' contact_motion |= 1;
            if (max(e.r,max(e.g,e.b)) > 0.5/255.) contact_motion |= (k==0 ? 2 : 4);''',2)
    old='        imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));'
    edit(old,'''        if (in_group()) {
            int opening = (g_new>0. ? 1 : 0) + (g_new>=1. ? 2 : 0) + (g_line>0 ? 4 : 0);
            o = (vec3(8.)+vec3(contact_flags,opening,contact_motion))/15.;
        }
'''+old)
    return source


def decode(key,codes):
    scene,mask,level=key
    assert len(codes)==3*SIZE and re.fullmatch('[89abcdef]+',codes)
    vals=tuple(int(c,16)-8 for c in codes)
    rows=list(zip(vals[::3],vals[1::3],vals[2::3],strict=True))
    assert all(a in (0,1,2,7) and g in (0,4,5,7) and d in (0,1,3,5,7) for a,g,d in rows)
    centre=int(level!=0 and mask!='around')
    around=int(level!=0 and mask!='centre')
    expected=1+2*centre+4*around
    counts=Counter(rows)
    def n(fn):
        return sum(k for (a,g,d),k in counts.items() if fn(a,g,d))
    data=dict(n=SIZE,input_centre=centre,input_around=around,
              centre_pass=n(lambda a,g,d:a&1),region_pass=n(lambda a,g,d:a&2),
              usable=n(lambda a,g,d:a==7),new=n(lambda a,g,d:g&1),
              full=n(lambda a,g,d:g&2),new_low_trust=n(lambda a,g,d:g&1 and not a&1),
              slow_read=n(lambda a,g,d:d&1),seen_centre=n(lambda a,g,d:d&2),
              seen_around=n(lambda a,g,d:d&4),
              read_mismatch=n(lambda a,g,d:d and d!=expected),
              hist={f'{a}{g}{d}':count for (a,g,d),count in sorted(counts.items())},
              sha256=hashlib.sha256(codes.encode()).hexdigest())
    return data,rows


def parse(text):
    if re.search('Validation Error|SYNC-HAZARD|VUID-| ERROR',text):
        raise RuntimeError(text[-1800:])
    assert text.splitlines().count('CDONE 864')==1
    device,=re.findall('^DEVICE (.+)$',text,re.M)
    samples={}
    raw={}
    for line in text.splitlines():
        if not line.startswith('CONTACT '):continue
        _,scene,mask,shade,codes=line.split()
        key=SCENES[int(scene)],MASKS[int(mask)],int(shade)
        name='/'.join(map(str,key))
        assert key not in raw
        samples[name],raw[key]=decode(key,codes)
    assert set(raw)=={(s,m,v)for s in SCENES for m in MASKS for v in LEVELS}
    # A zero-amplitude shadow changes no RGB, vector or depth value.
    for scene in SCENES[2:]:
        assert all(raw[scene,'both',0]==raw[scene,m,0] for m in MASKS)
    pairs={}
    def pair(k,a,b):
        # Compare diagnostic bits at the same (frame,x,y), never across pooled rates.
        diffs=Counter()
        for (t,g,d),(v,h,e) in zip(raw[a],raw[b],strict=True):
            diffs['centre_pass']+=int(bool((t^v)&1))
            diffs['new']+=int(bool((g^h)&1))
            diffs['new_or_centre_pass']+=int(bool(((t^v)|(g^h))&1))
            diffs['full']+=int(bool((g^h)&2))
            diffs['read_or_change']+=int(d!=e)
        pairs[k]=dict(diffs)
    for m in MASKS:
        for v in LEVELS:
            for mode in ('depth','plain'):
                pair(f'object_shadow/{mode}/{m}/{v}',('object_'+mode,m,v),('shadow_'+mode,m,v))
            for kind in ('object','shadow'):
                pair(f'depth_plain/{kind}/{m}/{v}',(kind+'_depth',m,v),(kind+'_plain',m,v))
        for s in SCENES:
            for v in LEVELS[1:]:
                pair(f'zero_vs_nonzero/{s}/{m}/{v}',(s,m,0),(s,m,v))
    for s in SCENES:
        for v in LEVELS:
            pair(f'centre_around/{s}/{v}',(s,'centre',v),(s,'around',v))
    return dict(driver=device,samples=samples,pairs=pairs)


def run(tmp,base):
    def sources():
        return {f:sha(D/f) for f in ['contact.cpp','contact.py','../lab/make.py','../lab/test.cpp','../v3.sha256']}
    hashes=sources()
    call('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    call(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    cpp=(D.parent/'lab/test.cpp').read_text().split('int main(')[0]
    assert cpp.count('void paintLab(')==1
    (tmp/'lab.inc').write_text(cpp.replace('void paintLab(','void paintUnused('))
    headers=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    call('g++','-std=c++20','-O2','-pthread','-I'+headers,'-I'+str(CORE),'-I'+str(tmp),'-Itests',
         D/'contact.cpp',CORE/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'contact')
    def compile_shader(src,out,*flags):
        call('glslangValidator','-V','--target-env','vulkan1.3',*flags,'-I'+str(FAST),src,'-o',out)
        call('spirv-val','--target-env','vulkan1.3',out)
    obs=tmp/'diagnostic'
    obs.mkdir()
    control={p.name:sha(p) for p in sorted(base.glob('*.spv'))}
    for file in control:shutil.copy(base/file,obs/file)
    src=tmp/'contact.comp'
    src.write_text(probe((FAST/'il.comp').read_text()))
    shaders=dict(diagnostic=sha(src),v3=sha(FAST/'il.comp'))
    for tag,defs in [('',()),('_ga',('-DNR_STYLE_GRADE_CLOSED',))]:
        file='renodx_il_sade'+tag+'.spv'
        compile_shader(FAST/'il.comp',tmp/file,'-DLEMMY_SADE',*defs)
        assert sha(tmp/file)==control[file],file
        compile_shader(src,obs/file,'-DLEMMY_SADE',*defs)
        shaders[file]=sha(obs/file)
    env={k:v for k,v in os.environ.items() if not k.startswith('NR_')}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    out=dict(scope='local CPU Vulkan, V3 decision masks, strength 3.00',frames=1728,
             clips=144,frames_per_clip=12,pixels_per_condition=SIZE,inputs=hashes,
             compiler=subprocess.check_output(['glslangValidator','--version'],text=True).splitlines()[0],
             control=control,programs=shaders,runs={})
    for name,flags in [('base',()),('alt',('-DALTERNATE_EDIT',))]:
        net=tmp/'net.spv'
        compile_shader('tests/fast217.comp',net,*flags)
        shaders[name]=sha(net)
        proc=subprocess.run([tmp/'contact',net,base,obs],cwd=ROOT,env=env,text=True,
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if proc.returncode:raise RuntimeError(proc.stdout[-1500:])
        out['runs'][name]=parse(proc.stdout)
        print(name,'complete',flush=True)
    assert hashes==sources() and control=={p.name:sha(p) for p in base.glob('*.spv')}
    call('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    return out


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
    with tempfile.TemporaryDirectory() as folder:
        data=run(Path(folder),Path(sys.argv[1]).resolve())
    (D/'evidence/contact.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
