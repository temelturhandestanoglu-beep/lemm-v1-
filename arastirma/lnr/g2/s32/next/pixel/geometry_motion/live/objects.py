"""Check moving world bodies, independently rotating balls and mixed surfaces."""
from pathlib import Path
import argparse,tempfile
from gprobe import WORK,g,proof,np,read_geo,screen,save,need,stats,sha

def separate(folder,f,now):
    rows=np.loadtxt(folder/f'{f}.pose',ndmin=2)
    tag=np.fromfile(folder/f'{f}.tag','<f4').reshape(180,320)[::-1].astype('i')
    raw=np.fromfile(folder/f'{f}.depth','<f4').reshape(180,320)[::-1].astype('d')
    recent=rows[rows[:,0]==0]
    previous={(p[2],p[3]):p for p in rows[rows[:,0]==1]}
    # Frustum culling can replace the first visible VBO even within a single tick.
    # Require a matched level VBO for both projections. The view origin itself
    # comes from the game before any world body transform, never from a platform.
    root=next((p for p in recent if p[3]==1 and (p[2],p[3]) in previous),None)
    if root is None:return {}
    prev=previous[root[2],root[3]]
    view=lambda p:p[20:].reshape(4,4).T
    projection=lambda p:p[4:20].reshape(4,4).T
    basis=folder/f'{f}.basis'
    camera,prior=np.loadtxt(basis).reshape(2,4,4).transpose(0,2,1)
    transform=projection(prev)@prior@np.linalg.inv(projection(root)@camera)
    coord=np.indices(tag.shape)[::-1].transpose(1,2,0)
    q=coord+now[...,1:3]
    valid=(now[...,3]>0)&(q[...,0]>=0)&(q[...,0]<=319)&(q[...,1]>=0)&(q[...,1]<=179)
    out={}
    for p in recent:
        old=previous.get((p[2],p[3]))
        m=(tag==p[1])&valid
        if not m.any() or old is None:continue
        current_local=np.linalg.inv(camera)@view(p)
        old_local=np.linalg.inv(prior)@view(old)
        delta=np.linalg.inv(old_local)@current_local
        rotation=float(np.linalg.norm(delta[:3,:3]-np.eye(3)))
        translation=float(np.linalg.norm(delta[:3,3]))
        kind='ball' if p[3]==2 else ('items' if p[3]>2 else
               ('rotating' if rotation>1.e-4 else 'platform' if translation>1.e-4 else 'static'))
        clip=np.c_[(coord[m]+.5)*[2/320,-2/180]+[-1,1],raw[m]*2-1,np.ones(m.sum())]
        old_clip=clip@transform.T
        sky=old_clip[:,:2]/old_clip[:,3:4]*[160,-90]+[159.5,89.5]
        camera_error=np.linalg.norm(sky-q[m],axis=-1)
        out.setdefault(kind,[]).append(dict(pixels=int(m.sum()),rotation=rotation,
              translation=translation,camera_only_error=stats(camera_error),
              v=stats(np.linalg.norm(now[m,1:3],axis=-1))))
    return out

def run(model,out,rotate=False):
    import unified
    e=unified.components()
    home=e.install(model,model.parent.name if model.name=='model.lnr' else model.stem)
    info=e.verify(home)
    rows=[]
    schedule=[('map-easy/easy','orange',True),('map-easy/mover','orange',False),
            ('map-misc/centrifuge','orange',False),('map-easy/fence','basic-ball',False)]
    if rotate:schedule=[(k,'orange',False) for k in ('map-misc/cube','map-misc/rotation2','map-tones/bumperoo','map-fwp/inferno')]
    for level,ball,control in schedule:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp);folder=root/'run'
            with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600) as display:
                g.launch(home,folder,display,level,ball=ball,route=2,min_play=24,high=24,geometry_only=control)
            play=proof.rows(folder)
            chosen=play[play['play']==1][23]
            f=int(chosen['frame'])
            r=dict(level=level,ball=ball,frame=f,play=24,tick=int(chosen['tick']),geometry_only=control,
                trace=sha(folder/'frames.csv'),stage=sha(e.SDK/'stock/data'/(level+'.sol')))
            im={k:proof.load(folder,chosen,k) for k in 'XYZPDB'}
            r['repeat']=bool(np.array_equal(im['X'],im['D']) and np.array_equal(im['X'],im['B']))
            r['hashes']={k:sha(folder/f'{f}{k}.rgba') for k in im}
            screen(home,folder,r,im,not control,compare=False)
            now,_,geo,_,_=read_geo(folder,f)
            r['geo']=geo
            r['relative']=separate(folder,f,now)
            if not r['relative']:r['unavailable']='no projected surface with matched level basis'
            r['basis']=sha(folder/f'{f}.basis')
            print(level,ball,r['repeat'],r['cpu_code_max'],r['valid'],r['presented'],
                  {k:sum(v['pixels']for v in a) for k,a in r['relative'].items()},flush=True)
            rows.append(r)
    need(e.verify(home)==info,'changed installation')
    save(out,dict(model=info['spec']['sha256'],shader=info['spec']['source']['game/filter.h'],
          files=info['files'],package=info['package'],rows=rows,development=True))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    p.add_argument('--rotate',action='store_true')
    args=p.parse_args()
    if not args.output.isalnum():raise ValueError('output label')
    run(args.model.resolve(),WORK/(args.output+'.json.gz'),args.rotate)
