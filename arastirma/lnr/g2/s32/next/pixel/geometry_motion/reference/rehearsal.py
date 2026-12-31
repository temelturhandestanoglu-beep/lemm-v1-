"""Development-only transport rehearsal, deliberately rejected by all real readers."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import numpy as np

if not __package__:
    g=Path(__file__).resolve().parents[1]
    sys.path[:0]=[str(p) for p in (g,*g.parents[:4])]
from silver import r1pair as r,look
from game import proof
from reference import geometry,bridge


def tint(x):
    y=x.copy()
    y[:,:8]+=.03
    return y


def sample(folder):
    shape=(6,16,16)
    x=np.full(shape+(3,),40,'u1')
    x[:,:,8:]=68
    x[:,8:,0,0]+=np.arange(6,dtype='u1')[:,None]
    x=proof.floats(x)
    valid=np.ones(shape,'f')
    mv=np.zeros(shape+(2,),'f')
    mv[:,:,8:,0]=.5
    data=dict(x=x,valid=valid,skin=valid*0,hud=valid*0,mv=mv)
    d=valid*8
    d[:,:,8:]=2
    v=mv.copy()
    v[:,:,8:,0]=-1.25
    source=valid.astype('u1')
    source[:,:,8:]=2
    source[[0,4]]=0
    v[source==0]=0
    z=np.where(source,d,0)
    side=dict(d=d,v=v,z=z,source=source,valid_d=valid.astype('u1'))
    for name,a in {**data,**side}.items():
        np.save(folder/(name+'.npy'),a)
    checks=r.hashes(folder,r.BASE)
    settings=dict(r.FIXED,tone=0,person=0,skin=0,exposure=1,sharpness=0,protection=0,boiling=False,
                  filter503=False,frame_reuse=False,scale=1,other={})
    jitter=[[0,0] for _ in range(6)]
    pair=dict(scene='synthetic',frames=6,width=16,height=16,first_id=11,model_size=[16,16],
              settings=settings,warmup=1,stage='pre_sr',color='linear709-full',fg=False,
              hud_included=False,jitter_xy=jitter,mv_direction='current_to_previous_px',
              mv_scale=[1,1],x_sha256=checks['x.npy'])
    phases=('startup','warmup','steady','steady','reset','steady')
    timeline=[dict(id=11+i,time_us=i*16667,jitter_xy=jitter[i],phase=phase,exposure=1)
              for i,phase in enumerate(phases)]
    meta=dict(format='LNR-R1',synthetic=True,authorized=True,provenance='synthetic test',
              mask_source='fixture',scene_family='schema_only',split='dev',pair=pair,timeline=timeline,
              inspection=dict(independent=True,source='synthetic',defect_boxes=[[2,0,0,4,16]]),
              recipe_sha256='a'*64,runtime_sha256='b'*64,recorder_sha256='c'*64,sha256=checks)
    r.write_once(folder/'source.json',meta)
    observations=[dict(row,prev_id=None if i in (0,4) else row['id']-1,
                       physics=i*3,viewport=[0,0,16,16],camera=np.eye(4).ravel().tolist())
                  for i,row in enumerate(timeline)]
    header=geometry.stamp(folder,meta,observations)
    data.update(r=tint(x),repeat=tint(x))
    return meta,data,header


def toy(directory):
    start=time.time_ns()
    dest=geometry.private(directory)
    meta=r.read(dest.parent/'source.json')
    req=r.read(dest/'request.json')
    r.need(meta['synthetic'] is True and meta['split']=='dev','synthetic rehearsal only')
    role=dest.name
    r.need(role in ('r','repeat'),'role')
    r.request_check(meta,role,req)
    x=np.load(dest.parent/'x.npy',allow_pickle=False)
    with (dest/(role+'.npy')).open('xb') as stream:
        np.save(stream,tint(x))
    rows=[dict(row,info_size=376,pass_path=7 if row['phase']=='steady' else 2,depth_path=0,
               frame_calls=1,optimized=1,aco=True,fallback=False,history=row['phase'] not in geometry.CUT,
               model_size=[16,16]) for row in meta['timeline']]
    log=dict(session='synthetic-'+secrets.token_hex(16),pid=os.getpid(),synthetic=True,clean_start=True,
             started_ns=start,finished_ns=time.time_ns(),request_sha256=r.digest(req),
             rgb_sha256=r.sha(dest/(role+'.npy')),pair=meta['pair'],rows=rows,
             effective_family=r.FIXED['family'],runtime_sha256=meta['runtime_sha256'],
             recorder_sha256=meta['recorder_sha256'])
    r.write_once(dest/(role+'.json'),log)


def run(folder,model=None):
    meta,data,header=sample(folder)
    seq=geometry.open_sequence(folder,meta)
    logs=[]
    for role in ('r','repeat'):
        dest=folder/role
        dest.mkdir()
        req=dict(r.request_data(meta,role),issued_ns=time.time_ns(),nonce=secrets.token_hex(32))
        r.write_once(dest/'request.json',req)
        subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--toy',str(dest)],check=True,timeout=60)
        log=r.read(dest/(role+'.json'))
        r.session(meta,log,req,r.sha(dest/(role+'.npy')))
        data[role]=np.load(dest/(role+'.npy'),allow_pickle=False)
        logs.append(log)
    r.separate(*logs)
    try:
        r.nonfake(meta)
        raise AssertionError('synthetic input accepted')
    except ValueError:
        pass
    r.need(logs[0]['pid']!=logs[1]['pid'],'reused process')
    try:
        r.separate(logs[0],logs[0])
        raise AssertionError('duplicate accepted')
    except ValueError:
        pass
    summaries={}
    if model:
        import gmnet
        net=gmnet.load(model)
        controls=bridge.runners()
        infer=gmnet.infer
    else:
        net=None
        controls={'P07m':lambda x:x,'G32':lambda x:x,'S32':lambda x:x}
        infer=lambda m,x,d,v,prev,z:tint(x)
    for sig in look.SIGNALS:
        y=bridge.player(net,seq,meta,data['x'],sig,infer)
        row=look.measure(data,meta,dict(controls,Y=y),sig)
        summaries[sig]=dict(valid=row['valid'],rounding=row['max_input_rounding'],
                            runners=list(row['groups']),groups={k:v['n'] for k,v in row['groups']['Y'].items()})
    return dict(synthetic=True,measured=0,rejected_as_silver=True,duplicate_rejected=True,
                independent_processes=True,frames=6,steady=3,cuts=[0,4],transfers=summaries,
                support_d_world_object=seq['support'],model=r.sha(Path(model)) if model else None,
                closer=look.NONE,appearance=look.NONE)


def temporary(model=None):
    geometry.WORK.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=geometry.WORK) as home:
        return run(Path(home),model)


if __name__=='__main__':
    r.need(len(sys.argv)==3 and sys.argv[1]=='--toy','toy only')
    toy(Path(sys.argv[2]))
