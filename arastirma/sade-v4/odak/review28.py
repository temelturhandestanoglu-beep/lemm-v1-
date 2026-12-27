"""Compare the same four cohorts at identical addresses. One hash-pinned pair per candidate."""
from pathlib import Path
import sys
import numpy as np
from summary import D,read,sha
from wirejump27 import events
from assess27 import addresses as pair
from audit26 import save
from rivetmatrix27 import better
import phaseveilscore as s
import matrix26 as m
import rerunlantern27 as light
import wallreader as wr
import shuttle28
from matrix26 import require

CANDIDATES=shuttle28.NAMES[1:]
PEERS=('filament','rivet','tenon')
COUNTS={'orchard':8,'plates':12,'fringe':16,'light':8}
RUNS={
 'filament':(('crest26','crest26_old'),('cam26e/run','crest26_camera'),
             ('rb26d/run','rb26d_score'),('lantern27a/run','lantern27_score')),
 'tenon':(('rivet27','rivet27_old'),('cam27a/run','rivet27_camera'),
          ('rb27a/run','rb27a_score'),('fener27b/run','fener27b_score')),
 'trial':(('shuttle28','shuttle28_old'),('cam28a/run','shuttle28_camera'),
          ('rb28a/run','rb28a_score'),('fener28a/run','fener28a_score'))}


def checked(n,a,rec,v3):
    require(a.shape==(2,6,rec['n'],3) and s.digest(a)==rec['sha'][n])
    require(s.means(s.totals(s.fields(a)),a.shape[2])==rec['means'][n])
    count=int(events(v3,a).sum())
    require(count==rec['regressions'][n]['new']['scene_colour'])
    return count


def rank(n,groups):
    losses=sum(any(i>0 for i in m.compare(row,n))for g in groups for row in g['tests'].values())
    return [losses,*[sum(g['result']['new'][key]for g in groups)for key in ('scene_colour','halo')],
            max(g['result']['worst_step']['pixel']['delta']for g in groups)]


def decode(root,folder,group,net,doc,info):
    path=root/folder/(net+'.bin')
    require(sha(path)==info['files'][net]['trace'])
    if group=='orchard':
        names=wr.ARMS['surface_orchard'] if 'surface' in folder else ['plum',*tuple(next(iter(doc['records'].values()))['sha'])[-3:]]
        it=wr.blocks(path.read_bytes(),len(names))
    else:
        names=doc.get('live',doc['names'])
        reader={'plates':s.P,'fringe':m.rb.B,'light':light.B}[group]
        it=reader.blocks(path,names)
    for case,data in it:
        yield net+'/'+case,dict(zip(names,data,strict=True))


def report(root):
    pins={k:sha(D/k)for k in ('SELECT28.md','review28.py','test_review28.py','matrix26.py','assess27.py',
                               'shuttle28.py','wirejump27.py','phaseveilscore.py','rivetmatrix27.py')}
    def get(label):
        rel='evidence/'+label+'.json'
        pins[rel]=sha(D/rel)
        return read(label)
    src=get('surface_orchard')
    cost=get('shuttle28cost')
    source={k:get(rows[0][0]+'stats')['capture']for k,rows in RUNS.items()}
    for n in CANDIDATES:require(cost['records'][n]['source']==source['trial']['generated'][n+'/v.comp'])
    output={}
    ranking={n:[] for n in CANDIDATES}
    for idx,(group,size) in enumerate(COUNTS.items()):
        runs={k:v[idx]for k,v in RUNS.items()}
        docs={k:get(row[1]) for k,row in runs.items()}
        if idx:
            rec=get(('','shuttle28','rb28a','fener28a')[idx]+'_record')
            trial=docs['trial']
            require(trial['record_sha256']==pins['evidence/'+('','shuttle28','rb28a','fener28a')[idx]+'_record.json'])
            require(trial['files']==rec['files'] and trial['strength']==3. and trial['live']==['V3',*CANDIDATES])
            require([i for i in trial['methods'] if i['name']in trial['live']]==rec['methods'])
            for key,doc in docs.items():
                for n in (('filament',)if key=='filament'else ('rivet','tenon')if key=='tenon'else CANDIDATES):
                    m.match(doc['methods'][doc['names'].index(n)],source[key]['generated'])
            if group=='fringe':m.rb.verify(trial,get('scoreblind26'))
            if group=='light':light.verify(trial,docs['filament'])
        base=get(('fix26_old','fix26_camera','scoreblind26','lantern27_score')[idx])['records']
        require(len(base)==size and all(doc['records'].keys()==base.keys()for doc in docs.values()))
        tests={}
        aggregates={}
        for n in ('V3',*PEERS,*CANDIDATES):
            key='filament'if n=='filament'else 'tenon'if n in PEERS else 'trial'
            rows=docs[key]['records']
            aggregates[n]=m.aggregate(rows,n,base)
            if n in CANDIDATES:ranking[n].append(dict(result=aggregates[n],tests=rows))
        for net in wr.NETS:
            streams=[decode(root,path,group,net,docs[k],source[k] if not idx else docs[k])for k,(path,_) in runs.items()]
            if not idx:streams.append(decode(root,'orchardsurface/tmpil6ayty9',group,net,src,src['capture']))
            for entries in zip(*streams,strict=True):
                tag=entries[0][0]
                require(all(e[0]==tag for e in entries)and tag not in tests)
                v3=entries[-1][1]['V3']
                item=tests[tag]={'n':v3.shape[2],'values':{},'changes':{}}
                pixels={}
                for (k,doc),(_,data) in zip(docs.items(),entries[:3],strict=True):
                    row=doc['records'][tag]
                    require(s.digest(v3)==row['sha']['V3'] and (not idx or np.array_equal(v3,data['V3'])))
                    for n in (('filament',) if k=='filament'else ('rivet','tenon') if k=='tenon'else ('V3',*CANDIDATES)):
                        a=pixels[n]=v3 if n=='V3'else data[n]
                        count=checked(n,a,row,v3)
                        item['values'][n]=dict(steps=count,halo=row['regressions'][n]['new']['halo'],
                            means=row['means'][n],maxima=row['peaks'][n]['worst_step'])
                for n in CANDIDATES:
                    row=item['changes'][n]={}
                    for other in PEERS:
                        z=row[other]=pair(v3,pixels[other],pixels[n])
                        for label,method in (('added',n),('gone',other)):
                            require(sum(z[label])+sum(z['both'])==item['values'][method]['steps'])
                        z['relative']=better(item['values'][n]['means'],item['values'][other]['means'])
        require(tests.keys()==base.keys())
        output[group]=dict(records=tests,results=aggregates)
        print(group,size,[aggregates[n]['new']['scene_colour'] for n in (*PEERS,*CANDIDATES)],flush=True)
    table={n:rank(n,ranking[n])for n in CANDIDATES}
    first=min(table,key=table.get)
    return dict(sources=pins,groups=output,ranking=table,selected=first,source=source['trial']['generated'][first+'/v.comp'],
                shaders={k:source['trial']['generated'][first+'/'+k] for k in m.SHADERS})


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    save(D/'evidence/review28.json',report(Path(sys.argv[1])))
