"""Plum için tek döngüde ton hesabı. Yalnız Orchard'ın on üç giriş bankası."""
import os,sys,subprocess,tempfile,hashlib,json,re
from pathlib import Path
sys.dont_write_bytecode=True
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import orchardparity as orchard
from parity import HERE,ROOT,LIMIT,F32,sha
from importlib.util import spec_from_file_location,module_from_spec
_spec=spec_from_file_location("_fastpair_check",HERE.parent/"koruma/shadercheck.py")
check=module_from_spec(_spec)
_spec.loader.exec_module(check)

PLAN='24bb5c82abf8029c35350736d815d4a18fd2b9f0a57a6619a2a488cdfc1fcb61'
PREVIOUS='c5d8bae3b0c8fb2732150c64576b4c88fa31ab9d9b092e7c5968d9426642e1a8'
CLEAN='11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5'
OUT=HERE/'evidence/fastpair.json'
BANKS=(*orchard.BANKS,orchard.EXTRA)
RUNS=('original','shared','trace_old','trace_new')
HEAD='vec3 v4_picture(vec3 x,vec3 p,vec3 q){'
END='// END_PICTURE'
HISTORY='    if(in_group() && v4_valid && gap<1.){'
RETURN='    return base+clamp(y,-reach,reach);'
TONE='    precise vec3 tone=vec3(greyG)+(hueB-vec3((((hueB.r+hueB.g)+hueB.b)/3.)));'
SAME='all(equal(floatBitsToUint(pH),floatBitsToUint(clamp(p,0.,1.)))) && all(equal(floatBitsToUint(qH),floatBitsToUint(base)))'
DIGEST=lambda data:hashlib.sha256(data).hexdigest()


def replace(src,old,new):
    assert src.count(old)==1,old
    return src.replace(old,new)


def split(src):
    assert src.count(HEAD)==src.count(END)==1
    a,b=src.split(HEAD)
    c,d=b.split(END)
    return a,HEAD+c,END+d


def share(source):
    pre,pic,post=split(source)
    x='precise vec3 dxG=x-vec3('
    grey='precise float greyG=0.;'
    assert pic.count(x)==pic.count(grey)==pic.count(TONE)==2
    # Önce iki kopyanın giriş rengi, katsayıları ve işlem sırasının aynı olduğunu doğrula.
    first,last=(s.split(TONE)[0]+TONE for s in pic.split(x)[1:])
    assert first==last and first.count('greyG+=')==16
    assert first.count('hueB+=')==first.count('hueF+=')==6
    shared,body=(x+first).split(grey)
    constants=[]
    for expr,name in [('(.03125+x.g)','fpGreen'),('(.03125+x.r)','fpRed'),
                      ('(1.+8.*x.b)','fpBlue'),('((x.r-.3)*(x.r-.3))','fpSquare'),
                      ('abs(dxG.r)','fpDx'),('abs(dxG.g)','fpDy')]:
        assert expr in body
        constants.append('    precise float '+name+'='+expr+';')
        body=body.replace(expr,name)
    prefix=pic[:pic.index('    precise vec3 d=vec3(0.);')]
    prefix=replace(prefix,'    vec3 a=clamp(p,0.,1.)-x,b=base-clamp(p,0.,1.);',
                   '    precise vec3 fpP=clamp(p,0.,1.);\n    vec3 a=fpP-x,b=base-fpP;')
    restore=pic[pic.index('    precise vec3 pH='):pic.index('    precise vec3 s=qH-x')]
    restore=replace(restore,'pH=clamp(p,0.,1.)','pH=fpP')
    tail=pic[pic.index(HISTORY):]
    # Tam boşlukta ilk ton gerekmiyor. Aynı P,Q için istek kutusu yine uygulanır.
    core=prefix+restore+shared+'\n'.join(constants)+"""
    precise vec3 d=vec3(0.),fpLast=vec3(0.);
    bool fpFull=gap>=1.;
    bool fpSame=all(equal(floatBitsToUint(pH),floatBitsToUint(fpP))) &&
                all(equal(floatBitsToUint(qH),floatBitsToUint(base)));
    bool fpBoth=gap>0. && !fpFull && !fpSame;
    [[dont_unroll]] for(int fpPass=0;fpPass<(fpBoth?2:1);++fpPass){
        bool fpMove=fpFull || fpPass==1;
        precise vec3 ag=fpMove?pH-x:a, bg=fpMove?qH-pH:b;
        precise vec3 s=(fpMove?qH:base)-x,t=bg-ag;
        """+grey+body+"""
        if(fpMove)fpLast=tone;
        else d=tone;
    }
    if(gap>0.){
        precise vec3 requested=clamp((qH-base)+((fpFull || fpBoth)?fpLast:d),loL,hiL);
        if(fpFull)d=requested;
        else{
            precise vec3 shiftL=requested-d;
            precise float lightG=((shiftL.r+shiftL.g)+shiftL.b)/3.;
            d=(d+vec3(lightG))+gap*(shiftL-vec3(lightG));
        }
    }
"""+tail
    assert core.count(TONE)==1 and core.count(HISTORY)==1
    assert core[core.index(HISTORY):]==tail
    for op in ('imageLoad(','imageStore(','texelFetch(','texture(','barrier(','post(','st_meta(','now_at(','own_at('):
        assert core.count(op)==pic.count(op)
    return pre+core+post


