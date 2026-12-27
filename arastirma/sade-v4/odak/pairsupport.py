"""Rowan'ın k katsayısına duvar öncesi çift veya yerleşmiş çevre ile iki ayrı yerel sınırlama."""
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import boughsurface as bs
import energycurve as ec
import stillpair as sp
import numpy as np

WORK=Path('/workspace/scratch/pairsupport')
OUT=E/'pairsupport.json'
VARS=('preserved','settled')
RUN=('V3',*VARS)
NAMES=('V3','beech','aspen','rowan',*VARS)
FRAMES=12*2*len(RUN)*len(CASES)*len(NETS)
PLAN='4d1fd2ac6d74dc8f6ed191771186a74a9717bcf4ec94aa6ddad48d8de3997a00'
ANCHOR=ec.ANCHOR
DECL='float v4_gap=0.; bool v4_valid=false; float v4_change=-1.;'
AFTER='            shown[other] = mix(oth + (open * wall.pf * wall.s * (1.0 - g_used)) * to_f + (open * wall.po * g_used) * to_o, its, t);'
FIRST="""
        precise vec3 psP=clamp(g_first,0.,1.),psQ=clamp(g_both,0.,1.);
        precise vec3 psD=f-otherH,psV=(psP-x)-(psQ-psP);
        if(pc.slot!=0u)psV=-psV;
        precise vec3 psE=psD-psV;
        precise float psH=clamp(1.-dot(psE,psE)/max(dot(psD,psD),1.e-12),0.,1.);
        addedC*=1.-psH;"""
SECOND="""
            precise vec3 psD=shown[pc.slot]-shown[other],psV=wall.own-wall.its;
            precise vec3 psE=psD-psV;
            precise float psH=clamp(1.-dot(psE,psE)/max(dot(psD,psD),1.e-12),0.,1.);
            psUse=1.-clamp(wall.known,0.,1.)*psH;"""
EXTRA=dict(preserved=((ANCHOR,FIRST),),
           settled=((DECL,'\nfloat psUse=1.;'),(AFTER,SECOND),(ANCHOR,'\n        addedC*=psUse;')))


def variant(src,name):
    out=src
    for marker,body in EXTRA[name]:out=replace(out,marker,marker+body)
    clean=out
    for _,body in EXTRA[name]:clean=replace(clean,body,'')
    assert clean==src
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','v4_picture(',
               'pc.strength_delta','wall_here(','now_at(','own_at('):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    s=ec.fixture(old)
    return replace(replace(s,'V3 rho2 square output','V3 preserved settled output'),
                   '"V3","rho2","square"','"V3","preserved","settled"')


