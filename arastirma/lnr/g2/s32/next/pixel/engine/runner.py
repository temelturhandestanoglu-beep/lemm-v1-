"""Isolated Linux build. No writes under the legacy SDK or stock game."""
import contextlib,fcntl,hashlib,json,os,re,shutil,subprocess as sp,tempfile
from pathlib import Path
import game_deps as g
from win.model_id import parse
from .native_pixel import ROOT,sources,unique

WORK=ROOT/'.work/pixel/engine/.tmp'
SDK=ROOT/'.work/lumen/game'
FILES=('weights.lnr','neverball','cpu')
SETTINGS=dict(key='F3',start='off',color='linear Rec.709 via SDR sRGB8',passes=1,
              inference='local FP32',history=False,generated_frames=False,hud='after',alpha='unchanged')
def digest(data):return hashlib.sha256(data).hexdigest()
def sha(p):return digest(p.read_bytes())
def encode(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()

@contextlib.contextmanager
def lock(shared=False):
    g.private(WORK).mkdir(exist_ok=True,parents=True,mode=0o700)
    fd=os.open(WORK/'install.lock',os.O_NOFOLLOW|os.O_CREAT|os.O_RDWR,0o600)
    try:
        fcntl.flock(fd,(fcntl.LOCK_SH if shared else fcntl.LOCK_EX)|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)

def local_sources(model,label):
    src=sources(model,label)
    h=src['game/target.h']
    key='int w=width*scale,h=height*scale;'
    h=unique(h,key,key+'GLint alpha=0;glGetIntegerv(GL_ALPHA_BITS,&alpha);')
    h=unique(h,'GL_RENDERBUFFER,GL_RGBA8,w,h);','GL_RENDERBUFFER,alpha?GL_RGBA8:GL_RGB8,w,h);')
    src['game/target.h']=h
    cpp=src['game/bridge.cpp']
    # Readback and matched redraws only in diagnostics. Observe the first post-toggle frame.
    cpp=unique(cpp,'(option("G2_TARGET")||route==6)','(option("G2_TARGET")||route==6||diagnose)')
    start=cpp.index('    capture=diagnose')
    end=cpp.index('    bool target=',start)
    cpp=cpp[:start]+'''    capture=diagnose&&(playCount<=3||playCount==7||playCount==24||
        playCount==41||playCount==53||playCount==60||playCount==160);
'''+cpp[end:]
    src['game/bridge.cpp']=cpp
    return src

def copy_tree(tree):
    index=(SDK/'tree.json').read_bytes()
    if g.tree_hash(index)!=g.TREE:raise ValueError('Neverball tree')
    entries=g.selected(json.loads(index))
    names=('Makefile','neverball-version.txt','neverball-build.txt','ball','share','putt','mk','scripts')
    tree.mkdir()
    for name,key in entries.items():
        if name.split('/')[0] not in names:continue
        body=g.private(SDK/'upstream'/name).read_bytes()
        if hashlib.sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()!=key:raise ValueError('upstream changed')
        dest=tree/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(body)
        if name.startswith('scripts/'):dest.chmod(0o700)

def objects(tree):
    # Optional local cache for the exact previous stock binary. Modified units always rebuild.
    base=SDK/'stock'
    files={p.relative_to(base).as_posix():sha(p)
           for folder in ('ball','putt','share') for p in (base/folder).glob('*.o')
           if p.stem not in ('game_client','game_server','game_draw','main','st_play') and not p.is_symlink()}
    h=digest(encode(files))
    if h=='bc6be87914d511c55e2b5b18fe4e74ae02dcdc33f98e9ee2e7257c18668a4121':
        for name,key in files.items():
            shutil.copyfile(base/name,tree/name)
            if sha(tree/name)!=key:raise ValueError('cache changed')
        return h
    return None

def build(temp,src,dest):
    from game.instrument import wire
    for k,v in src.items():
        f=temp/k
        f.parent.mkdir(exist_ok=True)
        f.write_text(v)
    tree=temp/'stage'
    copy_tree(tree)
    wire(tree)
    cached=objects(tree)
    env=g.env(SDK,temp/'builder')
    env.update(GIT_CEILING_DIRECTORIES=str(temp))
    c=['g++','-std=c++17','-pthread','-O3','-ffp-contract=off']
    sp.run(c+[temp/'runtime/cpu.cpp','-o',dest/'cpu'],env=env,cwd=temp,check=True)
    sp.run(c+['-c',temp/'game/bridge.cpp','-o',tree/'pixel.o'],env=env,cwd=temp,check=True)
    (tree/'offline.c').write_text('unsigned long FETCH_EVENT = ~0UL;\n')
    sp.run(['cc','-c','offline.c','-o','offline.o'],cwd=tree,env=env,check=True)
    cmd=['make','-j1','BUILD=release','ENABLE_FETCH=0','ENABLE_NLS=0',
        'SDL_CPPFLAGS=-D_REENTRANT','SDL_LIBS=-lSDL2','PNG_CPPFLAGS=','PNG_LIBS=-l:libpng16.so.16',
        'JPEG_CPPFLAGS=','JPEG_LIBS=-l:libjpeg.so.62','OGL_LIBS=-l:libGL.so.1',
        'OGG_LIBS=-l:libvorbisfile.so.3','neverball','LDFLAGS=offline.o pixel.o -pthread -lstdc++ -l:libX11.so.6']
    r=sp.run(cmd,cwd=tree,env=env,capture_output=True)
    if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-2000:])
    shutil.copy2(tree/'neverball',dest/'neverball')
    return cached

