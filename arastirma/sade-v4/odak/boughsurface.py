"""Aynı altı açık karede Bough, V3 ve Beech. Yalnız tanı kopyası k işaretini verir."""
import os,sys,json,shutil,tempfile,hashlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):os.environ[k]='1'
from gaptrace import invoke,replace
from summary import D,ROOT,E,sha,read
from fitmatched import DEVICE

OUT=E/'surface_bough.json'
NAMES=('V3','beech','hazel','holly','aspen','rowan')
PAIRS=(('hazel','holly'),('aspen','rowan'))
NETS=('base','alt')
CASES=('flat/walk30','dark/rise','flat/walk60','dark/walk30')
WORK=Path('/workspace/scratch/boughsurface')
TAGS=('AROW ','AAGE ','RROW ')
FRAMES=12*2*7*len(CASES)*len(NETS)
TRACE="""
    if(!in_group())return vec3(1.);
    uvec2 posZ=gl_GlobalInvocationID.xy;
    if(posZ.y==0u && posZ.x<256u)return vec3(posZ.x,255u-posZ.x,posZ.x^85u)/255.;
    uint atZ=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
    float trustZ=now_at(atZ).a;
    if(!(addedC>=0. && addedC<=.50001*(1.-gap) && g_new>=0. && g_new<=1. && gap>=0. && gap<=1. && trustZ>=0. && trustZ<=1.))
        return vec3(1.);
    bool wallZ=pc.strength_delta==1. && v4_valid && v4_gap==0. && g_new>0. &&
               length(g_moves*pc.mscale)<.25 && v4_change==0.;
    uint bitsZ=128u*uint(wallZ)+uint(addedC>0.)+2u*uint(gap==0.)+4u*uint(g_new>0.)+8u*uint(v4_valid)
              +16u*uint(trustZ==0.)+32u*pc.slot+64u*uint(g_new==1.);
    return vec3(float(bitsZ),roundEven(255.*addedC),roundEven(255.*gap))/255.;
"""
CAPTURE="""
            verifyPair(a,b);
            std::vector<unsigned char> bytes;
            for(const Played* r:{&a,&b}){
                if(id==6)for(int u=1;u<int(Length);u++)for(int x=0;x<256;x++){
                    const auto* v=&r->rgb[u][3*x];
                    require(v[0]==x&&v[1]==255-x&&v[2]==(x^85),"lost marker");
                }
                for(int age=0;age<6;age++)for(auto [j,start]:mask){
                    require(start>0 && start+age<int(Length) && j/3/int(W)>0,"mask index");
                    const auto* v=&r->rgb[start+age][j];
                    bytes.insert(bytes.end(),v,v+3);
                }
            }
            out.write((const char*)bytes.data(),bytes.size());
            require(bool(out),"binary write");
            if(id<6)assess(mask,names[id],a,b,ref,bare);
"""


def instrument(program):
    assert program.count('addedC=v4_valid?0.:(clamp(g_new,0.,1.)*(1.-gap))*supportH;')==1
    return replace(program,'    return base+clamp(y,-reach,reach);',TRACE)


def fixture(src):
    src=replace(src,'argc==7,"net V3 hybrid candidate1 candidate2 candidate3"',
                'argc==10,"net V3 beech hazel holly aspen rowan flag output"')
    src=replace(src,'"V3","weave",methodName(argv[4]),methodName(argv[5]),methodName(argv[6])',
                '"V3","beech","hazel","holly","aspen","rowan","flag"')
    src=replace(src,'for(int i=1;i<5;i++)for(int j=0;j<i;j++)require(names[i]!=names[j],"duplicate label");',
        'for(int i=1;i<7;i++)require(names[i]==methodName(argv[i+2]),"method name");\n'
        '    std::ofstream out(argv[9],std::ios::binary); require(bool(out),"output path");')
    src=replace(src,'    for(int unit=0;unit<24;unit++){','    for(int unit:{18,2,19,0}){')
    src=replace(src,'for(int id=0;id<5;id++){','for(int id=0;id<7;id++){')
    src=replace(src,'            if(power==3)assess(mask,names[id],a,b,ref,bare);\n            else require(!changes(ref,a)&&!changes(bare,b),"changed endpoint");',CAPTURE)
    src=replace(src,'    require(frames==2880,"coverage");','    out.close();require(bool(out)&&frames==672,"coverage");')
    return '#include <fstream>\n'+replace(src,'22 scenes 2 locked','4 scenes 0 locked')


