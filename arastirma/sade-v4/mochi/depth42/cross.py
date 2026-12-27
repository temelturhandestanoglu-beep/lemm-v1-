"""Paired depth-policy × fill contrasts. No screen combination, parameter estimation or dispatch."""
from pathlib import Path
import argparse, json
import numpy as np
import campaign as c
from campaign import d, stripe
METHODS=('v3','spar','gauss42','spline42','expand42')
KEYS=('mae','trail','reverse','temporal_rms','halos','new_halo','new_colour','chroma_rms','wall')

def values(entry,key):
    item=entry['exposure']['methods'][key]
    row=item['summary']
    out={k:row[k] for k in KEYS if k!='wall'}
    out['wall']=entry['wall'][key]['rgb']['wall_rms_step']
    for name in ['rgb','colour']:
        texture=item['texture'][name]
        for k in ['edge_rms_bare','edge_rms_event','added_lost','added_reversed','added_weaker']:
            out[name+'_'+k]=texture[k]
    return out

def compare(a,z):
    return {k:dict(delta=z[k]-v,pct=100*(z[k]/v-1) if v else None) for k,v in a.items()}

def open_series(pair):
    return [stripe.rgb(pair,*stripe.geometry(8,a)[:3]) for a in range(6)]

def phases(pair):
    ages=open_series(pair)
    out=[]
    for age,(x,y) in enumerate(ages):
        t,_,px,_,_=stripe.geometry(8,age)
        background=stripe.wall(px,np.arange(stripe.TOP,stripe.STOP)[None,:,None])
        for i,(a,b) in enumerate(zip(x,y,strict=True)):
            diff=a-b
            n=stripe.residual(diff,stripe.STRIPE-background[i])
            z=np.unravel_index(abs(diff).sum(-1).argmax(),diff.shape[:2])
            out.append(dict(t=int(t[i,0,0]),age=age,n=n['n'],mae=n['absolute']/(3*n['n']),
                           trail=n['trail']/n['n'],reverse=n['reverse']/n['n'],
                           peak_rgb=diff[z].tolist(),xy=[int(px[i,0,z[1]]),int(z[0])+stripe.TOP]))
    return out

def summarize(series,ref):
    check=d.check
    check(len(ref)==len(series)==27,'required exposure cohorts')
    data=[]
    for a,z in zip(ref,series,strict=True):
        check((a['t'],a['age'],a['n'])==(z['t'],z['age'],z['n']),'mismatched cohort')
        data.append(dict(t=z['t'],age=z['age'],**{k:z[k]-a[k] for k in ('mae','trail','reverse')}))
    def group(rows):
        ans={}
        for key in ('mae','trail','reverse'):
            dif=[row[key] for row in rows]
            ans[key]=dict(worse=sum(v>0 for v in dif),better=sum(v<0 for v in dif),
                          equal=sum(v==0 for v in dif),mean=float(np.mean(dif)),
                          largest=max(rows,key=lambda r:r[key]))
        return ans
    return dict(first=group([r for r in data if r['age']==0]),later=group([r for r in data if r['age']>0]))

def load(model,case):
    path=c.D/(model+'-'+case+'.json')
    doc=json.loads(path.read_text())
    check=d.check
    check(doc['model']==model and doc['case']==case and len(doc['records'])==2,'identity')
    d.compare(*doc['records'])
    series={}
    for key in METHODS:
        item=doc['exposure']['methods'][key]
        pair=[]
        for role in ('event','bare'):
            tag=role+('ref' if key=='v3' else key)
            for r,letter in zip(doc['records'],'ab',strict=True):
                block=r['blocks'][tag]
                path=d.bd.ROOT/(model+'-'+case+letter)/(tag+'.rgba')
                pix,info=stripe.read_rgba(path)
                check(info['sha256']==item['files'][role]['sha256']==block['rgba_sha256'],'different raw output')
                check(block['method']==key and block['policy']==('gain' if case=='fill' or key=='v3' else 'full'),
                      'different method')
                if letter=='a':pair.append(pix)
        series[key]=phases(pair)
        for metric in ('mae','trail','reverse'):
            check(abs(float(np.mean([r[metric] for r in series[key]]))-item['summary'][metric])<1e-7,
                  'different aggregate '+metric)
    return doc,series

def audit(model):
    gain,a=load(model,'fill')
    full,z=load(model,'fillfull')
    check=d.check
    for tag,block in gain['records'][0]['blocks'].items():
        other=full['records'][0]['blocks'][tag]
        for k in ('model','files','driver','env','size','strength','map','depth_sha256','scene','method'):
            check(block[k]==other[k],'different inputs '+k)
        if tag.endswith('ref'):check(block['rgba_sha256']==other['rgba_sha256'],'V3 changed')
    check(a['v3']==z['v3'],'reference series changed')
    result={}
    for key in METHODS:
        first,second=values(gain,key),values(full,key)
        result[key]=dict(gain=first,full=second,full_minus_gain=compare(first,second),
                         full_minus_v3=compare(values(full,'v3'),second),
                         full_minus_other_spar=compare(values(full,'spar'),second),
                         periods={'gain':a[key],'full':z[key]},full_vs_v3=summarize(z[key],z['v3']),
                         full_vs_gain=summarize(z[key],a[key]))
        print(key,[(r['worse'],round(r['mean'],5)) for r in result[key]['full_vs_v3']['first'].values()])
    return dict(model=model,power=3,methods=result,
                pins={p.name:d.sha(p) for p in (Path(__file__),Path(stripe.__file__),
                       c.D/(model+'-fill.json'),c.D/(model+'-fillfull.json'))})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=d.MODELS)
    model=parser.parse_args().model
    d.w.save(c.D/(model+'-cross.json'),audit(model))
