"""Linux research copy. No install into the user's game and no implicit model selection."""
import contextlib,fcntl,os,shutil,stat,subprocess as sp,tempfile
from pathlib import Path
import numpy as np
import bounded,game_deps as g,installer,trials
from game import proof
from game.instrument import wire
from identity import ROOT,HERE,WORK,atomic,candidate,digest,encode,pin_header,read,sha

SDK=WORK/'game'
NAMES={'neverball-s32','weights.g2','cpu'}
FILES=['game/bridge.cpp','game/target.h','game/filter.h','game/instrument.py','game/blocks.h',
       'game_deps.py','game-debian.json','runtime/cpu.cpp','runtime/model.h','bounded.py','installer.py',
       's32/identity.py','s32/package32.py']
def prepare_dir():
    if g.WORK.is_symlink() or WORK.is_symlink() or SDK.is_symlink():raise ValueError('linked work area')
    WORK.mkdir(exist_ok=True,parents=True,mode=0o700)
def new(prefix):
    prepare_dir()
    return Path(tempfile.mkdtemp(dir=WORK,prefix=prefix+'-'))

@contextlib.contextmanager
def lock(exclusive,key='client'):
    prepare_dir()
    fd=os.open(WORK/(key+'.lock'),os.O_NOFOLLOW|os.O_CREAT|os.O_RDWR,0o600)
    try:
        fcntl.flock(fd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)

def unique(text,before,after):
    if text.count(before)!=1:raise ValueError('unexpected G2 source '+before[:40])
    return text.replace(before,after)

def bridge():
    # Use the bounded writer for both long routes. Route 5 never toggles off.
    s=bounded.variant().replace('route==4&&!timing','(route==4||route==5)&&!timing')
    s=unique(s,'if(route==2)tap(key);','if(route==2||route==5)tap(key);')
    s=unique(s,'bool limit=activity>=duration','bool limit=(route==5?continuous:activity)>=duration')
    s=unique(s,'double start,previous','double continuous=0;\ndouble start,previous')
    s=unique(s,'activity+=dt;', 'activity+=dt; if(processed==frame)continuous+=dt;')
    s=unique(s,'g2::Model m(env("G2_MODEL"));','''require_model(env("G2_MODEL"));
            g2::Model m(env("G2_MODEL"));
            if (m.version!=2 || m.p.size()*4+20!=sizeof(lnr_expected) ||
                std::memcmp(m.p.data(),lnr_expected+20,m.p.size()*4)) throw std::runtime_error("weight mismatch");
            GLint draw=0,attach=0,samples=0;
            glGetIntegerv(GL_MAX_DRAW_BUFFERS,&draw);
            glGetIntegerv(GL_MAX_COLOR_ATTACHMENTS,&attach);
            glGetIntegerv(GL_MAX_TEXTURE_IMAGE_UNITS,&samples);
            std::cerr<<"limits "<<draw<<" "<<attach<<" "<<samples<<"\\n";
            if(draw<int(m.w/4)||attach<int(m.w/4)||samples<int(m.w/4+1))throw std::runtime_error("insufficient GL limits");''')
    s=unique(s,'ready=true;','''ready=true;
            std::cerr<<"LNR loaded "<<lnr_sha<<" "<<lnr_label<<" "<<m.w<<" "<<m.p.size()<<"\\n";''')
    s=unique(s,'processed=frame;','''if(!processed)std::cerr<<"LNR evaluated "<<lnr_sha<<" "<<frame<<"\\n";
            processed=frame;''')
    s=unique(s,'G2-%s %08x %s | frame %d | %s | %s",filter&&!filter->g?"F":"S",filter?filter->id:0,',
             'LNR %s %.12s %s | frame %d | %s | %s",lnr_label,lnr_sha,')
    s=unique(s,'if(ready)try{filter->resize(width,height);}', '''if(ready)try{
        if(filter->width!=width||filter->height!=height)
            std::cerr<<"LNR resize "<<width<<" "<<height<<"\\n";
        filter->resize(width,height);
    }''')
    # Keep expensive matching renders and readback entirely outside time trials.
    s=unique(s,'option("G2_TARGET")&&ready','(option("G2_TARGET")||route==6)&&ready')
    s=unique(s,'if(route==2||route==5)tap(key);','if(route==2||route==5||route==6)tap(key);')
    return '#include "pin.h"\n'+s

