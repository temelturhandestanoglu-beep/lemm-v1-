"""Read-only release checks for a downloaded installer and its GitHub Actions producers."""
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile

from denetim import ROOT, SCOPE, SEEDS, check, digest, git, validate

REPO = 'temelturhandestanoglu-beep/lemm-v1-'
BRANCH = 'work/lemmylevni-2.1.23'
PACKAGE = 'Lemmylevni-2.1.23-Tam-Kurulum'
MAIN, LAB = ('.github/workflows/'+f+'.yml' for f in ('lemmylevni-2','deney222'))
INVENTORY = ROOT/'tests/denetim.jsonl'


def api(path, binary=False):
    raw = subprocess.check_output(['gh','api','repos/'+REPO+'/'+path],cwd=ROOT)
    return raw if binary else json.loads(raw)


def inventory(path):
    sha=digest((ROOT/path).read_bytes().replace(b'\r\n',b'\n'))
    jobs={}
    for entry in map(json.loads,INVENTORY.read_text(encoding='utf8').splitlines()):
        if entry['workflow']==path:
            check(entry['digest']==sha, 'workflow changed since inventory')
            jobs.setdefault(entry['job'],[]).append(entry)
    check(len(jobs)==(15 if path==MAIN else 11), 'incomplete matrix')
    return jobs


def check_run(path, run_id, sha, run, jobs):
    plan=inventory(path)
    check(run['head_sha']==sha and run['head_branch']==BRANCH and run['path']==path and
          run['event']=='push' and run['id']==run_id and run['repository']['full_name']==REPO and
          run['status']=='completed' and run['conclusion']=='success','workflow was not successful at this SHA')
    check(jobs['total_count']==len(jobs['jobs'])==len(plan) and
          {x['name'] for x in jobs['jobs']}==set(plan) and
          len({x['id'] for x in jobs['jobs']})==len(plan),'missing or repeated job')
    rows=[]
    for job in jobs['jobs']:
        name=job['name']
        check(job['run_id']==run_id and job['head_sha']==sha and job['status']=='completed' and
              job['conclusion']=='success' and job['completed_at'] and job['started_at'],name)
        actual={s['number']:s for s in job['steps']}
        check(len(actual)==len(job['steps'])>0 and all(s['status']=='completed' and
              s['conclusion'] in ('success','skipped') for s in job['steps']),name+' status')
        allowed=set()
        for step in plan[name]:
            index=step['step']
            st=actual.get(index)
            expected='success' if step['required'] else 'skipped'
            if expected=='skipped':
                allowed.add(index)
            check(st and st['name']==step['name'] and st['conclusion']==expected,
                  f"{name} step {index} {step['name']} expected {expected}, got {st}")
            rows.append(dict(step,job_id=job['id'],run_id=run_id,sha=sha,expected=expected,
                             result=st['conclusion'],start=st['started_at'],end=st['completed_at']))
        check(all(s['conclusion']!='skipped' or s['number'] in allowed for s in job['steps']),name+' skipped step')
    return rows


def check_file(meta, name, run, sha, raw_sha, size):
    origin=meta['workflow_run']
    check(meta['name']==name and type(meta['id']) is int and meta['id']>0 and
          origin['id']==run and origin['head_branch']==BRANCH and origin['head_sha']==sha,'artifact origin')
    check(meta['expired'] is False and datetime.fromisoformat(meta['expires_at'].replace('Z','+00:00'))>
          datetime.now(timezone.utc),'expired artifact')
    check(meta['size_in_bytes']==size>0 and meta['digest']=='sha256:'+raw_sha,'artifact digest or size')


def package_info(package):
    with package.open('rb') as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    with ZipFile(package) as archive:
        files=archive.namelist()
        check(len(set(n.casefold() for n in files))==len(files) and
              all(not re.search(r'(^/|:|\\|(^|/)\.\.?(/|$)|\.zip$)',n,re.I) for n in files),'archive paths')
        check({'KUR.bat','OptiScaler.dll','MochizukiNrRuntime.dll','OpenFgRuntime.dll','OpenSrRuntime.dll',
               'dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin'}<=set(files),'package contents')
        check(not any('person-model/' in n.lower() or n.lower().endswith(('.onnx','.log','.py','.cpp'))
                      for n in files),'external or test data')
        paths=sorted(n for n in files if n!='SHA256SUMS.txt')
        check(len(paths)==1336 and digest('\n'.join(paths).encode())==
              'd68d7971059346bb1c280c311a6a7ef7092786e9b884007a9cc89ff1a586bfba','unapproved installer tree')
        check(archive.read('OKU.md').decode('utf-8-sig').splitlines()[0]=='# Lemmylevni 2.1.23'
              and b'title Lemmylevni 2.1.23' in archive.read('KUR.bat').splitlines(),'installer version')
        contents=archive.read('SHA256SUMS.txt')
        sums={'SHA256SUMS.txt':digest(contents)}
        for line in contents.decode('utf-8-sig').splitlines():
            checksum,name=line.split(' *',1)
            check(name not in sums and re.fullmatch('[a-fA-F0-9]{64}',checksum),'invalid manifest row')
            sums[name]=checksum.lower()
        check(set(sums)==set(files),'manifest paths')
        for n in files:
            raw=archive.read(n)
            check(digest(raw)==sums[n],n)
            if n in {'x86/d3d9.dll','x86/dxgi.dll','x86/opengl32.dll','x86/OptiScalerDx9Host.exe',
                     'OptiScaler.dll','OpenFgRuntime.dll','OpenSrRuntime.dll','MochizukiNrRuntime.dll'}:
                machine=b'\x4c\x01' if n.startswith('x86/') and n.endswith('.dll') else b'\x64\x86'
                offset=int.from_bytes(raw[60:64],'little')
                check(raw[:2]==b'MZ' and raw[offset:offset+6]==b'PE\0\0'+machine,'wrong architecture '+n)
        check(sums['dlssnr-amd/dlssnr.bin']=='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
              and sums['dlssnr-amd/dlssnr-small.bin']=='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
              'model identity')
    return dict(zip_sha=sha,bytes=package.stat().st_size,manifest_sha=digest(contents),files=len(files))


