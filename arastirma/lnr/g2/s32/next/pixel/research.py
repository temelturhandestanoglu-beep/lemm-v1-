"""Resume from content-addressed failures and the last verified training operation."""
import json,gzip,os,shutil,sys
from pathlib import Path
import challenge as c,ptrain,surfaces,pbank,advanced,targeted,replicate
from ptrain import HERE,WORK,tag,train
from integrity import must
def read(p):return json.loads(p.read_bytes())
def gz(p):return json.loads(gzip.decompress(p.read_bytes()))

def failures():
    q=gz(HERE/'assess/results/p07m.json.gz')
    u=gz(HERE/'screen/p07m.json.gz')
    z=gz(HERE/'evidence/diag1.json.gz')
    must(q['model']==tag(c.weights('p07m'))==u['meta']['models']['Y']==z['sha']['p07m'],'evidence')
    vals=dict(reverse=q['sets']['light32_fp32']['contrast']['G32']['reverse2']['mean']-1e-6,
        stone=q['sets']['ray2_fp32']['contrast']['S32']['mat5']['mean'],
        weak=u['limits']['delta']['Taa_X']-.001,stable=z['summary']['p07m']['normal']['twin'],
        contour=u['summary']['single']['Y_edges']-u['summary']['single']['X_edges'])
    return [dict(model='p07m',status='KALDI',deficits=vals)]

def schedule():
    for module,bank,configs in ((advanced,pbank.bank,ptrain.jobs()),(advanced,pbank.bank,advanced.trials()),
        (targeted,targeted.relight.bank,targeted.trials()),(surfaces,surfaces.bank,surfaces.trials())):
        for cfg in configs:yield module,bank,cfg
    for cfg in replicate.matched():
        if cfg['domain']=='gallery':yield surfaces,surfaces.bank,cfg
        else:yield advanced,pbank.bank,cfg

def complete(name):
    folder=WORK/'runs'/name
    archived=HERE/'evidence'/(name+'.json')
    if not archived.exists() and not (folder/'training.json').exists():return False
    docs=[read(p) for p in (archived,folder/'training.json') if p.exists()]
    for d in docs:
        must(d['task']==ptrain.key(d['recipe']) and d['sha256']==tag(c.weights(name)) and
             d['steps']==d['recipe']['args']['steps']==d['log'][-1]['step'],'invalid '+name)
        if (folder/'training.json').exists():must(tag(folder/'model.lnr')==d['sha256'],'invalid local '+name)
    return True

def advance(one=False):
    with ptrain.exclusive():
        must(shutil.disk_usage(WORK).free>32*1024*1024,'disk')
        actions=[]
        # Resume a paused job before opening another one.
        queue=sorted(schedule(),key=lambda step:not any((WORK/'runs'/step[2]['name']).glob('step*.json')))
        for module,bank,cfg in queue:
            name=cfg['name']
            if complete(name):continue
            actions.append(module.step(cfg,*bank()))
            if one:return actions
        rows=failures()
        while True:
            pair=c.plan(rows)
            if not pair:break
            kind,source=pair
            cfg=c.cfg_for(kind,source,c.weights(source))
            d=WORK/'runs'/cfg['name']
            tracked=HERE/'evidence'/(cfg['name']+'-decision.json')
            old=tracked if tracked.exists() else d/'decision.json'
            if old.exists():
                item=read(old)
                must(complete(cfg['name']) and item['task']==read(old.with_name(cfg['name']+'.json') if
                     tracked.exists() else d/'training.json')['task'] and item['sha256']==tag(c.weights(cfg['name'])),'stale')
            else:
                item=c.step(cfg,*surfaces.bank())
                actions.append(item)
                train.record(WORK/'last.json',item)
                if one:return actions
            rows.append(item)
        train.record(WORK/'frontier.json',dict(assessments=rows,external=['Windows x64 RX 9070 XT','R/R2']))
        # An sRGB8 geometry veto calls for an input-level counterfactual, not another seed.
        import sensor
        geometry=gz(HERE/'assess/results/p07m-geometry.json.gz')
        must(geometry['model']==tag(c.weights('p07m')),'sensor model')
        if not geometry['pass']:
            for cfg in sensor.trials():
                if complete(cfg['name']) and ((WORK/'runs'/cfg['name']/'decision.json').exists()
                        or (HERE/'evidence'/(cfg['name']+'-decision.json')).exists()):continue
                actions.append(sensor.step(cfg,*sensor.bank()))
                if one:return actions
        # Measure each response only on dev. Never use a hidden-target contradiction in training.
        import cue_train
        decoy=gz(HERE/'evidence/diag1.json.gz')['lights']['decoy']
        if sum(v['p07m']['response'] for v in decoy)>.001*len(decoy):
            for cfg in cue_train.trials():
                if complete(cfg['name']) and ((WORK/'runs'/cfg['name']/'decision.json').exists()
                        or (HERE/'evidence'/(cfg['name']+'-decision.json')).exists()):continue
                actions.append(cue_train.step(cfg,*cue_train.bank()))
                if one:return actions
        # Gradient adjustment is justified only when cue supervision improved one objective
        # and made the unchanged background worse.
        import conflict
        if (HERE/'evidence/dev8.json.gz').exists():
            before=gz(HERE/'evidence/dev2.json.gz')['summary']['p07m']['ray']['tie']
            after=gz(HERE/'evidence/dev8.json.gz')['summary']['p17']['ray']['tie']
            if after>before:
                for cfg in conflict.jobs():
                    if complete(cfg['name']) and ((WORK/'runs'/cfg['name']/'decision.json').exists()
                            or (HERE/'evidence'/(cfg['name']+'-decision.json')).exists()):continue
                    actions.append(conflict.step(cfg,*cue_train.bank()))
                    if one:return actions
        if not actions:
            # A post-regression run now introduces new physical constraints using the
            # remaining measured surface errors. Two solves per foreground invocation.
            import receiver
            actions.extend(receiver.advance(one))
        if not actions:
            import native_probe
            actions.extend(native_probe.advance(one))
        if not actions and (HERE/'wide/gate.json').is_file():
            from wide import focus
            actions.extend(focus.advance(one))
        if not actions:
            import reach
            actions.extend(reach.advance(one))
        if not actions:
            return [dict(pending='revisit counterexamples with spatial light cues',open=rows[-1]['deficits'],
                         external=['R/R2','physical GPU'],accepted=False)]
        return actions
