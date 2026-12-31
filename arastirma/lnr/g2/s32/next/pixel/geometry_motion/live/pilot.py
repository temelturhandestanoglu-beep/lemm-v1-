"""Isolated short software controls. NEVER used to accept physical performance."""
import argparse,tempfile
from pathlib import Path
import numpy as np
import gplay as g
from gprobe import WORK,proof,need,save
import telemetry,unified

def describe(play):
    valid=[b for a,b in zip(play,play[1:]) if a['frame']+1==b['frame'] and b['tick']>a['tick']]
    spans=np.array([b['ms'] for b in valid])
    if not len(spans):return None
    over=spans>16.667
    edges=np.flatnonzero(np.diff(np.r_[0,over,0]))
    n=max(1,int(np.ceil(.01*len(spans))))
    return dict(progressing=len(valid),seconds=float(spans.sum()/1e3),
                fps=float(1000/spans.mean()),all_elapsed_fps=float(1000*len(spans)/play['ms'][1:].sum()),
                ms=proof.stats(spans),low1=float(1000/np.sort(spans)[-n:].mean()),
                over=int(over.sum()),clusters=len(edges)//2,skipped=len(play)-1-len(valid))

def run(model,width,out,steps=None):
    h=width*9//16
    steps=steps or (96 if width==320 else 4)
    e=unified.components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    # No GL timer queries for the total cost series, including the full path.
    # Use the stock launcher for one separate decomposition pass.
    import inspect
    source=inspect.getsource(g.launch)
    env=dict(vars(g))
    source=g.unique(source,"G2_TIMING='0' if diag else '1'", "G2_TIMING='0'")
    source=g.unique(source,'geometry_only=False):','geometry_only=False,original=False):')
    source=g.unique(source,'    if high:',"    if original:e.update(G2_ORIGINAL='1')\n    if high:")
    exec(compile(source,'<pilot-control>','exec'),env)
    launch=env['launch']
    controls=[]
    modes=['instrumented_base','off','geometry','full','full_query']
    if width>320:modes.pop()
    for mode in modes:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp)
            folder=root/'run'
            with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',max(800,width+32),max(600,h+32)) as display:
                if mode=='full_query':launch=telemetry.launcher(g)
                launch(home,folder,display,'map-easy/easy',ball='orange',width=width,height=h,
                       min_play=steps,route=1 if mode in modes[:2] else 2,diag=False,
                       geometry_only=mode=='geometry',original=mode=='instrumented_base')
            need(not any(folder.glob('*.rgba')) and not any(folder.glob('*.now')),'readback')
            table=proof.rows(folder)
            play=table[table['play']==1]
            info_set=proof.performance(folder)
            need(len(play)>=steps and info_set['errors']==0,'incomplete test')
            need(not info_set['counts']['missed'],'missed hook')
            expected=mode not in modes[:2]
            need((play['applied'].sum()>0)==expected and np.all(play['applied'][1:]==int(expected)),'wrong mode')
            ms=describe(play[12:] if width==320 else play)
            frames=[[int(r[k]) for k in ('frame','tick','on','applied')]+
                    [float(r[k]) for k in ('ms','cpu','copy','features','compose','rssKiB')] for r in play]
            controls.append(dict(mode=mode,statistics=ms,presentation=info_set,rows=frames,
                first_ms=float(play[0]['ms']),first_active_ms=next((float(a['ms']) for a in play if a['applied']),None)))
            print(width,mode,ms,flush=True)
    need(e.verify(home)==info,'installation drift')
    save(out,dict(package=info['package'],model=info['spec']['sha256'],files=info['files'],
         shader=info['spec']['source']['game/filter.h'],modes=controls,width=width,height=h,
         warmup=12 if width==320 else 0,accepted=False,physical=False,software='Mesa llvmpipe',
         labels='frame tick on hook ms cpu copy features compose rssKiB',latency=None,vram=None))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path)
    p.add_argument('output')
    p.add_argument('width',choices=[320,1920,2560],type=int)
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('output name')
    run(a.model.resolve(),a.width,WORK/(a.output+'.json.gz'))
