"""M. Separate, unmodified client binary on a disposable Windows runner.
A manager is the only process that calls D3DSCR. Never package either binary.
"""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

from compare import ids, keys, rows
from experiment import TARGETS, build, fail, identity
from packages import run, soc
from phase2 import recording, checked
from phase10 import require, invoke
from phase11 import inspect, fixture_fits, BASE

ROOT = Path.cwd()
MARK = ROOT/'m-owned.txt'
SIDES = ('A', 'B')
FILES = ['c-full.sodb', *('c-full-'+t+'.psdb' for t in TARGETS)]
SOURCE = Path(__file__).resolve().parent


def guard():
    require(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true'
            and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'
            and os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd'
            and ROOT == Path(os.environ['RUNNER_TEMP'])/'asd', 'hosted Windows research job only')


def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def manager(folder, action):
    return invoke(folder, action, 'manager')


def ensure_empty(folder):
    require('action=empty apps=0' in manager(folder, 'empty'), 'not empty')


def cleanup():
    guard()
    if not MARK.exists():
        return
    name = MARK.read_text(encoding='ascii')
    require(re.fullmatch(r'ASDM[0-9a-f]{32}',name), 'invalid M namespace')
    folder = ROOT/name
    for rel in ['.', 'manager', 'manager/lab.exe', 'manager/D3D12', 'manager/D3D12/D3D12Core.dll']:
        p = folder/rel
        require(not p.is_symlink() and not p.is_junction() and
                p.resolve(strict=True) == ROOT.resolve(strict=True)/name/rel, 'redirected M path')
    for rel in ['lab.exe', 'D3D12/D3D12Core.dll']:
        require(digest(folder/'manager'/rel)==digest(rel), 'manager integrity')
    log = manager(folder, 'remove')
    ensure_empty(folder)
    MARK.unlink()
    print('M CLEAN verified=1 removed=' + str(log.count('J REMOVED')) + ' remaining=0')
    return log


@contextmanager
def claim(folder):
    guard()
    ensure_empty(folder)
    with MARK.open('x',encoding='ascii') as f:
        f.write(folder.name)
    try:
        yield
    finally:
        cleanup()


def sources():
    # Import inspection complements the small, single-purpose source review.
    def extract(name):
        return Path(name).read_bytes().replace(b'\x00',b'').decode('ascii',errors='replace')
    imports = extract('m-imports.txt')
    symbols = extract('m-object.txt')
    calls = [s for s in symbols.splitlines() if 'UNDEF' in s and 'External' in s]
    for label, lines in [('image',imports.splitlines()),('caller',calls)]:
        print('M DEPENDENCIES',label,[s.strip() for s in lines if 'd3d12' in s.lower() or 'dxgi' in s.lower()][:24])
    # Check the consumer's own undefined functions, independent of DLL import
    # libraries that may also bring in functions not called by the consumer.
    # The linked image may import by ordinal. The caller object retains names.
    require('CreateDXGIFactory2' in imports and any('D3D12CreateDevice' in s for s in calls) and
            not any('D3D12GetInterface' in s for s in calls),'reader calls')
    for name in ['implicit_reader.cpp','cases.h','extended.h','states.h']:
        body = (SOURCE/name).read_text(encoding='utf8')
        for forbidden in ['D3D12GetInterface','SetApplicationIdentity','ShaderCacheSession',
                          'RegisterApplication','CreateExplorer','ShaderCacheInstaller','LoadLibrary',
                          'GetProcAddress','.psdb','.sodb','CachedPSO']:
            require(forbidden not in body,(name, forbidden))
    print('M READER imports=checked source_scan=checked')


def prepare():
    folder = ROOT/('ASDM'+uuid4().hex)
    folder.mkdir()
    for side in (*SIDES,'manager'):
        (folder/side/'D3D12').mkdir(parents=True)
        shutil.copyfile('lab.exe' if side=='manager' else 'm-reader.exe', folder/side/'lab.exe')
        shutil.copyfile('D3D12/D3D12Core.dll',folder/side/'D3D12/D3D12Core.dll')
    require(not (folder/'A/lab.exe').samefile(folder/'B/lab.exe'), 'same file')
    check_exes(folder)
    return folder


def check_exes(folder):
    for side in SIDES:
        require(digest(folder/side/'lab.exe') == digest('m-reader.exe') != digest('lab.exe')
                and digest(folder/side/'D3D12/D3D12Core.dll')==digest('D3D12/D3D12Core.dll'), 'reader changed')
    print('M IMAGES identical=1 independent=1 reader='+digest('m-reader.exe')+' manager='+digest('lab.exe'))


def learn_inputs(folder):
    # Independent capture *before* any M registration. No capture during runtime observations.
    for label, args in [('m-empty',['empty']),('m-record',[])]:
        path = ROOT/(label+'.sodb')
        require(not path.exists(), 'stale capture')
        with recording(path):
            checked(folder/'A/lab.exe',*args)
        checked(soc,'checkpoint-db',path)
        checked(soc,'get-identity',path)
    negative = 'm-other'
    shutil.copyfile('out/Veri/b0/128.sodb',negative+'.sodb')
    require(len(ids(negative))==128 and not ids(negative) & ids('c-full'), 'overlapping negative fixture')
    extra = len(ids('m-empty'))
    require(extra>0 and ids('m-empty')<=ids('m-record') and len(ids('m-record'))==128+extra, 'WARP baseline')
    for target in TARGETS:
        for name, count in [('m-empty',extra),('m-record',extra+128),(negative,128)]:
            build(Path(name+'.sodb'),name,target,override=identity,expected=count)
            require(not fail, fail)
        empty, actual = keys('m-empty',target),keys('m-record',target)
        normal, other = keys('c-full',target),keys(negative,target)
        require(empty<=actual and actual-empty==normal and not normal & other, 'submitted PSOs differ')
        def values(name):
            return {(key,kind):sha256(v).digest() for key,kind,v in rows(name+'-'+target+'.psdb',
                   'SELECT k.key,v.type,v.value FROM keys k JOIN vals v ON k.keyid=v.keyid') if key in normal}
        matches = values('m-record')
        require(len(matches)==256 and matches==values('c-full'), 'captured values differ')
        print(f'M ORACLE {target} warp_extra={extra} captured={len(actual)} matched={len(normal)} '
              f'values={len(matches)} wrong_overlap={len(normal & other)}')
    print('M CAPTURE complete configuration=restored')


