"""Select one PRISM37 entrant using completed 52+12 replays only."""
from pathlib import Path
import sys
import select34 as previous
import harborread29 as metric
from matrix26 import SHADERS,match
from audit26 import save
from summary import D,sha,read

ARMS={'mast35':('mast','davit','cleat'),'spar36':('spar','yard','jib'),
      'ballast37':('ballast','fender','mooring')}
ORDER=sum(ARMS.values(),())[1:]
PINS={'SELECT37.md':'918d0898d0e1aac857aa5d5d4129488cffd839ff3509de28c993ae7711c80353',
      'PRISM37-PLAN.md':'238a99a92284780d46d31758fb18064a83ab5f114d99dc1045ed42e5fb9c3a77'}

def check(c,label):
    if not c:raise ValueError(label)

def key(v):
    check(len(v)==4 and all(type(x)is int and x>=0 for x in v),'score key')
    return list(v)

def combine(a,b):
    key(a);key(b)
    check(a[0]<=52 and b[0]<=12,'condition bounds')
    return [a[0]+b[0],a[1]+b[1],a[2]+b[2],max(a[3],b[3])]

def rank(values):
    check(tuple(values)==ORDER,'ordered complete pool')
    return min(ORDER,key=lambda n:key(values[n]))

def drift(doc,review,m):
    records=doc['records']
    check(review['traces_verified'] and review['purpose']==doc['purpose']=='development' and
          len(records)==12 and tuple(records)==tuple(review['records']),'12 cases')
    summary=review['overall']
    check(sum(r['n']for r in records.values())==summary['n']==196824,'Drift coverage')
    table=summary['methods'][m]
    events=glow=peak=0
    lost=[]
    sums=dict.fromkeys(metric.METRICS,0)
    for tag,r in records.items():
        row=review['records'][tag]
        z=metric.measure(r,m)
        base=metric.measure(r,'V3')
        check(row['n']==r['n'] and all(row['values'][m][k]==v for k,v in z.items()),'row '+tag)
        high=[k for k,a in z['means'].items() if a>base['means'][k]]
        check(high==row['values'][m]['higher'],'loss dimensions')
        if high:lost.append(tag)
        for k,v in z['sums'].items():sums[k]+=v
        events+=z['new']['scene_colour']
        glow+=z['new']['halo']
        hit=r['peaks'][m]['worst_step']['pixel']
        check(hit['scores'][m]==hit['delta']==row['worst'][m]['worst_step']['pixel']['delta'],'peak')
        peak=max(peak,hit['delta'])
    check(table['sums']==sums and table['means']==metric.means(sums,summary['n']),'means')
    check(table['loss_cases']==lost and table['losses']==len(lost),'loss count')
    check(table['new']==dict(scene_colour=events,halo=glow),'event count')
    check(summary['worst'][m]['worst_step']['pixel']['delta']==peak,'Drift peak')
    return [len(lost),events,glow,peak]

def family(root,fam,get,pin):
    names=ARMS[fam]
    suffix=fam[-2:]+'a'
    trial=get(fam+'_review')
    part=get(fam+'_44')
    stats=get(fam+'stats')
    cost=get(fam+'cost')
    dr='drift'+suffix
    review=get(dr+'_review')
    for refs in (trial['sources'],part['sources'],review['source']):
        for path,h in refs.items():check(pin(path)==h,path)
    check(trial['original44']==part['original44'] and tuple(part['groups'])==previous.base.GROUPS[:4]
          and all(g==trial['groups'][k] for k,g in part['groups'].items()),'44 in 52')
    check(stats['strength']==3. and stats['frames']==768 and len(stats['differences'])==8,'guard')
    for z in stats['differences'].values():
        check(tuple(z)==names and all(v['outside']==v['bare']==0 for v in z.values()),'guard mask')
    manifest=get(dr+'_methods')
    for k in ('record','score','methods'):
        check(pin('evidence/'+dr+'_'+k+'.json')==review['sha256'][k],'Drift '+k)
    ids=stats['capture']['generated']
    methods={m['name']:m for m in manifest[-3:]}
    check(tuple(methods)==names,'method order')
    for n,r in methods.items():
        match(r,ids)
        check(cost['records'][n]['source']==r['source_sha256'],'cost source')
        path=root/fam/n
        check(r['directory']==str(path) and r['source']==str(path/'v.comp'),'location')
        for k in ('v.comp',*SHADERS):
            check(sha(path/k)==ids[n+'/'+k],n+'/'+k)
    common={}
    old=get(fam+'_old')
    for k,r in old['records'].items():
        check(all(stats['records'][k]['sha'][n]==r['sha'][n] for n in ('V3',*names)),'initial trace')
        common['orchard/'+k]=(r['n'],r['sha']['V3'])
    for tag in (fam,'rb'+suffix,'fener'+suffix,'harbor'+suffix,dr):
        rec=get(tag+'_record')
        s=get(tag+('_camera' if tag==fam else '_score'))
        check(s['record_sha256']==pin('evidence/'+tag+'_record.json') and s['files']==rec['files'],
              tag+' record')
        check(s['strength']==3. and s['live']==['V3',*names] and
              [x for x in s['methods'] if x['name'] in s['live']]==rec['methods'],'live methods')
        check(rec['methods'][1:]==list(methods.values()) and rec['methods'][0]==manifest[0],'program identity')
        label='plates' if tag==fam else tag[:-3]
        for k,r in s['records'].items():common[label+'/'+k]=(r['n'],r['sha']['V3'])
    check(s['methods']==manifest and review['live']==s['live'] and len(common)==64,'inventory')
    return methods,common,{n:(previous.assess(trial,n),drift(s,review,n)) for n in names}

def selection(root):
    files={}
    def pin(path):
        if path not in files:files[path]=sha(D/path)
        return files[path]
    def get(k):
        pin('evidence/'+k+'.json')
        return read(k)
    for p,h in PINS.items():check(pin(p)==h,'selection plan')
    for p in ('select37.py','test_select37.py','select34.py','harborread29.py','review31.py','matrix26.py'):
        pin(p)
    controls=None
    rows={}
    raw={}
    for f in ARMS:
        methods,common,pair=family(root,f,get,pin)
        if controls is None:controls=common
        check(common==controls,'V3 output and sample identity')
        rows.update(methods)
        raw.update(pair)
    ranking={n:combine(*pair)for n,pair in raw.items() if n!='mast'}
    chosen=rank(ranking)
    p=rows[chosen]
    desc=dict(family=next(f for f,ns in ARMS.items() if chosen in ns),
              source_sha256=p['source_sha256'],spv_sha256=p['spv_sha256'])
    return dict(scope='PRISM37 selection only',strength=3.,sources=files,selected=chosen,
                selected_program=desc,selected_row=p,ranking=ranking,order=list(ORDER),
                parts={n:dict(open52=a,drift12=b)for n,(a,b)in raw.items()},methods=rows)

if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:raise SystemExit('verified work directory required')
    doc=selection(Path(sys.argv[1]).resolve())
    print(doc['ranking'],doc['selected'])
    save(D/'evidence/selection37.json',doc)
