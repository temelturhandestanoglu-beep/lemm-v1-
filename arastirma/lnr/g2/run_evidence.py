"""Recompute steady performance and soak evidence from isolated traces."""
from pathlib import Path
import argparse, csv, gzip, json
import numpy as np
import game_deps as g
import installer
from game.proof import performance, rows, confirm

def verify(root,spec):
    actual=performance(root)
    a=rows(root)
    if np.any(np.diff(a['frame'])!=1) or np.any(np.diff(a['end'])<0) or not np.isfinite(a['ms']).all():
        raise ValueError('damaged timeline')
    if np.any(np.diff(a['tick'])<0) or actual['counts']['missed'] or actual['errors']:
        raise ValueError('unprocessed or reversed')
    if (root/'stats.json').exists():
        stored=json.loads((root/'stats.json').read_text())
        if any(stored[k]!=actual[k] for k in actual):raise ValueError('stale statistics')
        actual['run']=stored['run']
        if spec and any(stored['run'][k]!=v for k,v in spec.items()):raise ValueError('wrong run')
    elif spec:
        raise ValueError('missing run')
    actual['wall_to_last_present']=float(a['end'][-1])
    actual['sizes']=sorted({(int(w),int(h)) for w,h in zip(a['w'],a['h'])})
    actual['play_ranges']={}
    for k,v in [('off',0),('on',1)]:
        r=a[(a['play']==1)&(a['applied']==v)]
        actual['play_ranges'][k]=dict(seconds=float(r['ms'].sum()/1000),frames=len(r),
             unique=len(np.unique(r['tick'][r['tick']>0])))
    return actual

def soak(root,reopen,model,cpu):
    spec={'route':4,'capture':False,'model':installer.sha(model)} if (root/'stats.json').exists() else None
    record=verify(root,spec)
    c=record['counts']
    if min(c['on'],c['off'])<100 or c['reentries']<2 or c['resizes']<2 or c['toggles']<3:
        raise ValueError('insufficient path')
    if record['all_play']['seconds']<1800 or len(record['sizes'])<2:raise ValueError('insufficient duration')
    second=confirm(reopen,model,cpu)
    record['reopen']=second
    record['model']=installer.sha(model)
    a=rows(root)
    record['returned_to_initial_size']=bool(a['w'][0]==a['w'][-1] and a['h'][0]==a['h'][-1])
    record['samples']=[]
    # 60-second bins, include non-play transitions in the RSS samples.
    for start in np.arange(0,a['end'][-1],60):
        r=a[(a['end']>=start)&(a['end']<start+60)]
        if not len(r):continue
        record['samples'].append(dict(start=int(start),first_frame=int(r[0]['frame']),last_frame=int(r[-1]['frame']),
              frames=len(r),rss_KiB=int(np.median(r['rssKiB'])),peak_KiB=int(r['rssKiB'].max()),
              missed=int((r['on'][r['play']==1]-r['applied'][r['play']==1]).sum())))
    return record

def batch(root,model):
    result={}
    for i,order in enumerate((('off','on'),('on','off'),('off','on')),1):
        for width in (1920,2560):
            for state in order:
                key=f'{width}-{i}-{state}'
                spec=dict(route=1 if state=='off' else 2,width=width,height=width*9//16,
                          model=installer.sha(model),capture=False)
                r=verify(root/key,spec)
                c=r['counts']
                if (state=='on' and (c['off']>1 or c['on']<1000)) or (state=='off' and c['on']):
                    raise ValueError('state '+key)
                if c['resizes'] or r['resolution']!=[width,spec['height']]:raise ValueError('size '+key)
                r['sufficient']=r['steady']['seconds']>=120 and r['steady']['unique']>=1000
                r['speed_ok']=r['sufficient'] and r['steady']['fps']>=60 and r['steady']['frame_ms']['p99']<=16.667
                result[key]=r
    if len({r['run']['binary'] for r in result.values()})!=1:raise ValueError('binary changed')
    return result

def traces(root,keys):
    # Frame timings, game tick and mode only. No game pixels, inputs or paths.
    cols='frame tick w h play on applied end ms cpu copy features compose rssKiB'.split()
    result={'fields':cols,'traces':{}}
    for key in keys:
        with (root/key/'frames.csv').open() as inp:
            result['traces'][key]=[[float(r[k]) if k in cols[7:13] else int(r[k]) for k in cols] for r in csv.DictReader(inp)]
    return gzip.compress(json.dumps(result,separators=(',',':'),allow_nan=False).encode(),mtime=0)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--reopen',type=Path)
    p.add_argument('--model',default='fast',choices=['s8','fast'])
    p.add_argument('--cpu',type=Path,default=installer.LIVE/'g2cpu')
    a=p.parse_args()
    model=g.G2/'models'/(a.model+'.g2')
    src=g.private(a.source)
    dst=g.private(a.output)
    if a.reopen:r=soak(src,g.private(a.reopen),model,g.private(a.cpu))
    else:
        r=batch(src,model)
        with dst.with_suffix('.frames.gz').open('xb') as f:f.write(traces(src,r))
    with dst.open('x') as f:json.dump(r,f,allow_nan=False,indent=2)
