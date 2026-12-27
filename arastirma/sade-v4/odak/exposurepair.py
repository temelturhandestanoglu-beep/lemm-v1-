"""Aynı konumlardaki iki girişin ortalanmış renk düzeniyle beşli düzeltmenin sınırlandırılması."""
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import boughsurface as bs
import energycurve as ec
import stillpair as sp
import lightcoherence as lc
import numpy as np

WORK=Path('/workspace/scratch/exposurepair')
OUT=E/'exposurepair.json'
VARS=('corr','residual')
PROBE='observe'
RUN=('V3',*VARS)
SERIES=(*RUN,PROBE)
NAMES=('V3','beech','aspen','rowan','coherent',*VARS)
FRAMES=12*2*len(SERIES)*len(CASES)*len(NETS)
PLAN='d5e2e773dc923bce891abee5cda76ef6320eff05407cbc69cd23dedd17adc581'
BASE='4a7b0539c98efab4b493faeaca3f82108fecbdba3ce99072c7792f6ff7d0924a'
GLOBALS="""
float epD=0.,epE=0.;
bool epOld=false,epNow=false,epAgree=false;"""
START="""
    precise vec3 epU=vec3(0.),epV=vec3(0.),epRef=vec3(0.);
    precise float epUU=0.,epVV=0.,epUV=0.;"""
EACH="""
            if(k==0)epRef=colour;
            precise vec3 epX=before[k]-before[0],epY=colour-epRef;
            epU+=epX;
            epV+=epY;
            epUU+=dot(epX,epX);
            epVV+=dot(epY,epY);
            epUV+=dot(epX,epY);"""
CENTRED="""
    if(lcH>0.) {
        const float epSigma=.75/255.,epN=12.*epSigma*epSigma;
        precise float epA=max(0.,epUU-.2*dot(epU,epU));
        precise float epB=max(0.,epVV-.2*dot(epV,epV));
        precise float epC=epUV-.2*dot(epU,epV);
        epOld=epA>0.;
        epNow=epB>0.;
        epAgree=epC>0.;"""
D_FORM="""
        precise float epPos=max(epC,0.);
        precise float epRatio=(epPos*epPos)/((epA+epN)*(epB+epN));
        if(!isnan(epRatio) && !isinf(epRatio))epD=clamp(epRatio,0.,1.);"""
E_FORM="""
        precise float epResid=1.-(epA+epB-2.*epC)/(epA+epB+2.*epN);
        if(!isnan(epResid) && !isinf(epResid))epE=clamp(epResid,0.,1.);"""
TRACE="""
    if(!in_group())return vec3(1.);
    uvec2 atEP=gl_GlobalInvocationID.xy;
    if(atEP.y==0u && atEP.x<256u)return vec3(atEP.x,255u-atEP.x,atEP.x^85u)/255.;
    if(!(epD>=0. && epD<=1. && epE>=0. && epE<=1.))return vec3(1.);
    if(addedC<=0.)return vec3(0.);
    uint flagsEP=1u+2u*uint(addedC*epD>0.)+4u*uint(addedC*epE>0.)+8u*uint(epOld)
                 +16u*uint(epNow)+32u*uint(epAgree)+64u*uint(epE==1.);
    return vec3(float(flagsEP),roundEven(255.*epD),roundEven(255.*epE))/255.;
"""
EXTRA={}
for tag,formula,suffix in [('corr',D_FORM,'epD'),('residual',E_FORM,'epE'),(PROBE,D_FORM+E_FORM,'')]:
    parts=((lc.FIELDS,GLOBALS),(lc.START,START),('            lcEnergy+=dot(lcD,lcD);',EACH),
           (lc.FINISH,CENTRED+formula+'\n    }'))
    if suffix:parts+=(('        addedC*=lcA*lcH;','\n        addedC*='+suffix+';'),)
    EXTRA[tag]=parts


def variant(src,name):
    out=src
    for marker,body in EXTRA[name]:out=replace(out,marker,marker+body)
    clean=out
    for _,body in EXTRA[name]:clean=replace(clean,body,'')
    assert clean==src
    if name==PROBE:out=replace(out,'    return base+clamp(y,-reach,reach);',TRACE)
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','v4_picture(',
               'pc.strength_delta','wall_here(','now_at(','own_at(','BasePrev','seen_at('):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    src=lc.fixture(old)
    return replace(replace(src,'V3 centre coherent observe','V3 corr residual observe'),
                   '"V3","centre","coherent","observe"','"V3","corr","residual","observe"')


