"""Evaluate each ablation independently. Keep reversals separate from average trajectory error."""
import math,statistics as st,sys
from summary import D,E,read,write,sha
import freshgate as g

LABELS=('paths first last fade grow cross away tv back monotone turned flipped reborn late reborn2 '
        'away2 away3 away4 away5 away6').split()
AGE=['age'+str(i)for i in range(1,7)]
MASKS={
    'light18':lambda s,e:s in ('dark','mid','colour') and e in ('rise','fall','flash5'),
    'dark_rise':lambda s,e:s=='dark'and e=='rise',
    'walk':lambda s,e:s in ('dark','mid','colour') and e.startswith('walk'),
    'dark':lambda s,e:s=='dark' and e.startswith('walk'),
    'flat':lambda s,e:s=='flat',
    'tint':lambda s,e:s=='tint',
    'fall':lambda s,e:e=='fall',
    'rise':lambda s,e:e=='rise',
    'flash5':lambda s,e:e=='flash5',
    'flash6':lambda s,e:e=='flash6',
}
def trajectory(values):
    r=dict(zip(LABELS,values,strict=True))
    assert all(math.isfinite(v)and v>=0. for v in values)
    assert r['paths']==int(r['paths'])>0 and max(values[9:15])<=1.
    assert abs((r['first']-r['last'])-5.*(r['fade']-r['grow']))<1.e-10
    assert abs(r['tv']-r['fade']-r['grow']-2.*r['cross'])<1.e-10
    assert abs(r['away']-r['grow']-r['cross'])<1.e-10
    assert abs(sum(values[15:])-5.*r['away'])<1.e-10
    assert r['back']<=r['away']+1.e-10
    for k in ('flipped','late'):assert r['monotone']+r[k]<=1.+1.e-10
    assert r['reborn']<=r['turned']+r['flipped']+1.e-10
    return r

def check(doc):
    data=g.verify(doc)
    results={}
    for n,rows in data.items():
        allrows=results[n]={}
        for k,value in rows.items():
            age=value['AAGE']
            t=trajectory(value['RROW'])
            a=value['AROW']
            assert a['pixels']*3==t['paths']
            for key,v in [('first',age[0]),('last',age[-1])]:assert abs(t[key]-v)<1.e-10
            assert abs(a['first3']-st.mean(age[:3]))<1.e-10
            assert abs(a['last3']-st.mean(age[3:]))<1.e-10
            allrows[k]={**dict(zip(AGE,age,strict=True)),
                **{key:a[key] for key in ('first6','peak','chroma','temporal')},
                **{key:t[key] for key in ('away','back','reborn','late','flipped','turned','tv')}}
    summary={}
    for label,pick in MASKS.items():
        keys=[k for k in results['V3'] if pick(*k.split('/')[1:])]
        expected=dict(light18=18,dark_rise=2,walk=12,dark=4,flat=4,tint=4).get(label,6)
        assert len(keys)==expected
        batch=summary[label]={}
        for n,rows in results.items():
            block=batch[n]={}
            for field in next(iter(rows.values())):
                row=block[field]={'mean':st.mean(rows[k][field]for k in keys)}
                for ref in g.METHODS[:3]:
                    diffs=[(rows[k][field]-results[ref][k][field],k)for k in keys]
                    row[ref]=dict(worse=sum(x>1.e-10 for x,_ in diffs),better=sum(x< -1.e-10 for x,_ in diffs),
                                  worst=list(max(diffs)),best=list(min(diffs)))
    return dict(local_only=True,frames=doc['frames'],sha256={k:sha(D/k)for k in
        ('gateaudit.py','test_gateaudit.py','evidence/freshgate.json','../denge/reversal.inc')},groups=summary)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result=check(read('freshgate'))
    if '--write' in sys.argv:write('gateaudit',result)
    assert read('gateaudit')==result
    for key,methods in result['groups'].items():
        for n,r in methods.items():
            print(key,n,*[round(r[k]['mean'],6)for k in ('age1','age2','age3','first6','temporal','away','back','reborn')],
                r['first6']['V3']['worse'],r['first6']['elm']['worse'])
