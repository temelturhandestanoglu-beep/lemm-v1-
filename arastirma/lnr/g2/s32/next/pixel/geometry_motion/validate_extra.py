"""Follow-up live study. Smaller diagnostic sample, never an independent trial."""
import sys,tempfile,os,json,traceback
from types import SimpleNamespace
from pathlib import Path
import torch
import gmnet as g
sys.path.insert(0,str(g.HERE/'live'))
import unified as engine, gprobe,match_game as m
from screen import annotate

def run(name):
    if not name.isalnum():raise ValueError('label')
    folder=g.WORK/'extra'
    folder.mkdir(exist_ok=True)
    model=g.WORK/'runs'/name/'model.lnr'
    if not model.exists():model=g.HERE/'models'/f'{name}.lnr'
    e=engine.components()
    e.WORK=folder/'build'
    home=e.install(model,name)
    info=e.verify(home)
    report=folder/f'{name}.json.gz'
    if report.exists():
        from check_game import read,bind
        row=read(report)
        if not bind(row,model.read_bytes()) or row['package']!=info['package']:raise ValueError('stale probe')
        return row
    base=dict(package=info['package'],files=info['files'],meta=info['spec'],accepted=False,protocol=g.sha(__file__))
    torch.set_num_threads(1)
    predict,pins=m.controls()
    ref=SimpleNamespace(PINS=dict(pins,Y=g.sha(model)),LABEL=name)
    rows=[]
    failures=[]
    for kind in ('live','normal','single'):
        for i in range(3):
            try:
                with tempfile.TemporaryDirectory(dir=folder) as tmp:
                    root=Path(tmp)
                    out=root/'run'
                    level='map-easy/easy'
                    with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600) as display:
                        engine.g.launch(home,out,display,level,kind!='live',kind!='single',
                                        ball='orange' if kind=='live' else 'basic-ball')
                    if kind=='live':
                        live=gprobe.inspect(home,out,'orange')
                        print(name,live['counts'],flush=True)
                    else:
                        records=annotate.capture(out,ref,level,kind=='normal')
                        samples=[m.score(home,out,r,predict) for r in records]
                        rows.extend(samples)
                        print(name,kind,[r['metrics']['Y_T']-r['metrics']['X_T'] for r in samples],flush=True)
                    if e.verify(home)!=info:raise ValueError('changed game')
                break
            except (ValueError,FileNotFoundError) as ex:
                failures.append(dict(kind=kind,trial=i,error=type(ex).__name__))
                print(name,kind,str(ex)[-120:],flush=True)
                if 'dropped capture' not in str(ex) or i==2:raise
    if len(rows)!=6:raise ValueError('lost alternate')
    ans=dict(base,**live,matches=rows,failures=failures,controls=pins)
    gprobe.save(report,ans)
    return ans
if __name__=='__main__':
    for label in sys.argv[1:]:
        try:run(label)
        except BaseException as ex:
            with (g.WORK/'game-faults.jsonl').open('a') as f:print(json.dumps([label,type(ex).__name__]),file=f)
            raise
