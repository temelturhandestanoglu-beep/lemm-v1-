"""Geometry-aware, chronological, paired Silver evaluator (never imported by the game)."""
from pathlib import Path
import platform
import sys
import argparse
import json
import zipfile
import hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
G=HERE.parent
P=G.parent
if not __package__:
    sys.path[:0]=[str(d) for d in (G,P,P.parent,*P.parents[1:3])]
from reference import geometry,locks
from silver import look,paired,r1pair as r
from game import proof

EXTRA=('P07m','R42','R50','R52','P20')
CONTROLS={'P07m':P/'models/p07m.lnr','P20':P/'wide/p20.lnp',
          **{key:P.parent/'models'/(key.lower()+'.lnr') for key in EXTRA[1:4]}}


def doctor():
    look.check_pins()
    windows=platform.system()=='Windows' and platform.machine().upper() in ('AMD64','X86_64')
    names=('MochizukiNrRuntime.dll','lnr_capture.dll','dlssnr-amd/dlssnr.bin','dlssnr-amd/aco/optimized')
    base=geometry.WORK/'licensed'
    return dict(os=platform.system(),windows_x64=windows,
                contracts=['LNR-R1',geometry.CONTRACT['format']],
                licensed={key:(base/key).exists() for key in names},capture_process='record.py',
                accepted_sessions=0,**paired.empty())


def runners():
    import torch
    import silver_pixel
    from wide import model as wide
    torch.set_num_threads(1)
    paths=CONTROLS
    rgb=silver_pixel.inference(paths['P07m'])
    rgb['P07m']=rgb.pop('Y')
    blob=paths['P20'].read_bytes()
    r.need(wide.target()==blob and
           r.sha(paths['P07m'])=='e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e',
           'old RGB identity')
    rgb['P20']=lambda x:wide.infer(blob,x.copy())
    return rgb


def player(model,seq,meta,x,signal,infer):
    """A fresh player per family and transfer. Do not skip non-steady warmups."""
    transform=(lambda a:proof.floats(proof.codes(a))) if signal=='srgb8' else (lambda a:a)
    index=0
    def step(observed):
        nonlocal index
        while index<len(meta['timeline']):
            j=index
            index+=1
            phase=meta['timeline'][j]['phase']
            if phase=='skipped':
                continue
            raw=transform(x[j:j+1])
            if phase=='steady':
                r.need(np.array_equal(observed,raw),'different X')
            d,v,prev,z=geometry.frame(seq,j)
            y=infer(model,raw.copy(),d,v,prev=prev,z=z)
            r.need(isinstance(y,np.ndarray) and y.dtype==np.float32 and raw.shape==y.shape
                   and np.isfinite(y).all() and y.min()>=0 and y.max()<=1,'invalid GM output')
            if phase=='steady':
                return y
        raise ValueError('extra steady frame')
    def finish():
        nonlocal index
        # Consume any trailing reset or warmup, but reject an omitted steady frame.
        while index<len(meta['timeline']):
            j=index
            index+=1
            phase=meta['timeline'][j]['phase']
            r.need(phase!='steady','missing steady frame')
            if phase!='skipped':
                d,v,prev,z=geometry.frame(seq,j)
                infer(model,transform(x[j:j+1]).copy(),d,v,prev=prev,z=z)
    step.finish=finish
    return step


def distance(rows,g):
    groups=[row['groups'] for row in rows if g in row['groups']['Y']]
    samples=[a for a in groups if a['Y'][g]['n']>=64]
    if not samples:
        return None
    stats=look.old.aggregate_stats
    raw=np.array([m['Y'][g]['x_mae'] for m in samples])
    y=np.array([m['Y'][g]['mae'] for m in samples])
    noise=np.array([m['R2'][g]['mae'] for m in samples])
    q=dict(X=stats(raw),P07m=stats([m['P07m'][g]['mae'] for m in samples]),Y=stats(y),
           R2=stats(noise),pixels=[m['Y'][g]['n'] for m in samples],raw_error_closed_pct=None)
    if len(samples)==len(rows)>=8 and q['X']['ci'][0]>max(.0001,q['R2']['mean']) and stats(raw-noise)['ci'][0]>0:
        ix=np.random.default_rng(2027).integers(0,len(raw),(4000,len(raw)))
        q['raw_error_closed_pct']=float(100*(1-y.mean()/raw.mean()))
        if raw[ix].mean(1).min()>0:
            q['raw_error_closed_pct_ci']=np.quantile(100*(1-y[ix].mean(1)/raw[ix].mean(1)),[.025,.975]).tolist()
    return q


