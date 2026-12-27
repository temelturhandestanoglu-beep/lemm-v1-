"""Verify the local inclined-object challenge and keep every paired regression."""
from diagonal import D,NAMES,MEASURES,FIELDS,sha
from summary import read
from statistics import fmean

def check():
    d=read('diagonal')
    assert d['frames']==1536 and list(d['samples'])==['base','alt']
    for path,digest in d['sources'].items():assert sha(D/path)==digest
    for name in NAMES:
        phase={'track':'grad','settle':'recovery'}.get(name,'opening')
        assert d['shaders'][name]==read('cost-'+phase)[name.lower()]['source']
    assert len(set(tuple(d['programs'][m])for m in NAMES))==len(NAMES)
    assert d['programs']['base']!=d['programs']['alt']
    cases={}
    for net,data in d['samples'].items():
        assert set(data)==set('0123')
        for kind,rows in data.items():
            assert list(rows)==NAMES
            case=cases[net+'/'+kind]={}
            for name,r in rows.items():
                score=case[name]={}
                for k in MEASURES:
                    stat=r[k]
                    assert list(stat)==FIELDS and all(type(v)==int for v in stat.values())
                    n=stat['count']
                    assert n==rows['V3'][k]['count'] and n>0
                    if k!='v3_stable':assert n==d['samples']['base']['0']['V3'][k]['count']
                    assert 0<=stat['over2']<=n and 0<=stat['peak']<=stat['sum']<=n*stat['peak']
                    assert stat['peak']<=510 and 1<=stat['frame']<=11
                    assert 5<=stat['x']<379 and 5<=stat['y']<211
                    score[k]=stat['sum']/n
                    score[k+'_peak']=stat['peak']
                    score[k+'_over2']=stat['over2']
                assert r['v3_stable']['over2']<=r['new']<=r['v3_stable']['count']
                score['new']=r['new']
                if name=='V3':assert r['new']==r['v3_stable']['sum']==0
                keys=MEASURES[:3]
                score['trail']=sum(r[k]['sum']for k in keys)/sum(r[k]['count']for k in keys)
    output={}
    for name in NAMES:
        row=output[name]={}
        for k in cases['base/0'][name]:
            nums=[r[name][k]for r in cases.values()]
            losses=[label for label,r in cases.items()if r[name][k]>r['V3'][k]]
            val=max(nums) if k.endswith('_peak') else sum(nums) if k=='new' or k.endswith('_over2') else fmean(nums)
            row[k]=dict(value=val,losses=losses)
    return output

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for name,row in check().items():
        print(name,*[k+'=%.5g/%d'%(row[k]['value'],len(row[k]['losses']))for k in
                     ('trail','first','fluctuation','uncovered','stopped','new','v3_stable_peak')])