def compatible(family, abi, profile, target):
    name, lo, hi, version = target
    return (family==name and 0<lo<=abi<=hi<(1<<64) and 0<=profile<1<<64 and 0<=version<1<<64
            and profile >> 32 == version >> 32)


def compatibility_tests():
    n = 9007200633975115
    a, b = 'family', 'other'
    p = (1<<32)+1
    trials = [(a,n,n,p,True),(a,n-1,n,p,True),(a,n,n+1,p+7,True),(b,n,n,p,False),
              (a,n+1,n+2,p,False),(a,n-1,n-1,p,False),(a,n+1,n-1,p,False),
              (a,n,n,p+(1<<32),False),(a,n,n,-1,False),(a,n,1<<64,p,False)]
    for *target, expected in trials:
        require(compatible(a,n,p,target) == expected, target)
    print('M MATCHER boundary_cases='+str(len(trials)))


def check_targets(folder, result):
    count, = re.findall(r'M TARGETS count=(\d+)',result)
    candidates = [(name,int(lo),int(hi),int(version)) for name,lo,hi,version in re.findall(
        r'M TARGET family=(\S+) min=(\d+) max=(\d+) profile=(\d+)',result)]
    require(len(candidates)==int(count), 'invalid target list')
    n = 0
    for target in TARGETS:
        item = inspect(folder/('c-full-'+target+'.psdb'),BASE)
        require(fixture_fits(item,target), 'fixture identity/ABI/profile mismatch')
        n += any(compatible(item.compiler['family'],item.compiler['abi'],item.app['app_profile_version'],x)
                 for x in candidates)
    print(f'M FIT targets={count} compatible_files={n}/3')
    require(n==0, 'unexpected compatible target on WARP-only runner, review evidence')


def parse_snaps(raw):
    snaps = re.findall(r'^M SNAP (\w+) default=([01]) created=(\d+) psdb_miss=(\d+) total_miss=(\d+) unknown=(\d+)\s*$',raw,re.M)
    require([x[0] for x in snaps]==['before','after','later'], 'snapshot order')
    first, last, later = [tuple(map(int,x[1:])) for x in snaps]
    require(last==later and first[0]==last[0]==0,'unexpected WARP default or delayed delta')
    delta = tuple(y-x for x,y in zip(first[1:],last[1:]))
    require(delta[0]==128 and min(delta)>=0 and delta[3]==128, 'expected WARP unknown coverage')
    return delta


def observe(folder,case):
    for side in SIDES:
        log = checked(folder/side/'lab.exe')
        made, miss, total, unknown = parse_snaps(log)
        print(f'M OBS case={case} path={side} default=0 made={made} psdb_miss={miss} '
              f'total_miss={total} unknown={unknown} hits=NA')


def main():
    guard()
    require(not MARK.exists() and not (ROOT/'j-owned.txt').exists(),'pending previous operation')
    print('M START')
    sources()
    compatibility_tests()
    folder = prepare()
    learn_inputs(folder)
    ensure_empty(folder)
    observe(folder,'before')
    # Deliberately stop a real child process between the two registration calls.
    with claim(folder):
        rc, out, _ = run(folder/'manager/lab.exe','j','interrupt',timeout=40)
        require(rc==37 and 'M INJECT registered-without-component' in out, 'interruption missing')
    ensure_empty(folder)
    print('M RECOVERY interrupted_after_application=1 empty_verified=1')
    for case, action, read, source in [
        ('nondefault','named','check-named','c-full'),
        ('wrong-content','add','read','m-other'),
        ('full-A','add','read','c-full'),
        ('full-B','reverse','check-reverse','c-full')]:
        manifest = {}
        for name in FILES:
            src = Path(name.replace('c-full',source))
            manifest[name] = digest(src)
            shutil.copyfile(src,folder/name)
        def verify():
            require(all(digest(folder/name)==value for name,value in manifest.items()),'file changed')
        verify()
        print('M CASE',case,'files',manifest)
        with claim(folder):
            require('J ADDED' in manager(folder,action),'registration failed')
            result = manager(folder,read)
            require('J VERIFIED explorer=0 mask=7' in result, 'mapping')
            check_targets(folder,result)
            observe(folder,case)
            verify()
        verify()
    observe(folder,'after')
    check_exes(folder)
    ensure_empty(folder)
    require(not MARK.exists(),'M cleanup not verified')
    print('M PASS observations=12 created=1536 default=0 unknown=1536 implicit=UNMEASURABLE cleanup=verified')


if __name__=='__main__':
    if sys.argv[1:]==['cleanup']:
        cleanup()
    elif len(sys.argv)==1:
        main()
    else:
        raise SystemExit('invalid mode')