def spec_for(model,label,src):
    s=parse(model.read_bytes(),label)
    return dict(s,source={k:digest(v.encode()) for k,v in src.items()},rev=g.REV,
        tree=g.TREE,build=sha(Path(__file__)),settings=SETTINGS,wire=sha(ROOT/'game/instrument.py'))

def name_for(spec):
    return 'pixel-'+spec['sha256']+'-'+digest(encode(spec))[:16]

def verify(home):
    home=g.private(Path(home))
    if home.parent!=WORK or not home.is_dir() or home.stat().st_uid!=os.getuid():
        raise ValueError('installation location')
    if set(x.name for x in home.iterdir())!=set(FILES)|{'receipt.json'}:raise ValueError('foreign files')
    for p in home.iterdir():
        if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 or p.stat().st_uid!=os.getuid():
            raise ValueError('file ownership')
    receipt=json.loads((home/'receipt.json').read_bytes())
    spec=receipt['spec']
    files={k:sha(home/k) for k in FILES}
    if (receipt['owner']!='pixel-linux-1' or spec['settings']!=SETTINGS or spec['rev']!=g.REV or
        receipt['inode']!=home.stat().st_ino or home.name!=name_for(spec) or files!=receipt['files'] or
        files['weights.lnr']!=spec['sha256'] or digest(encode([spec,files]))!=receipt['package']):
        raise ValueError('receipt mismatch')
    return receipt

def install(model_path,label=None):
    p=Path(model_path)
    label=label or p.stem
    with lock():
        src=local_sources(p,label)
        spec=spec_for(p,label,src)
        out=WORK/name_for(spec)
        if not out.exists():
            with tempfile.TemporaryDirectory(dir=WORK) as d:
                root=Path(d)
                dest=root/'output'
                dest.mkdir()
                cached=build(root,src,dest)
                shutil.copyfile(p,dest/'weights.lnr')
                files={k:sha(dest/k) for k in FILES}
                if files['weights.lnr']!=spec['sha256']:raise ValueError('model changed')
                (dest/'receipt.json').write_bytes(encode(dict(owner='pixel-linux-1',cache=cached,inode=dest.stat().st_ino,
                    files=files,spec=spec,package=digest(encode([spec,files])))))
                dest.rename(out)
        if verify(out)['spec']!=spec:raise ValueError('profile conflict')
        return out

def rollback(home):
    home=Path(home)
    with lock():
        receipt=verify(home)
        for name in (*FILES,'receipt.json'):(home/name).unlink()
        home.rmdir()
        return receipt['package']
