"""Archive first-run observations explicitly marked as unconfirmed. No dispatch."""
import argparse
import numpy as np
from compare import p,matched,stripe,overview,g,w,b,check,baseline,areas,side_effects

def report(model):
    base,first=p.run(model,'a',False)
    score={}
    for method,power in p.METHODS:
        key=f'{model}-{power}-v3-{method}-event'
        controls=overview.read(key)
        row=dict(reference=b.sha(overview.DATA/(key+'.json')))
        old={}
        for name in ('v3',method):
            pixels,files=matched.read(p.LAB,model,power,name)
            check(files==controls['methods'][name]['records'],'different control')
            overview.check_runs(files,model,int(power),name,'stripe')
            old[name]=pixels
        new=stripe.read_rgba(base/(method+'_stripe.rgba'))[0].astype('i4')
        row.update(method=method,strength=int(power),versus_v3=matched.measure(new,old['v3']),
                   versus_unmodified={k:side_effects(new,old[method],mask) for k,mask in areas().items()})
        if power=='3':
            pairs=[(n,*[baseline(model,n,power,s)[0] for s in ('stripe','bare')]) for n in ('v3',method)]
            row.update(exposure=stripe.run(model,[*pairs,('recipient',base/'spar_stripe.rgba',base/'spar_bare.rgba')]))
        score[power]=row
    return dict(model=model,status='one_candidate_trial_only',trial=first,
                measurements=score,source=b.sha(p.HERE/'first.py'))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    a=parser.parse_args()
    doc=report(a.model)
    w.save(p.HERE/(a.model+'-first.json'),doc)
    for k,row in doc['measurements'].items():
        print(k,row['versus_v3']['rgb']['wall_rms_step'],row['versus_v3']['colour']['new'])
