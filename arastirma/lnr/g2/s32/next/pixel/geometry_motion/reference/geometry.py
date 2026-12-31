"""LNR-DV1 is independent of R1. R1's mv.npy is an evaluation label only."""
from pathlib import Path
import hashlib
import numpy as np
from silver import r1pair as r

WORK=r.WORK/'geometry_motion'/'ref'
FIELDS=('d','v','z','valid_d','source')
FILES=tuple(k+'.npy' for k in FIELDS)
CONTRACT=dict(format='LNR-DV1',origin='upper-left',units='pixels',axes='right-down',
              mv_direction='current_to_previous',centres='integer',jitter_included=True,
              source_codes={'invalid':0,'world':1,'object':2},
              depth_space='positive_camera_z',valid='separate_uint8_zero_fill')
CUT=('startup','reset','skipped')


def private(path):
    p=r.private(path)
    r.need(p.is_relative_to(WORK) and p!=WORK,'use .work/geometry_motion/ref')
    return p


def raw(a):
    return hashlib.sha256(np.ascontiguousarray(a).view('u1')).hexdigest()


def arrays(folder):
    return {k:np.load(private(folder/(k+'.npy')),allow_pickle=False,mmap_mode='r') for k in ('x',*FIELDS)}


def stamp(folder,meta,observations):
    """Called by the capture side, with the game's own frame records, before any target read."""
    folder=private(folder)
    r.plan(meta,meta['split'])
    r.input_data(folder,meta)
    streams=arrays(folder)
    frames=[dict(record,**{k:raw(a[i]) for k,a in streams.items()})
            for i,record in enumerate(observations)]
    header=dict(CONTRACT,frames=frames,x_sha256=meta['pair']['x_sha256'],
                sha256=r.hashes(folder,FILES),pair=r.digest(meta['pair']),
                timeline=r.digest(meta['timeline']),recipe=meta['recipe_sha256'])
    check(folder,meta,header)
    r.write_once(folder/'geometry.json',header)
    return header


def audit_motion(frame,d,v,z,source):
    """Check correspondence to projected landmarks, not a digest supplied by the model."""
    points=frame.get('anchors',[])
    if frame['prev_id'] is None:
        r.need(not points,'reset anchors')
        return
    used=set()
    rows=[]
    for row in points:
        x,y,u,t,expected_d,expected_z=row
        r.need(r.integer(x) and r.integer(y) and x<d.shape[1] and y<d.shape[0]
               and source[y,x] and (x,y) not in used,'landmark coverage')
        used.add((x,y))
        r.need(np.isfinite(row).all() and min(expected_d,expected_z)>0,'landmark depth')
        r.need(np.hypot(x+float(v[y,x,0])-u,y+float(v[y,x,1])-t)<=.05 and
               abs(float(d[y,x])/expected_d-1)<=.001 and abs(float(z[y,x])/expected_z-1)<=.001,
               'wrong motion, axis or depth')
        rows.append(int(source[y,x]))
    for group in (1,2):
        r.need(rows.count(group)>=min(16,int((source==group).sum())),'missing geometry anchors')


def check(folder,meta,header):
    p=meta['pair']
    n,h,w=(p[k] for k in ('frames','height','width'))
    r.need(all(r.encoded(header[k])==r.encoded(v) for k,v in CONTRACT.items()),'flow or depth contract')
    r.need(len(header['frames'])==len(meta['timeline'])==n and
           header['pair']==r.digest(p) and header['recipe']==meta['recipe_sha256'] and
           header['timeline']==r.digest(meta['timeline']) and
           header['x_sha256']==p['x_sha256']==r.sha(folder/'x.npy'),'X/reprojection mismatch')
    r.need(r.hashes(folder,FILES)==header['sha256'],'stale geometry')
    streams=arrays(folder)
    for key,a in streams.items():
        tail={'x':(3,),'v':(2,)}.get(key,())
        dtype=np.uint8 if key in ('valid_d','source') else np.float32
        r.need(a.shape==(n,h,w)+tail and a.dtype==dtype,'same resolution and typed streams required')
    previous=None
    support=[0,0,0]
    for i,(frame,time) in enumerate(zip(header['frames'],meta['timeline'],strict=True)):
        for key in ('id','time_us','jitter_xy','phase'):
            r.need(r.encoded(frame[key])==r.encoded(time[key]),'clock/phase mismatch')
        camera=np.asarray(frame['camera'],dtype=np.float64)
        r.need(camera.shape==(16,) and np.isfinite(camera).all()
               and np.linalg.matrix_rank(camera.reshape(4,4))==4,'missing camera transform')
        r.need(frame['viewport']==[0,0,w,h] and r.integer(frame['physics']),'full-size frame required')
        if frame['phase'] in CUT:
            previous=None
        r.need(frame['prev_id']==previous,'wrong history')
        if previous is not None:
            r.need(frame['physics']>=header['frames'][i-1]['physics'],'shifted physics')
        d,v,z,valid,source=(streams[k][i] for k in FIELDS)
        r.need(all(raw(a[i])==frame[k] for k,a in streams.items()),'frame digest')
        r.need((source<=2).all() and (valid<=1).all(),'unknown geometry type')
        good=source!=0
        for a,mask in ((d,valid==1),(z,good)):
            r.need(np.isfinite(a).all() and (a[mask]>0).all() and (a[~mask]==0).all(),
                   'invalid depth or padding')
        r.need(np.isfinite(v).all() and (v[~good]==0).all(),'invalid motion or padding')
        r.need(not good.any() if previous is None else (valid[good]>0).all(),'motion without history/depth')
        if meta.get('synthetic') is False:
            audit_motion(frame,d,v,z,source)
        if frame['phase']=='steady':
            r.need(np.any(valid) and np.any(good),'missing D/V')
            support[0]+=int(valid.sum())
            support[1]+=int((source==1).sum())
            support[2]+=int((source==2).sum())
        previous=None if time['phase']=='skipped' else time['id']
    r.need(support[0]>0 and sum(support[1:])>0,'no usable geometry')
    return dict(arrays=streams,frames=header['frames'],support=support,seal=r.digest(header))


def open_sequence(folder,meta):
    folder=private(folder)
    return check(folder,meta,r.read(folder/'geometry.json'))


def frame(seq,i):
    streams=seq['arrays']
    k=slice(i,i+1)
    d=lambda j:np.where(streams['valid_d'][j],streams['d'][j],np.float32(np.nan))
    source=streams['source'][k]>0
    valid=seq['frames'][i]['prev_id'] is not None
    prev=d(slice(i-1,i)) if valid else None
    z=np.where(source,streams['z'][k],np.float32(np.nan)) if valid else None
    v=np.where(source[...,None],streams['v'][k],np.float32(np.nan))
    return d(k),v,prev,z
