"""Tek merkez ve beş konumlu fotometrik uyum. Yalnız mevcut giriş farkını kullan."""
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import boughsurface as bs
import energycurve as ec
import stillpair as sp
import pairsupport as ps
import numpy as np

WORK=Path('/workspace/scratch/lightcoherence')
OUT=E/'lightcoherence.json'
VARS=('centre','coherent')
PROBE='observe'
RUN=('V3',*VARS)
SERIES=(*RUN,PROBE)
NAMES=('V3','beech','aspen','rowan',*VARS)
FRAMES=12*2*len(SERIES)*len(CASES)*len(NETS)
PLAN='d4804596ea9e84b9f22aaa2766f9af9d06b33bd2f7fbf341970829299ef6776c'
DECL=ps.DECL
ANCHOR=ec.ANCHOR
BEFORE='    if (slow && speed<.25) v4_change=v4_abs(here-before[0]);'
INNER='        const vec4 now = now_at(at);   // (this frame\'s measurement, and the trust)'
AFTER='    m /= sum; f /= sum; old /= sum; g_used = used = usable ? 1.0 : used / sum;'
FIELDS="""
float lcA=0.,lcC=0.,lcH=0.;
bool lcReady=false,lcFive=false,lcSame=false;"""
CENTER="""
    if(!usable && slow && speed<.25) {
        vec3 lcDiff=here-before[0];
        lcReady=!any(isnan(lcDiff)) && !any(isinf(lcDiff));
        if(lcReady){
            lcC=255.*v4_abs(lcDiff);
            lcA=smoothstep(.75,2.5,lcC);
        }
    }"""
START="""
    precise vec3 lcSum=vec3(0.),lcMid=vec3(0.);
    precise float lcEnergy=0.;
    lcFive=lcReady;
    lcSame=lcReady;"""
EACH="""
        if(lcReady && k<5) {
            precise vec3 lcD=colour-before[k];
            if(any(isnan(lcD)) || any(isinf(lcD)))lcFive=false;
            if(k==0)lcMid=lcD;
            else lcSame=lcSame && dot(lcMid,lcD)>0.;
            lcSum+=lcD;
            lcEnergy+=dot(lcD,lcD);
        }"""
FINISH="""
    lcSame=lcFive && lcSame;
    if(lcSame) {
        const float lcSigma=.75/255.;
        precise float lcR=(dot(lcSum,lcSum)-lcEnergy)/(4.*(lcEnergy+15.*lcSigma*lcSigma));
        if(!isnan(lcR) && !isinf(lcR))lcH=clamp(lcR,0.,1.);
    }"""
TRACE="""
    if(!in_group())return vec3(1.);
    uvec2 atLC=gl_GlobalInvocationID.xy;
    if(atLC.y==0u && atLC.x<256u)return vec3(atLC.x,255u-atLC.x,atLC.x^85u)/255.;
    if(!(lcA>=0. && lcA<=1. && lcH>=0. && lcH<=1. && lcC>=0. && !isinf(lcC)))return vec3(1.);
    uint flagsLC=uint(lcReady)+2u*uint(lcFive)+4u*uint(lcSame)+8u*uint(lcA>0.)+16u*uint(lcA==1.)
                 +32u*uint(addedC*lcA>0.)+64u*uint(addedC*(lcA*lcH)>0.);
    return vec3(float(flagsLC),roundEven(min(255.,lcC)),roundEven(255.*lcH))/255.;
"""
COMMON=((DECL,FIELDS),)
FIVE=COMMON+((BEFORE,CENTER+START),(INNER,EACH),(AFTER,FINISH))
EXTRA=dict(centre=COMMON+((BEFORE,CENTER),(ANCHOR,'\n        addedC*=lcA;')),
           coherent=FIVE+((ANCHOR,'\n        addedC*=lcA*lcH;'),),observe=FIVE)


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
    s=bs.fixture(old)
    s=replace(s,'argc==10,"net V3 beech hazel holly aspen rowan flag output"','argc==7,"net V3 centre coherent observe output"')
    s=replace(s,'"V3","beech","hazel","holly","aspen","rowan","flag"','"V3","centre","coherent","observe"')
    s=replace(s,'for(int i=1;i<7;i++)','for(int i=1;i<4;i++)')
    s=replace(s,'std::ofstream out(argv[9]','std::ofstream out(argv[6]')
    s=replace(s,'for(int id=0;id<7;id++)','for(int id=0;id<4;id++)')
    s=replace(s,'if(id==6)','if(id==3)')
    s=replace(s,'if(id<6)assess','if(id<3)assess')
    return replace(s,'frames==672','frames==384')