def sources():
    keys=('gladesurface.py','evidence/gladesurface.json','evidence/pairage.json','boughmodel.py','boughshader.py','boughplan.py','evidence/parity_bough.json',
          'evidence/boughfit.json','evidence/branchfit.json','evidence/onsettrace.json','evidence/freshgate.json',
          'evidence/glade-base.txt','evidence/glade-alt.txt','evidence/parity_bough.json',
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
        clean=(src.parent/'init21'if n=='beech'else src)/(n+'_clean.comp')
        assert sha(clean)==read('parity_glade'if n=='beech'else'parity_bough')['results'][n]['clean']
        kernels[n]=clean.read_text()
    # K hesabında iki temiz kaynak aynı kodu çalıştırıyor.
    pieces=[kernels[n].split('        precise vec3 predicted=f;')[1].split('        if(pc.slot==0u){')[0]for n in ('holly','rowan')]
    assert pieces[0]==pieces[1] and 'addedC='in pieces[0]
    assert 'opposedB=max(-dot(f,errorH),0.);' in pieces[0]
    rows=[kernels[n].split('precise float halfD=')[1].split('// V4_ROUTE')[0]for n in NAMES[2:]]
    assert len(set(rows))==1 and 'pairW=' in rows[0]
    kernels['flag']=instrument(kernels['holly'])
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


def planes(words,xyz):
    bits=words[...,0]
    assert not (bits==255).any()
    wall=(bits&128)!=0
    plain=words.copy()
    plain[...,0]&=127
    flags,on,weight=prev.planes(plain,xyz)
    assert not wall[1].any() and not (wall[0]&on).any()
    assert not (wall&~(flags[...,0]&flags[...,2]&flags[...,3])).any()
    return flags,on,weight,wall[0]


def explain(flags,values,on,weight):
    # İlk koşul geçersiz geçmiş ve boşluk sıfır. Bu alt kümede duvar ek adımı yok.
    # Önceki iki katkı 1/64 kodluk ızgarada. Tam FP32 işareti ayrıca gölgelendiriciden.
    n,_,b0,valid,_,slot=np.moveaxis(flags[0],-1,0)
    f,r=np.split(values[0],2,axis=-1)
    sq=lambda t:(t*t).sum(-1)
    eps=1./128.+.0001
    estimate=(f*(f-r)).sum(-1)
    # f hatası en çok eps, f-r hatası 2 eps ve üç kanalın çarpım artığı en çok 6 eps².
    radius=eps*(abs(f-r)+2.*abs(f)).sum(-1)+6.*eps*eps+.01
    lower,upper=estimate-radius,estimate+radius
    mask=n&~valid&b0
    assert not (mask&(lower>0.)&~on).any() and not (mask&(upper<=0.)&on).any()
    out=[]
    for i in range(6):
        row=mask[i]
        pos=on[i]
        q=lambda a:np.percentile(a,[5,50,95]).tolist()if len(a)else []
        by_slot=[]
        for v in (0,1):
            select=row&(slot[i]==v)
            by_slot.append(dict(n=int(select.sum()),positive=int((pos&select).sum()),
                                threshold=q(estimate[i,select]),f_energy=q(sq(f[i,select])),
                                r_energy=q(sq(r[i,select])),k_codes=q(weight[i,select&pos])))
        out.append(dict(slots_zero=by_slot,eligible_zero=int(row.sum()),positive=int((row&pos).sum()),
                        definite_yes=int((row&(lower[i]>0.)).sum()),definite_no=int((row&(upper[i]<=0.)).sum()),
                        boundary=int((row&(lower[i]<=0.)&(upper[i]>0.)).sum()),
                        threshold_p05_p50_p95=q(estimate[i,row]),k_codes_p05_p50_p95=q(weight[i,pos]),
                        on=int(pos.sum()),tiny=int((pos&(weight[i]==0.)).sum()),
                        on_by_slot=[int((pos&(slot[i]==v)).sum())for v in (False,True)]))
    return out


def windows(contrasts,xyz,metrics,on,wall):
    x,y,t=xyz.T
    groups={}
    for key,con in contrasts.items():
        a,b=key.split('/')
        p=con['worst_step']['patch']
        j=p['age']-1
        mask=(abs(x-p['x'])<=2)&(abs(y-p['y'])<=2)&(t==p['frame']-j)
        assert mask.sum()==25
        sums={n:int(f['movement'][j-1,mask].sum())for n,f in metrics.items()}
        assert sums[b]-sums[a]==p['delta']
        span=lambda z:z[j-1:j+1,mask].sum(1).tolist()
        groups[key]=dict(sse=sums,active=span(on),wall=span(wall))
    return groups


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


REFERENCE={'glade':NAMES[:2],'bough':('V3',*NAMES[2:])}


def provenance():
    keys=['test_boughsurface.py','boughsurface.py','onsettrace.py','onsettrace_capture.py',
          'onsettrace_flat.py','fitmatched.py','../../../tests/fast217.cpp','../../../tests/sade217.cpp',
          'evidence/parity_glade.json','../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp']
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
    fresh=read('gladesurface')['log'][net]
    assert selected(lines,NAMES[:2])==selected(fresh,NAMES[:2])
    return counts


def collect(tmp,primary,extra):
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
        for case,block in blocks(trace):
            doc['records'][net+'/'+case]=digest_case(block,case,base[case])
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)==4 and sys.argv[1]=='--capture':
        capture(*[Path(a).resolve()for a in sys.argv[2:]])
    elif len(sys.argv)==5 and sys.argv[1]=='--collect':
        data=collect(*[Path(a).resolve()for a in sys.argv[2:]])
        from test_boughsurface import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],data['matched'],sha(OUT))
    else:
        raise SystemExit('boughsurface.py --capture V3 init22 | --collect FOLDER ONSET ONSET_FLAT')
