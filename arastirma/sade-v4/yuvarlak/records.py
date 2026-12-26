"""Read the new markers with the unchanged evaluator. All V3 control rows must match."""
from pathlib import Path
import runpy,sys
D=Path(__file__).resolve().parent
EV=D/'evidence'
before=runpy.run_path(str(D.parent/'denge/score.py'))
old=before['old']
controls=('V3',)
variants={'first':('round','low25','low37','low62'),
          'second':('round','spread','fade','bound'),
          'third':('limited','ratio','tracking','layer'),
          'fourth':('comp','bridge','nearby','window'),
          'fifth':('layer','bridge','guarded','signedfix')}
nets=('base','alt')
walk,light=before['walk'],before['light']
def activity(lines):
    return sorted(line for line in lines if line.split()[0] in ('IACTIVE','KACTIVE','PROW','AAGE') and set(line.split())&set(controls))
def partition(lines,wall,methods,net):
    assert len(lines)==20
    out={}
    for line in lines:
        marker,hz,m,*v=line.split()
        hz=int(hz)
        assert marker=='KPART' and m in methods and hz in (30,45,60,90) and len(v)==8
        assert (net,hz,m) not in out
        n,x,p,q,l,y,r,t=map(int,v)
        assert min(n,l)>0 and min(x,p,q,y,r,t)>=0
        assert abs(p-q)<=x<=p+q and abs(r-t)<=y<=r+t
        a=wall[m][net,0,hz,0]
        assert abs((x+y)/(n+l)-a['fluct'])<1.e-10
        out[net,hz,m]=dict(inner_n=n,edge_n=l,inner_sum=x,edge_sum=y,
            inner=x/n,edge=y/l,edge_prev=r/l,edge_now=t/l,interior_prev=p/n,interior_now=q/n,
            edge_weight=l/(n+l),edge_share=y/(x+y) if x+y else 0.,inner_part=x/(n+l),edge_part=y/(n+l))
    for hz in (30,45,60,90):
        for col in ('inner_n','edge_n'):assert len({out[net,hz,m][col]for m in methods})==1
    return out
def breakdown(phases=None):
    table={}
    for phase in phases or variants:
        for net in nets:
            lines=(EV/(phase+'-'+net+'.txt')).read_text().splitlines()
            part=partition([x for x in lines if x.startswith('KPART ')],read(phase,net)[2],controls+variants[phase],net)
            for k,v in part.items():
                if k in table:assert k[2] in ('V3','round','layer','bridge') and v==table[k]
                table[k]=v
    return table
def read(phase,net,folder=EV):
    assert phase in variants and net in nets
    file=Path(folder)/(phase+'-'+net+'.txt')
    lines=file.read_text().splitlines()
    assert len(lines)==(610 if phase=='first' else 651) and all(x.strip() for x in lines)
    if phase!='first':parse_hue(lines[610:],net,controls+variants[phase])
    lines=lines[:610]
    parts=[x for x in lines if x.startswith('KPART ')]
    lines=[x for x in lines if not x.startswith('KPART ')]
    assert len(lines)==590 and all(x.strip() for x in lines),file
    methods=controls+variants[phase]
    groups=(*before['_core'](lines[:255],methods,net),before['_after'](lines[255:],methods,net))
    partition(parts,groups[2],methods,net)
    if phase in ('first','second'):
        prev=runpy.run_path(str(D.parent/'ayrim/records.py'))['read']('fourth',net)
        for gold,obs in zip(prev,groups,strict=True):
            assert gold['round']==obs['round'],(net,'Round changed')
    prior=before['read']('center',net)
    for a,b in zip(groups,prior,strict=True):
        for m in controls:assert a[m]==b[m],(phase,net,m,'record differs from previous run')
    assert activity(lines)==activity((before['EV']/('center-'+net+'.txt')).read_text().splitlines())
    return groups
def combine(phases=tuple(variants)):
    if isinstance(phases,str):phases=(phases,)
    assert phases and len(set(phases))==len(phases)
    out=({},{},{},{})
    dup=0
    for phase in phases:
        for network in nets:
            for group,data in zip(out,read(phase,network),strict=True):
                for m,src in data.items():
                    dest=group.setdefault(m,{})
                    for k,row in src.items():
                        if k in dest:
                            assert m in ('V3','round','layer','bridge') and row==dest[k]
                            dup+=1
                        else:dest[k]=row
    count=len(set(m for phase in phases for m in variants[phase]))+1
    assert dup==(5*len(phases)-count)*126
    for r,n in zip(out,[14,16,52,44],strict=True):
        assert len(r)==count
        assert all(len(t)==n for t in r.values())
    return out
AGES=before['AGES']
def parse_hue(lines,net,methods):
    import math
    assert len(lines)==41 and lines[-1]=='JDONE 480 frames 4 scenes 0 protected V3 and four variants'
    rows={m:{} for m in methods}
    parts=[]
    for line in lines[:-1]:
        if line.startswith('JPART '):
            parts.append('K'+line[1:])
            continue
        tag,kind,hz,m,*rest=line.split()
        assert tag=='JROW' and kind=='0' and int(hz) in (30,45,60,90)
        key=(net,0,int(hz),0)
        val=dict(zip(old.read_ci.K+old.read_ci.D,map(float,rest),strict=True))
        assert all(math.isfinite(x) and x>=0 for x in val.values())
        assert val['area']<=1. and val['intact']==0 and min(val[x] for x in ('n','control_n','tail_n'))>0
        if m=='V3':assert val['fg']==val['bg']==val['pairs']==0
        assert key not in rows[m]
        rows[m][key]=val
    assert all(len(v)==4 for v in rows.values())
    for k in rows['V3']:
        for col in ('n','control_n','tail_n'):assert len({rows[m][k][col] for m in methods})==1
    return rows,partition(parts,rows,methods,net)
def hue(phases=None):
    rows,parts={},{}
    for phase in phases or tuple(variants):
        if phase=='first':continue
        for net in nets:
            lines=(EV/(phase+'-'+net+'.txt')).read_text().splitlines()
            data,stats=parse_hue(lines[610:],net,controls+variants[phase])
            for m,group in data.items():
                dest=rows.setdefault(m,{})
                for k,v in group.items():
                    if k in dest:assert m in ('V3','layer','bridge') and dest[k]==v
                    dest[k]=v
            for k,v in stats.items():
                if k in parts:assert k[2] in ('V3','layer','bridge') and parts[k]==v
                parts[k]=v
    return rows,parts
if __name__=='__main__':
    selected=sys.argv[1:] or list(variants)
    tables=combine(selected)
    print('V3 control rows',len(selected)*126,'between groups',(5*len(selected)-len(tables[0]))*126)
    print('unique rows',*(sum(map(len,s.values())) for s in tables))
