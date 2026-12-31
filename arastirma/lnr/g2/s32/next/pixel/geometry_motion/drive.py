"""Derive a deployment check and a new trial from open development measurements."""
import gzip,json,sys
from pathlib import Path
import numpy as np
import gmnet as g,gmtrain as t,train
from frontier import frozen,score
sys.path.insert(0,str(g.HERE/'live'))
import check_game

def guard(v,why):
    if not v:raise ValueError(why)

def evidence(label):
    for p in [g.WORK/'extra'/f'{label}.json.gz',g.HERE/'live'/f'{label}.json.gz']:
        if p.exists():return check_game.read(p)

def results(row,path):
    shader=check_game.bind(row,path.read_bytes())
    guard(row['model']==g.sha(path) and row['binary']==row['files']['neverball'],'wrong live study')
    play=[r for r in row['trace'] if r[2]]
    guard(len(play)>=168 and not play[0][3] and not row['errors'] and all(r[3]==r[4] for r in play)
          and sum(a[3]!=b[3] for a,b in zip(play,play[1:]))>=3,'missed switch')
    group={}
    for mode in ('normal','single'):
        records=[r for r in row['matches'] if r['lighting']==mode]
        guard([r['play'] for r in records]==[18,34,52] and
              all(a['tick']<b['tick'] for a,b in zip(records,records[1:])),'incomplete follow-up')
        for r in records:
            guard(r['level']=='map-easy/easy' and check_game.visible(r),'not same scene')
            for k in ['XD','DE','XE','XB','TU']+(['XN','LT'] if mode=='normal' else []):
                guard(r['hashes'][k[0]]==r['hashes'][k[1]],'frame repeat')
        for key,method,ref in ([('Taa_X','X','T'),('Taa_F','F','T')] if mode=='normal' else
                               [('T','X','T'),('L','X','L')]):
            group[key]=float(np.mean([r['metrics']['Y_'+ref]-r['metrics'][method+'_'+ref] for r in records]))
    guard(len(row['matches'])==6,'unexpected frame')
    errors=[dict(frame=r['frame'],D=r['geo']['mismatch_D'],V=r['geo']['mismatch_V'])
            for r in row['matches'] if r['geo']['mismatch_D'] or r['geo']['mismatch_V'] or not check_game.geometry(r)]
    return dict(mismatches=errors,delta=group,model=g.sha(path),shader=shader,package=row['package'],accepted=False,
                active=sum(r[4] for r in play),status='KALDI' if errors or max(group.values())>.001 else 'BELİRSİZ')

def follow(one):
    import budget,train_live
    actions=[]
    if not all((train_live.DATA/f'{i}.json').exists() for i in range(4)):
        if not (g.WORK.parent/'lumen/game/tree.json').exists():
            return [dict(blocked='missing local Neverball training observations',eligible=False)]
        # Explicitly capture four disjoint training levels before any fitting.
        train_live.record()
        actions.append(dict(name='capture',count=4))
        if one:return actions
    context=evidence('D33b')
    guard(context is not None,'D33b development probe required')
    former=results(context,g.HERE/'models/D33b.lnr')
    # A failed Taa guard with a narrow network. Compare capacity first without
    # changing the penalty, then adjust the penalty once at this capacity.
    need=max(former['delta'].values())>.001
    plan=[('D34',1.,24),('D35',3. if need else .5,24),('D36',3. if need else .5,8)]
    rows={}
    for label,weight,width in plan:
        path=g.WORK/'runs'/label
        old=path/'done.json'
        if not old.exists() and (g.HERE/'models'/f'{label}.lnr').exists():
            archived=frozen(label)
            args=archived['recipe']['args']
            guard(args['objective']==g.sha(budget.__file__) and args['excess']==weight
                  and args['hidden']==width and t.key(archived['recipe'])==archived['task']
                  and g.sha(g.HERE/'models'/f'{label}.lnr')==archived['model'],'invalid archive')
            row=archived
        else:
            completed=old.exists()
            row=budget.train(label,weight,hidden=width)
            if not completed:
                actions.append(dict(name=label,model=row['model'],dev=t.summary(row)))
                if one:return actions
        rows[label]=row
    key=min(rows,key=lambda k:score(rows[k]))
    if evidence(key) is None:
        import validate_extra
        validate_extra.run(key)
        actions.append(dict(name='live-'+key))
    path=g.WORK/'runs'/key/'model.lnr'
    m=results(evidence(key),path if path.exists() else g.HERE/'models'/f'{key}.lnr')
    train.record(g.WORK/'latest.json',dict(probe=key,study=m,predecessor=former,
                 dev_rank={k:score(q) for k,q in rows.items()},accepted=False))
    if one and actions:return actions
    if m['status']=='KALDI':
        actions.extend(calibrate(one))
    if not actions:
        actions.append(dict(probe=key,last=m,eligible=False,blocked=[
            'new controlled training families with independent illumination and geometry',
            'authorized paired Silver sessions','physical Windows RX 9070 XT']))
    return actions

def calibrate(one):
    """Counterfactual L and T are captured on training maps only."""
    import dual,two_lamps,paired_fit,stratified
    actions=[]
    if any(not (two_lamps.ROOT/f'{i}.json').is_file() for i in range(8)):
        two_lamps.collect()
        actions.append(dict(name='single-and-normal'))
        if one:return actions
    for method,names in ((dual.experiment,('D37','D38','D39')),(stratified.experiments,('D40','D41','D42'))):
        ranks={}
        before={n:(g.WORK/'runs'/n/'done.json').is_file() for n in names}
        for n,r in zip(names,method(),strict=True):
            guard(r['recipe']['args']['name']==n,'wrong study')
            ranks[n]=score(r)
            if not before[n]:
                actions.append(dict(name=n,model=r['model'],dev=t.summary(r)))
                if one:return actions
        best=min(ranks,key=ranks.get)
        for label in dict.fromkeys((names[0],best)):
            path=g.WORK/'runs'/label/'model.lnr'
            row=evidence(label)
            if row is None:
                row=paired_fit.run(label)
                actions.append(dict(name='live-'+label,probe=results(row,path)))
                if one:return actions
            summary=results(row,path)
            train.record(g.WORK/f'follow-{label}.json',dict(dev_rank=ranks,probe=summary))
            if not any(p.exists() for p in (g.WORK/f'{label}-open.json.gz',g.HERE/'experiments'/f'{label}-open.json.gz')):
                from measure import regress
                doc=regress.run(path)
                regress.review(doc)
                regress.base.save(g.WORK/f'{label}-open.json.gz',doc)
                actions.append(dict(name='measure-'+label,model=r['model'] if label==n else g.sha(path)))
                if one:return actions
    return actions
