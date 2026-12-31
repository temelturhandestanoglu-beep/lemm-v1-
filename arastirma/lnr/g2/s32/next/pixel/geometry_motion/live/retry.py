"""Retry only missing paired sequences with the original local installation."""
import argparse,json,gzip,tempfile
from pathlib import Path
from types import SimpleNamespace
import gplay as g
from gprobe import save,need
import match_game as m
from check_game import read

def resume(path,output):
    doc=read(path)
    e=g.components(True)
    if 'integration' in doc['meta']['settings']:
        import unified
        e=unified.components()
    home=e.WORK/e.name_for(doc['meta'])
    info=e.verify(home)
    need(info['package']==doc['package'] and info['files']==doc['files'],'different installation')
    m.torch.set_num_threads(1)
    predict,pins=m.controls()
    need(pins==doc['controls'],'changed baselines')
    b=SimpleNamespace(LABEL=info['spec']['name'],PINS=dict(pins,Y=doc['live']))
    for level in g.acquire.TRACK:
        if any(r['level']==level for r in doc['rows']):continue
        with tempfile.TemporaryDirectory(dir=g.WORK) as tmp:
            folder=Path(tmp)/'run'
            with e.g.display(e.g.env(e.SDK,Path(tmp)/'server'),Path(tmp)/'display',800,600) as display:
                g.launch(home,folder,display,level,True,True)
            try:captures=g.annotate.capture(folder,b,level,True)
            except ValueError as exc:
                print('incomplete',level,str(exc))
                doc['failed'].append(dict(level=level,both=True,reason=str(exc),trial=len(doc['failed'])))
                continue
            stage=[m.score(home,folder,r,predict) for r in captures]
            doc['rows'].extend(stage)
    need(e.verify(home)==info,'changed installation')
    doc['tracks_complete']=len(doc['rows'])==30
    doc['retry']=dict(previous=g.sha(path),measure=g.sha(Path(__file__)))
    save(output,doc)
    print('retry rows',len(doc['rows']))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('previous',type=Path)
    p.add_argument('next',type=Path)
    a=p.parse_args()
    resume(a.previous,a.next)
