"""Bind sanitized uzun222 pairs to the tested ZIP, DLL and explicitly requested profile."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard_versions223 import PINS,EXPECTED
engine=runpy.run_path(str(ROOT/'tools/uzun222.py'))
RUNTIME={'220':'88746674528b672b7cf14ee37dc7ccbdc042f186c2a58bcbfe34e58d6c8b2b5b',
         '222':'93fc675b455c08ec24f3d23d6461a54ef9934216a76e3d6962628eeea16badc2'}
KEYS='''Enabled=true NrBackend=mochizuki RunBeforeSR=true PresentWithoutUpscaler=true MochizukiAco=true
MochizukiOriginalModel=true MochizukiInt4=true MochizukiExperimental=false MochizukiApplyModel=true
MochizukiRenoPassesMode=1 MochizukiRenoFastVariant=0 MochizukiRenoFastUseExtrapolation=false
MochizukiRenoFastStrength=2.00 LemmyGuardHalo=true'''.split()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def check_run(folder,load,arm,study,revision):
    prefix=load+'-'+arm
    raw=folder/(prefix+'.txt')
    receipt=folder/(prefix+'-job.txt')
    rows=receipt.read_text().splitlines()
    match=re.fullmatch(r'GitHub Actions (\d+) job (\d+) success',rows[0])
    require(match,'job incomplete')
    run,job=match.groups()
    artifact=re.fullmatch(r'artifact (\d+) uzun-'+prefix+r'-1-\d+ sha256:([0-9a-f]{64})',rows[1])
    require(artifact,'wrong artifact')
    lines=raw.read_text().splitlines()
    require(rows.count(lines[0])==1 and rows.count(lines[-1])==1,'wrong session')
    meta,samples=engine['read'](raw,load)
    report=dict(arm=arm,load=load,source=revision,run=run,job=job,artifact=artifact[1],
                archive=artifact[2],receipt=hashlib.sha256(receipt.read_bytes()).hexdigest(),**meta)
    def many(key):
        return [l[len(key)+1:] for l in rows if l.startswith(key+' ')]
    def one(key):
        values=many(key)
        require(len(values)==1,'missing or duplicate '+key)
        return values[0]
    if arm=='off':
        require(not any(many(k) for k in ('VERIFIED_INPUT','MEASURED_MODULE_SHA256','SETTING','REQUESTED')),
                'unexpected installation')
        return raw,report
    variant='220' if arm=='R20' else '222'
    commit,size,digest,module=PINS[variant]
    measured=one('MEASURED_MODULE_SHA256').lower()
    require(re.fullmatch('[0-9a-f]{64}',measured),'module hash')
    if arm=='K2':
        require(measured not in (PINS['220'][3],PINS['222'][3]),'stale module')
        if study in ('checked','quality'):
            program=json.loads(one('GUARD_DLL'))
            require(program['source']==revision and program['module']==measured and
                    program['dxbc']=={k:list(v) for k,v in EXPECTED.items()},'candidate shader or source')
    else:
        require(measured==module,'wrong release DLL')
    report['module']=measured
    settings=[''.join(x.lower().split()) for x in many('SETTING')]
    require(all(settings.count(k)==1 for k in ('framegenenabled=false','menuoverlaymenu=auto',
            'framerateframeratelimit=auto','dlssnrenabled=true','dlssnrnrbackend=mochizuki')),'settings mismatch')
    if study!='initial':
        version,which=('2.1.20','release') if arm=='R20' else ('2.1.22','18159712774')
        require(one('VERIFIED_INPUT')==f'{version} {which} {size} {digest}','wrong ZIP')
        require(one('RUNTIME_SHA256').lower()==RUNTIME[variant],'wrong runtime')
        require(sorted(many('REQUESTED'))==sorted(KEYS+(['MochizukiOptimizedLayers=0'] if study=='quality' else [])),
                'request mismatch')
        report['ini']=one('TEST_INI_SHA256').lower()
        require(re.fullmatch('[0-9a-f]{64}',report['ini']),'INI identity')
    return raw,report


def compare(folder,out,load,study,revision):
    require(re.fullmatch('[0-9a-f]{40}',revision),'expected full source SHA')
    members=['off','installed','K2']+([] if study=='initial' else ['R20'])
    data={arm:check_run(folder,load,arm,study,revision) for arm in members}
    for key in ('job','artifact','sha256','archive'):
        require(len({v[1][key] for v in data.values()})==len(members),'duplicate '+key)
    require(len({v[1]['run'] for v in data.values()})==1,'cross-run comparison')
    if study!='initial':
        require(data['installed'][1]['ini']==data['K2'][1]['ini'],'different K2/222 INI')
    out.mkdir(parents=True,exist_ok=False)
    summary=[]
    statuses=[]
    for arm in members[1:]:
        target=out/arm
        engine['compare'](load,data['off'][0],data[arm][0],target)
        report=json.loads((target/'uzun.json').read_bytes())
        statuses.append(report['status'])
        for row in report['metrics']:
            if row['mode']=='off' and arm!='installed':
                continue
            who='off' if row['mode']=='off' else arm
            summary.append(dict(arm=who,**{k:row.get(k) for k in
              'pid resolution metric unit state n first_recorded warm_peak start peak end final_a remaining control_span per_min per_cycle trend_per_min quartiles'.split()}))
    verdict=1 if 1 in statuses else 2 if 2 in statuses else 0
    with (out/'summary.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=tuple(summary[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(summary)
    with (out/'proof.json').open('w') as f:
        json.dump(dict(engine=hashlib.sha256((ROOT/'tools/uzun222.py').read_bytes()).hexdigest(),
            tool=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), study=study, load=load,
            runs=[v[1] for v in data.values()],status=verdict),f,indent=2)
        f.write('\n')
    print(load,study,verdict,[(r['arm'],r['resolution'],r['state'],r['remaining']) for r in summary if r['metric']=='private'])
    return verdict


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('load',choices=['variable','steady'])
    parser.add_argument('study',choices=['initial','triple','checked','quality'])
    parser.add_argument('revision')
    try:
        sys.exit(compare(**vars(parser.parse_args())))
    except (OSError,ValueError,IndexError,KeyError,TypeError) as exc:
        print('INVALID',exc)
        sys.exit(3)