def reviews(data, identity):
    check(data['candidate']==identity and data['open']==[] and data['unresolved']==[],'unresolved findings or identity')
    check(data['physical']=='unmeasured' and len(data['reviews'])==3,'scope')
    distinct=set()
    for phase,row in enumerate(data['reviews'],1):
        check(row['phase']==phase and row['scope']==SCOPE[phase] and row['seed']==SEEDS[phase] and
              row['sha']==identity['sha'] and row['open']==[] and row['result']=='clean','incomplete review')
        check(len(row['evidence'])>=2 and row['reviewer'].strip() and len(row['challenge'].strip())>=40,
              'missing review evidence')
        for evidence in row['evidence']:
            check(evidence['actual']==evidence['expected'] and evidence['actual'] and evidence['test'] and
                  re.fullmatch('[a-f0-9]{64}',evidence['log_sha']),'review evidence')
        distinct.add(row['challenge'])
    check(len(distinct)==3,'repeated review')


def verify(out, main, lab, package, review):
    out.mkdir(parents=True,exist_ok=True)
    sha=git('rev-parse','HEAD')
    check(git('diff','--name-only','HEAD')=='','uncommitted source')
    check(api('git/ref/heads/'+BRANCH)['object']['sha']==sha,'remote moved')
    rows=[]
    for workflow,run in ((MAIN,main),(LAB,lab)):
        base='actions/runs/'+str(run)
        rows+=check_run(workflow,run,sha,api(base),api(base+'/jobs?per_page=100'))
    files=api(f'actions/runs/{main}/artifacts?per_page=100')['artifacts']
    def artifact(name):
        matches=[f for f in files if f['name']==name]
        check(len(matches)==1,name)
        ident=matches[0]['id']
        f=api(f'actions/artifacts/{ident}')
        check(f['id']==ident and matches[0]['digest']==f['digest'], 'artifact identity')
        return f
    info=package_info(package)
    zipmeta=artifact(PACKAGE)
    check_file(zipmeta, PACKAGE, main, sha, info['zip_sha'], info['bytes'])
    tests=artifact('denetim-222')
    payload=api('actions/artifacts/'+str(tests['id'])+'/zip',binary=True)
    check_file(tests,'denetim-222',main,sha,digest(payload),len(payload))
    identity=dict(sha=sha,branch=BRANCH,main=main,lab=lab,package=zipmeta['id'],audit=tests['id'],
                  audit_sha=digest(payload),**info)
    data=json.loads(review.read_text(encoding='utf8'))
    reviews(data,identity)
    with tempfile.TemporaryDirectory() as work, ZipFile(io.BytesIO(payload)) as archive:
        names=archive.namelist()
        check(len(set(names))==len(names) and all(re.fullmatch(r'tur-[123]-[0-9]+/[a-zA-Z0-9_]+\.(json|log)',n)
              for n in names),'audit paths')
        archive.extractall(work)
        for i,seed in SEEDS.items():
            receipt=validate(Path(work)/f'tur-{i}-{seed}',sha,'kapsamli',i,seed)
            check(receipt['workflow']==str(main),'audit run')
            logs={r['name']:(r['sha256'],r['expected']) for r in receipt['results']}
            evidence=data['reviews'][i-1]['evidence']
            check(len({e['test'] for e in evidence})==len(evidence) and
                  all(logs.get(e['test'])==(e['log_sha'],e['expected']) for e in evidence),'review references')
    check(api('git/ref/heads/'+BRANCH)['object']['sha']==sha,'remote moved during checks')
    (out/'ci.json').write_text(json.dumps(dict(candidate=identity,inventory=rows,
        reviews_sha=digest(review.read_bytes())),ensure_ascii=False,indent=2),encoding='utf8')
    print('PASS verified workflows, audits and exact archive',json.dumps(identity))
