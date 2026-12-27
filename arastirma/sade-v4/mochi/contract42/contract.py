"""Read-only V3 history diagnostic. No engine imports, launcher or shader changes."""
from pathlib import Path
import argparse
import hashlib
import json
import resource

import numpy as np

D=Path(__file__).resolve().parent
S=D.parent/'stages42'
ROOT=Path('/workspace/scratch/mochi40/batch')
PINS={'small':'5b96b6ee2edec70ddbd9959500cae902ab3869c60dc7a487249cbb60ec1c7e5f',
      'silver':'4c033a8d0cd05a00e906ba9974051bee25e7efb4b14a4935e0ff9857fe6a8f6e'}
FRAMES=[0,0,1,2,3,4,5,6,7]
SLOTS=[0,1,1,0,1,0,1,0,1]
SIDE=320
PIX=SIDE**2


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(path,expected=None):
    check(path.is_file() and not path.is_symlink(),f'missing or linked {path}')
    sha=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(262144),b''):
            sha.update(data)
    value=sha.hexdigest()
    check(expected is None or value==expected,f'wrong SHA {path}')
    return value


def contract(row,model):
    steps={'small':77,'silver':153}[model]
    check(row['call_frames']==FRAMES and row['slots']==SLOTS and row['stage_order']==['input','history','answer'],
          'wrong frame/slot/stage')
    check(row['isolated_record'] and [r[:4] for r in row['measurements']]==
          [[t,2 if not t else 1,steps*(2 if not t else 1),t] for t in range(8)],'call count or isolated control')


def verify(model):
    src=S/(model+'-3-v3.json')
    digest(src,PINS[model])
    doc=json.loads(src.read_text())
    digest(S/'score.py',doc['program'])
    digest(S/'observe.py',doc['verifier'])
    check(len(doc['trials'])==2 and doc['trials'][0]['rows']==doc['trials'][1]['rows'],'different repeats')
    paths=[]
    ids=[]
    for name,trial in zip('ab',doc['trials']):
        home=ROOT/f'trace42_{model}3{name}'
        check(home.resolve()==home and (home/'status').read_text().strip()=='0','run root or status')
        check(json.loads((home/'record.json').read_text())==trial,'record mismatch')
        launch=trial['launch']
        check(json.loads((home/'launch.json').read_text())==launch and launch['model']==model and
              launch['protocol']==42 and launch['jobs'][:2]==[['v3','3','bare','clean'],['v3','3','stripe','event']],
              'wrong launch')
        digest(home/'run.log',trial['log_sha256'])
        pin={'record':digest(home/'record.json'),'log':trial['log_sha256']}
        for tag in ('clean','event'):
            row=trial['rows'][tag]
            contract(row,model)
            rgba,fp=(home/(tag+ext) for ext in ('.rgba','.rgba.fp16'))
            check(fp.stat().st_size==9*3*PIX*8 and rgba.stat().st_size==8*PIX*4,'length')
            pin[tag]=[digest(fp,row['trace']),digest(rgba,row['rgba_sha256'])]
        ids.append(pin)
        paths.append(home)
    return paths[0],ids


def plane(home,tag,j,k):
    check(j in range(9) and k in range(3),'index')
    raw=np.memmap(home/(tag+'.rgba.fp16'),'<f2','r',offset=(3*j+k)*PIX*8,shape=(SIDE,SIDE,4))
    rgb=raw[:,:,:3].astype('f4')
    check(np.isfinite(rgb).all(),'nonfinite')
    return rgb


def display(home,tag,t):
    raw=np.memmap(home/(tag+'.rgba'),'u1','r',offset=t*PIX*4,shape=(SIDE,SIDE,4))
    return raw[:,:,:3].astype('i2')


def stripe(r):
    check(r in range(8),'frame')
    result=np.zeros((SIDE,SIDE),bool)
    result[21:300,32+8*r:56+8*r]=True
    return result


def opening(t):
    check(1<=t<=7,'opening')
    mask=stripe(t-1)&~stripe(t)
    mask[:26]=False
    mask[295:]=False
    return mask


