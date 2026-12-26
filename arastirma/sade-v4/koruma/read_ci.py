"""Verify the measurements reported by the two Vulkan tests and group comparable cases."""
from pathlib import Path
import json,math,statistics,sys
here=Path(__file__).resolve().parent
K='fg bg pairs trail area control step fluct chroma detail near1 near2 age1 age2 age3 peak n control_n amplitude even odd staticDrift'.split()
D='fgChange bgChange imbalance tail lateStep tail_n intact'.split()
def rows(path,follow,network):
    lines=path.read_text().strip().splitlines()
    assert lines[0]=='KSTART '+network
    n=26 if follow else 12
    ids=['V3','raw']+(['full','center','blend'] if follow else ['risk','calm','both'])
    assert lines[-1]==f'KDONE {(n+4)*120} frames {n} scenes 4 protected V3 and four variants'
    out={i:{} for i in ids}; proof={}
    for ln in lines[1:-1]:
        v=ln.split()
        if v[0]=='KACTIVE':
            assert v[-1]=='observed' and v[1] in ids[1:]
            proof[v[1]]=list(map(int,v[2:-1]));continue
        assert v[0]=='KROW'
        k,h,m=int(v[1]),int(v[2]),v[3]
        d=dict(zip(K+(D if follow else []),map(float,v[4:]),strict=True))
        assert all(math.isfinite(z) and z>=0. for z in d.values())
        assert d['area']<=1 and d['n']>0 and (k>=4 or d['control_n']>0)
        if follow and k<4:assert d['tail_n']>0
        key=(network,k,h,int(d.get('intact',0)))
        assert key not in out[m]
        out[m][key]=d
    for m,r in out.items():
        assert len(r)==n and r.keys()==out['V3'].keys()
        if m=='V3':assert all(z['fg']==z['bg']==z['pairs']==0 for z in r.values())
        else:
            assert [sum(v[key] for v in r.values()) for key in ('fg','bg','pairs')]+[sum(v['pairs']>0 for v in r.values())]==proof[m]
    return out
def subset(r,mode):
    if mode=='original':return [k for k in r if k[1]<4 and k[2] in (30,60) and not k[3]]
    if mode=='effects':return [k for k in r if k[1]>=4]
    if mode=='intact':return [k for k in r if k[3]]
    if mode=='same_stress':return [k for k in r if k[1] in (1,2,3) and k[2] in (30,60) and not k[3]]
    if mode=='dark':return [k for k in r if k[1]==0]
    if mode=='extra_hz':return [k for k in r if k[1]<4 and k[2] in (45,90)]
    if mode=='moving':return [k for k in r if k[1]<4 and not k[3]]
    raise ValueError(mode)
def group(rows,mode):
    r=rows['V3'];keys=subset(r,mode)
    result={'count':len(keys),'mean':{},'max':{},'above_V3':{},'above_raw':{},'below_raw':{}}
    cols=K[3:16]+['staticDrift']+(D[:5] if 'tail' in next(iter(r.values())) else [])
    for m,d in rows.items():
        result['mean'][m]={key:statistics.mean(d[k][key] for k in keys) for key in cols}
        result['max'][m]={key:max(d[k][key] for k in keys) for key in cols}
        for st,base,sign in [('above_V3','V3',1),('above_raw','raw',1),('below_raw','raw',-1)]:
            result[st][m]={key:sum(sign*(d[k][key]-rows[base][k][key])>0 for k in keys) for key in cols}
    return result
def read(follow):
    out={}
    for name in ('base','alt'):
        path=here/'evidence'/((('follow-' if follow else '')+name)+'.txt')
        for k,v in rows(path,follow,name).items():out.setdefault(k,{}).update(v)
    return out
def main():
    results={}
    for follow in [False,True]:
        if follow and '--initial' in sys.argv:break
        r=read(follow)
        if follow:
            for m in ['V3','raw']:
                for k,z in first[m].items():assert all(r[m][k][c]==z[c] for c in K),(m,k)
            print('V3 and raw matched 48 rows across runs')
        else:first=r
        sets=['original','effects']+(['moving','extra_hz','dark','intact','same_stress'] if follow else [])
        out=results['follow' if follow else 'initial']={mode:group(r,mode) for mode in sets}
        for g,d in out.items():
            print(g,d['count'],'trail, fluct, area (%), control, peak in worst case')
            for m,s in d['mean'].items():
                print(m,*(round(v,5) for v in [s['trail'],s['fluct'],100*s['area'],s['control'],d['max'][m]['peak']]))
    (here/'evidence'/'summary.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
