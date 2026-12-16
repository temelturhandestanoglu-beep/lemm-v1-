"""Rebuild earlier synthetic U/V inputs. Only hashes, counts and times leave CI."""
from collections import Counter
from contextlib import chdir
from pathlib import Path
import json
import os
import tempfile

from compare import rows
from experiment import TARGETS, lab, plugin
from u_fixture import make, table
from u_library import Profile, check, digest
from v_source import BUILD, CACHE, EXE, LIB, Release
from v_consumer import check_output, prepare

PINS = json.loads(Path(__file__).with_name('w_profiles.json').read_text(encoding='utf-8'))
ROOT = Path.cwd()
TAGS = ('u', 'v')


def guard():
    check(os.environ.get('GITHUB_ACTIONS') == 'true' and
          os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
          ROOT == Path(os.environ['RUNNER_TEMP'])/'asd' == Path.cwd(), 'W Windows CI only')


def pinned(tag):
    # Reconstruct the previous mapping solely from text in two older jobs.
    # make() treats placeholders as shader bytes. Ignore its doubly hashed
    # inventory. The digest below is also present in the older C# reader log.
    old = PINS[tag]
    placeholders = {(i,s):bytes.fromhex(PINS['shaders'][s+str(i)])
                    for i in range(16) for s in ('vs','ps','cs')}
    p,cache,entries,_,_ = make(placeholders,int(old['seed']))
    cue = digest(b''.join(k+bytes([stage])+sha for k,stage,sha in entries)).hex()
    check(len(set(placeholders.values())) == len(entries) == 48 and
          cue == old['cue'] and p.build.hex() == old['build'] and
          digest(cache).hex() == old['cache'], 'W historical inventory')
    return Profile(p.build, p.cache, tuple(sorted(entries)), 24)


def input_files(tag):
    # Independent producer. The consumer never takes hashes from these files.
    shaders = {(i,s):(ROOT/f'shaders/e-{s}{i}.bin').read_bytes()
               for i in range(16) for s in ('vs','ps','cs')}
    p,cache,entries,_,_ = make(shaders,int(PINS[tag]['seed']))
    return {EXE:lab.read_bytes(), BUILD:p.build, LIB:table(entries), CACHE:cache}


def fingerprint(records):
    # No dependence on SQLite row IDs or physical insertion order.
    def field(x):
        if isinstance(x,bytes):
            return 'blob:'+digest(x).hex()
        check(x is None or type(x) in (int,str,float),'W scalar')
        return 'text:'+x if type(x) is str else x
    items = sorted(json.dumps([field(x) for x in row],separators=(',',':')) for row in records)
    return digest(json.dumps(items,separators=(',',':')).encode('ascii')).hex()


def witness(path,target,n):
    # Private scratch copies of SDK 621 outputs from these 1:1 fixtures only.
    check_output(path,target,n)
    check(not rows(path,'PRAGMA foreign_key_check'),'W foreign keys')
    for t,size in [('groupkeys',n),('groups',n),('keys',n),('vals',2*n)]:
        check(rows(path,'SELECT count(*) FROM '+t)==[(size,)],'W raw count '+t)
    fields = [r[1] for r in rows(path,'PRAGMA table_info(groupkeys)')]
    index = fields.index('keyid')
    check(len(fields)>1, 'W group columns')
    data = rows(path,'SELECT a.*,b.key FROM groups g JOIN groupkeys a ON a.keyid=g.groupkeyid '
                     'JOIN keys b ON b.keyid=g.valuekeyid')
    groups = [r[:index]+r[index+1:] for r in data]
    links = rows(path,'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid')
    check(len(groups)==n and len({x[-1] for x in groups})==n and
          len({x[:-1] for x in groups})==n and len(links)==2*n and
          len({(k,t) for k,t,b in links if b})==2*n and
          set(Counter(k for k,t,b in links).values())=={2} and
          {k for k,t,b in links}=={x[-1] for x in groups},'W bindings')
    return {'payload':fingerprint(links),'groups':fingerprint(groups)}


def main():
    guard()
    exe = digest(lab.read_bytes())
    print('W0 EXE sha256='+exe.hex())
    print('W0 SCHEMA',rows('d-a-24-RDNA4.psdb','PRAGMA table_info(groupkeys)'))
    plugins = {t:plugin(v) for t,(v,_,_) in TARGETS.items()}
    for tag in TAGS:
        old = PINS[tag]
        prof = pinned(tag)
        files = input_files(tag)
        check(digest(files[LIB]).hex()==old['lib'] and digest(files[CACHE]).hex()==old['cache'],
              'W changed fixture')
        print('W0 SOURCE',tag,old['run'],old['cue'],old['lib'],old['cache'])
        home = ROOT/('w-'+tag)
        home.mkdir()
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            parent = Path(tmp)
            for rel,b in files.items():
                path = parent/rel
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(b)
            with chdir(home):
                prepare(parent,Release(exe,digest(prof.build),(),prof),'clear',plugins)
        actual = digest((home/'derived.sodb').read_bytes()).hex()
        check(actual == old['sodb'], 'W historical SODB '+tag+' '+actual)
        print('W0 REBUILT',tag,actual)
    for tag in (*TAGS,'d-a-24','d-a-32'):
        for target in TARGETS:
            src = ROOT/('w-'+tag)/f'output-{target}.psdb' if tag in TAGS else ROOT/f'{tag}-{target}.psdb'
            result = witness(src,target,80 if tag in TAGS else 32)
            print('W0 PROOF',tag,target,result['payload'],result['groups'])
    print('W0 PASS historical=2 local_psdb=6 references=6 no registration')


if __name__ == '__main__':
    main()
