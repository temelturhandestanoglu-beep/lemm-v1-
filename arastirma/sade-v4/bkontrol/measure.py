"""Validate marker lines, matched masks and exact replicates before computing any pooled numbers."""
from pathlib import Path
import math,statistics as st,json,sys
d=Path(__file__).resolve().parent
ev=d/'evidence'
sys.path.insert(0,str(d.parent/'koruma'))
import read_ci, read_pan
first=['V3','raw','blend','spatial','balanced']
second=['V3','raw','anchor','ac','hybrid']
masks=['strip','patch','inside','edge','spill','outside','hard']
ic='samples changed mae rmse peak over2 delta clean_dt faulty_dt clean_delta'.split()
def parse(phase,net):
    data=(ev/f'{phase}-{net}.txt').read_text().splitlines()
    one=phase=='first'
    assert data[0]==('ISTART ' if one else 'MSTART ')+net and len(data)==(79 if one else 255),(data[0],len(data))
    ids=first if one else second
    assert data[1:3]==['ILOCK 1 4 0','ILOCK 2 4 0'] and data[78]=='IDONE 240 frames'
    r={m:{} for m in ids}
    active={}
    for ln in data[3:78]:
        tag,m,g,*val=ln.split()
        if tag=='IACTIVE':
            active[m]=list(map(int,[g,*val]))
            assert active[m][-3:]==[5,0,0] and active[m][1]>0
            assert (m=='V3')==(active[m][0]==0)
        if tag=='IROW':
            assert g not in r[m]
            row=r[m][g]=dict(zip(ic,map(float,val),strict=True))
            assert row['samples']>0 and row['changed']<=row['samples']
            assert row['over2']*3<=row['samples']
            row['area']=300*row['over2']/row['samples']
        if tag=='ICOLOR':
            assert len(val)==1
            r[m][g]['chroma']=float(val[0])
    assert len(active)==5
    for m in ids:
        assert list(r[m])==masks
        for g,z in r[m].items():
            assert z['samples']==r['V3'][g]['samples'] and 'chroma' in z
            assert all(math.isfinite(f) and f>=0 for f in z.values())
    if one:return r,None,None
    assert data[119]=='PDONE 1056 frames' and data[-1]=='KDONE 3600 frames 26 scenes 4 protected V3 and four variants'
    pan={m:{} for m in ids}
    for line in data[79:119]:
        tag,h,m,*xs=line.split()
        key=(net,float(h))
        assert tag=='PROW' and key[1] in read_pan.speeds and key not in pan[m]
        z=dict(zip(read_pan.cols,map(float,xs),strict=True))
        assert all(math.isfinite(v) and v>=0 for v in z.values()) and z['count']<=z['n']
        assert (m=='V3')==(z['fg']==z['bg']==0)
        if not z['n']:
            assert key[1]<.25
            z['opened']=None
        z['area']=100*z['count']/z['n'] if z['n'] else None
        pan[m][key]=z
    wall={m:{} for m in ids}; proof={}
    for line in data[120:-1]:
        tag,*v=line.split()
        if tag=='KACTIVE':
            assert v[-1]=='observed'
            proof[v[0]]=list(map(int,v[1:5]));continue
        assert tag=='KROW'
        m=v[2]
        z=dict(zip(read_ci.K+read_ci.D,map(float,v[3:]),strict=True))
        k=(net,int(v[0]),int(v[1]),int(z['intact']))
        assert k not in wall[m] and z['area']<=1 and z['n']>0 and (k[1]>=4 or z['control_n']>0 and z['tail_n']>0)
        assert all(math.isfinite(val) and val>=0 for val in z.values())
        wall[m][k]=z
    for m in ids:
        assert len(pan[m])==8 and len(wall[m])==26
        assert pan[m].keys()==pan['V3'].keys() and wall[m].keys()==wall['V3'].keys()
        if m!='V3':
            rec=wall[m].values()
            assert proof[m]==[sum(v[x] for v in rec) for x in ['fg','bg','pairs']]+[sum(v['pairs']>0 for v in rec)]
    return r,pan,wall
def report():
    tests={};pan={m:{} for m in second};wall={m:{} for m in second}
    for net in ('base','alt'):
        i,_,_=parse('first',net)
        j,p,w=parse('mix',net)
        for m in ['V3','raw']:assert i[m]==j[m],(net,m)
        tests[net]={**i,**j}
        for m in second:
            pan[m].update(p[m]);wall[m].update(w[m])
    # Confirm control rows also match the prior experiment.
    oldp=read_pan.read()
    oldw=read_ci.read(True)
    for m in ('V3','raw'):
        for new,old in ((pan,oldp),(wall,oldw)):
            assert new[m]==old[m],m
    print('replicated',2*(2*7+16+52),'control rows')
    ids=first+second[2:]
    inj={g:{m:{k:st.mean(tests[t][m][g][k] for t in tests) for k in tests['base'][m][g]} for m in ids} for g in masks}
    read_pan.ids=second
    pp={s:read_pan.summary(pan,s) for s in ['fractional','integer','all']}
    ww={s:read_ci.group(wall,s) for s in ['moving','intact','dark','effects','same_stress','original','extra_hz']}
    result=dict(injection=inj,pan=pp,wall=ww)
    (ev/'scores.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for g in ['inside','edge','spill','outside']:
        print(g,[(m,round(z['rmse'],4)) for m,z in inj[g].items()])
    for k in ['temporal','stop','opened','band','control']:
        print(k,[(m,round(pp['fractional'][k][m]['mean'],4),pp['fractional'][k][m]['above_v3']) for m in second])
    for g in ['moving','intact','effects']:
        print(g,[(m,round(z['trail'],4),round(z['fluct'],4)) for m,z in ww[g]['mean'].items()])
    return result
if __name__=='__main__':report()
