"""Compare the shared-state and two-state V4 runs with physical V3 event and bare twins."""
import argparse
import numpy as np
import native as n
from native import c,w,g,b,check,stripe
import matched
import evaluate as e

def run(model,first):
    key=model+('-first' if first else '-paired')
    score=g.load(c.D/(key+'.json'))
    check(n.report(model,first)==score,'clock inputs changed')
    base=c.LAB/('batch/clock42_'+model+'a')
    event,ev=e.baseline(c.LAB,model,'stripe')
    bare,bg=e.baseline(c.LAB,model,'bare')
    controls=g.load(c.D.parent/'evidence/real'/(model+'-1-v3-chime-event.json'))
    check(controls['methods']['v3']['records']==ev,'V3 event identity')
    paths=[('v3',event,bare)]+[(k,base/(k+'_stripe.rgba'),base/(k+'_bare.rgba')) for k in ('two','one')]
    ref=stripe.read_rgba(event)[0].astype('i4')
    wall={k:matched.measure(stripe.read_rgba(p)[0].astype('i4'),ref) for k,p,_ in paths}
    opening=stripe.run(model,paths)
    for k,item in wall.items():
        m=opening['methods'][k]['summary']
        print(k,item['rgb']['wall_rms_step'],item['colour']['new'],*[m[t] for t in
                  ('mae','trail','reverse','temporal_rms','new_halo','new_colour')])
    return dict(status=score['status'],model=model,power=1,wall=wall,exposure=opening,
                control=b.sha(c.D/(key+'.json')),v3=dict(event=ev,bare=bg),
                scripts={p.name:b.sha(p) for p in (c.D/'motion.py',c.Path(matched.__file__),c.Path(e.__file__))})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    parser.add_argument('--first',action='store_true')
    a=parser.parse_args()
    w.save(c.D/(a.model+('-first' if a.first else '-paired')+'-motion.json'),run(a.model,a.first))