def summarize(rows,eligible):
    result=look.summarize(rows,eligible)
    groups=(*look.GROUPS,'clean','defect')
    result['additional']={k:{g:look.pairwise(rows,g,k) for g in groups}
                          for k in EXTRA if all(k in row['groups'] for row in rows)}
    for key,comparisons in {**result['paired'],**result['additional']}.items():
        for group in groups:
            if group not in comparisons:
                comparisons[group]=look.pairwise(rows,group,key)
            families=[]
            for index,row in enumerate(rows):
                tab=row['groups']
                if group not in tab['Y']:
                    continue
                y=tab['Y'][group]
                if y['n']<64:
                    continue
                ref=y['x_mae'] if key=='X' else tab[key][group]['mae']
                noise=tab['R2'][group]['mae']
                delta=ref-y['mae']
                families.append(dict(index=index,pixels=y['n'],difference=delta,noise=noise,net=delta-noise))
            comparisons[group].update(families=families,
                weakest_adjusted=min(families,key=lambda m:m['net']) if families else None)
    result['distance']={g:distance(rows,g) for g in groups}
    exact=all(row['max_input_rounding']==0 for row in rows)
    result['same_X']=exact
    if not exact:
        result.update(appearance=look.UNKNOWN,closer=look.UNKNOWN,eligible_for_pass=False)
    return result


def identity(model):
    import torch
    import gmformat
    look.check_pins()
    model=Path(model)
    r.need(model.is_file() and not model.is_symlink(),'GM candidate missing')
    record=gmformat.parse(model.read_bytes(),'GM')
    r.need(record['flags']&3==3,'full D/V model required')
    files=[*HERE.glob('*.py'),HERE/'capture.cpp',G/'GIRIS.md',G/'ON-KAYIT.md',
           *G.glob('gm*.py'),P/'pnet.py',P/'silver_pixel.py',P/'wide/model.py',
           P/'wide/learn.py',P/'multiscale.py',*CONTROLS.values(),
           *(P.parent/(k+'.py') for k in ('radiance','contextnet','projection','frame','photometry')),
           *(paired.HERE/(k+'.py') for k in ('look','paired','r1pair'))]
    files={p.relative_to(r.ROOT).as_posix():r.sha(p) for p in files}
    return dict(model=record['sha256'],spec=record,torch=str(torch.__version__),numpy=str(np.__version__),
                dependencies={**files,**look.PINS},seed=2027,samples=4000)


def case(folder,split,model,controls):
    import gmnet
    folder=geometry.private(folder)
    cap=r.sha(folder/'capture.json')
    geo=r.sha(folder/'geometry.json')
    meta,sessions=r.validate(folder,split)
    r.need(meta['pair']['hud_included'] is False,'model input must be pre-HUD')
    seq=geometry.open_sequence(folder,meta)
    a,b=(r.read(folder/(k+'.json')) for k in ('r','repeat'))
    r.need(all(r.integer(log['pid'],1) for log in (a,b)) and a['pid']!=b['pid'],'distinct capture processes')
    from reference import record
    r.need(a['adapter']==b['adapter'] and a['adapter'][0]==0x1002,'different capture adapters')
    for log in (a,b):
        raw=bytes.fromhex(log['controls_hex'])
        r.need(hashlib.sha256(raw).hexdigest()==log['controls_sha256']
               and record.controls(raw)==log['effective_settings'],'actual control buffer')
        for frame,row in zip(meta['timeline'],log['rows'],strict=True):
            observed=record.telemetry([row[k] for k in record.NAMES],meta['pair']['model_size'],frame)
            r.need(all(r.encoded(v)==r.encoded(row[k]) for k,v in observed.items()),'effective frame settings')
        r.need(log['geometry_sha256']==geo and log['effective_settings']==meta['pair']['settings'],
               'detached telemetry or geometry')
    r.need(a['controls_sha256']==b['controls_sha256'] and r.checksum(a['controls_sha256']),
           'effective controls differ')
    markers=paired.fingerprints(meta)+[r.digest(['session',s]) for s in sessions]
    data={key[:-4]:np.load(folder/key,mmap_mode='r',allow_pickle=False) for key in r.R1 if key.endswith('.npy')}
    rows={}
    for sig in look.SIGNALS:
        y=player(model,seq,meta,data['x'],sig,gmnet.infer)
        rows[sig]=look.measure(data,meta,dict(controls,Y=y),sig)
        y.finish()
    r.need(cap==r.sha(folder/'capture.json') and geo==r.sha(folder/'geometry.json')
           and r.hashes(folder,r.R1)==meta['sha256'] and geometry.open_sequence(folder,meta)['seal']==seq['seal'],
           'changed during replay')
    return markers,dict(capture=cap,geometry=geo,transfers=rows,support_d_world_object=seq['support'],
                        frames=len(meta['timeline']),steady=sum(v['phase']=='steady' for v in meta['timeline']))


