"""Read one local diagnostic timeline without unpacking images or treating it as Silver."""
import csv
from io import BytesIO,StringIO
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from game.proof import codes,floats
from silver import r1pair as r
from . import geometry,bridge


def anchors(raw,pose,tag,source):
    """Unproject original depth, independently reproject the same local point in FP64."""
    h,w=raw.shape
    current={int(p[1]):p for p in pose if p[0]==0}
    previous={(p[2],p[3]):p for p in pose if p[0]==1}
    points=[]
    for group in (1,2):
        ys,xs=np.where(source==group)
        for i in np.linspace(0,len(xs)-1,min(32,len(xs)),dtype=int):
            x,y=int(xs[i]),int(ys[i])
            now=current[tag[y,x]]
            old=previous[(now[2],now[3])]
            ndc=[(x+.5)*2/w-1,1-(y+.5)*2/h,float(raw[y,x])*2-1.,1.]
            eye=np.linalg.solve(now[4:20].reshape(4,4).T,ndc)
            eye/=eye[3]
            local=np.linalg.solve(now[20:].reshape(4,4).T,eye)
            then=old[20:].reshape(4,4).T@local
            pos=old[4:20].reshape(4,4).T@then
            u=(pos[0]/pos[3]+1.)*w/2-.5
            v=(1.-pos[1]/pos[3])*h/2-.5
            points.append([x,y,float(u),float(v),float(-eye[2]),float(-then[2])])
    return points


def extract(path,ids):
    """Single-sample diagnostics from the isolated Neverball build."""
    ids=list(ids)
    r.need(len(ids)>1 and ids==list(range(ids[0],ids[-1]+1)),'consecutive frame IDs')
    with ZipFile(geometry.private(path)) as archive:
        r.need(not archive.testzip() and len(archive.namelist())==len(set(archive.namelist())),'archive')
        trace=list(csv.DictReader(StringIO(archive.read('frames.csv').decode('ascii'))))
        rows=[q for q in trace if int(q['frame']) in ids]
        r.need([int(q['frame']) for q in rows]==ids,'missing frame')
        h,w=int(rows[0]['h']),int(rows[0]['w'])
        g=[]
        times=[]
        history=None
        for k,row in zip(ids,rows,strict=True):
            r.need(int(row['play'])==int(row['applied'])==1 and (int(row['h']),int(row['w']))==(h,w),
                   'unaligned native frame')
            def read(name,c=1,dtype='<f4'):
                return np.frombuffer(archive.read(str(k)+name),dtype).reshape(h,w,c)[::-1].copy()
            now=read('.now',4)
            prev=read('.prev',4)
            r.need(not np.any(prev) if history is None else np.array_equal(history,prev),'previous presentation')
            history=now
            d,v,z=now[...,0],now[...,1:3],now[...,3]
            tag=read('.tag')[...,0].astype('i')
            pose=np.loadtxt(BytesIO(archive.read(str(k)+'.pose')),ndmin=2)
            current=pose[pose[:,0]==0]
            r.need(np.array_equal(current[:,1],np.arange(1,len(current)+1)) and tag.min()>=0,
                   'geometry tag order')
            group=np.r_[0,current[:,3]][tag]
            source=np.where(z>0,np.where(group==1,1,2),0).astype('u1')
            r.need(not ((group==0)&(z>0)).any(),'unlabelled flow')
            base=current[current[:,3]==1][0]
            camera=base[4:20].reshape(4,4).T@base[20:36].reshape(4,4).T
            g.append(dict(x=floats(read('X.rgba',4,'u1')[...,:3]),d=d,v=v,z=z,
                          valid_d=(d>0).astype('u1'),source=source))
            times.append(dict(id=k,prev_id=None if k==ids[0] else k-1,
                              time_us=round(float(row['end'])*1e6),physics=int(row['tick']),
                              phase='startup' if k==ids[0] else 'steady',viewport=[0,0,w,h],
                              camera=camera.ravel().tolist(),jitter_xy=[0,0],
                              anchors=anchors(read('.depth')[...,0],pose,tag,source)))
            geometry.audit_motion(times[-1],d,v,z,source)
    return {key:np.stack([q[key] for q in g]) for key in g[0]},times


def stage(path,ids,folder,meta,masks):
    """For use with independently supplied masks, metadata and observed exposure only."""
    folder=geometry.private(folder)
    r.need(meta['split']=='dev' and not folder.exists(),'new open capture directory')
    r.nonfake(meta)
    images,times=extract(path,ids)
    for row,item in zip(times,meta['timeline'],strict=True):
        r.need(row['time_us']==item['time_us'] and row['id']==item['id'],'source time mismatch')
        row['phase']=item['phase']
    r.need(set(masks)=={'valid','hud','skin','mv'},'independent R1 labels')
    folder.mkdir(mode=0o700)
    for key,array in {**images,**masks}.items():
        np.save(folder/(key+'.npy'),array,allow_pickle=False)
    hashes=r.hashes(folder,r.BASE)
    source=dict(meta,sha256=hashes,pair=dict(meta['pair'],x_sha256=hashes['x.npy']))
    geometry.stamp(folder,source,times)
    r.write_once(folder/'source.json',source)


def replay(model,path,ids):
    """Run real X,D,V through the same sequence player. There are no target or mask files."""
    import gmnet
    net=gmnet.load(model)
    a,t=extract(path,ids)
    x=a['x']
    seq=dict(arrays=a,frames=t)
    reader=bridge.player(net,seq,dict(timeline=t),x,'srgb8',gmnet.infer)
    rows=[]
    for j,frame in enumerate(t):
        d,v,prev,z=geometry.frame(seq,j)
        direct=gmnet.infer(net,x[j:j+1],d,v,prev,z)
        count=None
        if frame['phase']=='steady':
            same=reader(x[j:j+1])
            r.need(np.array_equal(same,direct),'chronological replay disagreement')
            count=int((codes(same)!=codes(x[j:j+1])).any(-1).sum())
        src=a['source'][j]
        rows.append(dict(frame=frame['id'],phase=frame['phase'],valid_D=int(a['valid_d'][j].sum()),
                         world=int((src==1).sum()),object=int((src==2).sum()),changed=count,
                         landmarks=len(frame['anchors'])))
    return dict(open_development=True,capture='Neverball-D00',offline_model=r.sha(Path(model)),
                independent_reference=False,paired_sessions=0,closer=bridge.look.NONE,appearance=bridge.look.NONE,rows=rows)
