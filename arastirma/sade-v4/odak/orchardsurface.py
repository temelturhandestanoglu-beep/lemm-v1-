"""Orchard, V3 ve Aspen. k işaretini ve denetimleri Bough ile karşılaştır."""
import os,sys,json,shutil,tempfile,hashlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):os.environ[k]='1'
from gaptrace import invoke,replace
from summary import D,ROOT,E,sha,read
from fitmatched import DEVICE
import boughsurface as bs

OUT=E/'surface_orchard.json'
NAMES=('V3','aspen','olive','cherry','plum','quince')
PAIRS=(('olive','cherry'),('plum','quince'))
NETS,CASES,TAGS,FRAMES=bs.NETS,bs.CASES,bs.TAGS,bs.FRAMES
WORK=Path('/workspace/scratch/orchardsurface')


def fixture(src):
    out=bs.fixture(src)
    for a,b in zip(bs.NAMES[1:],NAMES[1:],strict=True):
        # V3 ve önceki etiketleri tek bir yeni diziyle eşleştir.
        assert out.count('"'+a+'"')==1
    old,new=bs.NAMES[1:],NAMES[1:]
    out=replace(out,' '.join(old),' '.join(new))
    return replace(out,'","'.join(old),'","'.join(new))


def sources():
    keys=('boughsurface.py','test_boughsurface.py','gladesurface.py','evidence/surface_bough.json',
          'evidence/parity_bough.json','orchardmodel.py','orchardplan.py','orchardshader.py',
          'evidence/parity_orchard.json','evidence/regiontail.json','ORCHARD-PLAN.md','evidence/onsettrace.json',
          'evidence/freshgate.json','evidence/bough-base.txt','evidence/bough-alt.txt',
          '../denge/fixture.py','../denge/reversal.inc','../isik/after.cpp','../lab/test.cpp',
          '../lab/make.py','../v3.sha256','gaptrace.py','../../../tests/fast217.comp')
    h={key:sha(D/key)for key in keys}
    h['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return h


def build(tmp,base,src,prepared=False):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    if not prepared:
        invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
        lab=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
        (tmp/'lab.inc').write_text(replace(lab,'void paintLab(','void paintBase('))
        invoke(sys.executable,'-B',D.parent/'denge/fixture.py',tmp)
        (tmp/'surface.cpp').write_text(fixture((tmp/'after.cpp').read_text()))
        invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),'-I'+str(tmp),
               '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
               tmp/'surface.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'surface')
    assert (tmp/'surface.cpp').read_text()==fixture((tmp/'after.cpp').read_text())
    invoke(tmp/'surface','--self-check')
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    kernels={}
    for n in NAMES[1:]:
        clean=(src.parent/'init22'if n=='aspen'else src)/(n+'_clean.comp')
        assert sha(clean)==read('parity_bough'if n=='aspen'else'parity_orchard')['results'][n]['clean']
        kernels[n]=clean.read_text()
    # K hesabında iki temiz kaynak aynı kodu çalıştırıyor.
    pieces=[kernels[n].split('        precise vec3 predicted=f;')[1].split('        if(pc.slot==0u){')[0]for n in ('cherry','quince')]
    assert pieces[0]==pieces[1] and 'addedC='in pieces[0]
    assert 'opposedB=max(-dot(f,errorH),0.);' in pieces[0]
    assert 'offsetH+=(addedC*f)*(dot(f,(f-otherH)-offsetH)/(dot(f,f)+varH));' in pieces[0]
    rows=[kernels[n].split('precise float halfD=')[1].split('// V4_ROUTE')[0]for n in NAMES[2:]]
    assert len(set(rows))==1 and 'pairW=.5*min(1.,g_new/max(halfD,1.e-12));' in rows[0]
    kernels['flag']=bs.instrument(kernels['cherry'])
    for k,program in kernels.items():
        folder=tmp/k
        folder.mkdir()
        for binary in base.glob('*.spv'):shutil.copyfile(binary,folder/binary.name)
        shader=folder/'v.comp'
        shader.write_text(program)
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke(*cmd,'-DLEMMY_SADE',*flags,'-I'+str(fast),shader,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
    for net in NETS:
        spv=tmp/(net+'.spv')
        flags=[] if net=='base' else ['-DALTERNATE_EDIT']
        invoke(*cmd,*flags,'tests/fast217.comp','-o',spv)
        invoke('spirv-val','--target-env','vulkan1.3',spv)


def generated(tmp):
    return {str(k.relative_to(tmp)):sha(k)for k in sorted(tmp.rglob('*'))if k.is_file()and k.suffix in ('.comp','.spv','.cpp','.inc')}


def capture(base,src,tmp=None):
    WORK.mkdir(exist_ok=True)
    prepared=tmp is not None
    if not prepared:tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    pins=sources()
    build(tmp,base,src,prepared)
    print('compiled',flush=True)
    binaries={k.name:sha(k)for k in sorted(base.glob('*.spv'))}
    assert binaries==read('freshgate')['binaries']
    info=dict(sources=pins,device=DEVICE,generated=generated(tmp),binaries=binaries,
              compiler=invoke('glslangValidator','--version').splitlines()[0],files={})
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    for net in NETS:
        path=tmp/(net+'.bin')
        log=invoke(tmp/'surface',tmp/(net+'.spv'),base,*[tmp/n for n in (*NAMES[1:],'flag')],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 672 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        info['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,info['files'][net],flush=True)
    assert pins==sources()and generated(tmp)==info['generated']
    (tmp/'record.json').write_text(json.dumps(info,indent=1))

# END_CAPTURE
import numpy as np
import gladesurface as prev
from gladesurface import (SIZES,GROUPS,coordinates,groups,origins,errors,measure,means,worst,compare,
                          selected,blocks)


planes,explain,windows=bs.planes,bs.explain,bs.windows


def witnesses(contrasts,xyz,block,flags,on,weight,wall,source):
    # Önceki katkı sayımları yalnız k işaretiyle karşılaştırılabildiği alt kümede.
    points={}
    for v in contrasts.values():
        p=v['worst_step']['pixel']
        x,y=p['x'],p['y']
        label=str(x)+'/'+str(y)
        if label in points:continue
        i,=np.where((xyz[:,0]==x)&(xyz[:,1]==y))[0]
        n,_,b0,valid,_,slot=flags[0,:,i].T
        signed={m:(arr[0,:,i].astype(int)-arr[1,:,i]).tolist()for m,arr in zip(NAMES,block[:-1],strict=True)}
        active=n&b0&~valid
        values=[source[0,j,i].tolist()if active[j]else None for j in range(6)]
        points[label]=dict(start=int(xyz[i,2]),slot=slot.astype(int).tolist(),on=on[:,i].tolist(),
                           wall=wall[:,i].tolist(),k=weight[:,i].tolist(),fixed=values,e=signed)
    return points


def digest_case(block,case,previous):
    xyz=coordinates(case)
    assert len(xyz)==SIZES[case]
    flags,on,weight,wall=planes(block[-1],xyz)
    old,value=previous
    np.testing.assert_array_equal(flags,old)
    why=explain(flags,value,on,weight)
    masks=groups(on,flags[0,:,:,2])
    metrics={n:errors(z)for n,z in zip(NAMES,block[:-1],strict=True)}
    scores={n:measure(f,masks)for n,f in metrics.items()}
    sums={n:hashlib.sha256(z.tobytes()).hexdigest()for n,z in zip(NAMES,block[:-1],strict=True)}
    pairs={}
    for a,b in PAIRS:
        ia,ib=NAMES.index(a),NAMES.index(b)
        delta=block[ia]!=block[ib]
        pairs[b]=dict(control=int(delta[1].sum()),off=int(delta[0][~on].sum()),
                      changed=delta[0].any(-1).sum(1).tolist())
    refs=[(a,b)for a in NAMES[:2]for b in NAMES[2:]]+list(PAIRS)
    contrasts={a+'/'+b:compare(metrics[a],metrics[b],on,xyz)for a,b in refs}
    # Aynı zaman adımında k ve geçerli duvar taşıma koşulları birbirini dışlar.
    state=on.astype(int)+2*wall.astype(int)
    transitions={}
    for i in range(3):
        for j in range(3):
            m=(state[:-1]==i)&(state[1:]==j)
            totals={n:(f['movement']*m).sum(1).tolist()for n,f in metrics.items()}
            transitions[str(i)+str(j)]=dict(count=m.sum(1).tolist(),sse=totals)
    return dict(energy=why,counts={k:int(m.sum())for k,m in masks.items()},scores=scores,
                peak={n:int(f['peak'].max())for n,f in metrics.items()},pairs=pairs,contrasts=contrasts,
                sha=sums,wall=wall.sum(1).tolist(),transitions=transitions,
                windows=windows(contrasts,xyz,metrics,on,wall),
                witnesses=witnesses(contrasts,xyz,block,flags,on,weight,wall,value))


REFERENCE={'bough':NAMES[:2],'orchard':('V3',*NAMES[2:])}


def provenance():
    keys=['test_orchardsurface.py','orchardsurface.py','onsettrace.py','onsettrace_capture.py',
          'onsettrace_flat.py','fitmatched.py','../../../tests/fast217.cpp','../../../tests/sade217.cpp',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp']
    return {k:sha(D/k)for k in keys+['evidence/'+p+'-'+n+'.txt'for p in REFERENCE for n in NETS]}


def match(net,lines):
    counts={}
    for p,names in REFERENCE.items():
        ci=(E/f'{p}-{net}.txt').read_text().splitlines()
        actual=selected(lines,names)
        expected=selected(ci,names)
        for key,row in actual.items():
            assert row==expected[key],(p,net,key,row,expected[key])
        counts[p]=len(actual)
    fresh=read('surface_bough')['log'][net]
    assert selected(lines,NAMES[:2])==selected(fresh,NAMES[:2])
    return counts


def collect(tmp,primary,extra,earlier):
    previous=read('surface_bough')
    pins=previous['capture']
    assert pins==json.loads((earlier/'record.json').read_text())
    assert pins['generated']==bs.generated(earlier)
    info=json.loads((tmp/'record.json').read_text())
    assert info['sources']==sources()and info['generated']==generated(tmp)
    assert info['device']==DEVICE and info['binaries']==read('freshgate')['binaries']
    doc=dict(frames=FRAMES,strength=3.,sources=provenance(),capture=info,log={},matched={},records={})
    for net in NETS:
        trace=tmp/(net+'.bin')
        log=tmp/(net+'.txt')
        assert info['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 672 frames 4 scenes 0 locked'
        assert not any('ERROR'in l for l in lines)
        own=doc['log'][net]=[l for l in lines if l.startswith(TAGS)]
        assert len(own)==72
        doc['matched'][net]=match(net,own)
        base=origins((primary,extra),net)
        old=earlier/(net+'.bin')
        assert sha(old)==pins['files'][net]['trace']
        for (case,block),(label,ref)in zip(blocks(trace),blocks(old),strict=True):
            assert case==label
            for idx in (0,1,-1):
                other=bs.NAMES.index(NAMES[idx]) if idx>=0 else -1
                np.testing.assert_array_equal(block[idx],ref[other])
            doc['records'][net+'/'+case]=digest_case(block,case,base[case])
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)==4 and sys.argv[1]=='--capture':
        capture(*[Path(a).resolve()for a in sys.argv[2:]])
    elif len(sys.argv)==6 and sys.argv[1]=='--collect':
        data=collect(*[Path(a).resolve()for a in sys.argv[2:]])
        from test_orchardsurface import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],data['matched'],sha(OUT))
    else:
        raise SystemExit('orchardsurface.py --capture V3 init23 | --collect FOLDER ONSET ONSET_FLAT BOUGH')
