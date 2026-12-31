"""Private functional playback, not a timed physical-device benchmark."""
from pathlib import Path
import json,subprocess as sp,tempfile
import numpy as np
from game import proof
from audit.verify_frames import sample_indices
from . import runner as e

def inspect(home,folder,zero=False):
    from live import active
    r=e.verify(home)
    s=r['spec']
    a=proof.rows(folder)
    play=a[a['play']==1]
    data=json.loads((folder/'run.json').read_bytes())
    summary=proof.performance(folder)
    log=(folder/'run.log').read_text(errors='replace')
    if (data['model']!=s['sha256'] or data['binary']!=r['files']['neverball'] or data['key']!='F3'
        or 'LNR loaded '+s['sha256']+' '+s['name']+' ' not in log or 'LNR evaluated '+s['sha256']+' ' not in log
        or summary['errors'] or summary['counts']['missed'] or max(summary['x_range'],summary['z_range'])<.01):
        raise ValueError('broken identity or movement')
    selected=sorted(sample_indices([dict(zip(play.dtype.names,t)) for t in play])|{1,2})
    records=[]
    for i in selected:
        row=play[i-1]
        w,h,n,tick=(int(row[k]) for k in ('w','h','frame','tick'))
        on=bool(row['applied'])
        tags='XYZP'+('DBTU' if i in (24,60,160) else '')
        files={t:folder/f'{n}{t}.rgba' for t in tags}
        def pixels(tag):
            scale=2 if tag in 'TU' else 1
            return np.fromfile(files[tag],'u1').reshape(h*scale,w*scale,4)[::-1]
        x,y,z,p=map(pixels,'XYZP')
        hashes={k:e.sha(f) for k,f in files.items()}
        checks={'alpha':bool(np.array_equal(x[:,:,3],y[:,:,3])),
                'presentation_rgb':bool(np.array_equal(z[:,:,:3],p[:,:,:3])),
                'lit':bool(x[:,:,:3].max()),'unchanged':hashes['X']==hashes['Y']}
        if 'T' in tags:
            checks.update(XDB=hashes['X']==hashes['D']==hashes['B'],TU=hashes['T']==hashes['U'])
        x,y,z=[arr[:,:,:3]for arr in [x,y,z]]
        if on:
            expected=np.frombuffer(sp.check_output([home/'cpu',home/'weights.lnr',str(w),str(h)],
                       input=proof.floats(x).tobytes(),timeout=180),'<f4').reshape(h,w,3)
            if not np.isfinite(expected).all():raise ValueError('nonfinite CPU')
            target=proof.codes(expected)
        else:target=x
        diff=np.abs(target.astype('i2')-y).max(2)
        visible=(x!=y).any(2)&(y==z).all(2)
        center=int(visible[h//4:3*h//4,w//4:3*w//4].sum())
        xy=int((x!=y).any(2).sum())
        u,v=h//2,w//2
        regions=dict(all=int(diff.max()),center=int(diff[u-48:u+48,v-48:v+48].max()),
                     edges=int(max(diff[[0,-1]].max(),diff[:,[0,-1]].max())),
                     corners=int(diff[np.ix_([0,h-1],[0,w-1])].max()),
                     seams=int(max(diff[:,::32].max(),diff[::32].max())))
        good=(all(v for k,v in checks.items() if k!='unchanged') and regions['all']<=1
              and (center>=64 if on and not zero else checks['unchanged']))
        records.append(dict(frame=n,ordinal=i,width=w,height=h,tick=tick,active=on,rgba=hashes,
            checks=checks,modified=xy,visible_center=center,hud_delta=int((z!=y).any(2).sum()),
            max_rgb8=regions,passed=good))
    result=dict(package=r['package'],files=r['files'],spec=s,run=data,played=len(play),
        samples=records,passed=all(v['passed']for v in records),active=active(a),zero=zero,
        trace=[list(map(int,[u['frame'],u['tick'],u['play'],u['on'],u['applied'],u['inputs'],round(u['ms']*1e6)]))for u in a],
        presentation='Private Xvfb XGetImage RGB. P alpha synthesized.',functional_only=True,summary=summary)
    return result

def launch(home,root,level):
    import client,trials
    if level not in ('easy','fence','maze'):raise ValueError('unregistered diagnostic route')
    with client.exclusive(timeout=600),e.lock(True):
        e.verify(home)
        with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600) as d:
            d['LP_NUM_THREADS']='1'
            trials.run(home/'neverball',home/'weights.lnr',root/'run',3,(320,180),1,168,
                       'map-easy/'+level,e.SDK,private_display=d)

def run(home,level='easy',zero=False):
    with tempfile.TemporaryDirectory(dir=e.WORK) as tmp:
        root=Path(tmp)
        launch(home,root,level)
        with e.lock(True):return inspect(home,root/'run',zero)
