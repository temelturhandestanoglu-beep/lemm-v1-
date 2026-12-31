"""Development exercise of resize, pause, F3, re-entry and history invalidation."""
from pathlib import Path
import argparse,tempfile,re
from gprobe import g,WORK,proof,screen,np,save,need
import unified

def run(model,out):
    e=unified.components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        p=Path(tmp);folder=p/'run'
        error=None
        try:
            with e.g.display(e.g.env(e.SDK,p/'server'),p/'display',800,600) as display:
                g.launch(home,folder,display,'map-easy/easy',ball='orange',route=7,min_play=38)
        except ValueError as exc:
            error=type(exc).__name__
        log=(folder/'run.log').read_text()
        signals=[s for s in log.splitlines() if s.startswith(('toggle ','geometry state','G2 error:','LNR resize ','LNR evaluated '))]
        result=proof.performance(folder)
        play=proof.rows(folder)
        play=play[play['play']==1]
        records=[]
        for i,u in enumerate(play,1):
            f,w,h=(int(u[k]) for k in ('frame','w','h'))
            if not (folder/f'{f}X.rgba').exists():continue
            r=dict(play=i,frame=f,w=w,h=h,active=bool(u['applied']),tick=int(u['tick']))
            im={k:proof.load(folder,u,k) for k in 'XYZP'}
            r['hashes']={k:g.sha(folder/f'{f}{k}.rgba') for k in im}
            r['black']=not bool(im['X'].any())
            screen(home,folder,r,im,r['active'],compare=False)
            records.append(r)
        changes=[]
        for i,(a,b) in enumerate(zip(play,play[1:]),2):
            if b['frame']>a['frame']+1 or b['w']!=a['w']:
                changes.append(dict(ordinal=i,gap=int(b['frame']-a['frame']),width=int(b['w'])))
        need(e.verify(home)==info,'changed installation')
        result.update(errors_observed=signals,changes=changes,rows=records,failed=error,
                      model=info['spec']['sha256'],package=info['package'],files=info['files'],
                      shader=info['spec']['source']['game/filter.h'],functional_only=True)
        save(out,result)
        print(result['counts'],signals,changes,flush=True)
        print([(r['play'],r['w'],r['visible_center'],r['cpu_code_max'],r['presented'],r['black']) for r in records])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('output label')
    run(a.model.resolve(),WORK/(a.output+'.json.gz'))
