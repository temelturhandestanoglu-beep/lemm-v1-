"""22. seri. v4_picture içinde işaretli kırılmalar ve zıt hata için on ikinci banka."""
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
import gladeparity as glade
from gladeparity import band,grove,crown,spectrum,support,old,pair_changes
from parity import F32,HERE,ROOT,LIMIT,sha
from residualparity import evaluate

NAMES=('hazel','holly','aspen','rowan')
BANKS=(*glade.BANKS,glade.EXTRA)
EXTRA='bough'
BOUGH_SEED=2208041
KNOTS=np.array([-24,-6,0,6,24],F32)
AGES=np.array([0.,.5,1.],F32)
GAPS=np.array([0.,2.**-13,.5-2.**-25,.5,.5+2.**-24,1.-2.**-13,1.],F32)
OFFSETS=np.array([-.5,-2.**-13,-2.**-22,0.,2.**-22,2.**-13,.5],F32)
DIRECTIONS=np.array([(28,28),(-28,-28),(28,-28),(-28,28),(28,-10),(-28,10)],F32)
SHAPE=(len(KNOTS),3,3,len(DIRECTIONS),len(OFFSETS),len(GAPS),len(AGES),2,2)
COUNT=int(np.prod(SHAPE))
PREVIOUS='8665d24e6666d8090ad05bead24e356b42583aed555ad1a2f97ccd76708566bb'
PIN='4c19fce6e49b89c02c39e7df7d7ed2c7f0d21f424d9c91a2265140bf6ddb46d0'
DEVICE=glade.DEVICE
OUT=HERE/'evidence/parity_bough.json'


def bough_samples():
    rng=np.random.default_rng(BOUGH_SEED)
    idx=np.indices(SHAPE[:-1]).reshape(len(SHAPE)-1,-1)
    k,channel,side,direction,offset,gap,age,usable=idx
    i=np.arange(len(k))
    # Seçili kanalda fark tam kırılmada, ardından en yakın alt veya üst P.
    x=rng.integers(106,150,(len(k),3)).astype(F32)/255.
    x[i,channel]=np.array([52.,13.,90.,6.,24.],F32)[k]/255.
    p=x.copy()
    knot=KNOTS[k]/255.
    p[i,channel]+=knot
    assert np.all((p-x)[i,channel]==knot)
    for _ in range(8):
        m=(side!=1)&((p-x)[i,channel]==knot)
        if not m.any():break
        p[m,channel[m]]=np.nextafter(p[m,channel[m]],(side[m]==2).astype(F32))
    for j in (1,2):p[i,(channel+j)%3]+=DIRECTIONS[direction,j-1]/255.
    a=p-x
    assert np.all(np.sign(a[i,channel]-knot)==side-1)
    free=a.copy()
    free[i,channel]=0.
    gap=GAPS[gap,None]
    c=1.-.4*gap
    d=OFFSETS[offset,None]
    # İki serbest kanalda b=scale*free. Gerçek sayılarda e·f işareti d'ye eş.
    # FP32 toplama ve çıkarmaları, özellikle d=0 çevresinde, işareti değiştirebilir.
    ratio=(a*a).sum(1,keepdims=True)/(free*free).sum(1,keepdims=True)
    past=rng.uniform(-.5,.5,x.shape).astype(np.float16)
    change=rng.choice(np.array([-1.,0.,.5/255.,3./255.],F32),len(k))
    rows=np.zeros((2,len(k),2,8,4),F32)
    rows[...,3,:]=np.nan
    for slot,r in enumerate(rows):
        scale=(1.-d)/c if slot else c*ratio+d
        q=p+scale*free
        f=q-p if slot else a
        r[...,:3,:3]=np.stack((x,p,q),axis=1)[:,None]
        r[...,0,3]=slot
        r[...,1,3]=gap
        r[...,2,3]=AGES[age,None]
        r[...,4,:3]=f[:,None]
        r[...,5,:3]=np.stack((f,past),axis=1)
        r[...,6,3]=2*usable[:,None]-1
        r[...,7,0]=change[:,None]
    return rows.reshape(2,COUNT,8,4)


def banks():
    yield from glade.banks()
    yield EXTRA,bough_samples()


def partitions():
    labels=(('knot',KNOTS),('axis','RGB'),('side',('below','exact','above')),
            ('direction',('up','down','cross','reverse','up_mixed','down_mixed')),
            ('offset',OFFSETS),('gap',GAPS),('age',AGES),
            ('history',('disabled','enabled')),('past',('same','unrelated')))
    grid=np.arange(COUNT).reshape(SHAPE)
    return {key:{str(v):grid.take(i,axis=dim).ravel()for i,v in enumerate(entries)}
            for dim,(key,entries)in enumerate(labels)}


def prior_record():
    assert sha(glade.OUT)==PREVIOUS
    assert sha(HERE/'gladeparity.py')=='957ec1d625dfc4e9c19a330b0f967c42ee6b99cd50ca3683dc4d07a304d10bb6'
    assert sha(HERE/'test_gladeparity.py')=='2cc990496b5a94fff8c2cfe435f8b97d74d51a8815b63bf2f73d77db63067996'
    prior=json.loads(glade.OUT.read_text())
    assert prior['phase']=='glade' and prior['strength']==3. and prior['driver']==DEVICE
    assert prior['grouped'] and prior['limit_rgb8']==LIMIT==.0001
    assert prior['sha256'][glade.EXTRA]==glade.PIN
    assert all(prior['sha256'][key]==h for key,h in glade.inputs().items())
    return prior


def inputs():
    prior=prior_record()
    hashes=glade.inputs()
    hashes['glade_record']=PREVIOUS
    for k in ('boughplan.py','boughmodel.py','boughshader.py','boughparity.py','test_boughparity.py',
              'boughfit.py','branchfit.py','evidence/boughfit.json','evidence/branchfit.json','BOUGH-PLAN.md'):
        hashes[k]=sha(HERE/k)
    for k,path in (('test','boughparity.py'),('candidate','boughmodel.py'),('shader','boughshader.py')):
        hashes[k]=hashes[path]
    assert all(hashes[k]==prior['sha256'][k]for k in ('runner','base','reader','jointparity','bandparity'))
    return hashes


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"boughshader.py",tmp],cwd=ROOT,check=True)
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
    glade.annotate(key,r,expected,actual,score)
    if key==EXTRA:
        for tag,sections in partitions().items():
            parts=score[tag]={}
            for label,ids in sections.items():
                parts[label]=band.subtotals([crown.compare(r[ids],expected[ids],actual[ids])])


def summarize(row):
    previous=glade.summarize(row)
    previous['first_eleven']=previous.pop('overall')
    return dict(**previous,bough=band.subtotals(row[EXTRA]),
                overall=band.subtotals([s for k in (*BANKS,EXTRA)for s in row[k]]))


def masks(r):
    b,n,usable=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
    fresh=(b==0.)&(n>0.)
    return dict(gap0=b==0.,fresh=fresh,gap1=b==1.,usable0=(b==0.)&usable,
                early=fresh&~usable,late=fresh&usable,age0=n==0.,usable=usable)


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import boughmodel as model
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
                if key in (glade.EXTRA,EXTRA):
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
    return dict(**common,phase="bough",bough_seed=BOUGH_SEED,bough_centres=COUNT,
                bough_ages=AGES.tolist(),bough_gaps=GAPS.tolist(),bough_knots=KNOTS.tolist(),
                bough_offsets=OFFSETS.tolist(),bough_directions=DIRECTIONS.tolist(),
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["bough"],default="bough")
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