def pins():
    keys=('lightcoherence.py','test_lightcoherence.py','evidence/lightcoherence.json','LIGHTCOHERENCE-PLAN.md',
          'boughsurface.py','evidence/surface_bough.json','evidence/parity_bough.json','boughshader.py',
          'pairsupport.py','evidence/pairsupport.json','energycurve.py','gladesurface.py','stillpair.py',
          'evidence/bough-base.txt','evidence/bough-alt.txt','evidence/glade-base.txt','evidence/glade-alt.txt',
          'gaptrace.py','../v3.sha256','../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['plan']=sha(D/'EXPOSUREPAIR-PLAN.md')
    assert p['plan']==PLAN and p['evidence/lightcoherence.json']==BASE
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


def prior(old,light):
    from test_lightcoherence import verify
    archive=lc.prior(old)
    doc=read('lightcoherence')
    assert verify(doc)
    m=doc['capture']
    assert json.loads((light/'record.json').read_text())==m
    assert m['generated']==g.generated(light) and m['device']==DEVICE
    for net in NETS:
        assert m['files'][net]==dict(trace=sha(light/(net+'.bin')),log=sha(light/(net+'.txt')))
    assert (light/'coherent/v.comp').read_text()==lc.variant((old/'rowan/v.comp').read_text(),'coherent')
    return archive,doc


def build(tmp,old,light):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    for ext in ('*.inc','*.spv'):
        for f in old.glob(ext):shutil.copyfile(f,tmp/f.name)
    (tmp/'pair.cpp').write_text(fixture((old/'after.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),
           '-I'+str(tmp),'-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'pair.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'pair')
    invoke(tmp/'pair','--self-check')
    source=(light/'coherent/v.comp').read_text()
    assert sha(light/'coherent/v.comp')==read('lightcoherence')['capture']['generated']['coherent/v.comp']
    for name in SERIES[1:]:
        d=tmp/name
        d.mkdir()
        for f in (old/'rowan').glob('*.spv'):shutil.copyfile(f,d/f.name)
        src=d/'v.comp'
        src.write_text(variant(source,name))
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=d/('renodx_il_sade'+suffix+'.spv')
            invoke('glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                   '-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)


def capture(base,old,light):
    WORK.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    before=pins()
    previous,_=prior(old,light)
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    binaries={f.name:sha(f)for f in base.glob('*.spv')}
    assert binaries==previous['capture']['binaries']
    build(tmp,old,light)
    meta=dict(device=DEVICE,pins=before,binaries=binaries,generated=g.generated(tmp),files={},
              compiler=invoke('glslangValidator','--version').splitlines()[0])
    print('compiled',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    for net in NETS:
        path=tmp/(net+'.bin')
        log=invoke(tmp/'pair',tmp/(net+'.spv'),base,*[tmp/v for v in SERIES[1:]],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 384 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        meta['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,meta['files'][net],flush=True)
    assert pins()==before and meta['generated']==g.generated(tmp)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))

# END_CAPTURE

COMPARE=tuple((a,b)for i,a in enumerate(NAMES)for b in NAMES[i+1:]if b!='beech')
STATES=lc.STATES
TAGS=sp.TAGS
BUCKETS=('both_flat','old_flat','new_flat','opposed','positive')


def provenance():
    return {k:sha(D/k)for k in ('exposurepair.py','test_exposurepair.py','test_stillpair.py',
                               'test_boughsurface.py','../koruma/shadercheck.py')}


def rowmap(net,lines,archive,light):
    own=g.selected(lines,RUN)
    earlier=lc.rowmap(net,light['log'][net],archive)
    assert all(earlier[k]==v for k,v in g.selected(lines,('V3',)).items())
    return {**earlier,**own}


def costs(tmp,old,light):
    from cost import check
    source=(light/'coherent/v.comp').read_text()
    rows={}
    assert (tmp/PROBE/'v.comp').read_text()==variant(source,PROBE)
    for name,folder in [('rowan',old),('coherent',light),*((v,tmp)for v in VARS)]:
        folder=folder/name
        if name in VARS:assert (folder/'v.comp').read_text()==variant(source,name)
        methods=rows[name]={}
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            info=check.inspect(spv.read_bytes(),invoke('spirv-dis',spv).encode())
            methods['vulkan'+suffix]={**info['counts'],'sha256':info['sha256']}
    return rows


def observed(probe,on):
    bits,d,e=np.moveaxis(probe[0],-1,0)
    assert bits.max()<128 and not probe[1].any()
    base,corr,residual,old,now,same,full=[(bits&(1<<j))!=0 for j in range(7)]
    np.testing.assert_array_equal(base,on)
    assert not probe[0][~base].any()
    assert not (corr&~same).any() and not (full&~residual).any()
    assert not ((d>0)&~corr).any() and not ((e>0)&~residual).any()
    assert not ((e!=255)&full).any()
    buckets=(base&~old&~now,base&~old&now,base&old&~now,base&old&now&~same,base&old&now&same)
    np.testing.assert_array_equal(np.stack(buckets).sum(0),base.astype(int))
    return corr,residual,full,d,e,dict(zip(BUCKETS,buckets,strict=True))


def profiles(probe,flags,on,pixels,fields):
    corr,residual,full,d,e,buckets=observed(probe,on)
    valid=flags[0,...,3]
    assert not (valid&on).any()
    gates={}
    for n,mask in [('coherent',on),('corr',corr),('residual',residual)]:
        signs=sp.stage(mask)
        v=pixels[n][0]
        gates[n]=dict(disabled=int(np.count_nonzero(v[~mask]!=pixels['aspen'][0][~mask])),
                      valid=int(np.count_nonzero(v[valid]!=pixels['rowan'][0][valid])),
                      changed=int(np.count_nonzero((v!=pixels['aspen'][0]).any(-1)&mask)),
                      count=mask.sum(1).tolist(),
                      transitions={k:dict(count=m.sum(1).tolist(),delta=((fields[n]['movement']-fields['aspen']['movement'])*m).sum(1).tolist())for k,m in signs.items()})
    gates['residual']['full_diff']=int(np.count_nonzero(pixels['residual'][0][full]!=pixels['coherent'][0][full]))
    # Aynı kB kümesinde ortalanmış enerjiler, faz, boşluk ve sıfırdan büyük çarpanlar.
    def counts(m):
        details=dict(count=m.sum(1).tolist())
        for key,a in [('corr',corr),('residual',residual),('full',full),
                      ('tinyD',corr&(d==0)),('tinyE',residual&(e==0))]:
            details[key]=(m&a).sum(1).tolist()
        for key,a in [('d',d),('e',e)]:
            details[key+'_p05_p50_p95']=np.percentile(a[m],[5,50,95]).tolist()if m.any()else []
            details[key+'_sum']=int(a[m].sum())
        return details
    b0,slot=flags[0,...,2],flags[0,...,5]
    profile={name:counts(m)for name,m in dict(all=on,**buckets,
                         zero=on&b0,gap=on&~b0,phase0=on&~slot,phase1=on&slot).items()}
    return profile,gates


def analyse(case,block,old,light,prior):
    xyz=g.coordinates(case)
    flags,on,weight,wall=bs.planes(old[-1],xyz)
    base=lc.observed(light[-1],flags,on)[6]
    np.testing.assert_array_equal(block[0],old[0])
    np.testing.assert_array_equal(block[0],light[0])
    pixels={m:old[bs.NAMES.index(m)]for m in NAMES[:4]}
    pixels['coherent']=light[lc.SERIES.index('coherent')]
    pixels.update(dict(zip(VARS,block[1:3],strict=True)))
    fields={m:sp.fields(z)for m,z in pixels.items()}
    hashes={m:ec.digest(v.tobytes())for m,v in pixels.items()}
    masks=sp.stage(on)
    scores={m:sp.reduce_metrics(f,masks)for m,f in fields.items()}
    for name in NAMES[:5]:
        assert hashes[name]==prior['sha'][name] and scores[name]==prior['scores'][name]
    profile,gate=profiles(block[-1],flags,base,pixels,fields)
    changes={}
    for name in VARS:
        delta=pixels[name]!=pixels['coherent']
        changes[name]=dict(control=int(delta[1].sum()),off=int(delta[0][~base].sum()),
                           changed=delta[0].any(-1).sum(1).tolist(),
                           vs_aspen=(pixels[name][0]!=pixels['aspen'][0]).any(-1).sum(1).tolist())
    state=on.astype(int)+2*wall.astype(int)
    stages={}
    for key in STATES:
        i,j=map(int,key)
        part=(state[:-1]==i)&(state[1:]==j)
        stages[key]=dict(count=part.sum(1).tolist(),
                         sse={n:(f['movement']*part).sum(1).tolist()for n,f in fields.items()})
    budget={}
    for baseline in ('rowan','coherent'):
        budget[baseline]={}
        for name in VARS:
            v=budget[baseline][name]={}
            for k in ('movement','absolute','away'):
                values=lc.account(*(fields[m][k]for m in ('aspen',baseline,name)))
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
                                  k=weight[:,i].tolist(),probe=block[-1,0,:,i].tolist(),
                                  light=light[-1,0,:,i].tolist(),e=errors)
    return dict(n=len(xyz),sha=hashes,active=on.sum(1).tolist(),wall=wall.sum(1).tolist(),
                profile=profile,gate=gate,scores=scores,changes=changes,contrasts=contrasts,windows=windows,spots=spots,stages=stages,budget=budget)


def collect(tmp,old,light):
    archive,prev=prior(old,light)
    meta=json.loads((tmp/'record.json').read_text())
    assert meta['pins']==pins()and meta['generated']==g.generated(tmp)
    data=dict(sources=provenance(),capture=meta,frames=FRAMES,strength=3.,
              extra=json.loads(json.dumps(EXTRA)),costs=costs(tmp,old,light),log={},records={})
    for net in NETS:
        trace,log=tmp/(net+'.bin'),tmp/(net+'.txt')
        assert meta['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,archive,prev)
        for (case,block),(k,ref),(q,last)in zip(lc.blocks(trace),g.blocks(old/(net+'.bin')),lc.blocks(light/(net+'.bin')),strict=True):
            assert k==case==q
            key=net+'/'+case
            data['records'][key]=analyse(case,block,ref,last,prev['records'][key])
    return data


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if len(args)!=3:raise SystemExit('exposurepair.py --capture V3 SURFACE LIGHT | --collect NEW SURFACE LIGHT')
    if sys.argv[1]=='--capture':capture(*args)
    elif sys.argv[1]=='--collect':
        data=collect(*args)
        from test_exposurepair import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('Geçersiz işlem')
