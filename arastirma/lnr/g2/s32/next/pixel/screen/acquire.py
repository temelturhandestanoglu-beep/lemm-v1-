"""Isolated light and native render pairs. No fallback to the desktop."""
from pathlib import Path
import inspect,types,re,struct
import numpy as np
from light32game import measure as base
from identity import sha,digest,read,candidate
from game.proof import rows

ROOT=base.ROOT
WORK=ROOT/'.work/pixel/screen'
HERE=Path(__file__).resolve().parent
STANDARD=('map-easy/easy','map-easy/fence','map-easy/maze')
TRACK=('map-fwp/atrium','map-mym/climb')
PINS={'r42':'073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e',
      'r50':'5787c535192c103d48d6b971002cb2f9e9c3e580135cb4c6f0b8ae85b0d3cb32',
      'r52':'e60dd43cff7f6015e7c6783bf5fdba6162ef3e5aafa8452b88c243d9fa2cd8d4',
      's32':base.PINS['s32'],'g32':base.PINS['g32'],
      'F':'40bc2bbcfb988dd12b98b6fe6f70606e9e9dd7f938b66237513aeed417ec4d26'}
BASE_SHA='aed41e9a3e1ae80cb7a8863982ee34d28c94e104680757745142c8cc2b8a7961'


def sources_text():
    # Reuse only the pinned previous builder and launch code, never its scores.
    if sha(base.__file__)!=BASE_SHA:raise ValueError("legacy source")
    code=inspect.getsource(base.build)+'\n'+inspect.getsource(base.launch)
    for before,after in (
        ("raw=sources(MODELS['r32'],'r32')","raw=student(MODELS['Y'],LABEL)"),
        ("raw17=sources(MODELS['r17'],'r17')","raw17=sources(MODELS['r42'],'r42')"),
        ('if (!lnr_native) glDisable(GL_LIGHT1);','if (!lnr_native && !getenv("G2_BOTH")) glDisable(GL_LIGHT1);'),
        ("p.write_text(sub(s,",r"""p.write_text('#include <stdlib.h>\n'+sub(s,"""),
        ('def launch(home,folder,display,level):','def launch(home,folder,display,level,both):'),
        ("G2_MODEL=str(MODELS['r32'])","G2_PRIVATE_XVFB='1',G2_MODEL=str(MODELS['Y'])"),
        ("'map-easy/'+level+'.sol'","level+'.sol'"),
        ("    with (folder/'run.log')",'''    if both:e['G2_BOTH']='1'
    if level in TRACK:e.update(G2_TRACK='1',G2_MIN='35')
    with (folder/'run.log')''')):
        code=base.sub(code,before,after)
    return code


def build(home,student,label):
    from engine import native_pixel
    if not re.fullmatch('[a-z0-9_]{1,32}',label):raise ValueError("label")
    if student.is_symlink() or not student.is_file():raise ValueError("model")
    models={k:ROOT/f's32/next/models/{k}.lnr' for k in ('r42','r50','r52')}
    models.update({k:candidate(k)[1] for k in ('s32','g32')})
    models.update(Y=student,F=ROOT/'models/fast.g2')
    b=types.ModuleType("pixel_protocol")
    b.__dict__.update(vars(base))
    b.MODELS=models
    b.PINS=dict(PINS,Y=sha(student))
    b.LABEL=label
    b.TRACK=TRACK
    b.student=native_pixel.sources
    b.CAPTURE=base.sub(base.CAPTURE,'(playCount==18||playCount==34||playCount==52)',
        '(option("G2_TRACK")?(playCount>=26&&playCount<=33):(playCount==18||playCount==34||playCount==52))')
    code=sources_text()
    exec(compile(code,'<pinned-light-builder>','exec'),vars(b))
    b.build(home)
    b.meta=read(home/'meta.json')
    b.meta.update(label=label,protocol=BASE_SHA,expansion=digest(code.encode()),
                  acquisition=sha(__file__),exporter=sha(native_pixel.__file__),
                  version=struct.unpack_from('<I',student.read_bytes(),4)[0],
                  game_revision=base.g.REV)
    return b


def capture(folder,b,level,both):
    if level not in (*STANDARD,*TRACK):raise ValueError("open development levels only")
    h=b.PINS['Y']
    log=(folder/'run.log').read_text()
    model_ok='LNR loaded '+h+' '+b.LABEL+' ' in log and 'LNR evaluated '+h+' ' in log
    if not model_ok or not re.search(r'^frames .* errors 0$',log,re.M):raise ValueError('wrong runtime identity')
    if 'GL llvmpipe' not in log:raise ValueError('not the software protocol')
    trace=rows(folder)
    if not np.array_equal(trace['frame'],np.arange(1,len(trace)+1)):raise ValueError('incomplete trace')
    if np.any(((trace['play']==1)&(trace['on']==1))!=(trace['applied']==1)):
        raise ValueError('unprocessed frame')
    records=[]
    for line in log.splitlines():
        if not line.startswith('pair '):continue
        play,frame,tick=map(int,line.split()[1:4])
        scene,*camera=map(float,line.split()[4:])
        if len(camera)!=7 or camera[-1]!=0 or not np.isfinite([scene,*camera]).all():
            raise ValueError('camera or fade')
        tr=trace[frame-1]
        if ([tr[k] for k in ('frame','tick','w','h','play','on','applied')]!=[frame,tick,320,180,1,1,1]
                or trace['play'][:frame].sum()!=play):
            raise ValueError('frame alignment')
        alpha=re.findall(r'^alpha bits '+str(frame)+r' ([A-Z]) (\d+) (\d+)$',log,re.M)
        if (''.join(a for a,_,_ in alpha)!='DLNTUE' or len({c for _,c,_ in alpha})!=1 or
            any(w!=f for _,w,f in alpha)):raise ValueError('alpha storage')
        records.append(dict(frame=frame,play=play,tick=tick,time=scene,camera=camera,
            level=level,lighting='normal' if both else 'single',exposure=1,
            alpha_bits=int(alpha[0][1]),trace=sha(folder/'frames.csv'),
            stage=sha(base.SDK/'stock/data'/(level+'.sol'))))
    plays=list(range(26,34)) if level in TRACK else [18,34,52]
    if [r['play'] for r in records]!=plays or np.any(np.diff([r['tick'] for r in records])<=0):
        raise ValueError('dropped capture or stopped physics')
    return records


def images(folder,rec):
    a={}
    hashes={}
    for k in 'XDLNTUEBYZP':
        path=folder/(str(rec['frame'])+k+'.rgba')
        scale=2 if k in 'LTU' else 1
        if path.is_symlink() or path.stat().st_size!=180*320*scale*scale*4:raise ValueError('capture size')
        raw=path.read_bytes()
        hashes[k]=digest(raw)
        a[k]=np.frombuffer(raw,'u1').reshape(scale*180,scale*320,4)[::-1]
    pairs=['XD','DE','XE','XB','TU']
    if rec['lighting']=='normal':pairs+=['XN','LT']
    if any(hashes[i]!=hashes[j] for i,j in pairs):raise ValueError('render repeat')
    if not np.array_equal(a['X'][...,3],a['Y'][...,3]):raise ValueError('world alpha')
    if not np.array_equal(a['Z'][...,:3],a['P'][...,:3]):raise ValueError('presentation')
    if not a['X'][...,:3].any() or not a['T'][...,:3].any():raise ValueError('dark capture')
    rec['hashes']=hashes
    rec['alpha']={k:[int(v[:,:,3].min()),int(v[:,:,3].max())] for k,v in a.items()}
    return {k:v[:,:,:3].copy() for k,v in a.items()}
