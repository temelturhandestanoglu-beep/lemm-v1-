"""Reuse the unchanged 24-second camera test and compare all six controls."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from summary import D,E,read,sha
import jointlong as old
import numpy as np

NEW=('olive','cherry','plum','quince')
ARCHIVES=(*old.ARCHIVES,'evidence/long_jointfit.json','evidence/long_band.json','evidence/long_nullspace.json','evidence/long_gap.json','evidence/long_spectrum.json','evidence/long_support.json','evidence/long_lock.json','evidence/long_grove.json','evidence/long_crown.json','evidence/long_glade.json','evidence/long_bough.json')
FILES=('orchardlong.py','orchardplan.py','evidence/regiontail.json','ORCHARD-PLAN.md','supportmodel.py','supportplan.py','evidence/supportfit.json','nullplan.py','evidence/sensitivity.json',
       'jointlong.py','bandbasis.py','rgbprojection.py','echomodel.py')

def verify(doc):
    prior=old.bind()
    assert doc['sha256']==old.lr.digests([D/'orchardmodel.py'])
    assert tuple(doc['names'])==(*old.lr.METHODS,*NEW)
    assert len(doc['cases'])==32 and doc['seconds_per_case']==24 and doc['frames']==43200
    assert doc['groups']==old.lr.aggregate(doc['cases'])
    snap=old.controls(doc)
    for f in ARCHIVES:
        other=json.loads((D/f).read_text())
        other.pop('joint_check',None)
        other.pop('band_check',None)
        other.pop('null_check',None)
        other.pop('gap_check',None)
        other.pop('spectrum_check',None)
        other.pop('support_check',None)
        other.pop('lock_check',None)
        other.pop('grove_check',None)
        other.pop('crown_check',None)
        other.pop('glade_check',None)
        other.pop('bough_check',None)
        assert all(other['sha256'][k]==prior[k]for k in old.lr.INPUTS)
        assert set(other)==set(doc)
        assert all(doc[k]==other[k]for k in set(doc)-{'names','cases','groups','sha256'})
        assert old.controls(other)==snap
    for key,row in doc['cases'].items():
        hz=int(key.split('/')[1])
        assert set(row)==set(doc['groups']) and hz in old.lr.RATES
        for kind in old.CUTS:
            base=row[kind+'/all']
            assert base['n']==12*hz-hz//5 and base['temporal_n']==base['n']-1
            for k in ('n','temporal_n','stable','new_over1'):
                assert base[k]==np.sum([row[kind+'/'+t][k]for t in old.lr.GROUPS],axis=0).tolist()
            assert base['new_over1'][0]==0 and all(0<=t<=base['stable']for t in base['new_over1'])
    return {f:sha(D/f)for f in (*ARCHIVES,*FILES)}

def record(path):
    doc=json.loads(path.read_text())
    doc['orchard_check']=verify(doc)
    (E/'long_orchard.json').write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')

def check():
    doc=read('long_orchard')
    hashes=doc.pop('orchard_check')
    assert verify(doc)==hashes
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('--rerun',action='store_true')
    parser.add_argument('--jobs',type=int,choices=[1,2],default=2)
    args=parser.parse_args()
    if args.rerun:
        with tempfile.TemporaryDirectory()as folder:
            out=Path(folder)/'long.json'
            subprocess.run([sys.executable,'-B',D/'longrun.py','--candidate',D/'orchardmodel.py','--jobs',str(args.jobs),
                            '--out',out],check=True,cwd=D)
            record(out)
    doc=check()
    for k in ('exact/all','degraded/all','exact/stop','degraded/stop'):
        print(k)
        for j,n in enumerate(doc['names']):
            if n in ('V3','shield',*NEW):
                g=doc['groups'][k]
                print(n,*(round(g[m]['mean'][j],6)for m in ('rgb','temporal','chroma','gradient')),
                      g['temporal']['worse'][j],sum(v[k]['new_over1'][j]for v in doc['cases'].values()))
