"""Additional normal-light development maps. Never modify the original panel."""
import argparse,tempfile
from pathlib import Path
from types import SimpleNamespace
import unified,match_game
import game_target
from gprobe import WORK,g,acquire,annotate,need,save,sha

LEVELS=('map-fwp/museum','map-tones/city','map-medium/spiralup')

def run(model,out):
    if set(LEVELS)&set(game_target.TRAIN):raise ValueError('training scene overlap')
    e=unified.components()
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    ann=g.isolate(annotate)
    # Limit the copied recorder to these extra maps. Keep the same checks on
    # samples, alpha, matched draws, strictly advancing physics and F3.
    ann.a=SimpleNamespace(STANDARD=LEVELS,base=acquire.base)
    ann.TRACK=()
    match_game.torch.set_num_threads(1)
    predict,pins=match_game.controls()
    b=SimpleNamespace(LABEL=label,PINS=dict(pins,Y=sha(model)))
    rows=[]
    failures=[]
    for level in LEVELS:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            root=Path(tmp)
            folder=root/'run'
            try:
                with e.g.display(e.g.env(e.SDK,root/'server'),root/'display',800,600) as display:
                    g.launch(home,folder,display,level,True,True)
                captures=ann.capture(folder,b,level,True)
                stage=[match_game.score(home,folder,r,predict) for r in captures]
                rows.extend(stage)
                print(level,[(r['play'],r['regions']['stone']['n'],r['regions']['motion']['n']) for r in stage],flush=True)
            except (ValueError,FileNotFoundError) as exc:
                why=str(exc).splitlines()[-1]
                if '/' in why or len(why)>100:why='invalid diagnostic data'
                failures.append(dict(level=level,reason=why))
                print(failures[-1],flush=True)
    need(e.verify(home)==info,'installation drift')
    save(out,dict(files=info['files'],model=info['spec']['sha256'],package=info['package'],
         shader=info['spec']['source']['game/filter.h'],controls=pins,rows=rows,levels=LEVELS,
         failed=failures,development=True,accepted=False))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('output')
    a=p.parse_args()
    if not a.output.isalnum():raise ValueError('label')
    run(a.model.resolve(),WORK/(a.output+'.json.gz'))
