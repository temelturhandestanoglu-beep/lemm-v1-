"""Recalculate open game controls from frame and family records. No hardware verdict."""
from pathlib import Path
import gzip,hashlib,json,math
import numpy as np

def need(value,message):
    if not value:raise ValueError(message)

def digest(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def read(path):
    r=json.loads(gzip.decompress(Path(path).read_bytes()))
    canon(r)
    return r

def bind(data,weight):
    spec=data['meta']
    key=digest(weight)
    need(data['files']['weights.lnr']==spec['sha256']==key,'different weights')
    need(spec['format']=='LGM1' and spec['version']==31 and spec['flags']&3==3 and
         spec['toggle']=='F3' and spec['default_on'] is False and spec['precision']=='FP32','wrong mode')
    need(digest(canon([spec,data['files']]))==data['package'],'package identity')
    need(set(data['files'])=={'neverball','weights.lnr','cpu'},'wrong files')
    return spec['source']['game/filter.h']

def geometry(r):
    d=r['geo']
    if not (0<d['D']<=d['count']==320*180 and 0<=d['V']<=d['D'] and
            d['V']+d['outside']==d['projected'] and d['depth_relative']['p95']<=.001):
        return False
    if d['no_history']:return d['V']==0 and d['endpoint_px'] is None
    return bool(d['V']>=64 and d['endpoint_px'] and d['endpoint_px']['n']==d['V'] and
                d['endpoint_px']['p95']<=.05)

def visible(r):
    if not (r['presented'] and r['visible_center']>=64 and r['cpu_code_max']<=1 and
            max(r['cpu_by_region'].values())<=1 and r['hashes']['X']!=r['hashes']['Y']):return False
    d=r.get('python_cpu')
    return d is None or (d['p99']<=1e-5 and d['max']<=5e-5)

def assess(live_path,paired_path,weight_path):
    live,pair=read(live_path),read(paired_path)
    path=Path(weight_path)
    weights=path.read_bytes()
    shader=bind(live,weights)
    need(bind(pair,weights)==shader,'different shader')
    need(pair['live']==live['model']==digest(weights) and live['binary']==live['files']['neverball'],'live identity')
    need(live['meta']['name']==pair['meta']['name'],'label')
    import gplay
    current=gplay.geo_sources(path,live['meta']['name'])
    for name in ('game/filter.h','game/pin.h','runtime/cpu.cpp','runtime/model.h'):
        need(digest(current[name].encode())==live['meta']['source'][name]==pair['meta']['source'][name],
             'stale generated source '+name)
    trace=live['trace']
    need([r[0] for r in trace]==list(range(1,len(trace)+1)),'trace missing')
    play=[r for r in trace if r[2]]
    need(len(play)>=168 and all(r[3] in (0,1) and r[4] in (0,1) for r in play),'playback')
    changes={i+1 for i in range(1,len(play)) if play[i-1][3]!=play[i][3]}
    samples={r['play']:r for r in live['rows']}
    need(len(samples)==len(live['rows']) and {1,2,3,24,60,160,len(play),*changes}<=set(samples),'incomplete F3')
    misses=sum(a[3]!=a[4] for a in play)
    active=sum(a[4] for a in play)
    ok=len(changes)>=3 and not play[0][3] and not misses and not live['errors']
    for i,r in samples.items():
        ref=play[i-1]
        need((r['frame'],r['tick'],r['active'])==(ref[0],ref[1],bool(ref[4])),'frame identity')
        ok&=r['alpha'] and r['presented'] and r.get('redraw',True)
        if r['active']:
            ok&=visible(r)
            if i in changes:ok&=r['geo']['no_history']
        else:ok&=r['hashes']['X']==r['hashes']['Y']
    rows=pair['rows']
    levels=('map-easy/easy','map-easy/fence','map-easy/maze')
    group={}
    required={(m,l) for m in ('single','normal') for l in levels}
    required.update(('normal',l) for l in ('map-fwp/atrium','map-mym/climb'))
    for r in rows:
        family=r['lighting'],r['level']
        group.setdefault(family,[]).append(r)
        hashes=r['hashes']
        keys=['XD','DE','XE','XB','TU']
        if r['lighting']=='normal':keys+=['XN','LT']
        need(all(hashes[a]==hashes[b] for a,b in keys) and not r['camera'][-1],'mismatched reference')
    for (mode,level),values in group.items():
        schedule=[18,34,52] if level in levels else list(range(26,32))
        need([r['play'] for r in values]==schedule and all(i['tick']<j['tick'] for i,j in zip(values,values[1:])),
             'repeated or missing paired frame')
    need(required.issuperset(group) and all((m,l) in group for m in ('single','normal') for l in levels),'incomplete levels')
    summary={}
    for m in ('single','normal'):
        stats=[[r['metrics'] for r in group[m,l]] for l in levels]
        summary[m]={k:float(np.mean([[q[k] for q in g] for g in stats])) for k in stats[0][0]}
    need(canon(summary)==canon(pair['paired']),'modified summary')
    single,normal=summary['single'],summary['normal']
    delta=dict(T=single['Y_T']-single['X_T'],L=single['Y_L']-single['X_L'],
               Taa_X=normal['Y_T']-normal['X_T'],Taa_F=normal['Y_T']-normal['F_T'])
    limits=dict(delta=delta,max_allowed=.001,status='KALDI' if max(delta.values())>.001 else 'BELİRSİZ')
    need(canon(limits)==canon(pair['limits']),'modified thresholds')
    all_rows=[r for r in samples.values() if r['active']]+rows
    same=live['package']==pair['package'] and live['files']==pair['files']
    fresh=[b for a,b in zip(play,play[1:]) if a[1]<b[1] and a[0]+1==b[0]]
    return dict(model=digest(weights),package=live['package'],paired_package=pair['package'],
                shader=shader,linked=same,live_valid=bool(ok),paired_valid=bool(set(group)==required and all(map(visible,rows))),
                geometry_valid=all(map(geometry,all_rows)),min_center=min(r['visible_center'] for r in all_rows),
                cpu_peak=max(r['cpu_code_max'] for r in all_rows),frames=len(play),active=active,toggles=len(changes),
                missed=misses,progressing_intervals=len(fresh),limits=limits,summary=summary,independent=False)