def pins():
    keys=('boughsurface.py','evidence/surface_bough.json','evidence/parity_bough.json','boughshader.py',
          'pairsupport.py','evidence/pairsupport.json','energycurve.py','gladesurface.py','stillpair.py',
          'evidence/bough-base.txt','evidence/bough-alt.txt','evidence/glade-base.txt','evidence/glade-alt.txt',
          'gaptrace.py','../v3.sha256','../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['plan']=sha(D/'LIGHTCOHERENCE-PLAN.md')
    assert p['plan']==PLAN
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


prior=ps.prior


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
    for name in SERIES[1:]:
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
STATES=tuple(str(i)+str(j) for i in range(3)for j in range(3))
TAGS=sp.TAGS


def provenance():
    return {k:sha(D/k)for k in ('lightcoherence.py','test_lightcoherence.py','test_stillpair.py',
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
    assert (tmp/PROBE/'v.comp').read_text()==variant(source,PROBE)
    for name in ('rowan',*VARS):
        folder=(tmp if name in VARS else old)/name
        if name in VARS:assert (folder/'v.comp').read_text()==variant(source,name)
        methods=rows[name]={}
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            info=check.inspect(spv.read_bytes(),invoke('spirv-dis',spv).encode())
            methods['vulkan'+suffix]={**info['counts'],'sha256':info['sha256']}
    return rows


account=ps.account


def blocks(trace):
    raw=np.fromfile(trace,dtype=np.uint8)
    assert raw.size==36*len(SERIES)*sum(g.SIZES.values())
    for case in CASES:
        n=g.SIZES[case]
        length=n*36*len(SERIES)
        yield case,raw[:length].reshape(len(SERIES),2,6,n,3)
        raw=raw[length:]
    assert raw.size==0


def observed(probe,flags,on):
    bits,c,h=np.moveaxis(probe,-1,0)
    assert bits.max()<128
    ready,five,same,positive,full,a,b=[(bits&(1<<j))!=0 for j in range(7)]
    assert not (ready&flags[...,3]).any() and not bits[1].any()
    for small,big in [(five,ready),(same,five),(positive,ready),(full,positive),(a,positive),(b,a),(b,same)]:
        assert not (small&~big).any()
    assert not (h[~same]!=0).any() and not (c[~ready]!=0).any()
    assert not ((c>1)&~positive).any() and not (full&(c<2)).any() and not ((c>=3)&~full).any()
    assert not (positive&(c==0)).any()
    assert not (a[0]&~on).any() and not (b[0]&~on).any()
    assert not ((full[0]&on)&~a[0]).any()
    assert not ((a&(h>0))&~b).any()
    return ready[0],five[0],same[0],positive[0],full[0],a[0],b[0],c[0],h[0]


def profiles(probe,flags,on,pixels,fields):
    ready,five,same,positive,full,a,b,c,h=observed(probe,flags,on)
    b0=flags[0,...,2]
    valid=flags[0,...,3]
    slot=flags[0,...,5]
    def quantile(x):
        return np.percentile(x,[5,50,95]).tolist()if len(x)else []
    def group(mask,i):
        n=lambda z:int((mask&z[i]).sum())
        ci=c[i,mask&ready[i]]
        hi=h[i,mask&same[i]]
        return dict(count=int(mask.sum()),ready=n(ready),five=n(five),same=n(same),
                    positive=n(positive),full=n(full),centre=n(a),coherent=n(b),
                    c_p05_p50_p95=quantile(ci),h_p05_p50_p95=quantile(hi),
                    csum=int(ci.sum()),hsum=int(hi.sum()),tiny=int((mask&b[i]&(h[i]==0)).sum()))
    profile=[]
    for i in range(6):
        groups=dict(invalid=~valid[i],active=on[i],zero=on[i]&b0[i],gap=on[i]&~b0[i],
                    phase0=on[i]&~slot[i],phase1=on[i]&slot[i])
        profile.append({k:group(v,i)for k,v in groups.items()})
    compare={}
    for n,mask in zip(VARS,(a,b),strict=True):
        signs=sp.stage(mask)
        v=pixels[n][0]
        compare[n]=dict(disabled=int(np.count_nonzero(v[~mask]!=pixels['aspen'][0][~mask])),
                        valid=int(np.count_nonzero(v[valid]!=pixels['rowan'][0][valid])),
                        changed=int(np.count_nonzero((v!=pixels['aspen'][0]).any(-1)&mask)),
                        count=mask.sum(1).tolist(),
                        transitions={k:dict(count=m.sum(1).tolist(),delta=((fields[n]['movement']-fields['aspen']['movement'])*m).sum(1).tolist())for k,m in signs.items()})
    compare['centre']['full_diff']=int(np.count_nonzero(pixels['centre'][0][full]!=pixels['rowan'][0][full]))
    return profile,compare


def analyse(case,block,old,prior_row):
    xyz=g.coordinates(case)
    flags,on,weight,wall=bs.planes(old[-1],xyz)
    np.testing.assert_array_equal(block[0],old[0])
    pixels={m:old[bs.NAMES.index(m)]for m in NAMES[:4]}
    pixels.update(dict(zip(VARS,block[1:3],strict=True)))
    fields={m:sp.fields(z)for m,z in pixels.items()}
    hashes={m:ec.digest(v.tobytes())for m,v in pixels.items()}
    masks=sp.stage(on)
    scores={m:sp.reduce_metrics(f,masks)for m,f in fields.items()}
    for name in NAMES[:4]:
        assert hashes[name]==prior_row['sha'][name]
        assert all(scores[name]['all'][k]==v for k,v in prior_row['scores'][name]['all'].items())
    profile,gate=profiles(block[-1],flags,on,pixels,fields)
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
                                  k=weight[:,i].tolist(),probe=block[-1,0,:,i].tolist(),e=errors)
    return dict(n=len(xyz),sha=hashes,active=on.sum(1).tolist(),wall=wall.sum(1).tolist(),
                profile=profile,gate=gate,scores=scores,changes=changes,contrasts=contrasts,windows=windows,spots=spots,stages=stages,budget=budget)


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
        assert lines[0]==DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,archive)
        for (case,block),(k,ref)in zip(blocks(trace),g.blocks(old/(net+'.bin')),strict=True):
            assert k==case
            key=net+'/'+case
            data['records'][key]=analyse(case,block,ref,archive['records'][key])
    return data


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if len(args)!=2:raise SystemExit('lightcoherence.py --capture V3 SURFACE | --collect NEW SURFACE')
    if sys.argv[1]=='--capture':capture(*args)
    elif sys.argv[1]=='--collect':
        data=collect(*args)
        from test_lightcoherence import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('Geçersiz işlem')
