"""Revalidate local G2 evidence before deciding if a new run is possible."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp

import g2
import hardware
import installer

ROOT = g2.BASE


def sources():
    files = []
    for folder, directories, names in os.walk(ROOT):
        directories[:] = [d for d in directories if d not in ('.work','__pycache__','.git')]
        for name in names:
            p = Path(folder)/name
            if (p.suffix in ('.py','.cpp','.h','.hpp','.comp','.cmake') or
                    name in ('CMakeLists.txt','game-debian.json','requirements.txt') or p.parent.name=='configs'):
                files.append(p.relative_to(ROOT).as_posix())
    return {k:g2.digest(ROOT/k) for k in sorted(files)}


def source_id():
    return hashlib.sha256(json.dumps(sources(),sort_keys=True).encode()).hexdigest()


def branch(offline, state, verification):
    if 'head' not in verification:
        return dict(status='standalone',verified_remote=None)
    def git(*args,timeout=20):
        return sp.check_output(['git',*args],cwd=ROOT,timeout=timeout,stderr=sp.DEVNULL,
                     env=dict(os.environ,GIT_TERMINAL_PROMPT='0'),text=True).strip()
    tip=state['last_good']
    git('merge-base','--is-ancestor',tip,'HEAD')
    cached=None
    try:cached=git('rev-parse','--verify','refs/remotes/origin/arastirma/lnr')
    except sp.CalledProcessError:pass
    result=dict(head=verification['head'],last_good=tip,cached=cached,verified_remote=None,
                status='offline' if offline else 'unavailable')
    if not offline:
        try:
            url=git('remote','get-url','origin')
            if url.rstrip('/').removesuffix('.git') not in (
                  'https://github.com/temelturhandestanoglu-beep/lemm-v1-',
                  'git@github.com:temelturhandestanoglu-beep/lemm-v1-'):
                raise ValueError('unexpected origin')
            rows=git('ls-remote','--heads','origin','refs/heads/arastirma/lnr')
            if not rows:raise ValueError('remote branch missing')
            remote,ref=rows.split()
            if ref!='refs/heads/arastirma/lnr':raise ValueError('remote ref')
            result.update(verified_remote=remote,status='same' if remote==result['head'] else 'check')
            if remote!=result['head']:
                git('merge-base','--is-ancestor',remote,'HEAD')
                result['status']='local_ahead'
        except (sp.CalledProcessError,sp.TimeoutExpired):
            if result['verified_remote']:raise ValueError('remote is newer or diverged')
    return result


def checkpoint(record):
    p=ROOT/record['path']
    if not p.exists():return 'yerel devam dosyası yok'
    if p.is_symlink() or g2.digest(p)!=record['sha256']:raise ValueError('checkpoint identity')
    import torch
    data=torch.load(p,map_location='cpu',weights_only=True)
    if data['cfg']['data_id']!=record['data'] or data['step']!=record['step']:
        raise ValueError('training identity')
    if not data['opt']['state'] or not data['rng'] or not len(data['torch']):raise ValueError('missing optimizer/RNG')
    return 'optimizer ve iki RNG doğrulandı'


def validate_game():
    ready=g2.load(g2.EV/'clean.json')
    for k in ('play2','fence2'):
        r=ready[k]
        if (r['captures']<63 or r['states']!=[False,True,False,True] or r['off_max'] or
            r['screen_max'] or r['counts']['missed'] or r['errors'] or
            not r['samples'] or any(t['model']!=g2.digest(g2.M/'fast.g2') or t['expected_max']>1
                                    for t in r['samples'])):
            raise ValueError('presentation proof')
    if not ready['stock']['rollback'] or ready['stock']['instrumented_symbol']:
        raise ValueError('stock launch')
    if len(set(ready['stock']['frames']))!=2:raise ValueError('stock game input')
    return ready['package']['files']


def run(offline=False):
    verification=g2.verify()
    state=g2.load(ROOT/'state.json')
    if state['last_good'] not in (ROOT/'DEVAM.md').read_text():raise ValueError('continuation mismatch')
    info=branch(offline,state,verification)
    if source_id()!=state['source_id']:raise ValueError('source changed')
    if any(g2.digest(ROOT/k)!=v for k,v in state['evidence'].items()):raise ValueError('evidence changed')
    files=validate_game()
    if files['fast.g2']!=state['model']['sha256']:raise ValueError('wrong model')
    audit={k:checkpoint(v) for k,v in state['checkpoints'].items()}
    result=dict(branch=info,checkpoints=audit,ready=files,stage=state['stage'],next=state['next'])
    if verification.get('changes'):raise ValueError('review pending research changes')
    if state.get('pending'):
        result['status']=state['stage']
        result['found']={k:dict(present=(ROOT/k).is_dir(),measured=len(list((ROOT/k).glob('**/measure.json'))),
                                  stats=len(list((ROOT/k).glob('**/stats.json')))) for k in state['pending']}
        return result
    if not hardware.render_nodes() or not os.environ.get('DISPLAY'):
        result['status']='ENGELLİ — oyun kabulü tamamlanmadı'
        return result
    # A busy run must not launch a duplicate. Native sessions never capture screen contents.
    try:
        with installer.locked(True):pass
    except BlockingIOError:
        result['status']='Etkin oyun var, ikinci koşu başlatılmadı'
        return result
    out=g2.WORK/'native-next'
    if out.exists():
        result['status']='Önce .work/native-next ölçümlerini inceleyin'
        return result
    result['native']=hardware.run(out,offline)
    return result
