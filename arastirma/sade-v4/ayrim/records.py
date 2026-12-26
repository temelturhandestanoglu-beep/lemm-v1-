"""Read the new markers with the unchanged evaluator. All V3 control rows must match."""
from pathlib import Path
import runpy,sys
D=Path(__file__).resolve().parent
EV=D/'evidence'
before=runpy.run_path(str(D.parent/'denge/score.py'))
old=before['old']
controls=('V3',)
variants={'first':('pulse4','dim','chroma','muted'),
          'second':('timing','split','gentle','direct'),
          'third':('aclean','xclean','bothclean','similar'),
          'fourth':('even','local','round','calm9')}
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
                if k in table:assert k[2]=='V3' and v==table[k]
                table[k]=v
    return table
def read(phase,net,folder=EV):
    assert phase in variants and net in nets
    file=Path(folder)/(phase+'-'+net+'.txt')
    lines=file.read_text().splitlines()
    assert len(lines)==610 and all(x.strip() for x in lines)
    parts=[x for x in lines if x.startswith('KPART ')]
    lines=[x for x in lines if not x.startswith('KPART ')]
    assert len(lines)==590 and all(x.strip() for x in lines),file
    methods=controls+variants[phase]
    groups=(*before['_core'](lines[:255],methods,net),before['_after'](lines[255:],methods,net))
    partition(parts,groups[2],methods,net)
    if phase=='first':
        prev=runpy.run_path(str(D.parent/'bagimsiz/records.py'))['read']('second',net)
        for gold,obs in zip(prev,groups,strict=True):
            assert gold['pulse4']==obs['pulse4'],(net,'Pulse4 changed')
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
                            assert m in controls and row==dest[k]
                            dup+=1
                        else:dest[k]=row
    assert dup==(len(phases)-1)*126
    for r,n in zip(out,[14,16,52,44],strict=True):
        assert len(r)==1+4*len(phases)
        assert all(len(t)==n for t in r.values())
    return out
AGES=before['AGES']
if __name__=='__main__':
    selected=sys.argv[1:] or list(variants)
    tables=combine(selected)
    print('previous',len(selected)*126,'between groups',(len(selected)-1)*126)
    print('unique rows',*(sum(map(len,s.values())) for s in tables))