def trace(source,fast):
    # Her ton değerlendirmesine gerçek gövdenin sonunda bir işaret ekle.
    pre,pic,post=split(source)
    pic=replace(pic,HEAD,HEAD+'\n    int fpMask=0;bool fpHistory=false,fpEqual=false;')
    if fast:
        pic=replace(pic,TONE,TONE+'\n        fpMask+=fpMove?2:1;')
        pic=replace(pic,'    bool fpBoth=','    fpEqual=fpSame;\n    bool fpBoth=')
    else:
        assert pic.count(TONE)==2
        a,b,c=pic.split(TONE)
        pic=a+TONE+'\n    fpMask+=1;'+b+TONE+'\n    fpMask+=2;fpEqual='+SAME+';'+c
        pic=replace(pic,'    float gap=v4_gap;','    float gap=v4_gap;fpEqual=gap==0.;')
    pic=replace(pic,HISTORY,HISTORY+'\n        fpHistory=true;')
    return pre+replace(pic,RETURN,'    return vec3(float(fpMask),float(fpEqual),float(fpHistory));')+post


def input_hashes():
    result={k:sha(HERE/k)for k in ('FASTPAIR-PLAN.md','fastpair.py','test_fastpair.py','orchardparity.py',
       'boughparity.py','gladeparity.py','crownparity.py','groveparity.py','lockparity.py','supportparity.py',
       'spectrumparity.py','bandparity.py','jointparity.py','echoparity.py','parity.py','parity.cpp',
       '../koruma/shadercheck.py','evidence/parity_orchard.json','evidence/cost-orchard.json')}
    assert result['FASTPAIR-PLAN.md']==PLAN and result['evidence/parity_orchard.json']==PREVIOUS
    return result


def compile_modes(cc,src,defines):
    set_level=cc.compile_options_set_optimization_level
    results={}
    try:
        for label,level in (('base',0),('perf',2)):
            cc.compile_options_set_optimization_level=lambda opts,unused:set_level(opts,level)
            binary,asm=cc.compile(src,defines)
            cc.validate(binary)
            info=check.inspect(binary,asm)
            results[label]=dict(sha256=info['sha256'],bytes=len(binary),counts=info['counts'],
                                loops=info['opcodes'].get('OpLoopMerge',0),interface=info['interface'],
                                picture=info['per_function'].get('v4_picture'))
    finally:cc.compile_options_set_optimization_level=set_level
    return results