def stats(diff,where=None):
    # Output units are the numeric stored floats multiplied by 255.
    d=np.max(np.abs(diff),axis=-1)
    if where is not None:
        d=np.where(where,d,0.)
        vals=diff[where]
    else:
        vals=diff
    count=vals.size//3
    check(count>0,'empty domain')
    y,x=np.unravel_index(np.argmax(d),d.shape)
    return dict(n=count,changed=int(np.count_nonzero(d)),over_one=int((d>1.).sum()),
                peak=float(d[y,x]),xy=[int(x),int(y)] if d[y,x] else None,
                rms=float(np.sqrt(np.mean(np.square(vals,dtype='f8')))))


def first(home,tag,t):
    check(t in (2,4,6),'slot 0')
    h=plane(home,tag,t+1,1)
    p=plane(home,tag,t,0)
    diff=(h-p)*255.
    result={'t':t,'all':stats(diff)}
    # ULP count only in this nonnegative domain.
    check((h>=0).all() and (p>=0).all(),'negative half')
    codes=lambda a:a.astype('<f2').view('<u2').astype('i4')
    result['peak_half_steps']=int(np.abs(codes(h)-codes(p)).max())
    if tag=='event':
        result['prior_foreground']=stats(diff,stripe(t-1))
        result['prior_opening']=stats(diff,opening(t-1))
        mask=opening(t)
        result['opening']=stats(diff,mask)
        changed=(diff!=0).any(-1)
        for key,delta in [('answer',255.*(plane(home,tag,t+1,2)-plane(home,'clean',t+1,2))),
                          ('display',display(home,tag,t)-display(home,'clean',t))]:
            result[key+'_on_opening']=stats(delta,mask)
            result[key+'_overlap']=int((mask & changed & (delta!=0).any(-1)).sum())
    return result


def align(arr,r):
    # History at t uses the domain of r=t-1. Move from q=t-2 to r only.
    check(r in (2,4,6),'odd slot domain')
    s=stripe(r)
    out=arr.copy()
    out[s]=arr[stripe(r-1)]
    return out


def second(home,tag,t):
    check(t in (1,3,5,7),'slot 1')
    j=max(1,t-1)
    p=plane(home,tag,j,0)
    n=plane(home,tag,j,2)
    d=n-p
    h=plane(home,tag,t+1,1)
    old=np.clip(p+d,0.,1.)
    result={'t':t,'last_frame':FRAMES[j],'same_xy':stats((h-old)*255.)}
    if t==1:
        return result
    now=plane(home,tag,t,2) # preceding physical frame's slot 0 answer
    if tag=='event':
        r=t-1
        pole=stripe(r)
        hole=stripe(r-1)&~pole
        eligible=~hole
        moved=align(d,r)
        prior=align(old,r)
        domains=dict(same_surface=eligible,foreground=pole,wall=~(pole|hole))
        result['unmatched']=int(hole.sum())
    else:
        moved,prior=d,old
        domains=dict(same_surface=np.ones(h.shape[:2],bool))
    projected=np.clip(now+moved,0.,1.)
    for key,mask in domains.items():
        result[key]=dict(last=stats((h-prior)*255.,mask),rebased=stats((h-projected)*255.,mask))
    return result


def run():
    result=dict(source=digest(Path(__file__)),inputs=PINS,models={})
    for model in PINS:
        home,ids=verify(model)
        item=dict(trials=ids)
        for tag in ('clean','event'):
            item[tag]=dict(first=[first(home,tag,t) for t in (2,4,6)],
                           second=[second(home,tag,t) for t in (1,3,5,7)])
        result['models'][model]=item
    return result


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--save',action='store_true')
    args=a.parse_args()
    result=run()
    out=D/'contract.json'
    if args.save:
        with out.open('x') as f:
            json.dump(result,f,allow_nan=False,indent=2,sort_keys=True)
            f.write('\n')
    else:
        check(result==json.loads(out.read_text()),'result mismatch')
    print('Verified',digest(out),'peak KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
