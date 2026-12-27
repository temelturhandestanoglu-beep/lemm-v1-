"""Score paired RGB8 and controlled interventions on an untouched copy of the Phaseveil evaluator."""
from pathlib import Path
import sys
import numpy as np
import blind26 as b
import blind26run as h
import phaseveilscore as s
import audit26 as dev
from twocapture26 import PIN
from summary import D,read,sha
require=h.require
PRE='c47bae0aaccc947e5bdf5143852a11d07006be0450f0a5aa3c2d3bcdbabf03c3'


def sources():
    return {**s.sources(),**h.sources(),**dev.pinned(('twocapture26.py','scoreblind26.py','test_scoreblind26.py',
            'audit26.py','ECHO26-PLAN.md','evidence/blind26_method.json','evidence/local26stats.json'))}


def match(one,two,kind):
    require((one,two) in h.TWINS[kind],'intervention')
    x,y=b.coordinates(one),b.coordinates(two)
    dx,dy=(b.SHIFT if kind=='translation' else (0,0))
    require(np.array_equal(y-x,np.broadcast_to([dx,dy,0],x.shape)),'physical address')
    f,g=b.groups(one),b.groups(two)
    require(list(f)==list(g) and all(np.array_equal(g[k],v)for k,v in f.items()),'cohort drift')
    return x


def summarize(x):
    def sums(z):return z.sum((1,2),dtype=np.int64).tolist()
    return dict(mae_units=sums(abs(x)),squared=sums(x*x),moving=sums(np.diff(x,axis=0)**2),
                changed=(x!=0).any(-1).sum(1).tolist(),peak=int(abs(x).max()),
                opponent_peak=int(abs(x[...,::2]-x[...,1,None]).max()))


def effect(a,z):
    require(a.shape==z.shape and a.dtype==z.dtype==np.uint8 and a.shape[:2]==(2,6),'paired RGB')
    event,bare=np.subtract(z,a,dtype=np.int32)
    return dict(event=summarize(event),bare=summarize(bare),residual=summarize(event-bare))


def twin_rows(data,labels):
    out={}
    for kind,pairs in h.TWINS.items():
        table=out[kind]=[]
        for one,two in pairs:
            coords=match(one,two,kind)
            subset=b.groups(one)['group_change']
            row=dict(left=one,right=two,n=len(coords),switched=int(subset.sum()),scores={})
            for name,x,y in zip(labels,data[one],data[two],strict=True):
                delta=effect(x,y)
                if kind=='translation':
                    delta['crossed']=summarize(np.subtract(y[0][:,subset],x[0][:,subset],dtype=np.int32))
                    delta['internal']=summarize(np.subtract(y[0][:,~subset],x[0][:,~subset],dtype=np.int32))
                    require(np.array_equal(np.add(delta['crossed']['mae_units'],delta['internal']['mae_units']),
                                        delta['event']['mae_units']),'split')
                row['scores'][name]=delta
            table.append(row)
    return out


def capture_score(path):
    build=b.bind(s.collect,P=b,R=h,sources=sources,alignment=b.bind(s.alignment,P=b))
    rec=build(path,PRE,sha(path/'record.json'))
    for net in h.NETS:
        data=dict(b.blocks(path/(net+'.bin'),rec['names']))
        for key,z in data.items():
            r=rec['records'][net+'/'+key]
            check=r['small_steps']={}
            for name,pair in zip(rec['names'],z,strict=True):
                a=dev.new(z[0],pair)
                for k in ('step','colour'):
                    require(a[k]==r['jumps'][name]['scene'][k]['new'],'unstable count')
                check[name]={k:v for k,v in a.items() if k.endswith('_any')}
        rec.setdefault('twins',{})[net]=twin_rows(data,rec['names'])
    require(h.verify_capture(path,PRE)==rec['record_sha256'],'changed raw')
    return rec


def verify(d):
    require(d['sources']==sources()and d['strength']==3. and d['frames']==2688,'provenance')
    require(d['manifest_sha256']==PIN==sha(D/'evidence/blind26_method.json'),'method pin')
    require(d['prepared_sha256']==PRE and d['methods']==read('blind26_method'),'method drift')
    require(d['names']==['V3','aspen','plum','variance','bridge','witness','echo'],'method order')
    echo=d['methods'][-1]
    files=read('local26stats')['capture']['generated']
    require(echo['source_sha256']==files['echo/v.comp']and
            all(v==files['echo/'+k]for k,v in echo['spv_sha256'].items()),'wrong shader')
    require(tuple(d['records'])==tuple(net+'/'+c for net in h.NETS for c in b.CASES),'condition order')
    for tag,r in d['records'].items():
        net,case=tag.split('/',1)
        require(r['sha']==d['files'][net]['cases'][case] and r['n']==8486,'input')
        for name in d['names']:
            require(r['means'][name]==s.means(r['scores'][name]['all'],r['n']),'metrics')
            for k in ('step','colour'):
                require(all(x>=y for x,y in zip(r['small_steps'][name][k+'_any'],
                            r['jumps'][name]['scene'][k]['new'],strict=True)),'step checks')
    for net in h.NETS:
        for kind,series in h.TWINS.items():
            for row,(one,two) in zip(d['twins'][net][kind],series,strict=True):
                require((row['left'],row['right'],row['n'],row['switched'])==(one,two,8486,5120),'twin identity')
                for name in d['names']:
                    for k,m in row['scores'][name].items():
                        require((0<=m['peak']<=(510 if k=='residual'else 255))and
                                len(m['mae_units'])==6 and len(m['moving'])==5,'range')
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    dest=D/'evidence/scoreblind26.json'
    if len(sys.argv)==2:
        record=capture_score(Path(sys.argv[1]).resolve())
        verify(record)
        dev.save(dest,record)
    elif len(sys.argv)!=1:raise SystemExit('capture folder required')
    verify(read('scoreblind26'))