def layout(rows):
    # Optimizasyondan sonra tanımlayıcı numaraları farklı olabilir.
    by_name={}
    push=[]
    spec=[]
    for kind,k,v in rows:
        if kind=='Push':push.append([int(k),int(v)])
        elif kind=='SpecId':spec.append(int(v))
        else:
            assert kind in ('Binding','DescriptorSet')
            by_name.setdefault(k,{})[kind]=int(v)
    bindings=sorted([a['DescriptorSet'],a['Binding']]for a in by_name.values())
    return dict(bindings=bindings,push=sorted(push),spec=sorted(spec))


def static_cost(old,new):
    cc=check.Compiler('libshaderc.so.1')
    original=json.loads((HERE/'evidence/cost-orchard.json').read_text())['plum']
    result={}
    deps={}
    for label,text in [('original',old),('shared',new)]:
        includes={}
        src=check.expand(text,(ROOT/check.FAST).resolve(),includes).encode()
        if deps:assert deps==includes
        deps=includes
        rec=result[label]=compile_modes(cc,src,['LEMMY_SADE'])
        for mode,info in rec.items():
            if label=='original':
                assert {**info['counts'],'sha256':info['sha256']}==original[mode]
            info['layout']=layout(info['interface'])
            info['interface']=DIGEST(json.dumps(info['interface'],separators=(',',':')).encode())
    for mode in ('base','perf'):
        a,b=(result[key][mode]for key in ('original','shared'))
        assert a['layout']==b['layout']
    return dict(full=result,includes=deps)


def command(args):
    proc=subprocess.run(args,text=True,capture_output=True)
    if proc.returncode or re.search(r'Validation Error|SYNC-HAZARD|VUID-|\bERROR\b',proc.stdout+proc.stderr):
        raise RuntimeError(proc.stdout+proc.stderr)
    return proc.stdout.strip()


def compile_all(tmp,old,new,record):
    exe=tmp/'parity'
    inc=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    command(['g++','-std=c++20','-I',inc,HERE/'parity.cpp','-l:libvulkan.so.1','-o',exe])
    results={}
    for key,text in zip(RUNS,(old,new,trace(old,False),trace(new,True)),strict=True):
        kernel=orchard.band.joint.extract(text)
        if '[[dont_unroll]]'in kernel:
            kernel=replace(kernel,'#version 460','#version 460\n#extension GL_EXT_control_flow_attributes : require')
        src=tmp/(key+'.comp')
        src.write_text(kernel)
        spv=tmp/(key+'.spv')
        command(['glslangValidator','-V','--target-env','vulkan1.3',src,'-o',spv])
        command(['spirv-val','--target-env','vulkan1.3',spv])
        info=check.inspect(spv.read_bytes(),command(['spirv-dis',spv]).encode())
        meta=results[key]=dict(clean=DIGEST(text.encode()),kernel=sha(src),spirv=sha(spv))
        if key=='original':
            assert all(v==record['results']['plum'][k]for k,v in meta.items())
        meta.update(counts=info['counts'],loops=info['opcodes'].get('OpLoopMerge',0))
    return exe,results

def evaluate(tmp,exe,label,rows):
    out=tmp/'result.bin'
    driver=command([exe,tmp/(label+'.spv'),tmp/'input.bin',out])
    assert driver==orchard.DEVICE
    actual=np.fromfile(out,dtype=F32).reshape(rows.shape)
    assert (actual[:,:,3,3]==1.).all() and np.isfinite(actual[:,:,3,:]).all()
    for axis in (slice(0,3),slice(4,None)):
        assert np.array_equal(actual[:,:,axis].view('u4'),rows[:,:,axis].view('u4'))
    return actual[:,:,3,:3].copy()


