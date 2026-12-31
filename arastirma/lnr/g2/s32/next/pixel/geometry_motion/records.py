"""Recalculate measurements using the selected runtime. Development only."""
import sys,math,numpy as np
from audit_gm import G,read,require,sha
from scenarios import sweep
from frontier import frozen
from sensitivity import paired
sys.path.insert(0,str(G/'live'))
import check_game,pilot

def contribution(model,rank):
    report=sweep.verify(G/'scenarios/sweep.json.gz',model)
    ref=frozen(model.stem)
    result={}
    for mode,panel in report.items():
        result[mode]={k+'_'+group:panel['interventions'][k][group]
                    for k,group in [('D','edge'),('V','object'),('V','reveal')]}
    for key,label,field in [('D','D22','edge'),('V','D23','object'),('DV','D24','all')]:
        other=frozen(label)
        data=rank['comparisons'][key]
        require(data['refit']==other['model'] and data['same_budget'] and
                paired(ref,other,field)==data['refitted'],'wrong control')
    # Necessary conditions only. No repeat threshold inferred from a synthetic pair.
    necessary=all(row['support_ok'] and row['ci'][0]>.0001 and row['worst_gain']>=-.001
                  for item in result.values() for row in item.values())
    for key in ('D','V'):
        for kind in ('fixed','refitted'):
            row=rank['comparisons'][key][kind]
            necessary &= bool(row['support'] and row['ci'][0]>.0001 and row['worst']>=-.001)
    return dict(studio=result,necessary=necessary,refits=rank['comparisons'])

def regions(rows):
    out={}
    source=[r for r in rows if r['lighting']=='normal' and check_game.geometry(r) and
            not r['geo']['mismatch_D'] and not r['geo']['mismatch_V']]
    for field in ('shadow','metal','stone','motion'):
        masks=[r['regions'][field] for r in source if r['regions'][field]['n']>=64]
        out[field]=dict(n=sum(m['n'] for m in masks),frames=len(masks),
                   mae={k:float(np.mean([m[k] for m in masks])) if masks else None
                        for k in ('X','F','p07m','Y')})
    return out

def timing(log,model,package,shader):
    require(log['model']==model and log['package']==package and log['shader']==shader,'other timing')
    require(log['physical'] is False and log['accepted'] is False and log['software']=='Mesa llvmpipe',
            'only software pilots allowed here')
    output={}
    for series in log['modes']:
        rows=series['rows']
        play=np.array([tuple(r[:5]) for r in rows],
                dtype=[('frame','i8'),('tick','i8'),('on','i8'),('applied','i8'),('ms','f8')])
        actual=pilot.describe(play[log['warmup']:])
        require(actual==series['statistics'] and all(np.diff(play['frame'])>0),
                'stale time series')
        short=log['width']>320
        output[series['mode']]=None if actual is None else dict(
            advancing=actual['progressing'],skipped=actual['skipped'],elapsed_fps=actual['all_elapsed_fps'],
            p99_ms=None if short else actual['ms']['p99'],low1=None if short else actual['low1'],
            over=None if short else actual['over'])
    require(set(output)==({'instrumented_base','off','geometry','full'}|
                ({'full_query'} if log['width']==320 else set())),'missing control')
    return output

def extra(candidate):
    name=candidate['name']
    key=candidate['spec']['sha256']
    def load(tag):return read(G/'live'/(name+tag+'.json.gz'))
    live=load('')
    def linked(tag):
        d=load(tag)
        require((d['model'],d['files'],d['shader'],d['package'])==
                (key,live['files'],candidate['shader'],candidate['linux']),'wrong live runtime '+tag)
        return d
    parity=load('parity')
    require(parity['model']==key and parity['shader']==candidate['shader'] and parity['valid'] and parity['alpha'] and parity['precision']=='FP32' and
            parity['fp32']['p99']<=1e-5 and parity['fp32']['peak']<=5e-5 and parity['rgb8']['peak']<=1,
            'incorrect GL parity')
    clean=load('clean')
    require(clean['model']==key and clean['binary']==live['binary'] and clean['counts']['missed']==0,
            'clean executable mismatch')
    weight=(G/'models'/f'{name}.lnr').read_bytes()
    require(check_game.bind(clean,weight)==candidate['shader'] and clean['files']==live['files']
            and not clean['errors'] and not clean['meta']['settings']['cached'] and
            dict(clean['meta'],settings=dict(clean['meta']['settings'],cached=True))==live['meta'],
            'different clean build')
    playback=[r for r in clean['trace'] if r[2]]
    require(len(playback)>=168 and not playback[0][3] and all(r[3]==r[4] for r in playback) and
            sum(x[3]!=y[3] for x,y in zip(playback,playback[1:]))>=3,'clean F3')
    game=load('paired')
    rows=game['rows']
    stone=linked('stone')['rows']
    rotate=linked('rotate')['rows']
    objects=linked('objects')['rows']
    events=linked('events')
    require(len(rows)==30 and len(stone)==9 and len(rotate)==4 and len(objects)>=4 and not events['failed']
            and events['counts']['missed']==0,'incomplete additional probes')
    mismatch=[dict(level=r['level'],frame=r['frame'],D=r['geo']['mismatch_D'],V=r['geo']['mismatch_V'],
                   support=r['geo']['D']) for r in rows+stone+rotate+objects if
              r['geo']['mismatch_D'] or r['geo']['mismatch_V'] or r['geo']['D']==0]
    hi={}
    for h in (1080,1440):
        d=linked('x'+str(h))
        require(d['ok'] and d['alpha'] and d['screen'] and d['visible_center']>=64 and
                d['cpu']['over1']==0 and d['functional_only'] and d['height']==h and d['width']==h*16//9
                and not d['black'] and d['validD']>=64 and d['projected']>=64,'high size')
        hi[h]=d['visible_center']
    software={}
    for size in (180,1080,1440):
        p=linked('pilot'+('' if size==180 else str(size)))
        require(p['height']==size,'timing size')
        software[str(size)]=timing(p,key,candidate['linux'],candidate['shader'])
    return dict(normal=regions(rows),extra={k:regions([r for r in stone if r['level']==k])
                for k in sorted(set(r['level'] for r in stone))},mismatches=mismatch,software=software,
                high={str(k):v for k,v in hi.items()},parity=parity['fp32'],events=events['counts'])
