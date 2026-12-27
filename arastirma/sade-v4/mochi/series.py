"""Resume pinned 8-frame comparisons. Every event and bare stream must repeat byte for byte."""
import argparse
import filecmp
import json
from pathlib import Path
import resource
import graph as g
import stripe

def schedule(method):
    return (('stripe','c' if method=='v3' else 'event'),('stripe','repeat'),('bare','twin'),('bare','twin2'))

def process(lab,model,method,verify):
    wd=lab/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    first={}
    records={}
    for scene,trial in schedule(method):
        out=wd/f'{model}-{method}-{trial}'
        rec=g.run(lab,model,method,scene,trial,8,verify or out.exists())
        records[trial]=rec
        rgba=out/'colour.rgba'
        if scene not in first:
            first[scene]=rgba
        else:
            g.require(filecmp.cmp(first[scene],rgba,shallow=False),'different repeat '+str(out))
        print('peak child RSS KiB so far',resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,flush=True)
    g.require(not filecmp.cmp(first['stripe'],first['bare'],shallow=False),'indistinguishable pair')
    g.w.save(wd/f'{model}-{method}.json',records)
    return [method,str(first['stripe']),str(first['bare'])]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('methods',choices=g.build.PAIRS,nargs='+')
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    lab=a.lab.resolve()
    g.require(a.methods[0]=='v3' and len(a.methods)==len(set(a.methods)),'V3 first and no duplicate')
    specs=[]
    for method in a.methods:
        specs.append(process(lab,a.model,method,a.verify))
        result=stripe.run(a.model,specs)
        output=lab/'large'/('stripe-'+a.model+'-'+'-'.join(x[0] for x in specs)+'.json')
        g.w.save(output,result)
        print(method,json.dumps(result['methods'][method]['summary']),flush=True)

if __name__=='__main__':main()
