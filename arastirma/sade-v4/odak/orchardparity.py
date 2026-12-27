"""23. seri. İki kırılma ve yenilik izdüşümü için on üçüncü bağımsız banka."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
sys.dont_write_bytecode=True
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import boughparity as bough
from boughparity import band,grove,crown,spectrum,support,old,pair_changes,glade
from parity import F32,HERE,ROOT,LIMIT,sha
from residualparity import evaluate

NAMES=('olive','cherry','plum','quince')
BANKS=(*bough.BANKS,bough.EXTRA)
EXTRA='orchard'
ORCHARD_SEED=2308163
KNOTS=np.array([-24,-6,0,6,24],F32)
OFFSETS=np.array([-2.,-1.,-2.**-13,-2.**-24,0.,2.**-24,2.**-13,.5],F32)
STATES=np.array([(0.,1.,0.),(0.,.5,0.),(.5,1.,0.),(1.-2.**-13,1.,0.),
                 (1.,1.,0.),(0.,0.,0.),(0.,1.,1.),(.5,.5,1.)],F32)
DIRECTIONS=np.array([-32.,32.],F32)
SHAPE=(5,5,3,3,3,2,len(OFFSETS),len(STATES),2)
COUNT=int(np.prod(SHAPE))
PREVIOUS='cc1ae421c40258aad2469322cd081c9be2088f55d16987875d6eafa3a700dafb'
PIN='dd31db4ef7873f8533c889f56c70466606cf1b300b82199d611b44629fcd33d2'
DEVICE=bough.DEVICE
OUT=HERE/'evidence/parity_orchard.json'


def knot(k,side):
    # FP32 farkını gerçekten değiştiren en yakın alt ve üst giriş.
    x=np.array([52.,13.,90.,6.,24.],F32)[k]/255.
    a=KNOTS[k]/255.
    y=x+a
    assert np.all(y-x==a)
    for _ in range(8):
        m=(side!=1)&(y-x==a)
        if not m.any():break
        y[m]=np.nextafter(y[m],(side[m]==2).astype(F32))
    assert np.all(np.sign((y-x)-a)==side-1)
    return x,y


def orchard_samples():
    rng=np.random.default_rng(ORCHARD_SEED)
    index=np.indices(SHAPE[:-1]).reshape(len(SHAPE)-1,-1)
    k,l,ch,adj,side,direction,offset,state=index
    i=np.arange(len(k))
    u,v= (ch+1)%3,(ch+2)%3
    x=np.zeros((len(k),3),F32)
    p,q=x.copy(),x.copy()
    x[i,ch],p[i,ch]=knot(k,adj)
    q[i,ch]=p[i,ch]
    x[i,u],q[i,u]=knot(l,side)
    p[i,u]=x[i,u]
    x[i,v]=rng.integers(118,138,len(i)).astype(F32)/255.
    gap,age,usable=STATES[state].T
    c=1.-.4*gap
    t=DIRECTIONS[direction]/255.
    past=rng.uniform(-.5,.5,x.shape).astype(np.float16)
    change=rng.choice(np.array([-1.,0.,.5/255.,3./255.],F32),len(i))
    rows=np.zeros((2,len(i),2,8,4),F32)
    rows[...,3,:]=np.nan
    for slot,r in enumerate(rows):
        # Seçili iki kanalda a*b=0. Kalan kanalda f=t, f·(other-c*f)=d*t².
        other_f=(q[i,u]-p[i,u])if slot else (p[i,ch]-x[i,ch])
        ratio=1.+(other_f*other_f)/(t*t)
        other=(c*ratio+OFFSETS[offset])*t
        p[i,v]=x[i,v]+(other if slot else t)
        q[i,v]=p[i,v]+(t if slot else other)
        f=q-p if slot else p-x
        r[...,:3,:3]=np.stack((x,p,q),axis=1)[:,None]
        r[...,0,3]=slot
        r[...,1,3]=gap[:,None]
        r[...,2,3]=age[:,None]
        r[...,4,:3]=f[:,None]
        r[...,5,:3]=np.stack((f,past),axis=1)
        r[...,6,3]=2.*usable[:,None]-1.
        r[...,7,0]=change[:,None]
    return rows.reshape(2,COUNT,8,4)


def banks():
    yield from bough.banks()
    yield EXTRA,orchard_samples()


def partitions():
    sides=('below','exact','above')
    labels=(('a_knot',KNOTS),('v_knot',KNOTS),('axis',('RGB','GBR','BRG')),
            ('a_side',sides),('v_side',sides),('direction',DIRECTIONS),
            ('offset',OFFSETS),('state',tuple('/'.join(str(v)for v in z)for z in STATES)),
            ('past',('same','unrelated')))
    grid=np.arange(COUNT).reshape(SHAPE)
    return {key:{str(v):grid.take(i,axis=dim).ravel()for i,v in enumerate(entries)}
            for dim,(key,entries)in enumerate(labels)}


def prior_record():
    assert sha(bough.OUT)==PREVIOUS
    assert sha(HERE/'boughparity.py')=='40c593c499a958f0981e31969306c71c07204f61f35b06e7dc58bd3f1d9ec639'
    assert sha(HERE/'test_boughparity.py')=='422cffae66347994ca3395ba06b6b91bac3335d661782f18e3267b40d15bedeb'
    prior=json.loads(bough.OUT.read_text())
    assert prior['phase']=='bough' and prior['strength']==3. and prior['driver']==DEVICE
    assert prior['grouped'] and prior['limit_rgb8']==LIMIT==.0001
    assert prior['sha256'][bough.EXTRA]==bough.PIN
    assert all(prior['sha256'][key]==h for key,h in bough.inputs().items())
    return prior


def inputs():
    prior=prior_record()
    hashes=bough.inputs()
    hashes['bough_record']=PREVIOUS
    region=json.loads((HERE/'evidence/regiontail.json').read_text())
    for k,v in region['pins'].items():
        hashes[k]=sha(HERE/k)
        assert hashes[k]==v,k
    for k in ('orchardplan.py','orchardmodel.py','orchardshader.py','orchardparity.py','test_orchardparity.py',
              'evidence/regiontail.json','ORCHARD-PLAN.md'):
        hashes[k]=sha(HERE/k)
    for k,path in (('test','orchardparity.py'),('candidate','orchardmodel.py'),('shader','orchardshader.py')):
        hashes[k]=hashes[path]
    assert all(hashes[k]==prior['sha256'][k]for k in ('runner','base','reader','jointparity','bandparity'))
    return hashes


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"orchardshader.py",tmp],cwd=ROOT,check=True)
    exe=tmp/"parity"
    inc=os.environ.get("LEMMYLEVNI_VULKAN_HEADERS","/usr/include")
    subprocess.run(["g++","-std=c++20","-I",inc,HERE/"parity.cpp","-l:libvulkan.so.1","-o",exe],check=True)
    kernels={}
    for n in NAMES:
        clean=tmp/(n+"_clean.comp")
        shader,spv=tmp/(n+".comp"),tmp/(n+".spv")
        shader.write_text(band.joint.extract(clean.read_text()))
        subprocess.run(["glslangValidator","-V","--target-env","vulkan1.3",shader,"-o",spv],check=True)
        subprocess.run(["spirv-val","--target-env","vulkan1.3",spv],check=True)
        kernels[n]=dict(clean=sha(clean),kernel=sha(shader),spirv=sha(spv))
    assert len({r["spirv"]for r in kernels.values()})==4
    return exe,kernels


def reference(model,key,slot,r):
    x,p,q=(r[:,i,:3]for i in range(3))
    params=dict(slot=slot,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4],
                usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
    values=model.pic(x,p,q,**params)
    assert tuple(values)==NAMES and all(z.dtype==F32 and z.shape==x.shape for z in values.values())
    if key=="measured":
        unknown=model.pic(x,p,q,**{**params,"change":-1.})
        for name in NAMES:
            assert not np.array_equal(values[name],unknown[name]),(name,slot)
    checks={}
    if key=="disabled":
        # Geçersiz geçmişin içeriği hiçbir yöntemi etkilememeli. Kullanılabilirlik
        # bitinin kendisi n>0 ve b<1 iken yeni yüzey hesabının girdisi.
        same=model.pic(x,p,q,**{**params,"past":params["raw"]})
        neutral=model.pic(x,p,q,**{**params,"past":params["raw"],"usable":True})
        for name in NAMES:
            np.testing.assert_array_equal(values[name],same[name])
            check=(r[:,2,3]==0.)|(r[:,1,3]==1.)
            if name in NAMES[::2]:check[:]=True
            np.testing.assert_array_equal(values[name][check],neutral[name][check])
            checks[name]=dict(fixed_channels=int(3*check.sum()),
                              same_history=pair_changes(values[name],same[name]),
                              enabled_neutral=pair_changes(values[name],neutral[name]))
    return values,checks


def annotate(key,r,expected,actual,score):
    bough.annotate(key,r,expected,actual,score)
    if key==EXTRA:
        for tag,sections in partitions().items():
            parts=score[tag]={}
            for label,ids in sections.items():
                parts[label]=band.subtotals([crown.compare(r[ids],expected[ids],actual[ids])])


def summarize(row):
    previous=bough.summarize(row)
    previous['first_twelve']=previous.pop('overall')
    return dict(**previous,orchard=band.subtotals(row[EXTRA]),
                overall=band.subtotals([s for k in (*BANKS,EXTRA)for s in row[k]]))


def masks(r):
    b,n,usable=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
    fresh=(b==0.)&(n>0.)
    return dict(gap0=b==0.,fresh=fresh,gap1=b==1.,usable0=(b==0.)&usable,
                early=fresh&~usable,late=fresh&usable,age0=n==0.,usable=usable)


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import orchardmodel as model
    exe,results=compile_all(tmp)
    drivers=set()
    for key,rows in banks():
        rows.setflags(write=False)
        path=tmp/"samples.bin"
        rows.tofile(path)
        hashes[key]=sha(path)
        assert hashes[key]==(PIN if key==EXTRA else previous["sha256"][key]),key
        expected,checks=zip(*(reference(model,key,s,r)for s,r in enumerate(rows)),strict=True)
        zero=(rows[:,:,1,3]==0.)&(rows[:,:,2,3]==0.)
        identity=np.all(rows[:,:,:3,:3]==rows[:,:,0:1,:3],axis=(2,3))
        pairs={}
        for n in NAMES:
            out=tmp/"out.bin"
            slots,driver=evaluate(exe,tmp/(n+".spv"),path,out,rows,[p[n]for p in expected])
            drivers.add(driver)
            actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
            for s,score in enumerate(slots):
                annotate(key,rows[s],expected[s][n],actual[s,:,3,:3],score)
            for s,(r,slot) in enumerate(zip(rows,slots,strict=True)):
                vk=actual[s,:,3,:3]
                cpu=expected[s][n]
                fixed=identity[s]
                entry=slot["invariants"]=dict(identity_channels=3*int(fixed.sum()),
                    identity_numpy=int(np.count_nonzero(cpu[fixed]!=r[fixed,0,:3])),
                    identity_vulkan=int(np.count_nonzero(vk[fixed]!=r[fixed,0,:3])))
                if key=="disabled":slot["disabled"]=checks[s][n]
                if key in (glade.EXTRA,bough.EXTRA,EXTRA):
                    # Parçalı güvenli geçersiz ve tam boşluklu geçmişte aynı
                    # girdinin farklı iki geçmişi birbirine eş olmalı.
                    invalid=(r[::2,6,3]<0.)|(r[::2,1,3]==1.)
                    entry["unused_channels"]=3*int(invalid.sum())
                    for tag,arr in (("numpy",cpu),("vulkan",vk)):
                        entry["unused_"+tag]=int(np.count_nonzero(arr[::2][invalid]!=arr[1::2][invalid]))
                if key==grove.EXTRA:
                    grid=vk.reshape(grove.COUNT,len(grove.GAPS),2,3)
                    cpugrid=cpu.reshape(grid.shape)
                    for tag,arr in (("numpy",cpugrid),("vulkan",grid)):
                        entry["no_trust_"+tag]=int(np.count_nonzero(arr[:,-1,0]!=arr[:,-1,1]))
                if n in NAMES[::2]:
                    pairs[s]=(cpu,vk)
                else:
                    ref_a,ref_b=pairs[s]
                    full=zero[s]
                    entry.update(full_channels=3*int(full.sum()),
                                 full_numpy=int(np.count_nonzero(cpu[full]!=ref_a[full])),
                                 full_vulkan=int(np.count_nonzero(vk[full]!=ref_b[full])))
                    slot["surface_pairs"]={}
                    for label,mask in masks(r).items():
                        v=slot["surface_pairs"][label]=dict(numpy=pair_changes(ref_a[mask],cpu[mask]),
                                                            vulkan=pair_changes(ref_b[mask],vk[mask]))
                        if label in ("gap1","usable0","age0","usable"):
                            for tag in v:entry[label+"_"+tag]=v[tag]["different"]
            results[n][key]=slots
            print(key,n,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                         for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    common={k:v for k,v in previous.items()if k not in ("phase","numpy","driver","compiler","sha256","results","summary")}
    return dict(**common,phase="orchard",orchard_seed=ORCHARD_SEED,orchard_centres=COUNT,
                orchard_states=STATES.tolist(),orchard_knots=KNOTS.tolist(),
                orchard_offsets=OFFSETS.tolist(),orchard_directions=DIRECTIONS.tolist(),
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["orchard"],default="orchard")
    cli.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    OUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if report["driver"]!=DEVICE:sys.exit("Beklenen aygıt "+DEVICE)
    if any(row["overall"]["over_limit"]for row in report["summary"].values()):
        sys.exit("Kanal hatası 0,0001 RGB8 sınırını aştı")
    if any(num for record in report["results"].values() for key in (*BANKS,EXTRA)
           for slot in record[key] for label,num in slot["invariants"].items() if not label.endswith("channels")):
        sys.exit("Özdeşlik veya güven uçları koşulu sağlanmadı")
