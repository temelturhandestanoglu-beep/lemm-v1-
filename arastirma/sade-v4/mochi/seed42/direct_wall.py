"""Can the direct single evaluation itself satisfy the V3 static-wall criteria?"""
from pathlib import Path
import argparse,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parent/'contrast42')]
import static as wall
from static import LAB,WAVE,b,g,w,matched,stripe,check,overview

def report(model):
    control=D.parent/'one/control'/(model+'.json')
    record=g.load(control)
    identity=record['identity']['direct']
    files=[LAB/'direct41'/(model+'-stripe-'+letter)/'colour.rgba' for letter in 'ab']
    for letter,f in zip('ab',files,strict=True):
        check(b.sha(f.parent/'record.json')==identity['trials'][letter],'direct identity')
    target=wall.paired(files,[identity['rgba']]*2).astype('i4')
    ref=overview.DATA/(model+'-1-v3-chime-event.json')
    rows=g.load(ref)['methods']['v3']['records']
    overview.check_runs(rows,model,1,'v3','stripe')
    paths=[WAVE/('p1-'+model+'-v3-'+label)/'colour.rgba' for label in ('power','powerrep')]
    v3=wall.paired(paths,[r['rgba_sha256'] for r in rows]).astype('i4')
    src,fg=matched.pattern()
    mask=~fg.any(0)
    baseline=v3[:,mask]-src[:,mask]
    out={}
    for k,z in [('v3',v3),('direct',target)]:
        effect=wall.decompose(z[:,mask]-src[:,mask],baseline)
        val=matched.measure(z,v3)
        check(abs(effect['total_rms']-val['wall_rgb_rms'])<1e-7,'identity')
        out[k]=dict(effect=effect,measure=val)
    check(out['v3']['measure']==g.load(ref)['methods']['v3']['metrics'],'different reference')
    return dict(model=model,power=1,rows=out,reference=identity,
                sources={x.name:b.sha(x) for x in (Path(__file__),Path(wall.__file__),Path(matched.__file__),ref,control)})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    model=p.parse_args().model
    data=report(model)
    w.save(D/(model+'-direct-wall.json'),data)
    for k,v in data['rows'].items():
        print(model,k,v['effect']['constant_rms'],v['measure']['rgb']['wall_rms_step'],v['measure']['colour']['new'])
