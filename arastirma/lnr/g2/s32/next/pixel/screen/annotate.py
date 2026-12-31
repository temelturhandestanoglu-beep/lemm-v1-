"""Three offscreen render interventions inside the transient Neverball copy."""
from pathlib import Path
import re,types
import numpy as np
from identity import digest,sha,read
from game.proof import rows
from . import acquire as a

TRACK=a.TRACK
TIMES=list(range(26,32))
SOURCES='DLNTUHMSE'
TAGS={'shadow':'H','metal':'M','stone':'S'}


def patch(tree):
    def change(path,old,new):
        path=tree/path
        path.write_text(a.base.sub(path.read_text(),old,new))
    draw='ball/game_draw.c'
    change(draw,'int lnr_native=0,lnr_lights=0;','int lnr_native=0,lnr_lights=0,lnr_probe=0;')
    change(draw,'if (enable && config_get_d(CONFIG_SHADOW))',
           "if (enable && lnr_probe!='H' && config_get_d(CONFIG_SHADOW))")
    mesh='share/solid_draw.c'
    change(mesh,'        r_apply_mtrl(rend, mp->mtrl);',"""        extern int lnr_probe;
        if (lnr_probe == 'M' || lnr_probe == 'S') {
            const char *n = mtrl_get(mp->mtrl)->base.f;
            if (lnr_probe == 'M' && (!strncmp(n,"mtrl/chrome",11) || !strncmp(n,"mtrl/brass",10))) return;
            if (lnr_probe == 'S' && !strncmp(n,"mtrl/marble",11)) return;
        }
        r_apply_mtrl(rend, mp->mtrl);""")


def build(home,model,label):
    from engine import native_pixel
    if not re.fullmatch('[a-z0-9_]{1,32}',label):raise ValueError("invalid experiment")
    if not model.is_file() or model.is_symlink():raise ValueError("missing weight")
    models={k:a.ROOT/f's32/next/models/{k}.lnr' for k in ('r42','r50','r52')}
    models.update({k:a.candidate(k)[1] for k in ('s32','g32')})
    models.update(Y=model,F=a.ROOT/'models/fast.g2')
    b=types.ModuleType('material_protocol')
    b.__dict__.update(vars(a.base))
    b.MODELS,b.LABEL,b.TRACK=models,label,TRACK
    b.PINS=dict(a.PINS,Y=sha(model))
    b.student,b.patch=native_pixel.sources,patch
    b.CAPTURE=a.base.sub(a.base.CAPTURE,'(playCount==18||playCount==34||playCount==52)',
        '(option("G2_TRACK")?(playCount>=26&&playCount<=31):(playCount==18||playCount==34||playCount==52))')
    b.CAPTURE=a.base.sub(b.CAPTURE,'lnr_native=light;',"lnr_native=light;lnr_probe=tag;")
    b.CAPTURE=a.base.sub(b.CAPTURE,"take(0,1,'E');",
        "take(0,1,'H');take(0,1,'M');take(0,1,'S');take(0,1,'E');lnr_probe=0;")
    b.CAPTURE="""
    if(ready&&enabled&&option("G2_TRACK")&&playCount==18)try{
        for(int tag: {'H','M','S'}){
            lnr_probe=tag;
            g2::capture_reference(frame,width,height,sceneTime,1,tag);
        }
        lnr_probe=0;
    }catch(const std::exception&e){lnr_probe=0;fail(e.what());}
    """+b.CAPTURE
    code=a.base.sub(a.sources_text(),'extern int lnr_native,lnr_lights;',
                    'extern int lnr_native,lnr_lights,lnr_probe;')
    code=a.base.sub(code,"    pos=cpp.index", '''    cpp=sub(cpp,'(a>.25&&a<.65)','(!option("G2_TRACK")&&a>.25&&a<.65)')
    pos=cpp.index''')
    code=a.base.sub(code,"    e=g.env(SDK,home/'builder')","    patch(tree)\n    e=g.env(SDK,home/'builder')")
    exec(compile(code,'<annotated-paired-builder>','exec'),vars(b))
    b.build(home)
    b.meta=read(home/'meta.json')
    m=home/'stage/share/solid_draw.c'
    b.meta.update(label=label,protocol=a.BASE_SHA,expansion=digest(code.encode()),mesh=sha(m),
        acquisition=sha(a.__file__),annotate=sha(__file__),exporter=sha(native_pixel.__file__),
        version=int.from_bytes(model.read_bytes()[4:8],'little'),game_revision=a.base.g.REV)
    return b


def capture(folder,b,level,both):
    if level not in (*a.STANDARD,*TRACK):raise ValueError("non-development level")
    h=b.PINS['Y']
    log=(folder/'run.log').read_text()
    if not ('LNR loaded '+h+' '+b.LABEL+' ' in log and 'LNR evaluated '+h+' ' in log and
            re.search(r'^frames .* errors 0$',log,re.M) and 'GL llvmpipe' in log):
        raise ValueError('live identity')
    trace=rows(folder)
    if not np.array_equal(trace['frame'],np.arange(1,len(trace)+1)):raise ValueError('incomplete trace')
    if np.any(((trace['play']==1)&(trace['on']==1))!=(trace['applied']==1)):
        raise ValueError('missed frame')
    records=[]
    for line in log.splitlines():
        if not line.startswith('pair '):continue
        play,frame,tick=map(int,line.split()[1:4])
        scene,*camera=map(float,line.split()[4:])
        print('probe',level,play,frame,tick,scene,camera[-1],flush=True)
        if len(camera)!=7 or camera[-1]!=0 or not np.isfinite([scene,*camera]).all():
            raise ValueError('camera or fade')
        tr=trace[frame-1]
        if ([tr[k] for k in ('frame','tick','w','h','play','on','applied')]!=[frame,tick,320,180,1,1,1]
                or trace['play'][:frame].sum()!=play):
            raise ValueError('frame alignment')
        alpha=re.findall(r'^alpha bits '+str(frame)+r' ([A-Z]) (\d+) (\d+)$',log,re.M)
        if (''.join(q for q,_,_ in alpha)!=SOURCES or len({c for _,c,_ in alpha})!=1 or
            any(w!=f for _,w,f in alpha)):raise ValueError('alpha storage')
        records.append(dict(frame=frame,play=play,tick=tick,time=scene,camera=camera,
            level=level,lighting='normal' if both else 'single',exposure=1,
            alpha_bits=int(alpha[0][1]),trace=sha(folder/'frames.csv'),
            stage=sha(a.base.SDK/'stock/data'/(level+'.sol'))))
    plays=TIMES if level in TRACK else [18,34,52]
    if [r['play'] for r in records]!=plays or np.any(np.diff([r['tick'] for r in records])<=0):
        raise ValueError('dropped capture or stopped physics')
    return records


def regions(folder,rec,rgb):
    result={}
    for k,tag in TAGS.items():
        path=folder/(str(rec['frame'])+tag+'.rgba')
        if path.is_symlink() or path.stat().st_size!=320*180*4:raise ValueError('probe')
        data=path.read_bytes()
        rec['hashes'][tag]=digest(data)
        probe=np.frombuffer(data,'u1').reshape(180,320,4)[::-1,:,:3]
        result[k]=(probe!=rgb).any(2)
    return result
