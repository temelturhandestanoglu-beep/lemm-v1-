"""Read the new markers with the unchanged evaluator. All old Balance and V3 rows must match."""
from pathlib import Path
import runpy,sys
D=Path(__file__).resolve().parent
EV=D/'evidence'
before=runpy.run_path(str(D.parent/'denge/score.py'))
old=before['old']
controls=('V3','balance')
variants={'gate':('ramp','wide','constant'),'texture':('grain','tone','limited'),
          'light':('pulse','beam','arc'),'stable':('lead','span','pivot'),'soft':('soft','shade','slope'),'guard':('guard','plain','fence')}
nets=('base','alt')
walk,light=before['walk'],before['light']
def activity(lines):
    return sorted(line for line in lines if line.split()[0] in ('IACTIVE','KACTIVE','PROW','AAGE') and set(line.split())&set(controls))
def read(phase,net,folder=EV):
    assert phase in variants and net in nets
    file=Path(folder)/(phase+'-'+net+'.txt')
    lines=file.read_text().splitlines()
    assert len(lines)==590 and all(x.strip() for x in lines),file
    methods=controls+variants[phase]
    groups=(*before['_core'](lines[:255],methods,net),before['_after'](lines[255:],methods,net))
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
    assert dup==(len(phases)-1)*252
    for r,n in zip(out,[14,16,52,44],strict=True):
        assert len(r)==2+3*len(phases)
        assert all(len(t)==n for t in r.values())
    return out
AGES=before['AGES']
if __name__=='__main__':
    selected=sys.argv[1:] or list(variants)
    tables=combine(selected)
    print('previous',len(selected)*252,'between groups',(len(selected)-1)*252)
    print('unique rows',*(sum(map(len,s.values())) for s in tables))
