"""Compare the same events and retain the worst regression alongside averages."""
from statistics import mean
from pathlib import Path
import json,sys,records as score
D=Path(__file__).resolve().parent
def load(name):return json.loads((D/'evidence'/(name+'.json')).read_text())
def report(phases=None):
    inj,pan,wall,after=score.combine(phases or tuple(score.variants))
    out={}
    def part(group,db,keys,cols):
        by=out[group]={}
        assert keys and len(keys)==len(set(keys))
        for m,rows in db.items():
            rec=by[m]={}
            for col in cols.split():
                valid=[k for k in keys if rows[k][col] is not None]
                if not valid:continue
                vals=[rows[k][col] for k in valid]
                t=rec[col]={'avg':mean(vals),'n':len(vals),'max':max(vals)}
                for ref in score.controls:
                    dif=[rows[k][col]-db[ref][k][col] for k in valid]
                    t[ref]={'worse':sum(d>1e-10 for d in dif),'better':sum(d< -1e-10 for d in dif),
                            'worst':max(dif),'where':valid[dif.index(max(dif))]}
    for g in ['dark','moving','effects','intact','same_stress']:
        part(g,wall,score.old.read_ci.subset(wall['V3'],g),'trail area control fluct chroma detail near1 near2 age1 age2 age3 peak staticDrift tail')
    hue=score.hue(phases)[0]
    if hue:part("hue",hue,list(hue["V3"]),"trail area control fluct chroma detail near1 near2 age1 age2 age3 peak staticDrift tail")
    for g in ['inside','spill','outside','edge']:
        part(g,inj,[k for k in inj['V3'] if k[1]==g],'rmse area chroma peak')
    for name,frac in [('pan',True),('integer',False)]:
        part(name,pan,[k for k in pan['V3'] if (k[1]<1)==frac],'temporal stop during distance control area')
    groups=['walk','dark_walk','mid_walk','colour_walk','flat_walk','tint_walk','light','dark_light',
            'mid_light','colour_light','dark_rise','rise','fall','flash5','flash6']
    for g in groups:
        def include(key):
            net,s,e=key
            if '_' in g and s!=g.split('_')[0]:return False
            if g=='walk' and s in ('flat','tint'):return False
            token=g.split('_')[-1]
            return e in score.light if token=='light' else e.startswith(token)
        cols='first first3 first6 last3 rms6 peak p99 area2 temporal wall_dt chroma quiet away grow cross back tv turned flipped reborn reborn2 late'
        part(g,after,[k for k in after['V3'] if include(k)],cols+' '+' '.join(score.AGES))
    part('light18',after,[k for k in after['V3'] if k[2] in ('rise','fall','flash5')],'first6 age1 age2 age6 temporal away chroma')
    return out
def print_brief(r):
    print('mean/worse than V3',*r['dark'])
    for g,cols in [('dark','trail fluct control'),('flat_walk','away'),('dark_walk','first6 temporal away reborn2'),
                ('tint_walk','first6 away'),('effects','near1 near2'),('light','first6 away age2'),('inside','rmse'),('spill','rmse'),
                ('intact','trail control'),('pan','temporal stop')]:
        for c in cols.split():
            print(g,c,*(f"{d[c]['avg']:.5f}/{d[c]['V3']['worse']}" for d in r[g].values()))
if __name__=='__main__':
    r=report(sys.argv[1:])
    print_brief(r)
    if not sys.argv[1:]:(D/'evidence/scores.json').write_text(json.dumps(r,allow_nan=False)+'\n')
