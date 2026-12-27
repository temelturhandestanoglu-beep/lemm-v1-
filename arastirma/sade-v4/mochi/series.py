"""Resume pinned 8-frame comparisons. Every event and bare stream must repeat byte for byte."""
import argparse
import filecmp
import json
from pathlib import Path
import resource
import graph as g
import stripe

def labels(model,method,power):
    g.require(power in ('1','2','3') and model in g.MODELS, 'invalid pair')
    if method in g.EXTRA:
        g.require(g.EXTRA[method]['strength']==power,'different strength')
    else:
        g.require(method=='v3' or (power=='3' and method in g.build.PAIRS),'unsupported method')
    return (model if power=='3' else 'p'+power+'-'+model), power

def schedule(method,power='3'):
    if power!='3':
        return (('stripe','power'),('stripe','powerrep'),('bare','twin'),('bare','twin2'))
    return (('stripe','c' if method=='v3' else 'event'),('stripe','repeat'),('bare','twin'),('bare','twin2'))

def process(lab,model,method,verify,power='3'):
    label,power=labels(model,method,power)
    wd=lab/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    first={}
    records={}
    counts={}
    for scene,trial in schedule(method,power):
        out=wd/f'{label}-{method}-{trial}'
        rec=g.run(lab,model,method,scene,trial,8,verify or out.exists(),power)
        records[trial]=rec
        rgba=out/'colour.rgba'
        if scene not in first:
            first[scene]=rgba
            counts[scene]=rec['measurements']
        else:
            g.require(counts[scene]==rec['measurements'],'different counters '+str(out))
            g.require(filecmp.cmp(first[scene],rgba,shallow=False),'different repeat '+str(out))
        print('peak child RSS KiB so far',resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,flush=True)
    g.require(not filecmp.cmp(first['stripe'],first['bare'],shallow=False),'indistinguishable pair')
    g.w.save(wd/f'{label}-{method}.json',records)
    return [method,str(first['stripe']),str(first['bare'])]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('methods',choices=(*g.build.PAIRS,*g.EXTRA),nargs='+')
    p.add_argument('--verify',action='store_true')
    p.add_argument('--strength',choices=('1','2','3'),default='3')
    a=p.parse_args()
    lab=a.lab.resolve()
    g.require(a.methods[0]=='v3' and len(a.methods)==len(set(a.methods)),'V3 first and no duplicate')
    for method in a.methods:labels(a.model,method,a.strength)
    specs=[]
    for method in a.methods:
        specs.append(process(lab,a.model,method,a.verify,a.strength))
        result=stripe.run(a.model,specs)
        label,_=labels(a.model,method,a.strength)
        if a.strength!='3': result['strength']=int(a.strength)
        output=lab/'large'/('stripe-'+label+'-'+'-'.join(x[0] for x in specs)+'.json')
        g.w.save(output,result)
        print(method,json.dumps(result['methods'][method]['summary']),flush=True)

if __name__=='__main__':main()
