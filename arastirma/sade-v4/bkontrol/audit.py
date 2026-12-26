"""Offline checks of the controlled CPU and shader experiments."""
from pathlib import Path
import json,hashlib,math
here=Path(__file__).resolve().parent
def load(name):return json.loads((here/name).read_text())
def checksum(path):return hashlib.sha256((here/path).read_bytes()).hexdigest()
def check():
    dataset=[('previous','../koruma/model.py'),('holdout','methods.py'),('mix-holdout','mix.py'),('witness','witness.py'),('fitted-holdout','shared.py')]
    snap=None;clip=None;out={}
    for name,src in dataset:
        r=load(name+'.json')
        assert r['hash']==dict(candidate=checksum(src),quiet=checksum('../koruma/quiet/quiet.py'),holdout=checksum('holdout.py'))
        assert r['cases']==len(r['snapshots'])==168 and r['motion_steps']==576
        base=[z['metrics']['v3'] for z in r['snapshots']]
        clips=[z['metrics']['v3'] for z in r['clips']]
        if snap is not None:assert base==snap and clip==clips
        snap=base;clip=clips
        for z in r['snapshots']:
            assert all(d['far_peak']<1e-10 for d in z['metrics'].values())
        for group in ('point_A_hidden','point_B_hidden','strip_A_hidden','strip_B_hidden','patch_A_hidden','patch_B_hidden','motion_fixed','motion_integer','motion_subpixel'):
            g=r['summary'][group]
            keys=('temporal','start_stop','phase','rgb','fault') if group.startswith('motion_') else ('rgb','halo','color')+ (('inside',) if group.startswith('patch_') else ())
            for k in keys:
                if k not in g:raise AssertionError((group,k))
                accum=out.setdefault(group,{}).setdefault(k,{})
                for m,z in g[k].items():
                    if m in accum:assert accum[m]==z
                    accum[m]=z
    (here/'evidence/cpu.json').write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
    stats={}
    for p in sorted((here/'static').glob('*/shadercheck.json')):
        raw=json.loads(p.read_text())
        assert not raw['failures']
        for name,c in raw['comparisons'].items():
            assert c['interface_equal']
            if name.startswith('fallback'):assert c['binary_equal']
            assert all(c['delta'][key]==0 for key in ('image_reads','image_writes','barriers'))
        for name,data in raw['sources'].items():
            key='V3' if name=='v3' else p.parent.name
            stats[key]=data['variants']['sade']['counts']
    assert len(stats)==14
    (here/'evidence/static.json').write_text(json.dumps(stats,indent=2)+'\n')
    print('PASS 5 replays of 168 matched faults and 576 motion steps, 13 shader sets')
    print('math',[(k,z['math']) for k,z in stats.items() if not k.endswith('fault')])
    return out
if __name__=='__main__':check()