def compare(a,b):
    delta=np.abs(a.astype(np.float64)-b)*255.
    bits=a.view('u4')!=b.view('u4')
    half=lambda z:z.astype(np.float16)
    rnd=lambda z:np.rint(half(z).astype(np.float64)*255.)
    witness=None
    if bits.any():
        i,j=np.argwhere(bits)[0]
        witness=dict(index=int(i),channel='RGB'[j],original=float(a[i,j]),shared=float(b[i,j]),
                     bits=[int(z.view('u4')[i,j])for z in (a,b)])
    return dict(channels=int(a.size),different=int(bits.sum()),numeric=int((a!=b).sum()),
                peak=float(delta.max()),over=int((delta>LIMIT).sum()),
                fp16=int((half(a).view('u2')!=half(b).view('u2')).sum()),
                rgb8=int((rnd(a)!=rnd(b)).sum()),first=witness)


def inspect_trace(r,t0,t1):
    gap,n,valid=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
    assert np.all((gap>=0.)&(gap<=1.))
    some=(gap>0.)&(gap<1.)
    old,same,hist=t0.T
    shared=t1[:,0]
    assert np.array_equal(t0[:,1:],t1[:,1:])
    assert np.all((same==0)|(same==1))
    eq=same==1
    assert np.all(eq[gap==0.])
    assert np.array_equal(hist,valid&(gap<1.))
    assert np.array_equal(old,1+2*(gap>0.))
    assert np.array_equal(shared,np.where(gap==1.,2,np.where(some&~eq,3,1)))
    def count(mask):
        num=lambda x:int((mask&x).sum())
        return dict(centres=int(mask.sum()),zero=num(gap==0.),full=num(gap==1.),same=num(some&eq),
                    partial=num(some&~eq),history=num(hist==1),
                    original=num(old==1)+2*num(old==3),
                    shared=num(shared!=3)+2*num(shared==3),moved_only=num(shared==2))
    return dict(all=count(np.ones(len(r),bool)),age0=count(n==0.),older=count(n!=0.))


def sumrows(rows):
    d={k:sum(r[k]for r in rows)for k in ('channels','different','numeric','over','fp16','rgb8')}
    d['peak']=max(r['peak']for r in rows)
    d['paths']={part:{k:sum(r['paths'][part][k]for r in rows)for k in vals}
                for part,vals in rows[0]['paths'].items()}
    return d


def records(tmp,old,new):
    previous=json.loads(orchard.OUT.read_text())
    exe,kernels=compile_all(tmp,old,new,previous)
    print('compiled',flush=True)
    records={}
    for key,rows in orchard.banks():
        path=tmp/'input.bin'
        rows.tofile(path)
        h=sha(path)
        assert h==previous['sha256'][key]
        buffers={name:evaluate(tmp,exe,name,rows)for name in RUNS}
        phases=[]
        for i,r in enumerate(rows):
            a,b,t0,t1=(buffers[n][i]for n in RUNS)
            result=compare(a,b)
            result['paths']=inspect_trace(r,t0,t1)
            result['sha256']={k:DIGEST(v[i].tobytes())for k,v in buffers.items()}
            phases.append(result)
        total=sumrows(phases)
        records[key]=dict(input_sha256=h,phases=phases,total=total)
        print(key,total['different'],total['paths']['all'],flush=True)
    return dict(kernels=kernels,records=records,summary=sumrows([r for rec in records.values()for r in rec['phases']]))


def main(path):
    assert sha(path)==CLEAN
    before=input_hashes()
    old=path.read_text()
    new=share(old)
    with tempfile.TemporaryDirectory()as d:
        report=records(Path(d),old,new)
    report.update(sources=before,strength=3.,driver=orchard.DEVICE,limit=LIMIT,
        numpy=np.__version__,compiler=command(['glslangValidator','--version']).splitlines()[0],
        costs=static_cost(old,new))
    assert sha(path)==CLEAN and input_hashes()==before
    OUT.write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print(sha(OUT),report['summary'],flush=True)
    if report['summary']['different']:sys.exit('FP32 bitleri ayrıldı, sonuç kaydedildi.')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=2:raise SystemExit('fastpair.py PLUM_CLEAN.comp')
    main(Path(sys.argv[1]))
