"""Use one Linux installation for ordinary play, material interventions and high probes."""
import argparse,inspect,tempfile
from pathlib import Path
import gplay as g
from gplay import WORK,sha,unique
import gprobe,match_game

def sources(model,label):
    src=g.geo_sources(model,label,True)
    ordinary=g.geo_sources(model,label,False)
    first='    if(ready&&enabled&&option("G2_TRACK")&&playCount==18)'
    last='    if(capture&&enabled)try{g2::geo.dump'
    game=src['game/bridge.cpp']
    live=ordinary['game/bridge.cpp']
    branch=live[live.index('    capture=diagnose'):live.index(last)]
    game=game[:game.index(first)]+'    if(diagnose&&route==2&&!option("G2_HIGH_FRAME")){\n'+game[game.index(first):game.index(last)]+'\n    }else{\n'+branch+'\n    }\n'+game[game.index(last):]
    import telemetry
    src['game/bridge.cpp']=telemetry.transform(game)
    if any(k not in ('game/bridge.cpp','game/target.h') and src[k]!=v for k,v in ordinary.items()):
        raise ValueError('different shader or reference')
    return src

def components(cached=True):
    e=g.components(True,cached)
    e.local_sources=sources
    e.SETTINGS.update(protocol='same binary / normal + paired',integration=sha(Path(__file__)))
    import telemetry
    e.SETTINGS['telemetry']=sha(Path(telemetry.__file__))
    return e

def run(model,output,kind='both',cached=True):
    e=components(cached)
    label=model.parent.name if model.name=='model.lnr' else model.stem
    home=e.install(model,label)
    info=e.verify(home)
    print('unified',label,info['package'],flush=True)
    base=dict(meta=info['spec'],files=info['files'],package=info['package'],cache=info['cache'],
              script=sha(Path(gprobe.__file__)),protocol=sha(Path(__file__)),accepted=False)
    if kind in ('live','both'):
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            parent=Path(tmp)
            folder=parent/'run'
            with e.g.display(e.g.env(e.SDK,parent/'server'),parent/'display',800,600) as display:
                g.launch(home,folder,display,'map-easy/easy',ball='orange')
            report=gprobe.inspect(home,folder,'orange')
        if e.verify(home)!=info:raise ValueError('installation changed')
        gprobe.save(WORK/(output+'.json.gz'),dict(base,**report))
        print(report['counts'],flush=True)
        print([(r['play'],r['visible_center'],r['cpu_code_max']) for r in report['rows']],flush=True)
    if kind in ('paired','both'):
        paired=match_game.compare(home,model)
        if e.verify(home)!=info:raise ValueError('installation changed')
        gprobe.save(WORK/(output+'paired.json.gz'),dict(base,**paired))
    if kind in ('1080','1440'):
        import probe_native
        fresh=g.isolate(g)
        fresh.components=components
        copy=g.isolate(probe_native)
        copy.g=fresh
        copy.test(model,WORK/(output+'x'+kind+'.json.gz'),int(kind)*16//9)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path)
    p.add_argument('output')
    p.add_argument('kind',choices=['live','paired','both','1080','1440'])
    p.add_argument('--clean',action='store_true')
    args=p.parse_args()
    if not args.output.isalnum():raise ValueError('output label')
    run(args.model.resolve(),args.output,args.kind,not args.clean)
