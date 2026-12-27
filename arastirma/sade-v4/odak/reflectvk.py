"""Compile both accepted training fits. Check the complete one-channel bank in two slots."""
import os,re,sys,tempfile
from pathlib import Path
import fastpair as f
import orbitbandprobe as ob
from summary import D,read,write,sha
import numpy as np
g,b,bank=ob.g,ob.b,ob.bank
NAMES=('zero','low')
FIELDS=('colour','rgb')


def weights(name):
    row=read('orbitband')['trials'][name][-1]
    assert name in NAMES and row['passed'] and b.valid(row['w'])
    return np.array(row['w'])


def program(src,w):
    assert f.DIGEST(src.encode())==f.CLEAN
    body=f.share(src)
    for key,values in [('greyG',w[:16]),('hueB',w[17:23]),('hueF',w[23:29])]:
        items=iter(values)
        body,n=re.subn(r'('+key+r'\+=)-?[0-9.]+\*',lambda m:m[1]+str(float(next(items)))+'*',body)
        assert n==len(values)
    extra=f"""    precise float denB=dot(ag,ag)+dot(bg,bg)+{b.TAU};
    precise vec3 reflectedB=((2.*dot(ag,bg))*bg-dot(bg,bg)*ag)/denB;
    greyG+={w[16]}*(((reflectedB.r+reflectedB.g)+reflectedB.b)/3.);
    hueB+={w[29]}*reflectedB;
"""
    return f.replace(body,f.TONE,extra+f.TONE)


def build(tmp,src,key):
    text=program(src,weights(key))
    full=f.static_cost(src,text)
    kernel=f.orchard.band.joint.extract(text)
    kernel=f.replace(kernel,'#version 460','#version 460\n#extension GL_EXT_control_flow_attributes : require')
    path=tmp/(key+'.comp')
    path.write_text(kernel)
    binary=tmp/(key+'.spv')
    f.command(['glslangValidator','-V','--target-env','vulkan1.3',path,'-o',binary])
    f.command(['spirv-val','--target-env','vulkan1.3',binary])
    return dict(cost=full,source=f.DIGEST(text.encode()),kernel=sha(path),spv=sha(binary))


def prepare(clip,moves):
    points=np.broadcast_to(clip,(1+len(moves),*clip.shape)).copy()
    points[1:,:,1:]+=np.asarray(moves)[:,None]
    assert points.min()>=0 and points.max()<=1020
    pts=(points.reshape(-1,3,3)/1020.).astype(np.float32)
    rows=np.zeros((2,len(pts),8,4),np.float32)
    rows[:,:,:3,:3]=pts
    rows[1,:,0,3]=1.
    rows[:,:,3]=np.nan
    rows[:,:,4,:3]=np.diff(pts,axis=1).transpose(1,0,2)
    rows[:,:,5,:3]=rows[:,:,4,:3]
    rows[:,:,6,3]=1.
    return rows


def events(a,c,masks):
    return dict(colour=int(((g.old.delta(a,c)>1)&masks['colour']).sum()),
                rgb=int(((abs(a-c).max(-1)>1)&masks['rgb']).sum()))


def sums(byte,labels):
    z=byte.reshape(7,bank.N,3)
    return {k:sum(r[k] for r in [events(z[0],c,m)for c,m in zip(z[1:],labels,strict=True)])for k in FIELDS}


def pins():
    return {**ob.sources(),**f.input_hashes(),**{k:sha(D/k)for k in ('test_reflectvk.py','reflectvk.py',
            'REFLECTVK-PLAN.md','evidence/orbitbandprobe.json','evidence/fastpair.json')}}


def run(tmp,path):
    src=path.read_text()
    exe=tmp/'parity'
    f.command(['g++','-std=c++20','-I',os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
               D/'parity.cpp','-l:libvulkan.so.1','-o',exe])
    methods={k:build(tmp,src,k)for k in NAMES}
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    sample=patches[:,:,1,1]
    first=g.old.quant(g.old.v3(patches/1020.))
    logs={}
    for idx,(label,moves) in enumerate(zip(bank.CASES,bank.MOVES,strict=True)):
        masks=[]
        for step in moves:
            trial=patches.copy()
            trial[:,1:,1,1]+=step
            masks.append(g.masks(first,g.old.quant(g.old.v3(trial/1020.))))
        rows=prepare(sample,moves)
        rows.tofile(tmp/'input.bin')
        x,p,q=(np.rint(rows[0,:,:3,:3].astype(float)*1020.)/1020.).transpose(1,0,2)
        M,H=b.design(x,p,q)
        section=logs[label]=dict(input=sha(tmp/'input.bin'),reports={})
        for key in NAMES:
            ref=q+g.rgb.protect(q,b.output(M,H,weights(key)))
            vk=f.evaluate(tmp,exe,key,rows)
            assert np.array_equal(vk[0].view('u4'),vk[1].view('u4'))
            rec=section['reports'][key]=dict(slots_equal=True,output=f.DIGEST(vk.tobytes()),
                cpu=sums(g.old.quant(ref),masks),gpu=sums(g.old.quant(vk[0]),masks))
            start=bank.N if idx else 0
            diff=abs(ref[start:]-vk[0,start:])*255.
            i,j=map(int,np.unravel_index(diff.argmax(),diff.shape))
            rec.update(channels=2*int(diff.size),over=2*int((diff>f.LIMIT).sum()),peak=float(diff.max()),
                       at=[start+i,j],cpu_value=float(ref[start+i,j]),gpu_value=float(vk[0,start+i,j]),
                       half=2*int((ref[start:].astype('f2')!=vk[0,start:].astype('f2')).sum()),
                       byte=2*int((g.old.quant(ref[start:])!=g.old.quant(vk[0,start:])).sum()))
            print(key,label,rec['over'],rec['peak'],rec['half'],rec['byte'],rec['gpu'],flush=True)
    return dict(sources=pins(),methods=methods,driver=f.orchard.DEVICE,slots=2,strength=3.,limit=f.LIMIT,logs=logs)


def verify(d):
    assert d['sources']==pins()and d['driver']==f.orchard.DEVICE and d['limit']==.0001==f.LIMIT
    assert d['slots']==2 and d['strength']==3. and tuple(d['logs'])==tuple(bank.CASES)
    prior=read('orbitbandprobe')['rows']
    assert tuple(d['methods'])==NAMES
    for key in NAMES:
        n=0
        for label,part in d['logs'].items():
            r=part['reports'][key]
            n+=r['channels']
            assert r['slots_equal'] and 0<=r['over']<=r['channels'] and 0<=r['byte']<=r['half']<=r['channels']
            assert r['peak']==abs(r['cpu_value']-r['gpu_value'])*255.
            assert (r['peak']>f.LIMIT)==bool(r['over'])
            for k in FIELDS:
                assert r['cpu'][k]==prior[label][key][k]['byte_'+k]
                assert abs(r['cpu'][k]-r['gpu'][k])<=3*sum(s['reports'][key]['byte'] for s in d['logs'].values())
        assert n==19*bank.N*3*2
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        with tempfile.TemporaryDirectory()as folder:doc=run(Path(folder),Path(sys.argv[1]))
        assert verify(doc)
        write('reflectvk',doc)
    elif len(sys.argv)>1:raise SystemExit('Plum clean shader required')
    assert verify(read('reflectvk'))
