"""Development-only model selection. An opened regression can veto, never select."""
from gmtrain import config, summary
import gmnet as g
import json

def guarded(name,**kw):
    return config(name,**dict(dict(flags=135,body=.001,stone=1.,metal=.85),**kw))

def next_trial(done):
    def metric(name,k):
        return done[name]['dev']['summary'][k]
    if 'D16' not in done:
        # D14 improved the surface but quantized rank led to edge losses.
        return guarded('D16')
    if 'D17' not in done and metric('D16','light_reverse2')>0:
        return guarded('D17',tail=.25)
    if 'D18' not in done:
        # Is correction excessive where the input is already close to target?
        return guarded('D18',tail=.25,trust=.75)
    if 'D19' not in done:
        return guarded('D19',tail=.25,trust=.75,flags=167)
    if 'D20' not in done:
        # Test whether the Y/opponent head separates residual failure from power.
        return guarded('D20',tail=.25,trust=.75,flags=199)
    if 'D21' not in done:
        return guarded('D21',tail=.25,trust=.75,flags=135,radius=180)
    a=choose(done)
    args=done[a]['recipe']['args']
    for label,bit in (('D22',1),('D23',2),('D24',3)):
        if label not in done:
            return dict(args,name=label,flags=args['flags']&~(bit|4),radius=0)
    if 'D25' not in done:
        return dict(args,name='D25',steps=1200)
    for seed in (947,2027):
        name='D25s'+str(seed)
        if name not in done:return dict(args,name=name,steps=1200,seed=seed)
    # Paired intervention. Remove only one loss, keep indices and seed fixed.
    if metric(a,'light_reverse2')>0:
        for i,loss in enumerate(('reverse52','twins','forward50','temporal','light42','surface52','stone32')):
            key='D28'+chr(97+i)
            if key not in done:return dict(args,name=key,skip=loss)
        # Corrected bank and rank guard with the same-locality counterfactual.
        if 'D29' not in done:return dict(args,name='D29',flags=args['flags']|8)
        if 'D30' not in done:return dict(args,name='D30',camera=True)
        if 'D31' not in done:return dict(args,name='D31',flags=args['flags']&~4)
        if 'D32' not in done:
            # Rebalance the high-error material only if its loss had an effect.
            key='ray_metal' if metric(a,'ray_metal')>metric(a,'ray_stone') else 'ray_stone'
            target='D28f' if key=='ray_metal' else 'D28g'
            field='metal' if key=='ray_metal' else 'stone'
            factor=1.5 if metric(target,key)>metric(a,key) else .5
            return dict(args,name='D32',**{field:args[field]*factor})
    return None

def score(row):
    r=row['dev']['summary']
    # A ranking statistic only. No acceptance threshold uses this score.
    linear=dict(ray_all=1,ray_moving=1,ray_metal=.2,ray_stone=.5,light_all=.75,field_all=.5,
                light_reverse2=2.,light_forward2=2.,light_reverse36=1.,light_forward36=1.)
    return sum(r[k]*a for k,a in linear.items())

def choose(done):
    return min((k for k in done if k in ('D16','D17','D18','D19','D20','D21')),key=lambda k:score(done[k]))

def frozen(name):
    import gzip
    return json.loads(gzip.decompress((g.HERE/'experiments'/f'{name}.json.gz').read_bytes()))
