"""Aynı altı açık karede Glade, V3 ve Elm. Yalnız tanı kopyası k işaretini verir."""
import os,sys,json,shutil,tempfile,hashlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):os.environ[k]='1'
from gaptrace import invoke,replace
from summary import D,ROOT,E,sha,read
from fitmatched import DEVICE

OUT=E/'gladesurface.json'
NAMES=('V3','elm','ash','birch','beech','maple')
PAIRS=(('ash','birch'),('beech','maple'))
NETS=('base','alt')
CASES=('flat/walk30','dark/rise','flat/walk60','dark/walk30')
WORK=Path('/workspace/scratch/gladesurface')
TAGS=('AROW ','AAGE ','RROW ')
FRAMES=12*2*7*len(CASES)*len(NETS)
TRACE="""
    if(!in_group())return vec3(1.);
    uvec2 posZ=gl_GlobalInvocationID.xy;
    if(posZ.y==0u && posZ.x<256u)return vec3(posZ.x,255u-posZ.x,posZ.x^85u)/255.;
    uint atZ=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
    float trustZ=now_at(atZ).a;
    if(!(addedC>=0. && addedC<=1. && g_new>=0. && g_new<=1. && gap>=0. && gap<=1. && trustZ>=0. && trustZ<=1.))
        return vec3(1.);
    uint bitsZ=uint(addedC>0.)+2u*uint(gap==0.)+4u*uint(g_new>0.)+8u*uint(v4_valid)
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
                'argc==10,"net V3 elm ash birch beech maple flag output"')
    src=replace(src,'"V3","weave",methodName(argv[4]),methodName(argv[5]),methodName(argv[6])',
                '"V3","elm","ash","birch","beech","maple","flag"')
    src=replace(src,'for(int i=1;i<5;i++)for(int j=0;j<i;j++)require(names[i]!=names[j],"duplicate label");',
        'for(int i=1;i<7;i++)require(names[i]==methodName(argv[i+2]),"method name");\n'
        '    std::ofstream out(argv[9],std::ios::binary); require(bool(out),"output path");')
    src=replace(src,'    for(int unit=0;unit<24;unit++){','    for(int unit:{18,2,19,0}){')
    src=replace(src,'for(int id=0;id<5;id++){','for(int id=0;id<7;id++){')
    src=replace(src,'            if(power==3)assess(mask,names[id],a,b,ref,bare);\n            else require(!changes(ref,a)&&!changes(bare,b),"changed endpoint");',CAPTURE)
    src=replace(src,'    require(frames==2880,"coverage");','    out.close();require(bool(out)&&frames==672,"coverage");')
    return '#include <fstream>\n'+replace(src,'22 scenes 2 locked','4 scenes 0 locked')


def sources():
    keys=('glademodel.py','gladeshader.py','gladeplan.py','evidence/parity_glade.json',
          'evidence/gladepair.json','evidence/onsettrace.json','evidence/freshgate.json',
          'evidence/crown-base.txt','evidence/crown-alt.txt','evidence/parity_crown.json',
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
        clean=(src.parent/'init20'if n=='elm'else src)/(n+'_clean.comp')
        assert sha(clean)==read('parity_crown'if n=='elm'else'parity_glade')['results'][n]['clean']
        kernels[n]=clean.read_text()
    # K hesabında iki temiz kaynak aynı kodu çalıştırıyor.
    pieces=[kernels[n].split('        precise vec3 predicted=f;')[1].split('        if(pc.slot==0u){')[0]for n in ('birch','maple')]
    assert pieces[0]==pieces[1] and 'addedC='in pieces[0]
    kernels['flag']=instrument(kernels['birch'])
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
import onsettrace as onset

SIZES={'flat/walk30':11172,'dark/rise':77044,'flat/walk60':4746,'dark/walk30':11172}
GROUPS=('all','on','off','open_on','open_off','gap_on','gap_off','later','never')
FLOOR=np.array([.0003283056278903389,.0005702208536381081])*255.**2


def coordinates(case):
    y,x=np.mgrid[5:211,5:379]
    if case=='dark/rise':return np.column_stack((x.ravel(),y.ravel(),np.full(x.size,6)))
    stride=18 if case.endswith('30')else 9
    def inside(t,extra=0):
        a,b=39+extra,60+extra
        return (x-(66+stride*t))**2*b*b+(y-108)**2*a*a<a*a*b*b
    last=np.full(x.shape,-1)
    for t in range(12):last[inside(t)]=t
    first=last+1
    take=(last>=0)&(first<=6)&~inside(first,2)
    return np.column_stack((x[take],y[take],first[take]))


def planes(words,xyz):
    bits,k,gap=np.moveaxis(words,-1,0)
    assert bits.max()<128
    on,b0,n,valid,empty,slot,full=[(bits&(1<<j))!=0 for j in range(7)]
    assert not (on&(~n|valid)).any() and not (valid&~b0).any()
    assert not ((k>0)&~on).any() and not ((gap>0)&b0).any()
    assert not n[1].any() and valid[1].all() and b0[1].all() and not on[1].any()
    assert np.all(slot==(xyz[None,None,:,2]+np.arange(6)[None,:,None])%2)
    flags=np.stack((n,full,b0,valid,empty,slot),axis=-1)
    return flags,on[0],k[0]


def origins(root,net):
    paths=[Path(k)for k in root]
    doc=read('onsettrace')
    assert sha(D/'onsettrace.py')==doc['source']
    return {**onset.read_data(paths[0],doc['capture'],net),**onset.read_data(paths[1],doc['flat'],net)}


def explain(flags,values,on,weight):
    # Çekirdek 0/1 işareti tam FP32'den alır. Bu ikincil denetim 1/64 kodluk ölçümleri kullanır.
    n,_,b0,valid,_,slot=np.moveaxis(flags[0],-1,0)
    f,r=np.split(values[0],2,axis=-1)
    floor=FLOOR[slot.astype(int)]
    sq=lambda t:(t*t).sum(-1)
    eps=1./128.+.0001
    low=lambda t:sq(np.maximum(abs(t)-eps,0.))
    high=lambda t:sq(abs(t)+eps)
    # 0,01 kod² FP32 iç çarpım payı. İşaret kararında bu pay kullanılmaz.
    lower,upper=low(f)-2.*high(r)-floor-.01,high(f)-2.*low(r)-floor+.01
    estimate=sq(f)-2.*sq(r)-floor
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


def groups(on,b0):
    first=on[0]
    return dict(all=np.ones_like(first),on=first,off=~first,open_on=first&b0[0],open_off=~first&b0[0],
                gap_on=first&~b0[0],gap_off=~first&~b0[0],later=~first&on.any(0),never=~on.any(0))


def errors(y):
    # Adayın olay ve kendi eşinin işaretli RGB farkı, int32 ile güvenli çarpım.
    v=y[0].astype(np.int32)-y[1]
    step=np.diff(v,axis=0)
    away=np.maximum(np.diff(abs(v),axis=0),0)+np.where(v[1:]*v[:-1]<0,np.minimum(abs(v[1:]),abs(v[:-1])),0)
    return dict(absolute=abs(v).sum(2),squared=(v*v).sum(2),peak=abs(v).max(2),
                chroma=((v[:,:,0]-v[:,:,1])**2+(v[:,:,2]-v[:,:,1])**2),
                movement=(step*step).sum(2),common3=step.sum(2)**2,away=away.sum(2))


def group_sums(fields,mode):
    return {key:arr[:,mode].sum(1).tolist()for key,arr in fields.items()if key!='peak'}


def measure(fields,selection):
    return {k:group_sums(fields,m)for k,m in selection.items()}


def means(s,n):
    if not n:return None
    return dict(mae=sum(s['absolute'])/(18*n),first=s['absolute'][0]/(3*n),
                first3=sum(s['absolute'][:3])/(9*n),last3=sum(s['absolute'][3:])/(9*n),
                rms=(sum(s['squared'])/(18*n))**.5,chroma=(sum(s['chroma'])/(12*n))**.5,
                temporal=(sum(s['movement'])/(15*n))**.5,away=sum(s['away'])/(15*n),
                ages=[x/(3*n)for x in s['absolute']])


def worst(diff,xyz):
    # 5×5 yalnız tüm 25 pikselin aynı gerçek karede ve aynı yaştaki örnekleriyle.
    height=diff.shape[0]
    assert height in (5,6)
    shift=6-height
    j,i=np.unravel_index(diff.argmax(),diff.shape)
    spot=dict(x=int(xyz[i,0]),y=int(xyz[i,1]),frame=int(xyz[i,2]+j+shift),age=int(j+1+shift),delta=int(diff[j,i]))
    x,y,start=xyz.T
    patch=None
    for t in np.unique(start):
        locations=start==t
        cols,rows=x[locations],y[locations]
        l,r=cols.min(),rows.min()
        a=np.zeros((7,rows.max()-r+1,cols.max()-l+1),np.int64)
        a[:height,rows-r,cols-l]=diff[:,locations]
        a[6,rows-r,cols-l]=1
        z=np.pad(a,((0,0),(1,0),(1,0))).cumsum(1).cumsum(2)
        sq=z[:,5:,5:]-z[:,:-5,5:]-z[:,5:,:-5]+z[:,:-5,:-5]
        if not (sq[6]==25).any():continue
        sq[:height,sq[6]!=25]=np.iinfo(np.int64).min
        u,v,w=np.unravel_index(sq[:height].argmax(),sq[:height].shape)
        score=int(sq[u,v,w])
        if patch is None or score>patch['delta']:
            patch=dict(x=int(l+w+2),y=int(r+v+2),frame=int(t+u+shift),age=int(u+1+shift),delta=score)
    assert patch is not None
    return dict(pixel=spot,patch=patch)


def partition(diff,mask):
    return dict(n=mask.sum(1).tolist(),positive=np.where(mask,np.maximum(diff,0),0).sum(1).tolist(),
                negative=np.where(mask,np.maximum(-diff,0),0).sum(1).tolist(),
                worse=((diff>0)&mask).sum(1).tolist(),better=((diff<0)&mask).sum(1).tolist())


def compare(old,new,on,xyz):
    # Pozitif işaret kötüleşme. Hareket ve renk için fark, kare hataların farkı.
    diff={k:new[k]-old[k]for k in ('absolute','chroma','movement','common3','away')}
    loc=worst(diff['absolute'],xyz)
    static=np.broadcast_to(on[0],on.shape)
    cells={}
    for key,v in diff.items():
        masks=dict(first_on=static[:len(v)],first_off=~static[:len(v)])
        if len(v)==6:masks.update(current_on=on,current_off=~on)
        else:
            for a in (0,1):
                for b in (0,1):masks[str(a)+str(b)]=(on[:-1]==a)&(on[1:]==b)
        cells[key]={group:partition(v,m)for group,m in masks.items()}
    return dict(worst=loc,worst_step=worst(diff['movement'],xyz),split=cells)


def digest_case(block,case,previous):
    xyz=coordinates(case)
    assert len(xyz)==SIZES[case]
    flags,on,weight=planes(block[-1],xyz)
    old,value=previous
    np.testing.assert_array_equal(flags,old)
    why=explain(flags,value,on,weight)
    masks=groups(on,flags[0,:,:,2])
    metrics={n:errors(z)for n,z in zip(NAMES,block[:-1],strict=True)}
    scores={n:measure(f,masks)for n,f in metrics.items()}
    pairs={}
    for a,b in PAIRS:
        ia,ib=NAMES.index(a),NAMES.index(b)
        delta=block[ia]!=block[ib]
        pairs[b]=dict(control=int(delta[1].sum()),off=int(delta[0][~on].sum()),
                      changed=delta[0].any(-1).sum(1).tolist())
    refs=[(a,b)for a in ('V3','elm')for b in NAMES[2:]]+list(PAIRS)
    contrasts={a+'/'+b:compare(metrics[a],metrics[b],on,xyz)for a,b in refs}
    return dict(energy=why,counts={k:int(m.sum())for k,m in masks.items()},scores=scores,
                peak={n:int(f['peak'].max())for n,f in metrics.items()},pairs=pairs,contrasts=contrasts)


REFERENCE={'crown':NAMES[:2],'glade':('V3',*NAMES[2:])}


def provenance():
    keys=['test_gladesurface.py','gladesurface.py','onsettrace.py','onsettrace_capture.py',
          'onsettrace_flat.py','fitmatched.py','../../../tests/fast217.cpp','../../../tests/sade217.cpp',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp']
    return {k:sha(D/k)for k in keys+['evidence/'+p+'-'+n+'.txt'for p in REFERENCE for n in NETS]}


def selected(lines,names):
    rows={}
    for line in lines:
        if not line.startswith(TAGS):continue
        tag,s,e,name,*_=line.split()
        case=s+'/'+e
        if case in CASES and name in names:
            key=(case,name,tag)
            assert key not in rows,key
            rows[key]=line
    assert set(rows)=={(k,n,t.strip())for k in CASES for n in names for t in TAGS}
    return rows


def match(net,lines):
    counts={}
    for p,names in REFERENCE.items():
        ci=(E/f'{p}-{net}.txt').read_text().splitlines()
        actual=selected(lines,names)
        expected=selected(ci,names)
        for key,row in actual.items():
            assert row==expected[key],(p,net,key,row,expected[key])
        counts[p]=len(actual)
    fresh=read('freshgate')['log'][net]
    assert selected(lines,NAMES[:2])==selected(fresh,NAMES[:2])
    return counts


def blocks(path):
    data=np.fromfile(path,dtype=np.uint8)
    assert data.size==7*36*sum(SIZES.values())
    for case in CASES:
        n=SIZES[case]
        block,data=data[:252*n],data[252*n:]
        yield case,block.reshape(7,2,6,n,3)
    assert not data.size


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
        from test_gladesurface import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],data['matched'],sha(OUT))
    else:
        raise SystemExit('gladesurface.py --capture V3 init21 | --collect FOLDER ONSET ONSET_FLAT')
