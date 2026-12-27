"""Compare each compiled method independently across the three opened development sets."""
import sys
import math
from summary import read,sha,D
from audit26 import save
import rerunblind26 as rb

SHADERS=('renodx_il_sade.spv','renodx_il_sade_ga.spv')
FIELDS=('mae','temporal','chroma')
SERIES={'rb26b':{'structure26':('origin','contour','orbit'),'finite26':('slope','secant','tangent')},
        'rb26c':{'ridge26':('keel','ridge','spoke')}}


def require(ok):
    if not ok:raise ValueError('method, control or provenance mismatch')


def match(row,generated):
    k=row['name']+'/'
    require(row['source_sha256']==generated[k+'v.comp'])
    require(row['spv_sha256']=={t:generated[k+t]for t in SHADERS})


def compare(row,n):
    def get(z):
        a,b=[row['means'][k][z]for k in (n,'V3')]
        require(math.isfinite(a)and math.isfinite(b)and a>=0 and b>=0)
        return int(a>b)-int(a<b)
    return tuple(map(get,FIELDS))


def aggregate(rows,n,prior):
    require(rows.keys()==prior.keys())
    points=list(rows.items())
    for tag,r in points:require(prior[tag]['sha']['V3']==r['sha']['V3'])
    same=sum(r['sha'][n]==prior[tag]['sha']['echo']for tag,r in points)
    out={'n':len(rows),'same_echo':same}
    for field,signs in zip(FIELDS,zip(*(compare(r,n)for _,r in points)),strict=True):
        def delta(r):
            a,b=[r['means'][m][field]for m in (n,'V3')]
            return (a/b-1)*100 if b else None
        ds={k:delta(r)for k,r in points}
        vs={k:v for k,v in ds.items()if v is not None}
        out[field]=dict(wins=signs.count(-1),ties=signs.count(0),losses=signs.count(1),
                        worst=max(vs,key=vs.get,default=None),percent=ds)
    keys=('scene_step','scene_colour','control_step','control_colour','paired_step','paired_colour','area','edges','halo')
    if n!='V3':
        out['new']={key:sum(r['regressions'][n]['new'][key]for _,r in points)for key in keys}
    for k in ('worst','worst_step','worst_chroma'):
        out[k]={}
        for item in ('pixel','patch','frame'):
            metric='mean'if item=='frame'else'delta'
            choices=[(tag,r['peaks'][n][k][item])for tag,r in points if r['peaks'][n][k][item]is not None]
            if choices:
                tag,p=max(choices,key=lambda q:q[1][metric])
                out[k][item]=dict(tag=tag,**p)
    return out


def collect(series):
    hashes={p:sha(D/p)for p in ('matrix26.py','test_matrix26.py')}
    def get(label):
        path='evidence/'+label+'.json'
        hashes[path]=sha(D/path)
        return read(label)
    results={}
    methods=SERIES[series]
    data=get(series+'_score')
    record=get(series+'_record')
    prior=get('scoreblind26')
    rb.verify(data,prior)
    require(data['record_sha256']==hashes['evidence/'+series+'_record.json'])
    require(rb.select(data['methods'])==record['methods'] and data['files']==record['files'])
    require(data['live']==['V3',*[n for ns in methods.values()for n in ns]])
    ref=get('fix26_old')['records']
    camera=get('fix26_camera')['records']
    require((len(ref),len(camera),len(prior['records']))==(8,12,16))
    def entry(n,u,v):
        return dict(orchard=aggregate(u,n,ref),camera=aggregate(v,n,camera),
                    fringe=aggregate(data['records'],n,prior['records']))
    results['V3']=entry('V3',ref,camera)
    results['echo']=entry('echo',ref,camera)
    for group,names in methods.items():
        stats=get(group+'stats')
        cost=get(group+'cost')
        old=get(group+'_old')['records']
        cam=get(group+'_camera')
        host=get(group+'_record')
        require(cam['record_sha256']==hashes['evidence/'+group+'_record.json']and rb.replay.select(cam['methods'])==host['methods'] and cam['files']==host['files'])
        require(cam['strength']==stats['strength']==data['strength']==3.)
        for n in names:
            for doc in (cam,data):
                row=doc['methods'][doc['names'].index(n)]
                match(row,stats['capture']['generated'])
                require(cost['records'][n]['source']==row['source_sha256'])
            for tag,r in old.items():require(stats['records'][tag]['sha'][n]==r['sha'][n])
            results[n]=entry(n,old,cam['records'])
    return dict(sources=hashes,results=results)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    for series in sys.argv[1:]:
        z=collect(series)
        save(D/'evidence'/(series+'_matrix.json'),z)