def location(name):
    candidate(name)
    return WORK/('installed-'+name)

def build_spec(name):
    r,p=candidate(name)
    hashes={f:sha(ROOT/f) for f in FILES}
    hashes['generated_bridge']=digest(bridge().encode())
    hashes['pin']=digest(pin_header(p,name).encode())
    return dict(candidate=r,game=g.REV,source=hashes,shader=hashes['game/filter.h'],
                runtime=hashes['runtime/model.h'],driver_path='OpenGL 3.3 compatibility',format=1)

def audit(name,current=True):
    home=location(name)
    if home.is_symlink() or not home.is_dir() or {p.name for p in home.iterdir()}!=NAMES|{'owner.json'}:
        raise ValueError('unowned or incomplete package')
    for p in home.iterdir():
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_uid!=os.getuid():raise ValueError('not a private regular file')
    value=read(home/'owner.json')
    if value['inode']!=home.stat().st_ino or value['owner']!='LNR-S32-local-v1':raise ValueError('foreign installation')
    spec=value['spec']
    if current and spec!=build_spec(name):raise ValueError('build changed')
    if spec['candidate']!=candidate(name)[0]:raise ValueError('candidate changed')
    files={k:sha(home/k) for k in sorted(NAMES)}
    if files!=value['files'] or files['weights.g2']!=spec['candidate']['sha256']:raise ValueError('installed identity')
    if value['package']!=digest(encode([spec,files])):raise ValueError('invalid receipt')
    return {k:v for k,v in value.items() if k!='inode'}

def install(name,offline=True):
    home=location(name)
    with lock(False):
        if home.exists():return audit(name)
    with lock(True):
        if home.exists():return audit(name)
        spec=build_spec(name)
        source=candidate(name)[1]
        g.ensure(SDK,offline)
        with tempfile.TemporaryDirectory(dir=WORK) as t:
            temp=Path(t)
            d=temp/'game'
            d.mkdir()
            (temp/'runtime').mkdir()
            for f in ('game/filter.h','game/target.h','game/blocks.h','runtime/model.h'):
                shutil.copyfile(ROOT/f,temp/f)
            (d/'pin.h').write_text(pin_header(source,name))
            (d/'bridge.cpp').write_text(bridge())
            tree=temp/'client'
            shutil.copytree(SDK/'upstream',tree)
            wire(tree)
            sp.run(['g++','-std=c++17','-pthread','-Wall','-O3','-c',d/'bridge.cpp','-o',tree/'lnr.o'],
                   check=True,env=g.env(SDK,temp/'compiler'))
            binary=g.build(SDK,tree,'lnr.o -pthread -lstdc++ -l:libX11.so.6')
            dest=temp/'install'
            dest.mkdir()
            shutil.copy2(binary,dest/'neverball-s32')
            shutil.copyfile(source,dest/'weights.g2')
            installer.build_cpu(dest/'cpu')
            files={k:sha(dest/k) for k in sorted(NAMES)}
            if build_spec(name)!=spec or files['weights.g2']!=spec['candidate']['sha256']:raise ValueError('build raced')
            atomic(dest/'owner.json',dict(inode=dest.stat().st_ino,owner='LNR-S32-local-v1',spec=spec,files=files,
                                         package=digest(encode([spec,files]))))
            dest.rename(home)
        return audit(name)

def rollback(name):
    with lock(True):
        home=location(name)
        if not home.exists() and not home.is_symlink():return 'absent'
        old=audit(name,False)
        for k in sorted(NAMES)+['owner.json']:(home/k).unlink()
        home.rmdir()
        return dict(removed=old['files'],package=old['package'])

