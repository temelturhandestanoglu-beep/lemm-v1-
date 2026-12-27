"""Geçerli ve hareketsiz merkezde Beech'in duvar öncesi katkılarını birlikte geri al."""
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import energycurve as ec
import numpy as np

WORK=Path('/workspace/scratch/stillpair')
OUT=E/'stillpair.json'
VARS=('halfway','origin')
RUN=('V3',*VARS)
NAMES=('V3','beech','maple',*VARS)
FRAMES=12*2*len(RUN)*len(CASES)*len(NETS)
ANCHOR='            // V4_ROUTE'
GATE="""            if (pc.strength_delta==1.0 && in_group() && v4_valid && v4_gap==0. && g_new>0. &&
                length(g_moves*pc.mscale)<.25 && v4_change==0.) {"""
EXTRA={
    'halfway':GATE+"""
                first=mix(first,clamp(g_first,0.,1.),.5);
                o=mix(o,clamp(g_both,0.,1.),.5);
            }
""",
    'origin':GATE+"""
                first=clamp(g_first,0.,1.);
                o=clamp(g_both,0.,1.);
            }
"""
}


def variant(src,name):
    out=replace(src,ANCHOR,EXTRA[name]+ANCHOR)
    assert out.replace(EXTRA[name],'')==src
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','v4_picture('):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    s=ec.fixture(old)
    return replace(replace(s,'V3 rho2 square output','V3 halfway origin output'),
                   '"V3","rho2","square"','"V3","halfway","origin"')


def pins():
    keys=('gladesurface.py','energycurve.py','gladeshader.py','evidence/gladesurface.json',
          'evidence/glade-base.txt','evidence/glade-alt.txt','gaptrace.py','../v3.sha256',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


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
    beech=(old/'beech/v.comp').read_text()
    assert ec.digest(beech.encode())==read('parity_glade')['results']['beech']['clean']
    for name in VARS:
        d=tmp/name
        d.mkdir()
        for f in (old/'beech').glob('*.spv'):shutil.copyfile(f,d/f.name)
        src=d/'v.comp'
        src.write_text(variant(beech,name))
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
    previous=ec.prior(old)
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

TAGS=('00','01','10','11')
COMPARE=(('V3','beech'),('V3','maple'),*((a,b)for a in NAMES[:3]for b in VARS))


def provenance():
    return {k:sha(D/k)for k in ('stillpair.py','test_stillpair.py','evidence/energycurve.json',
                              'evidence/onsettrace.json','evidence/parity_glade.json','../koruma/shadercheck.py')}


def rowmap(net,lines,prior):
    own=g.selected(lines,RUN)
    previous=g.selected(prior['log'][net],NAMES[:3])
    assert previous==g.selected((E/f'glade-{net}.txt').read_text().splitlines(),NAMES[:3])
    assert g.selected(lines,('V3',))==g.selected(prior['log'][net],('V3',))
    return {**previous,**own}


def costs(tmp,old):
    from cost import check
    beech=(old/'beech/v.comp').read_text()
    out={}
    for name in ('beech',*VARS):
        folder=(tmp if name in VARS else old)/name
        if name in VARS:assert (folder/'v.comp').read_text()==variant(beech,name)
        methods=out[name]={}
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            asm=invoke('spirv-dis',spv).encode()
            info=check.inspect(spv.read_bytes(),asm)
            methods['vulkan'+suffix]={**info['counts'],'sha256':info['sha256']}
    return out


def fields(pixels):
    f=g.errors(pixels)
    delta=pixels[0].astype(np.int32)-pixels[1]
    u,v=delta[:-1],delta[1:]
    cross=np.where(u*v<0,np.minimum(abs(u),abs(v)),0)
    f['toward']=(np.maximum(abs(u)-abs(v),0)+cross).sum(2)
    f['cross']=cross.sum(2)
    f['tv']=abs(v-u).sum(2)
    assert np.array_equal(f['tv'],f['away']+f['toward'])
    assert np.array_equal(np.diff(f['absolute'],axis=0),f['away']-f['toward'])
    return f


def stage(valid):
    return {tag:((valid[:-1]==int(tag[0]))&(valid[1:]==int(tag[1])))for tag in TAGS}


def reduce_metrics(meta,masks):
    totals={k:v.sum(1).tolist()for k,v in meta.items()if k!='peak'}
    parts={tag:{k:(a*m).sum(1).tolist()for k,a in meta.items()if len(a)==5}for tag,m in masks.items()}
    return dict(all=totals,transitions=parts,peak=int(meta['peak'].max()))


def contrast(a,b,valid,xyz,masks):
    # İşaretli farklar ve kareler tamsayıdır. Önce pikseller, sonra toplam.
    d={k:b[k]-a[k]for k in ('absolute','chroma','movement','toward','away')}
    parts={}
    for k,v in d.items():
        sections=masks if len(v)==5 else {'valid':valid,'invalid':~valid}
        parts[k]={tag:g.partition(v,m)for tag,m in sections.items()}
    return dict(worst=g.worst(d['absolute'],xyz),worst_step=g.worst(d['movement'],xyz),split=parts)


def analyse(case,raw,prior,old,archive):
    xyz=g.coordinates(case)
    flags,_,_=g.planes(prior[-1],xyz)
    n,_,b0,valid,_,slot=np.moveaxis(flags[0],-1,0)
    possible=n&b0&valid
    masks=stage(valid)
    np.testing.assert_array_equal(raw[0],prior[0])
    pixels={n:prior[g.NAMES.index(n)]for n in NAMES[:3]}
    pixels.update(dict(zip(VARS,raw[1:],strict=True)))
    metrics={n:fields(v)for n,v in pixels.items()}
    scores={n:reduce_metrics(f,masks)for n,f in metrics.items()}
    hashes={n:ec.digest(v.tobytes())for n,v in pixels.items()}
    for name in NAMES[:3]:
        assert hashes[name]==archive['sha'][name]
        assert all(scores[name]['all'][k]==value for k,value in old['scores'][name]['all'].items())
    changes={}
    for name in VARS:
        diff=pixels[name]!=pixels['beech']
        changes[name]=dict(control=int(diff[1].sum()),outside=int(diff[0][~possible].sum()),
                           changed=diff[0].any(-1).sum(1).tolist())
    contrasts={a+'/'+b:contrast(metrics[a],metrics[b],valid,xyz,masks)for a,b in COMPARE}
    # Aynı kesitte tüm yöntemlerin altı işaretli RGB hatası.
    spot={}
    for d in contrasts.values():
        for key in ('worst','worst_step'):
            for p in d[key].values():
                x,y=p['x'],p['y']
                label=f'{x}/{y}'
                if label in spot:continue
                i,=np.where((xyz[:,0]==x)&(xyz[:,1]==y))[0]
                traces={m:(arr[0,:,i].astype(int)-arr[1,:,i]).tolist()for m,arr in pixels.items()}
                spot[label]=dict(start=int(xyz[i,2]),valid=valid[:,i].tolist(),e=traces)
    return dict(n=len(xyz),sha=hashes,v3_channels=raw[0].size,valid=valid.sum(1).tolist(),
                possible=possible.sum(1).tolist(),transitions={k:z.sum(1).tolist()for k,z in masks.items()},
                scores=scores,changes=changes,contrasts=contrasts,spots=spot)


def collect(tmp,old):
    previous=ec.prior(old)
    archive=read('energycurve')['records']
    meta=json.loads((tmp/'record.json').read_text())
    assert meta['pins']==pins() and meta['generated']==g.generated(tmp)
    data=dict(sources=provenance(),capture=meta,frames=FRAMES,strength=3.,extra=EXTRA,
              costs=costs(tmp,old),log={},records={})
    for net in NETS:
        trace,log=tmp/(net+'.bin'),tmp/(net+'.txt')
        assert meta['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 288 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,previous)
        for (case,raw),(k,ref)in zip(ec.blocks(trace),g.blocks(old/(net+'.bin')),strict=True):
            assert k==case
            key=net+'/'+case
            data['records'][key]=analyse(case,raw,ref,previous['records'][key],archive[key])
    return data


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=4:raise SystemExit('stillpair.py --capture V3 OLD | --collect NEW OLD')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if sys.argv[1]=='--capture':capture(*args)
    elif sys.argv[1]=='--collect':
        data=collect(*args)
        from test_stillpair import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('Geçersiz işlem')
