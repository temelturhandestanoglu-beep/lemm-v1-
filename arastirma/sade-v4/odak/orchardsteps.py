"""Pair the same physical line samples with Jasper at full and stored precision."""
from types import FunctionType
import runpy,sys
import numpy as np
import celllines as cell
from summary import D,read,write,sha

NAMES=['V3','shield','jasper','elm','cedar','pine','spruce','ash','birch','beech','maple','hazel','holly','aspen','rowan','olive','cherry','plum','quince']
REFS=cell.REFS
EPS=cell.EPS
def pins(lines):
    for stem,model in [('lock','lockmodel'),('crown','crownmodel'),('glade','glademodel'),('bough','boughmodel'),('orchard','orchardmodel')]:
        assert read('lines_'+stem)['sha256']==lines.provenance(D/(model+'.py'))
    return {k:sha(D/k)for k in ('orchardsteps.py','evidence/lines_bough.json','boughplan.py','evidence/boughfit.json','evidence/branchfit.json','evidence/lines_orchard.json','orchardplan.py','evidence/regiontail.json','celllines.py','evidence/lines_lock.json',
        'evidence/lines_glade.json','gladeplan.py','evidence/gladepair.json','evidence/lines_crown.json','crownplan.py','rgbprojection.py','lockplan.py','supportmodel.py',
        'bandbasis.py','nullplan.py','supportplan.py','evidence/sparsegrey.json','evidence/lockfit.json',
        'evidence/supportfit.json','evidence/gradweights.json','evidence/sensitivity.json','evidence/weights.json')}

def compare(doc):
    for stem in ('lock','crown','glade','bough','orchard'):
        base=read('lines_'+stem)
        for lab,t in [('normal',doc['groups']['normal']),*doc['regions'].items()]:
            old=base['groups'][lab] if lab=='normal' else base['regions'][lab]
            assert old['n']==t['n']
            for code in cell.CODES:
                for ref in REFS:
                    for k,row in old[code][ref].items():
                        v=t[code][ref][k]
                        if not isinstance(row,list):
                            assert row==v
                            continue
                        for j,n in enumerate(NAMES):
                            if n in base['names']:assert row[base['names'].index(n)]==v[j]

def describe(rows):
    result={}
    for ref in REFS:
        found=[]
        for key,(_,steps,(x,y,at)) in rows.items():
            raw,shown=[steps[c][ref]for c in cell.CODES]
            v=abs(shown).max(-1)
            stable=(v[...,0]<EPS)
            for t,j in np.argwhere(stable & (v[...,2:].max(-1)>1.+EPS)):
                pt=j%len(x)
                found.append(dict(case=key,kind='hue' if ref=='hue' else ('hot' if j<len(x) else 'cold'),
                  x=int(x[pt]),y=int(y[pt]),frame=int(at[pt]+t-3),age=int(t-3),
                  display=shown[t,j].astype(int).tolist(),raw=raw[t,j].tolist()))
        result[ref]=found
    return result

def verify(doc):
    compare(doc)
    for ref,events in doc['pairs'].items():
        expected=doc['groups']['normal']['fp16_rgb8'][ref]
        code,raw=[abs(np.array([e[k]for e in events])).max(-1) for k in ('display','raw')]
        assert not code[:,0].any() and np.all(code[:,2:].max(1)>1)
        for group in (code,raw):
            np.testing.assert_array_equal(group[:,3::2],group[:,4::2])
        assert len({(e['case'],e['kind'],e['x'],e['y'],e['frame'])for e in events})==len(events)
        for j,n in enumerate(NAMES[2:],2):
            m=code[:,j]>1
            assert m.sum()==expected['new_over1'][j]
            assert code[m,j].max()==expected['new_peak'][j]
            assert (raw[m,j]>1+EPS).sum()==expected['raw_over1_at_new'][j]
            other=code[:,2]>1
            peak=events[np.argmax(code[:,j])]
            print(ref,n,'all/same/new/gone',int(m.sum()),int((m&other).sum()),int((m&~other).sum()),
              int((other&~m).sum()),'peak',int(code[:,j].max()),peak['case'],peak['frame'],peak['x'],peak['y'])

def run():
    glade=runpy.run_path(str(D/'glademodel.py'))
    bough=runpy.run_path(str(D/'boughmodel.py'))
    orchard=runpy.run_path(str(D/'orchardmodel.py'))
    crown=runpy.run_path(str(D/'crownmodel.py'))
    def batch(t,lines,_,lock):
        return {'shield':lines.axis.batch(t)['shield'],'jasper':lock.batch(t)['jasper'],**crown['batch'](t),**glade['batch'](t),**bough['batch'](t),**orchard['batch'](t)}
    env=dict(cell.run.__globals__,NAMES=NAMES,batch=batch,sources=pins,describe=describe,check_original=verify)
    return FunctionType(cell.run.__code__,env)()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()
    if '--check'in sys.argv:assert read('orchardsteps')==doc
    else:write('orchardsteps',doc)
