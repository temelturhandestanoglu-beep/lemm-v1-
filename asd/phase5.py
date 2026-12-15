"""Rootless synthetic shaders. Strict reflection versus pinned stock rule."""
from hashlib import sha1,sha256
from pathlib import Path
from random import Random
import os

import e_shaders
import root_check
from compare import ids,keys
from experiment import lab,TARGETS,inventory
from packages import kits
from phase2 import checked,recording
from phase4 import compile_db,need,values,audit,stored
from ue_fixture import fixture
from ue_translate import translate


def roots():
    # Hide the reference counts during inference. No serializer output exists yet.
    e_shaders.main()
    counts = Path('e-bindings.txt')
    expected = counts.read_text(encoding='ascii')
    counts.unlink()
    dll = (kits()[0].parent/'dxcompiler.dll').resolve(strict=True)
    inventory(dll)
    output = checked(lab,'e-infer',dll)
    need(output.count('E REJECT')==3 and 'sparse register' in output and
         'shader stage or model mismatch' in output and 'register space' in output,'negative controls')
    got={}
    for line in output.splitlines():
        if line.startswith('E REFLECT '):
            _,_,num,stage,*fields=line.split()
            got[int(num),stage]=list(map(int,fields))
    correct={}
    for line in expected.splitlines():
        pieces=line.split()
        for at in range(1,len(pieces),5):
            correct[int(pieces[0]),pieces[at][0].lower()]=list(map(int,pieces[at+1:at+5]))
    need(len(got)==48 and got==correct,'resource counts differ')
    print('E REFLECTION stages=48 matches=48 negative=3')
    counts.write_text(expected,encoding='ascii')
    root_check.main()
    distinct=set()
    for i in range(32):
        ref,guess,control=(Path(f'shaders/e-{mode}{i}.rs').read_bytes() for mode in ['ref','guess','alt'])
        if ref!=guess:
            print('E ROOT difference',i,len(ref),len(guess),
                  [(off,a,b) for off,(a,b) in enumerate(zip(ref,guess)) if off>=20 and a!=b][:12])
        need(ref==guess and ref!=control,('root mismatch or inactive control',i))
        distinct.add(sha256(ref).digest())
    print(f'E ROOT compared=32 identical=32 distinct={len(distinct)} mesh_flag_control_different=32')


def convert(plan):
    pairs = [tuple(Path(f'shaders/e-{s}{i}.bin').read_bytes() for s in ('vs','ps')) for i in range(16)]
    data,_ = fixture(plan,pairs,5557)
    for mode in ['guess','alt']:
        catalog = {sha1(blob).digest():(stage,blob,Path(f'shaders/e-{mode}{i}.rs').read_bytes())
                   for i,pair in enumerate(pairs) for stage,blob in zip(('vs','ps'),pair)}
        need(len(catalog)==32,'shader catalog')
        name='e-g-'+mode
        batch,count=translate(data,catalog,'24',64)
        need(count==64,'candidate count')
        path=Path(name+'.batch')
        path.write_bytes(batch)
        checked(lab,'d-import',path,name+'.sodb')
        compile_db(name,count)
        name='e-c-'+mode
        checked(lab,'e-cs',mode,name+'.sodb')
        compile_db(name,16)


def oracle(plan):
    file=Path('e-g-ref.txt')
    file.write_text(f'{len(plan)} 24\n'+''.join(f'{i} {v}\n' for i,v in plan),encoding='ascii')
    with recording(Path('e-g-ref.sodb').resolve()):
        checked(lab,'e-ref',file)
    with recording(Path('e-c-ref.sodb').resolve()):
        checked(lab,'e-cs','ref','-')
    compile_db('e-g-ref',66,True)
    compile_db('e-c-ref',18,True)
    need(audit('E',24,'e-g-guess','e-g-ref'),'graphics descriptor differences')


def compare(kind,metric,get):
    name = f'e-{kind}-'
    base = get('e-empty')
    raw = get(name+'ref')
    guessed = get(name+'guess')
    control = get(name+'alt')
    want=raw-base
    print(f'E MATCH {kind} {metric} reference={len(want)} got={len(guessed)} '
          f'common={len(want & guessed)} missing={len(want-guessed)} extra={len(guessed-want)} '
          f'other_mesh_common={len(want & control)} other_mesh_total={len(control)}')
    need(base<=raw and len(guessed)==len(want)>0,(kind,metric,'size differs from WARP'))
    if metric!='SODB':
        need(guessed==want,(kind,metric,'content differs from WARP'))
    if metric=='SODB':
        need(len(guessed)==(64 if kind=='g' else 16) and not guessed & control,'wrong control not detected')


def main():
    need(os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and os.environ.get('GITHUB_ACTIONS')=='true',
         'requires research runner')
    print('E START')
    roots()
    rng=Random(552801)
    plan=[(i,v) for i in range(16) for v in rng.sample(range(16),4)]
    convert(plan)
    empty=Path('e-empty.txt')
    empty.write_text('0 24',encoding='ascii')
    with recording(Path('e-empty.sodb').resolve()):
        checked(lab,'e-ref',empty)
    compile_db('e-empty',2,True)
    oracle(plan)
    for kind in ['g','c']:
        compare(kind,'SODB',ids)
        if kind=='g':
            compare(kind,'STORED',stored)
        for target in TARGETS:
            compare(kind,target,lambda mode:keys(mode,target))
            compare(kind,target+'-values',lambda mode:values(mode,target))
    print('E PASS root inference for a restricted synthetic profile only')


if __name__=='__main__':
    main()
