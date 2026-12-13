"""Offline XeFG 2x replay using archived cross1440 fields, frozen camera choice and flat proxy depth."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cross
from cross import s, fallback as f

HASH = {"f5":"01ec42f0e3bb597af39aa49e3b1b836c08faa8f00478f93b08cdb7b300b5baeb",
        "ffx64":"c3b8e4b0dc82ff933c6234b2d9970ded01fa436cfe3dd19e53353f4874a9a9d9"}


def halfway():
    # Analytic mid-exposure pose, same world and procedural surfaces, no warping of an input image.
    yaw,pose,actor=s.YAW,s.pose,s.actor
    def mid(name,t):
        a,b=pose(name,t),pose(name,t+1)
        r=np.deg2rad((yaw[t]+yaw[t+1])*.5)
        return np.float32(np.cos(r)),np.float32(np.sin(r)),np.float32((a[2]+b[2])*.5),np.float32((a[3]+b[3])*.5)
    try:
        s.pose=mid
        s.actor=lambda t:actor(t+.5)
        # The last pose has no successor.
        gen=s.render(cross.NAME)
        return [(next(gen),s.labels(cross.NAME,t)) for t in range(len(yaw)-1)]
    finally:
        s.pose,s.actor=pose,actor


def planes(folder, engine, images, options):
    with np.load(folder/(engine+'-cross1440.npz')) as df:
        flow,idx,repl,cuts,models=(df[k] for k in ('flow','index','replacement','cuts','models'))
    xy=f.b.grid(s.H,s.W)
    revised=flow.copy()
    area=s.H*s.W
    for t in range(1,len(images)):
        raw=flow[t].astype('f')
        edge=raw.copy()
        mask=idx//area==t
        edge.reshape(-1,2)[idx[mask]%area]=repl[mask]
        revised[t]=f.choose(images[t-1],images[t],xy,raw,edge,cuts[t],models[t,10],options.get(t))['guarded']
    print('changed',engine,np.any(revised!=flow,axis=-1).sum(axis=(1,2)).tolist(),flush=True)
    return flow,revised


def capture(work, exe, images, flows):
    for p in work.glob("buffer-*.u8"): p.unlink()
    with (work/"planes.bin").open("wb") as out:
        for im,flow in zip(images,flows):
            rgba=np.repeat(im[...,None],4,axis=2)
            rgba[...,3]=255
            rgba.tofile(out)
            flow.astype("<f2").tofile(out)
    result=subprocess.run([exe,"replay"],cwd=work,timeout=420,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(result.stdout,flush=True)
    result.check_returncode()
    rows=[x for x in result.stdout.splitlines() if x.startswith("XeFG i=")]
    assert len(rows)==len(images) and all("status=0 result=0 count=2 enabled=1" in r for r in rows[1:])
    assert len(list(work.glob("buffer-*.u8")))==2*len(images)-1
    def sample(i):
        return np.fromfile(work/f"buffer-{i}.u8","u1").reshape(s.H,s.W)
    for t,im in enumerate(images):
        assert np.array_equal(sample(2*t), im), f"Source frame mismatch at {t}"
    return [sample(2*t-1) for t in range(1,len(images))]


def summarize(data, truth, inputs):
    rows=[]
    for t,(img,(target,labels)) in enumerate(zip(data,truth),1):
        assert not np.array_equal(img,inputs[t]) and not np.array_equal(img,inputs[t-1])
        err=np.abs(img.astype('i2')-target)
        row=dict(t=t,sha=hashlib.sha256(img.tobytes()).hexdigest(),groups={})
        for key,values in [('all',err),('background',err[(labels==0)|(labels==1)]),
                           ('moving',err[labels==2]),('thin',err[labels==3]),('hud',err[labels==-2])]:
            row['groups'][key]=dict(n=int(values.size),error=int(values.sum()),large=int((values>20).sum()))
        rows.append(row)
    return rows


def run(folder,exe,out,engines):
    cross.setup()
    for mode,digest in HASH.items():
        assert hashlib.sha256((folder/(mode+'-cross1440.npz')).read_bytes()).hexdigest()==digest
    images=np.array(list(s.render(cross.NAME)))
    options=f.prepare(cross.NAME,images,folder,1)
    truth=halfway()
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        for mode in engines:
            raw,guarded=planes(folder,mode,images,options)
            if exe is None: continue
            for method,field in [('raw',raw),('guarded',guarded)]:
                frames=capture(work,exe,images,field)
                rows=summarize(frames,truth,images)
                output=out/(mode+'-'+method)
                output.with_suffix('.json').write_text(json.dumps(rows,indent=1))
                np.savez_compressed(output,frames=np.stack(frames))
                print('XeFG MAE',mode,method,[round(r['groups']['all']['error']/(s.H*s.W),4) for r in rows],flush=True)
    print("Reference and input checks passed", flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),None if sys.argv[2]=='check' else Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),
        sys.argv[4:] or HASH)
