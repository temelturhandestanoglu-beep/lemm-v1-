"""21. seri. Sabit aydınlık ve karşıt renkleri önceki on bankadan ayrı tut."""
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
import crownparity as crown
from crownparity import band,grove,spectrum,support,old,pair_changes
from parity import F32,HERE,ROOT,SEED,LIMIT,sha
from residualparity import evaluate

NAMES=('ash','birch','beech','maple')
BANKS=(*crown.BANKS,crown.EXTRA)
EXTRA='glade'
GLADE_SEED=2108041
COUNT=1536
AGES=np.array([0.,.5,1.],F32)
GAPS=np.array([0.,.5,1.],F32)
CHANGES=np.array([-1.,0.,3./255.],F32)
RATIOS=np.array([-1.,-.5,-.25,0.,.25,.5,.75,1.],F32)
SHAPE=(COUNT,len(GAPS),len(AGES),len(CHANGES),2,2)
PREVIOUS='2eefa6b2c66f4c4c68406cc692e6ce9beff2f770e762ff3dc274a9209deb8a45'
PIN='455a4930bf84910850cb7d77c67dab1e6966ad4be98ba33b8f62866a893356d8'
DEVICE=crown.DEVICE
OUT=HERE/'evidence/parity_glade.json'


def glade_samples():
    rng=np.random.default_rng(GLADE_SEED)
    j=np.arange(COUNT)
    dirs=np.array([[1.,-1.,0.],[1.,0.,-1.],[0.,1.,-1.],
                   [1.,-.5,-.5],[-.5,1.,-.5],[-.5,-.5,1.]],F32)
    size=np.array([.125,.5,1.,2.,3.,5.,9.,16.],F32)[(j//8)%8]
    x=rng.integers(34,222,(COUNT,3)).astype(F32)/256.
    f=dirs[(j//64)%6]*(size*np.where((j//384)%2,-1.,1.).astype(F32)/256.)[:,None]
    other=RATIOS[j%8,None]*f
    rows=np.zeros((2,*SHAPE,8,4),F32)
    rows[...,3,:]=np.nan
    rows[...,1,3]=GAPS[None,None,:,None,None,None,None]
    rows[...,2,3]=AGES[None,None,None,:,None,None,None]
    rows[...,6,3]=np.array([-1.,1.],F32)[:,None]
    rows[...,7,0]=CHANGES[None,None,None,None,:,None,None]
    previous=np.stack([f,rng.uniform(-.5,.5,f.shape).astype(np.float16)],axis=1)
    for s,r in enumerate(rows):
        # Her iki fazda da f güncel ölçüm, ikinci katkı aynı oranlı vektör.
        p=x+(other if s else f)
        q=x+f+other
        r[...,0,3]=s
        r[...,:3,:3]=np.stack((x,p,q),axis=1)[:,None,None,None,None,None]
        r[...,4,:3]=f[:,None,None,None,None,None]
        r[...,5,:3]=previous[:,None,None,None,None]
    return rows.reshape(2,-1,8,4)


def banks():
    yield from crown.banks()
    yield EXTRA,glade_samples()


def partitions():
    grid=np.arange(np.prod(SHAPE)).reshape(SHAPE)
    return dict(gap={str(v):grid[:,i].ravel()for i,v in enumerate(GAPS)},
                age={str(v):grid[:,:,i].ravel()for i,v in enumerate(AGES)},
                centre={str(v):grid[:,:,:,i].ravel()for i,v in enumerate(CHANGES)},
                history={label:grid[...,i,:].ravel()for i,label in enumerate(('disabled','enabled'))},
                past={label:grid[...,i].ravel()for i,label in enumerate(('same','unrelated'))},
                ratio={str(v):grid[i::8].ravel()for i,v in enumerate(RATIOS)})


def prior_record():
    assert sha(crown.OUT)==PREVIOUS
    assert sha(HERE/'crownparity.py')=='1f56af9d634d112cf6fade474ddf0e698b7ee9cd807de1f19187265e2bab2d7c'
    assert sha(HERE/'test_crownparity.py')=='4868e001b29aec2d11ac4dbcb1b840f1652da79a1d1ac561f0db26fc6bce3664'
    prior=json.loads(crown.OUT.read_text())
    assert prior['phase']=='crown' and prior['strength']==3. and prior['driver']==DEVICE
    assert prior['grouped'] and prior['limit_rgb8']==LIMIT==.0001
    assert prior['sha256'][crown.EXTRA]==crown.PIN
    assert all(prior['sha256'][key]==h for key,h in crown.inputs().items())
    return prior


def inputs():
    prior=prior_record()
    hashes=crown.inputs()
    hashes['crown_record']=PREVIOUS
    for k in ('gladeplan.py','glademodel.py','gladeshader.py','gladeparity.py','test_gladeparity.py',
              'evidence/gladepair.json'):
        hashes[k]=sha(HERE/k)
    for k,path in (('test','gladeparity.py'),('candidate','glademodel.py'),('shader','gladeshader.py')):
        hashes[k]=hashes[path]
    assert all(hashes[k]==prior['sha256'][k]for k in ('runner','base','reader','jointparity','bandparity'))
    return hashes


def compile_all(tmp):
    subprocess.run([sys.executable,"-B",HERE/"gladeshader.py",tmp],cwd=ROOT,check=True)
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
    crown.annotate(key,r,expected,actual,score)
    if key==EXTRA:
        for tag,sections in partitions().items():
            parts=score[tag]={}
            for label,ids in sections.items():
                parts[label]=band.subtotals([crown.compare(r[ids],expected[ids],actual[ids])])


def summarize(row):
    previous=crown.summarize(row)
    previous['first_ten']=previous.pop('overall')
    return dict(**previous,glade=band.subtotals(row[EXTRA]),
                overall=band.subtotals([s for k in (*BANKS,EXTRA)for s in row[k]]))


def masks(r):
    b,n,usable=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
    fresh=(b==0.)&(n>0.)
    return dict(gap0=b==0.,fresh=fresh,gap1=b==1.,usable0=(b==0.)&usable,
                early=fresh&~usable,late=fresh&usable)


def run(tmp):
    hashes=inputs()
    previous=prior_record()
    import glademodel as model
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
                if key==EXTRA:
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
                        if label in ("gap1","usable0"):
                            for tag in v:entry[label+"_"+tag]=v[tag]["different"]
            results[n][key]=slots
            print(key,n,[(v["max_rgb8"],v["over_limit"],v["fp16"]["rounded_rgb8_changed"])
                         for v in slots],flush=True)
    assert len(drivers)==1 and all(hashes[k]==v for k,v in inputs().items())
    common={k:v for k,v in previous.items()if k not in ("phase","numpy","driver","compiler","sha256","results","summary")}
    return dict(**common,phase="glade",glade_seed=GLADE_SEED,glade_centres=COUNT,
                glade_ages=AGES.tolist(),glade_gaps=GAPS.tolist(),glade_changes=CHANGES.tolist(),glade_ratios=RATIOS.tolist(),
                numpy=np.__version__,driver=drivers.pop(),compiler=subprocess.check_output(
                ["glslangValidator","--version"],text=True).splitlines()[0],sha256=hashes,
                results=results,summary={n:summarize(row)for n,row in results.items()})


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase",choices=["glade"],default="glade")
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