def pins():
    keys=('boughsurface.py','evidence/surface_bough.json','evidence/parity_bough.json','boughshader.py',
          'energycurve.py','gladesurface.py','stillpair.py','evidence/bough-base.txt','evidence/bough-alt.txt',
          'evidence/glade-base.txt','evidence/glade-alt.txt','gaptrace.py','../v3.sha256',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['plan']=sha(D/'PAIRSUPPORT-PLAN.md')
    assert p['plan']==PLAN
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


def prior(folder):
    doc=read('surface_bough')
    meta=doc['capture']
    assert json.loads((folder/'record.json').read_text())==meta
    assert meta['device']==DEVICE and meta['generated']==g.generated(folder)
    for net in NETS:
        assert sha(folder/(net+'.bin'))==meta['files'][net]['trace']
        assert sha(folder/(net+'.txt'))==meta['files'][net]['log']
        assert bs.match(net,doc['log'][net])==doc['matched'][net]
    assert meta['generated']['rowan/v.comp']==read('parity_bough')['results']['rowan']['clean']
    return doc


def build(tmp,old):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    for ext in ('*.inc','*.spv'):
        for f in old.glob(ext):shutil.copyfile(f,tmp/f.name)
    (tmp/'pair.cpp').write_text(fixture((old/'after.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),
           '-I'+str(tmp),'-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'pair.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'pair')
    invoke(tmp/'pair','--self-check')
    rowan=(old/'rowan/v.comp').read_text()
    assert ec.digest(rowan.encode())==read('parity_bough')['results']['rowan']['clean']
    for name in VARS:
        d=tmp/name
        d.mkdir()
        for f in (old/'rowan').glob('*.spv'):shutil.copyfile(f,d/f.name)
        src=d/'v.comp'
        src.write_text(variant(rowan,name))
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=d/('renodx_il_sade'+suffix+'.spv')
            invoke('glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                   '-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)


def capture(base,old):
    WORK.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    before=pins()
    previous=prior(old)
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    binaries={f.name:sha(f)for f in base.glob('*.spv')}
    assert binaries==previous['capture']['binaries']
    build(tmp,old)
    meta=dict(device=DEVICE,pins=before,binaries=binaries,generated=g.generated(tmp),files={},
              compiler=invoke('glslangValidator','--version').splitlines()[0])
    print('compiled',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    for net in NETS:
        path=tmp/(net+'.bin')
        log=invoke(tmp/'pair',tmp/(net+'.spv'),base,*[tmp/v for v in VARS],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 288 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        meta['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,meta['files'][net],flush=True)
    assert pins()==before and meta['generated']==g.generated(tmp)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))

# END_CAPTURE

COMPARE=tuple((a,b)for i,a in enumerate(NAMES)for b in NAMES[i+1:]if b!='beech')
STATES=tuple(str(i)+str(j) for i in range(3)for j in range(3))
TAGS=sp.TAGS


def provenance():
    return {k:sha(D/k)for k in ('pairsupport.py','test_pairsupport.py','test_stillpair.py',
                               'test_boughsurface.py','../koruma/shadercheck.py')}


def rowmap(net,lines,archive):
    own=g.selected(lines,RUN)
    earlier=g.selected(archive['log'][net],NAMES[:4])
    assert bs.match(net,archive['log'][net])==archive['matched'][net]
    assert all(earlier[k]==v for k,v in g.selected(lines,('V3',)).items())
    return {**earlier,**own}


def costs(tmp,old):
    from cost import check
    source=(old/'rowan/v.comp').read_text()
    rows={}
    for name in ('rowan',*VARS):
        folder=(tmp if name in VARS else old)/name
        if name in VARS:assert (folder/'v.comp').read_text()==variant(source,name)
        methods=rows[name]={}
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            info=check.inspect(spv.read_bytes(),invoke('spirv-dis',spv).encode())
            methods['vulkan'+suffix]={**info['counts'],'sha256':info['sha256']}
    return rows


def account(base,original,new):
    # Kaçınılan kayıp eski farkı aşamaz. Aşan kısım yeni kazanç olarak kaydedilir.
    pos=lambda a:np.maximum(a,0)
    loss=pos(original-base)
    gain=pos(base-original)
    recovered=np.minimum(loss,pos(original-new))
    lost=np.minimum(gain,pos(new-original))
    remaining=loss-recovered
    kept=gain-lost
    extra_loss=pos(new-np.maximum(base,original))
    extra_gain=pos(np.minimum(base,original)-new)
    assert np.array_equal(remaining+extra_loss-kept-extra_gain,new-base)
    return dict(loss=loss,gain=gain,recovered=recovered,remaining=remaining,lost=lost,kept=kept,
                extra_loss=extra_loss,extra_gain=extra_gain)


def analyse(case,block,old,prior_row):
    xyz=g.coordinates(case)
    flags,on,weight,wall=bs.planes(old[-1],xyz)
    np.testing.assert_array_equal(block[0],old[0])
    pixels={m:old[bs.NAMES.index(m)]for m in NAMES[:4]}
    pixels.update(dict(zip(VARS,block[1:],strict=True)))
    fields={m:sp.fields(z)for m,z in pixels.items()}
    hashes={m:ec.digest(v.tobytes())for m,v in pixels.items()}
    masks=sp.stage(on)
    scores={m:sp.reduce_metrics(f,masks)for m,f in fields.items()}
    for name in NAMES[:4]:
        assert hashes[name]==prior_row['sha'][name]
        assert all(scores[name]['all'][k]==v for k,v in prior_row['scores'][name]['all'].items())
    changes={}
    for name in VARS:
        delta=pixels[name]!=pixels['rowan']
        changes[name]=dict(control=int(delta[1].sum()),off=int(delta[0][~on].sum()),
                           changed=delta[0].any(-1).sum(1).tolist(),
                           vs_aspen=(pixels[name][0]!=pixels['aspen'][0]).any(-1).sum(1).tolist())
    # Tüm ayrımlar orijinal Rowan işaretlerine göre. Yeni k için tekrar sınıflandırma yok.
    state=on.astype(int)+2*wall.astype(int)
    stages={}
    for key in STATES:
        i,j=map(int,key)
        part=(state[:-1]==i)&(state[1:]==j)
        stages[key]=dict(count=part.sum(1).tolist(),
                         sse={n:(f['movement']*part).sum(1).tolist()for n,f in fields.items()})
    budget={}
    for name in VARS:
        v=budget[name]={}
        for k in ('movement','absolute','away'):
            values=account(*(fields[m][k]for m in ('aspen','rowan',name)))
            v[k]={label:a.sum(1).tolist()for label,a in values.items()}
    contrasts={a+'/'+b:g.compare(fields[a],fields[b],on,xyz)for a,b in COMPARE}
    windows=bs.windows(contrasts,xyz,fields,on,wall)
    spots={}
    for v in contrasts.values():
        for name in ('worst','worst_step'):
            for p in v[name].values():
                x,y=p['x'],p['y']
                label=f'{x}/{y}'
                if label in spots:continue
                i,=np.where((xyz[:,0]==x)&(xyz[:,1]==y))[0]
                errors={m:(arr[0,:,i].astype(int)-arr[1,:,i]).tolist()for m,arr in pixels.items()}
                spots[label]=dict(start=int(xyz[i,2]),state=state[:,i].tolist(),slot=flags[0,:,i,5].astype(int).tolist(),
                                  k=weight[:,i].tolist(),e=errors)
    return dict(n=len(xyz),sha=hashes,active=on.sum(1).tolist(),wall=wall.sum(1).tolist(),
                scores=scores,changes=changes,contrasts=contrasts,windows=windows,spots=spots,stages=stages,budget=budget)


def collect(tmp,old):
    archive=prior(old)
    meta=json.loads((tmp/'record.json').read_text())
    assert meta['pins']==pins()and meta['generated']==g.generated(tmp)
    data=dict(sources=provenance(),capture=meta,frames=FRAMES,strength=3.,
              extra=json.loads(json.dumps(EXTRA)),costs=costs(tmp,old),log={},records={})
    for net in NETS:
        trace,log=tmp/(net+'.bin'),tmp/(net+'.txt')
        assert meta['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 288 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,archive)
        for (case,block),(k,ref)in zip(ec.blocks(trace),g.blocks(old/(net+'.bin')),strict=True):
            assert k==case
            key=net+'/'+case
            data['records'][key]=analyse(case,block,ref,archive['records'][key])
    return data


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if len(args)!=2:raise SystemExit('pairsupport.py --capture V3 SURFACE | --collect NEW SURFACE')
    if sys.argv[1]=='--capture':capture(*args)
    elif sys.argv[1]=='--collect':
        data=collect(*args)
        from test_pairsupport import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('Geçersiz işlem')