def check_presentation(info,expected):
    on=[r for r in info['samples'] if r['active']]
    if (info['counts']['missed'] or info['errors'] or info['states']!=[False,True,False,True]
            or info['off_max'] or info['screen_max'] or info['captures']<63 or not on
            or min(info['inputs'],info['tick'])<=0 or max(info['z_range'],info['x_range'])<.01
            or any(r['model']!=expected or r['expected_max']>1 or r['zero_max'] for r in info['samples'])
            or any(r['corrected_visible']<64 for r in on)):
        raise ValueError('presentation or candidate mismatch')

def check_run(home,status,receipt,active=True):
    meta=status['run']
    model=receipt['spec']['candidate']
    sha256=model['sha256']
    log=(home/'run.log').read_text(errors='replace')
    if (meta['model']!=sha256 or meta['binary']!=receipt['files']['neverball-s32'] or status['errors']
            or 'LNR loaded '+sha256+' '+model['name']+' ' not in log or status['counts']['missed']
            or (active and ('LNR evaluated '+sha256+' ' not in log or not status['counts']['on']))
            or (not active and status['counts']['on'])):
        raise ValueError('selected/installed/loaded/evaluated mismatch')
    return dict(package=receipt['package'],selected=sha256,installed=receipt['files']['weights.g2'],
                loaded=sha256,evaluated=sha256 if active else None,
                limits=next(l for l in log.splitlines() if l.startswith('limits ')))

def inspect(home,pack,receipt):
    status=read(home/'stats.json')
    witness=check_run(home,status,receipt)
    model=pack/'weights.g2'
    info=trials.confirm(home,model,pack/'cpu')
    check_presentation(info,witness['selected'])
    # Independent equal-input F reference is diagnostic only. Never sent to the renderer.
    rows=proof.rows(home)
    for sample in info['samples']:
        if not sample['active']:continue
        row=rows[rows['frame']==sample['frame']][0]
        x,y,z,p=[proof.load(home,row,k) for k in 'XYZP']
        h,w,_=x.shape
        roi=np.s_[h//4:3*h//4,w//4:3*w//4]
        data=proof.floats(x).tobytes()
        f=sp.check_output([pack/'cpu',ROOT/'models/fast.g2',str(w),str(h)],input=data)
        control=proof.codes(np.frombuffer(f,'<f4').reshape(x.shape))
        visible=(y==z).all(-1)&(p==z).all(-1)&(x!=y).any(-1)
        diff=(np.abs(control.astype(int)-y)>1).any(-1)
        sample['visible_roi']=int(visible[roi].sum())
        sample['distinct_F_roi']=int((visible&diff)[roi].sum())
        if sample['distinct_F_roi']<64:raise ValueError('cannot distinguish F from candidate')
    info.update(run=status['run'],identity=witness)
    return info

def play(name,virtual,level='easy',size=None):
    if level not in ('easy','fence'):raise ValueError('level')
    pack=location(name)
    if not virtual and not os.getenv('DISPLAY'):raise RuntimeError('X11 required. Use --virtual for the private screen check.')
    with lock(False):
        receipt=audit(name)
        work=new('play')
        args=(pack/'neverball-s32',pack/'weights.g2',work/'play')
        if not virtual:
            trials.run(*args,0,size or (800,600),level='map-easy/'+level,sdk=SDK)
            return dict(closed=True,package=receipt['package'])
        with g.display(g.env(SDK,work/'server'),work/'xvfb',800,600) as display:
            trials.run(*args,3,size or (320,180),seconds=8,minimum=72,level='map-easy/'+level,
                       sdk=SDK,private_display=display,deadline=240)
        report=inspect(work/'play',pack,receipt)
        atomic(work/'proof.json',report)
        return dict(proof=str((work/'proof.json').relative_to(ROOT)),model=report['identity']['evaluated'],
                    count=report['captures'],max_screen=report['screen_max'],seconds=report['all_play']['seconds'])
