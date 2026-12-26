"""Decode Vulkan logs. All repeated controls and both channel sums must agree exactly."""
import sys,runpy
from pathlib import Path
from functools import lru_cache
D=Path(__file__).resolve().parent
EV=D/'evidence'
previous=runpy.run_path(str(D.parent/'yuvarlak/records.py'))
before=previous['before']
old=previous['old']
controls=('V3',)
variants={'first':('guarded','channel','aligned','shoulder'),
          'second':('nodetail','editonly','inputonly','support'),
          'third':('bothwin','bonly','bstrong','bscale'),
          'fourth':('bwide','glide','bandpass','linked'),
          'fifth':('broad','taper','woven','slope'),
          'sixth':('relative','closer','gentle','gentlenear')}
nets=('base','alt')
walk,light,AGES=[previous[k] for k in ('walk','light','AGES')]
def paths(lines,partition,net,kind):
    """|u-v| = growth + decay + 2*min(|u|,|v|) if u and v have opposite signs."""
    raw={}
    for line in lines:
        tag,hz,m,*numbers=line.split()
        key=(net,int(hz),m)
        assert tag==kind+'PART' and key in partition and key not in raw
        raw[key]=list(map(int,numbers))
    assert len(raw)==20
    return raw
def enrich(raw,parts,net,kind):
    counts=paths([s for s in raw if s.startswith(kind+'PART ')],parts,net,kind)
    steps=[s for s in raw if s.startswith(kind+'PATH ')]
    seen=set()
    for line in steps:
        tag,hz,m,*v=line.split()
        key=(net,int(hz),m)
        assert tag==kind+'PATH' and key not in seen and len(v)==8 and key in counts
        seen.add(key)
        row=parts[key]
        weights=row['inner_n']+row['edge_n']
        for region,j in (('inner',0),('edge',4)):
            n,total,prior,current=counts[key][j:j+4]
            grow,fade,flip,cross=map(int,v[j:j+4])
            assert min(grow,fade,flip,cross)>=0 and grow+fade+flip==total
            assert grow-fade==current-prior and flip%2==0 and 2*cross<=flip<=510*cross and cross<=n
            assert total==row[region+'_sum'] and n==row[region+'_n']
            for field,number in zip(('growth','decay','flip','cross'),(grow,fade,flip,cross)):
                row[region+'_'+field]=number/weights
        for field in ('growth','decay','flip','cross'):
            row[field]=row['inner_'+field]+row['edge_'+field]
        assert abs(row['growth']+row['decay']+row['flip']-row['inner_part']-row['edge_part'])<1.e-12
    assert len(seen)==len(parts)==20
@lru_cache(None)
def earlier(net):
    a=previous['read']('fifth',net)
    raw=(previous['EV']/('fifth-'+net+'.txt')).read_text().splitlines()
    h,p=previous['parse_hue'](raw[610:],net,controls+previous['variants']['fifth'])
    k=previous['partition']([x for x in raw if x.startswith('KPART ')],a[2],controls+previous['variants']['fifth'],net)
    return a,h,k,p
def decode(phase,net,folder=EV):
    assert net in nets and phase in variants
    raw=(Path(folder)/(phase+'-'+net+'.txt')).read_text().splitlines()
    assert len(raw)==691 and all(line.strip() for line in raw)
    normalized=[s for s in raw if not s.startswith(('JPATH ','KPATH '))]
    assert len(normalized)==651
    methods=controls+variants[phase]
    hue,p=previous['parse_hue'](normalized[610:],net,methods)
    lines=[s for s in normalized[:610] if not s.startswith('KPART ')]
    assert len(lines)==590
    parts=[s for s in normalized[:610] if s.startswith('KPART ')]
    a=(*before['_core'](lines[:255],methods,net),before['_after'](lines[255:],methods,net))
    k=previous['partition'](parts,a[2],methods,net)
    b,ref,rk,rp=earlier(net)
    for m in (('V3','guarded') if phase=='first' else controls):
        for measured,anchor in zip((*a,hue),(*b,ref),strict=True):
            assert measured[m]==anchor[m],(phase,net,m,'prior control mismatch')
        for region,control in ((k,rk),(p,rp)):
            for hz in (30,45,60,90):assert region[net,hz,m]==control[net,hz,m]
    assert previous['activity'](lines)==previous['activity']((before['EV']/('center-'+net+'.txt')).read_text().splitlines())
    enrich(raw,k,net,'K')
    enrich(raw,p,net,'J')
    return a,hue,k,p
def read(phase,net,folder=EV):
    return decode(phase,net,folder)[0]
@lru_cache(None)
def parsed(phase,net):
    return decode(phase,net)
def gather(phases):
    phases=tuple(phases or variants)
    assert phases and len(set(phases))==len(phases)
    rows=[{}for _ in range(5)]
    parts=({}, {})
    for phase in phases:
        for net in nets:
            a,b,k,p=parsed(phase,net)
            for group,data in zip(rows,(*a,b),strict=True):
                for name,src in data.items():
                    dst=group.setdefault(name,{})
                    for key,v in src.items():
                        if key in dst:assert name=='V3' and dst[key]==v
                        dst[key]=v
            for group,data in zip(parts,(k,p)):
                for key,v in data.items():
                    if key in group:assert key[-1]=='V3' and group[key]==v
                    group[key]=v
    n=1+4*len(phases)
    for group,size in zip(rows,(14,16,52,44,8),strict=True):
        assert len(group)==n and all(len(s)==size for s in group.values())
    assert all(len(g)==8*n for g in parts)
    return rows,parts
def combine(phases=None):return tuple(gather(phases)[0][:4])
def breakdown(phases=None):return gather(phases)[1][0]
def hue(phases=None):
    rows,parts=gather(phases)
    return rows[4],parts[1]
if __name__=='__main__':
    rows,parts=gather(sys.argv[1:])
    print('Unique per scene',*[sum(map(len,s.values())) for s in rows])
    print('Exact partitions',*[len(p)for p in parts])
