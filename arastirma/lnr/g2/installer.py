"""Local build from pins. The private test client and game data never enter the repository."""
import contextlib,fcntl,hashlib,json,os,shutil,stat,subprocess as sp,tempfile,time
from pathlib import Path
import game_deps as deps
from game.instrument import wire

BASE=deps.G2
WORK=deps.WORK
LIVE=WORK/'portable'
NAMES={'neverball-g2','fast.g2','g2cpu'}

def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def standard_model():
    model=BASE/'models/fast.g2'
    if sha(model)!=json.loads((BASE/'models/fast.json').read_text())['sha256']:raise ValueError('wrong fast model')
    return model
def source_id():
    names=('game/instrument.py','game/bridge.cpp','game/filter.h','game/target.h','runtime/model.h',
           'runtime/cpu.cpp','game_deps.py','game-debian.json','models/fast.g2')
    return hashlib.sha256(''.join(sha(BASE/n) for n in names).encode()).hexdigest()

@contextlib.contextmanager
def locked(exclusive):
    deps.private(WORK).mkdir(exist_ok=True,mode=0o700)
    lock=os.open(WORK/'package.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
        yield
    finally:os.close(lock)

def audit(live=LIVE,check_src=True):
    live=deps.private(live)
    if not live.is_dir() or {p.name for p in live.iterdir()}!=NAMES|{'owner.json'}:raise ValueError('unowned file or incomplete package')
    for path in live.iterdir():
        status=path.lstat()
        if not stat.S_ISREG(status.st_mode) or status.st_nlink!=1 or status.st_uid!=os.getuid():raise ValueError('not a private regular file')
    d=json.loads((live/'owner.json').read_text())
    if d['owner']!='LNR-G2-local-v1' or set(d['files'])!=NAMES or d['directory_inode']!=live.stat().st_ino:
        raise ValueError('not the owned install')
    for name in NAMES:
        if sha(live/name)!=d['files'][name]:raise ValueError('changed '+name)
    if check_src and (source_id()!=d['source'] or d['files']['fast.g2']!=sha(standard_model())):raise ValueError('build differs from source')
    return d
def rollback():
    with locked(True):
        if not LIVE.exists() and not LIVE.is_symlink():return 'absent'
        audit(LIVE,False)
        for name in sorted(NAMES)+['owner.json']:(LIVE/name).unlink()
        LIVE.rmdir()
        return 'removed only verified package files'

def build_cpu(out):
    sp.run(['g++','-O3','-std=c++17',str(BASE/'runtime/cpu.cpp'),'-o',out],check=True)
def build_game(tree):
    tree=deps.private(tree)
    if tree.exists():raise FileExistsError(tree)
    shutil.copytree(deps.ROOT/'upstream',tree)
    wire(tree)
    e=deps.env(deps.ROOT,deps.ROOT/'builder')
    sp.run(['g++','-std=c++17','-Wall','-O3','-c',BASE/'game/bridge.cpp','-o',tree/'nr.o'],env=e,check=True)
    return deps.build(deps.ROOT,tree,'nr.o -lstdc++ -l:libX11.so.6')
def prepare(offline=False):
    # A complete, immutable package may have multiple isolated readers.
    # Both creation and removal still require exclusive access.
    with locked(False):
        if LIVE.exists():return audit()
    with locked(True):
        if LIVE.exists():return audit()
        deps.ensure(offline=offline)
        with tempfile.TemporaryDirectory(prefix='assemble-',dir=WORK) as tmp:
            package=Path(tmp)/'installation'
            package.mkdir()
            compiled=build_game(Path(tmp)/'client')
            shutil.copy2(compiled,package/'neverball-g2')
            shutil.copyfile(standard_model(),package/'fast.g2')
            build_cpu(package/'g2cpu')
            record=dict(owner='LNR-G2-local-v1',source=source_id(),directory_inode=package.stat().st_ino,
                        files={name:sha(package/name) for name in sorted(NAMES)},revision=deps.REV)
            (package/'owner.json').write_text(json.dumps(record,indent=2)+'\n')
            audit(package)
            package.rename(LIVE)
        return audit()

def diagnose(binary,model,folder,display,key='F3',level='map-easy/easy'):
    import trials
    # Toggle at 6, 40 and 52. Keep all 63 observations even on a slow driver.
    return trials.run(binary,model,folder,route=3,minimum=72,private_display=display,key=key,level=level)

def session(virtual=False,offline=False,key='F3',level='map-easy/easy'):
    if not virtual and not os.environ.get('DISPLAY'):
        raise RuntimeError('X11 DISPLAY required for interactive play. Use --virtual to run the diagnostic on Xvfb.')
    if key not in ('F1','F2','F3'):raise ValueError('key')
    if level not in ('map-easy/easy','map-easy/fence'):raise ValueError('level')
    prepare(offline)
    import trials
    with locked(False):
        audit()
        binary=LIVE/'neverball-g2'
        model=LIVE/'fast.g2'
        if virtual:
            path=Path(tempfile.mkdtemp(prefix='toggle-',dir=WORK))
            with deps.display(deps.env(deps.ROOT,path/'server'),path/'xvfb',800,600) as env:
                diagnose(binary,model,path/'play',env,key,level)
            r=trials.confirm(path/'play',model,LIVE/'g2cpu')
            (path/'proof.json').write_text(json.dumps(r,indent=2)+'\n')
            return dict(check='presented',model=sha(model),states=r['states'],max_screen=r['screen_max'],
                        count=r['captures'],proof=str(path.relative_to(BASE)/'proof.json'))
        with tempfile.TemporaryDirectory(dir=WORK,prefix='user-test-') as home:
            trials.run(binary,model,Path(home)/'profile',route=0,size=(800,600),key=key,level=level)
            return 'isolated session closed'

def stock_probe():
    """Re-open the uninstrumented game in another profile, using native game input."""
    if LIVE.exists():raise ValueError('rollback must precede this check')
    src=deps.ROOT/'stock/neverball'
    folder=Path(tempfile.mkdtemp(prefix='stock-check-',dir=WORK))
    home=folder/'home'
    e=deps.env(deps.ROOT,home)
    cfg=home/'.neverball';cfg.mkdir()
    (cfg/'neverballrc').write_text('width 320\nheight 180\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    with deps.display(e,folder/'xvfb',800,600) as env,(folder/'output.log').open('xb') as log:
        proc=sp.Popen([src,'-d',deps.ROOT/'stock/data','-l','map-easy/easy.sol'],env=env,cwd=home,stdout=log,stderr=sp.STDOUT)
        def xdo(*args):
            return sp.check_output(['xdotool',*args],env=env,timeout=15).decode().strip()
        try:
            win=xdo('search','--sync','--onlyvisible','--name','Neverball').splitlines()[0]
            xdo('windowfocus',win);time.sleep(2)
            xdo('key','Return');time.sleep(3)
            xdo('key','F12');xdo('keydown','Up');time.sleep(.5);xdo('keyup','Up');xdo('keydown','d')
            time.sleep(.8);xdo('keyup','d');xdo('key','F12');time.sleep(1)
            title=xdo('getwindowname',win)
            shots=sorted((cfg/'Screenshots').glob('*.png'))
            if len(shots)!=2 or sha(shots[0])==sha(shots[1]) or 'G2-' in title:raise RuntimeError('stock input check failed')
            return dict(stock_sha=sha(src),title=title,frames=[sha(p) for p in shots],
                        rollback=not LIVE.exists(),instrumented_symbol=b'nr_scene' in sp.check_output(['nm',src]))
        finally:
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=10)