def _score(paths,model,split):
    import gmnet
    pins=identity(model)
    net=gmnet.load(model)
    rgb=runners()
    results=[]
    used=set()
    for path in paths:
        keys,row=case(path,split,net,rgb)
        r.need(not used.intersection(keys),'repeated family, X or session')
        used.update(keys)
        results.append(row)
    r.need(identity(model)==pins,'identity changed during measurement')
    transfers={s:summarize([row['transfers'][s] for row in results],split=='exam' and len(paths)>=8)
               for s in look.SIGNALS}
    return dict(split=split,pins=pins,measured=len(results),transfers=transfers,rows=results,
                **{k:look.merge(row[k] for row in transfers.values()) for k in ('closer','appearance')})


def evaluate(paths,model):
    if not paths:
        return paired.empty()
    return _score(paths,model,'dev')


def family(path,exam=True):
    """Only declared manifest digests, never the held-out target bytes."""
    path=geometry.private(path)
    f=path/('capture.json' if (path/'capture.json').exists() else 'source.json')
    doc=r.read(f)
    r.nonfake(doc)
    r.need(doc['split']=='exam' if exam else doc['split'] in ('train','dev'),'lineage split')
    if exam:
        r.plan(doc,'exam')
        r.need(f.name=='capture.json' and doc.get('inspection',{}).get('independent') is True,
               'exam requires independent region inspection')
    lineage=doc['lineage']
    return dict(family=r.digest(doc['scene_family'].strip().casefold()),
                scene=r.digest(doc['pair']['scene'].strip().casefold()),recipe=doc['recipe_sha256'],
                input=doc['pair']['x_sha256'],target=doc['sha256'].get('r.npy') or lineage['target'],
                **{k:lineage[k] for k in ('geometry','material','route','lamp')})


def exam(paths,model,package,exclude,lock,seal=None,eligible=None):
    """Two calls, freeze then consume. Open verdict is required from the caller."""
    paths=list(map(geometry.private,paths))
    excluded=[family(p,False) for p in exclude]
    pins=identity(model)
    package=Path(package)
    with zipfile.ZipFile(package) as src:
        meta=json.loads(src.read('package.json'))
        r.need(not src.testzip() and len(src.namelist())==len(set(src.namelist())) and
               meta['candidate']['sha256']==pins['model']==hashlib.sha256(src.read('selected.lnr')).hexdigest(),
               'different packaged weights')
        for k,sha in meta['files'].items():
            r.need(sha==hashlib.sha256(src.read(k)).hexdigest(),'package file mismatch')
        r.need(meta['shader']==meta['files']['game/filter.h'] and
               meta['runtime']==meta['files']['runtime/model.h'],'runtime/shader')
        # A self-consistent archive can still contain a shader from an older model.
        # Regenerate every entry from this exact model and the pinned research source.
        sys.path.insert(0,str(G/'live'))
        try:
            import pack
            r.need(Path(pack.__file__).resolve()==G/'live/pack.py','unexpected package builder')
            fresh,expected=pack.files_for(Path(model),meta['candidate']['name'])
            r.need(expected==meta and set(fresh)==set(src.namelist()) and
                   all(src.read(name)==blob for name,blob in fresh.items()),'stale runtime or shader')
        finally:
            sys.path.remove(str(G/'live'))
    def sources():
        return r.digest([(r.sha(p/'capture.json'),r.sha(p/'geometry.json')) for p in paths])
    families=[family(path) for path in paths]
    bind=dict(weights=pins['model'],model_format=r.digest(pins['spec']),shader=meta['shader'],
              precision=r.digest(meta['precision']),runtime=meta['runtime'],configuration=r.digest(meta),
              generator=r.digest([d['recipe'] for d in families]),measurement=r.sha(HERE/'bridge.py'),
              source=sources(),geometry_contract=r.digest(geometry.CONTRACT),package=r.sha(package),
              dependencies=r.digest(pins))
    if seal is None:
        return locks.freeze(lock,'silver',bind,families,excluded,list(look.GROUPS))
    def measure(doc):
        r.need(doc['families']==families and doc['exclude']==excluded,'family order')
        result=_score(paths,model,'exam')
        r.need(sources()==bind['source'] and r.sha(package)==bind['package'] and result['pins']==pins,
               'changed during exam')
        return dict(result,seal=seal,binding=bind,families=families)
    r.need(callable(eligible),'open verifier callback required')
    return locks.consume(lock,seal,'silver',bind,eligible(bind),measure)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['doctor','compare','rehearse'])
    parser.add_argument('--model',type=Path)
    parser.add_argument('--input',action='append',type=Path,default=[])
    args=parser.parse_args()
    if args.command=='rehearse':
        from reference import rehearsal
        result=rehearsal.temporary(args.model)
    else:
        result=doctor() if args.command=='doctor' else evaluate(args.input,args.model)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
