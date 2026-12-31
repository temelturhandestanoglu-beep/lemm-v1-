"""Full-scene LNG3 v13/v14 high-resolution diagnostic. Private Xvfb only."""
from pathlib import Path
import argparse,csv,gzip,hashlib,json,re,shutil,subprocess as sp,sys,tempfile
import numpy as np

ROOT=Path.cwd().resolve() if (Path.cwd()/'s32/next/native.py').is_file() else Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
import game_deps as g
if __package__:
    from . import global_panel
else:
    import global_panel
from game.instrument import wire
SDK=ROOT/'.work/lumen/game'

HEADER=r'''
// Linux x64 SDL2 public SDL_SysWMinfo ABI, 64-byte union. Query only this SDL window.
struct XBinding{
    SDL_version ver;int subsystem;
    union{struct{void* dpy; unsigned long window;} x11; unsigned char data[64];};
};
static_assert(sizeof(XBinding)==72);
extern "C" int SDL_GetWindowWMInfo(SDL_Window*,XBinding*);
extern "C" int XGetGeometry(void*,unsigned long,unsigned long*,int*,int*,unsigned*,unsigned*,unsigned*,unsigned*);
extern "C" float probe_fade(void);
extern "C" unsigned probe_lost;
namespace {
bool live=option("LNR_LIVE")!=0,late=option("LNR_LATE")!=0,waitFade=option("LNR_FADE")!=0;
int highW=option("LNR_WIDTH"),highH=highW*9/16,paused=-1;
bool resumed=false,raised=false,lowered=false,again=false;
SDL_GLContext firstContext=nullptr;
void requestSize(int w,int h){
    std::cerr<<"request "<<frame<<" "<<w<<" "<<h<<"\n";
    SDL_SetWindowSize(window,w,h);
}
}
'''
DRIVE=r'''
    if(state==2&&live){
        if(playCount==2&&!raised){requestSize(highW,highH);raised=true;}
        if(playCount==4&&!lowered){requestSize(320,180);lowered=true;}
        if(playCount==5&&paused==-1){paused=frame;tap(SDLK_ESCAPE);}
        if(playCount==6&&!again){requestSize(highW,highH);again=true;}
    }
    if(state==5&&paused>=0&&!resumed&&frame>paused+1){
        std::cerr<<"resume "<<frame<<" "<<tick<<"\n";
        tap(SDLK_ESCAPE);resumed=true;
    }
    bool limit=playCount>=(live?7:4);
'''
PRIVATE=r'''
    if(capture && option("G2_PRIVATE_XVFB")){
        XBinding info={}; SDL_VERSION(&info.ver);
        if(!SDL_GetWindowWMInfo(window,&info)||info.subsystem!=2)throw std::runtime_error("not X11");
        auto* display=info.x11.dpy;
        int x=0,y=0,sw=0,sh=0,dw=0,dh=0;
        unsigned long root;unsigned pw,ph,border,depth;
        if(!XGetGeometry(display,info.x11.window,&root,&x,&y,&pw,&ph,&border,&depth)
            ||!pw||!ph||pw>2560||ph>1440||depth!=24)throw std::runtime_error("X geometry");
        SDL_GetWindowSize(window,&sw,&sh);
        SDL_GL_GetDrawableSize(window,&dw,&dh);
        GLint viewport[4];glGetIntegerv(GL_VIEWPORT,viewport);
        auto ctx=SDL_GL_GetCurrentContext();
        if(!firstContext)firstContext=ctx;
        std::cerr<<"sample "<<playCount<<" "<<frame<<" "<<tick<<" "<<probe_fade()<<" "<<probe_lost<<" "
                 <<width<<" "<<height<<" "<<sw<<" "<<sh<<" "<<dw<<" "<<dh<<" "<<pw<<" "<<ph<<" "
                 <<viewport[2]<<" "<<viewport[3]<<" "<<filter->width<<" "<<filter->height<<" "
                 <<(ctx==firstContext)<<" "<<glGetError()<<"\n";
        void* image=XGetImage(display,info.x11.window,0,0,pw,ph,0xffffff,2);
        if(!image)throw std::runtime_error("XGetImage");
        std::vector<unsigned char> rgb(pw*ph*4,255);
        for(unsigned j=0;j<ph;++j)for(unsigned i=0;i<pw;++i){
            unsigned long c=XGetPixel(image,i,ph-1-j);
            for(int k=0;k<3;++k)rgb[4*(j*pw+i)+k]=(c>>(16-8*k))&255;
        }
        XDestroyImage(image);
        std::ofstream(std::to_string(frame)+"P.rgba",std::ios::binary).write((char*)rgb.data(),rgb.size());
    }
'''


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def sub(s,a,b):
    if s.count(a)!=1:raise ValueError(a)
    return s.replace(a,b)


def patch_main(tree):
    main=tree/'ball/main.c'
    s=sub(main.read_text(),'curr_state()==&st_fail?4:0','curr_state()==&st_fail?4:curr_state()==&st_pause?5:0')
    s=sub(s,'if (0 < dt && dt < 1000)','if(dt>=1000)++probe_lost;\n        if (0 < dt && dt < 1000)')
    s=sub(s,'mainloop->now = now;',"""mainloop->now = now;
        /* Diagnostic only. After an upstream-rejected dt, allow one real 90 Hz tick.
           Never substitute a synthetic delta or convert the stall to gameplay time. */
        if(dt>=1000 && getenv("LNR_RECOVER"))SDL_Delay(12);""")
    s=sub(s,'int running = loop();',"""if(curr_state()==&st_play_ready && getenv("LNR_SKIP")){
        SDL_Event e={0};e.type=SDL_KEYDOWN;e.key.keysym.sym=SDLK_RETURN;
        e.key.state=SDL_PRESSED;SDL_PushEvent(&e);
        e.type=SDL_KEYUP;e.key.state=SDL_RELEASED;SDL_PushEvent(&e);
    }
    int running = loop();""")
    main.write_text('unsigned probe_lost=0;\n'+s)


def build(pack,home):
    from native import sources
    rec=json.loads((pack/'receipt.json').read_bytes())
    if set(rec['files'])!={'cpu','weights.lnr','neverball'} or rec['inode']!=pack.stat().st_ino:
        raise ValueError('unrecognized installation')
    expected=hashlib.sha256(json.dumps([rec['spec'],rec['files']],sort_keys=True,
                                     separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    if expected!=rec['package'] or rec['files']['weights.lnr']!=rec['spec']['sha256']:
        raise ValueError('bad installation receipt')
    for k,v in rec['files'].items():
        if sha(pack/k)!=v:raise ValueError('installed files changed')
    spec=rec['spec']
    for k in ['cpu','weights.lnr']:shutil.copyfile(pack/k,home/k)
    (home/'cpu').chmod(0o700)
    raw=sources(home/'weights.lnr',spec['name'])
    if {k:hashlib.sha256(v.encode()).hexdigest() for k,v in raw.items()}!=spec['source']:
        raise ValueError('export no longer matches installed package')
    cpp=raw['game/bridge.cpp']
    cpp=sub(cpp,'extern "C" void nr_poll',HEADER+'extern "C" void nr_poll')
    cpp=sub(cpp,'if(t-entered>.15&&!episode)','if(t-entered>.15&&!episode&&!(waitFade&&state==3&&probe_fade()>0.f))')
    cpp=cpp[:cpp.index('    bool limit=')]+DRIVE+cpp[cpp.index('    if(limit||t-start>'):]
    cpp=cpp[:cpp.index('    if(capture && option("G2_PRIVATE_XVFB"))')]+PRIVATE+cpp[cpp.index('    if(route){'):]
    cpp=sub(cpp,'window=SDL_GL_GetCurrentWindow();','window=SDL_GL_GetCurrentWindow();SDL_SetWindowPosition(window,8,8);')
    cpp=sub(cpp,"    snap('X');","    capture=playCount<=(live?7:4);snap('X');")
    cpp=sub(cpp,"nr_finish(){snap('Z');}", """nr_finish(){
        snap('Z');
        if(live&&late&&play&&playCount==4&&!lowered){
            requestSize(320,180);lowered=true;
        }
    }""")
    raw['game/bridge.cpp']=cpp
    for k,v in raw.items():
        p=home/k;p.parent.mkdir(exist_ok=True);p.write_text(v)
    tree=home/'stage'
    tree.mkdir()
    for d in ('ball','putt','share','mk','scripts'):shutil.copytree(SDK/'stock'/d,tree/d)
    for f in ('Makefile','offline.o','neverball-version.txt','neverball-build.txt'):shutil.copyfile(SDK/'stock'/f,tree/f)
    wire(tree)
    client=tree/'ball/game_client.c'
    with client.open('a') as f:f.write('\nfloat probe_fade(void){return gd.fade_k;}\n')
    patch_main(tree)
    e=g.env(SDK,home/'builder')
    e['GIT_CEILING_DIRECTORIES']=str(home)
    sp.run(['g++','-std=c++17','-pthread','-O3','-c',home/'game/bridge.cpp','-o',tree/'probe.o'],env=e,check=True,cwd=home)
    cmd=['make','-j1','BUILD=release','ENABLE_FETCH=0','ENABLE_NLS=0',
        'SDL_CPPFLAGS=-D_REENTRANT','SDL_LIBS=-lSDL2','PNG_CPPFLAGS=','PNG_LIBS=-l:libpng16.so.16',
        'JPEG_CPPFLAGS=','JPEG_LIBS=-l:libjpeg.so.62','OGL_LIBS=-l:libGL.so.1',
        'OGG_LIBS=-l:libvorbisfile.so.3','neverball','LDFLAGS=offline.o probe.o -pthread -lstdc++ -l:libX11.so.6']
    result=sp.run(cmd,cwd=tree,env=e,capture_output=True)
    if result.returncode:raise ValueError(result.stderr.decode()[-1500:])
    test=global_panel.compile_check(home) if spec['version'] in (13,14) else None
    return dict(spec=spec,package=rec['package'],global_meter=test,main=sha(tree/'ball/main.c'),modified_bridge=sha(home/'game/bridge.cpp'),
                executable=sha(tree/'neverball'),installed_binary=rec['files']['neverball'],cpu=sha(home/'cpu'))


def launch(home,folder,display,w,mode):
    if (not Path(display['XAUTHORITY']).resolve().is_relative_to(home.resolve()) or
            not display['DISPLAY'].startswith(':') or display['LIBGL_ALWAYS_SOFTWARE']!='1'):
        raise ValueError('Isolated Xvfb required')
    if mode not in ('skip','raw','guard','recover','late','safe') or w not in (1920,2560):
        raise ValueError('unplanned diagnostic')
    e={k:v for k,v in g.env(SDK,folder).items() if not k.startswith(('G2_','LNR_'))}
    for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE'):
        e[k]=display[k]
    live=mode in ('late','safe')
    a,b=(320,180) if live else (w,w*9//16)
    level='easy'
    cfg=folder/'.neverball';cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {a}\nheight {b}\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    e.update(XDG_CACHE_HOME=str(home/'cache'),LP_NUM_THREADS='1',G2_PRIVATE_XVFB='1',G2_ROUTE='2',G2_TIMING='0',
             G2_MODEL=str(home/'weights.lnr'),G2_DEADLINE='58',G2_WIDTH=str(a),G2_HEIGHT=str(b),
             LNR_LIVE=str(int(live)),LNR_LATE=str(int(mode=='late')),LNR_WIDTH=str(w),
             LNR_FADE=str(int(mode not in ('raw','skip'))))
    if mode=='skip':e['LNR_SKIP']='1'
    if mode in ('recover','safe','late'):e['LNR_RECOVER']='1'
    with (folder/'run.log').open('xb') as f:
        sp.run([home/'stage/neverball','-d',SDK/'stock/data','-l','map-easy/'+level+'.sol'],
               cwd=folder,env=e,stdout=f,stderr=f,check=True,timeout=70)


def panel(home,x,y,version):
    """Independent central CPU check, guard exceeds both 18 px and 30 px radii."""
    if version>=13:
        raise ValueError('Global model cannot use a cropped input')
    from game.proof import floats,codes
    h,w=x.shape[:2]
    cx,cy=w//2,h//2
    margin=36 if version>=9 else 24
    reach=48+margin
    side=str(2*reach)
    crop=x[cy-reach:cy+reach,cx-reach:cx+reach,:3]
    raw=sp.check_output([home/'cpu',home/'weights.lnr',side,side],input=floats(crop).tobytes(),timeout=15)
    estimate=codes(np.frombuffer(raw,'<f4').reshape(crop.shape))
    ref=y[cy-48:cy+48,cx-48:cx+48,:3]
    return int(np.abs(ref.astype('i2')-estimate[margin:-margin,margin:-margin]).max())


def scene_check(home,x,y,version):
    # Both models require the scene ratio evaluated from the complete input.
    if version not in (13,14):
        raise ValueError('Expected LNG3 v13/v14')
    return global_panel.measure(home,x,y)


def observe(home,folder,native,mode,w):
    log=(folder/'run.log').read_text(errors='replace')
    with (folder/'frames.csv').open() as f:
        rows=list(csv.DictReader(f))
    spec=native['spec'];tag=spec['sha256']
    play=[r for r in rows if int(r['play'])]
    active=next((r['frame'] for r in play if int(r['applied'])),None)
    end=re.findall(r'^frames (\d+) play (\d+) seconds [^ ]+ tick (\d+) initMs [^ ]+ errors 0$',log,re.M)
    if (len(end)!=1 or end[0][:2]!=(str(len(rows)),str(len(play))) or
        f"LNR loaded {tag} {spec['name']} {spec['width']} {spec['params']}" not in log or
        f'LNR evaluated {tag} {active}' not in log or 'G2 error:' in log or 'GL llvmpipe' not in log):
        raise ValueError('Missing model, log, software driver or counters')
    out=[]
    keys='ordinal frame tick fade lost width height sw sh dw dh xw xh vw vh fw fh context error'.split()
    for raw in log.splitlines():
        if not raw.startswith('sample '):continue
        obs={k:(float(v) if k=='fade' else int(v)) for k,v in zip(keys,raw.split()[1:],strict=True)}
        i,a,b=obs['frame'],obs['width'],obs['height']
        t=rows[i-1]
        on=bool(int(t['applied']))
        if i!=int(t['frame']) or obs['tick']!=int(t['tick']) or t['play']!='1' or t['on']!=t['applied']:
            raise ValueError('Contradictory evidence')
        sha256={}
        def data(key):
            path=folder/f'{i}{key}.rgba'
            sha256[key]=sha(path)
            shape=(obs['xh'],obs['xw']) if key=='P' else (b,a)
            return np.fromfile(path,dtype=np.uint8).reshape(*shape,4)[::-1]
        x,y,z,p=[data(k) for k in 'XYZP']
        aligned=all((obs[k+'w'],obs[k+'h'])==(a,b) for k in 'sdxvf')
        same=z.shape==p.shape
        u,v=min(len(z),len(p)),min(z.shape[1],p.shape[1])
        diff=abs(z[:u,:v,:3].astype('i2')-p[:u,:v,:3])
        delta=int(diff.max())
        black=not bool(x[:,:,:3].any())
        cpu=None
        if on:
            cpu,obs['scene_ratio']=scene_check(home,x,y,spec['version'])
        alpha=np.array_equal(x[:,:,3],y[:,:,3])
        s=np.s_[b//4:3*b//4,a//4:3*a//4,:3]
        center=int(((x[s]!=y[s]).any(2)&(z[s]==y[s]).all(2)).sum())
        valid=bool(not black and aligned and obs['context'] and not obs['error'] and
                   same and not delta and np.array_equal(z,p) and alpha and (cpu<=1 and center>=64 if on else np.array_equal(x,y)))
        obs.update(on=on,aligned=aligned,black=black,max_input=int(x[:,:,:3].max()),
            cpu_center_code=cpu,visible_center=center,xy_alpha=alpha,
            zp_rgba=bool(same and np.array_equal(z,p)),
            zp_rgb_max=delta if same else None,overlap_rgb_max=delta,
            overlap_error_pixels=int((diff!=0).any(2).sum()),hashes=sha256,valid=valid)
        out.append(obs)
    return summarize(mode,w,rows,play,out,log,sha(folder/'frames.csv'))


def summarize(mode,w,rows,play,out,log,trace):
    live=mode in ('late','safe')
    desired=[320,320,w,w,320,320,w] if live else [w]*4
    resume=next((int(s.split()[1]) for s in log.splitlines() if s.startswith('resume ')),None)
    back=next((r for r in out if resume and r['frame']>resume),None)
    oks=(len(play)==len(out) and not out[0]['on'] and [x['width'] for x in out]==desired and
         all(x['valid'] for x in out) and all(x['on'] for x in out[1:]) and
         len({r['tick'] for r in out if r['on'] and r['tick']>0 and r['width']==w})>=2 and (not live or back and back['valid'] and back['ordinal']==6))
    return dict(mode=mode,size=[w,w*9//16],trace_sha=trace,present=len(rows),play=len(play),
                resume=resume,first_resumed=back['frame'] if back else None,
                driver=next(s for s in log.splitlines() if s.startswith('GL llvmpipe')),
                samples=out,all_checked=bool(oks),hardware=None,performance=None,
                transitions=[s for s in log.splitlines() if s.startswith(('LNR resize','resume ','request ','toggle '))])


PLAN=[('skip',2560),('recover',2560),('late',1920),('safe',1920),('recover',1920),('safe',2560)]
SCOPE='isolated Xvfb llvmpipe, diagnostic build, neither display nor timing acceptance'


def collect(pack,out,plan=PLAN):
    pack=g.private(Path(pack).absolute())
    out=g.private(Path(out).absolute())
    out.mkdir(exist_ok=False,parents=True,mode=0o700)
    def save(label,data):
        with (out/(label+'.json')).open('x') as f:
            json.dump(data,f,indent=2,allow_nan=False)
            f.write('\n')
    save('plan',dict(scope=SCOPE,helper=sha(Path(global_panel.__file__)),script=sha(Path(__file__)),trials=plan))
    with tempfile.TemporaryDirectory(dir=out) as temp:
        home=Path(temp)
        compiled=build(pack,home)
        save('build',compiled)
        with g.display(g.env(SDK,home/'server'),home/'display',2640,1500) as display:
            for mode,w in plan:
                with tempfile.TemporaryDirectory(dir=home) as t:
                    label=mode+str(w)
                    folder=Path(t)
                    if shutil.disk_usage(home).free<330*1024**2:
                        raise RuntimeError('insufficient private capture space')
                    try:
                        launch(home,folder,display,w,mode)
                        record=observe(home,folder,compiled,mode,w)
                        save(label,record)
                        print(label,record['all_checked'],flush=True)
                    except (ValueError,RuntimeError,OSError,sp.SubprocessError) as error:
                        save(label+'-failure',dict(error=type(error).__name__,scope=SCOPE))
                        raise


import contextlib,time


@contextlib.contextmanager
def locked(client):
    deadline=time.monotonic()+600
    while True:
        with contextlib.ExitStack() as stack:
            try:
                stack.enter_context(client.exclusive())
            except BlockingIOError:
                if time.monotonic()>=deadline:
                    raise
                time.sleep(1)
                continue
            yield
            return


def run(pack,out):
    import client
    pack=g.private(Path(pack).absolute())
    out=g.private(Path(out).absolute())
    with locked(client):
        name=json.loads((pack/'receipt.json').read_bytes())['spec']['name']
        if not re.fullmatch('[a-zA-Z0-9_-]{1,40}',name):
            raise ValueError('candidate')
        model=ROOT/'s32/next/models'/(name+'.lnr')
        checked,receipt=client.audit(model)
        if checked!=pack or receipt['spec']['version'] not in (13,14):
            raise ValueError('verified LNG3 v13 or v14 installation required')
        collect(pack,out)
        if client.audit(model)!=(checked,receipt):
            raise ValueError('installation changed')
    def read(stem):return json.loads((out/(stem+'.json')).read_bytes())
    runs={k+str(w):read(k+str(w)) for k,w in PLAN}
    result=dict(plan=read('plan'),build=read('build'),runs=runs,exclusive=True,
                source_window='X11 RGB via XGetImage, P alpha fixed at 255',
                receipt_verified_before_after=True,hardware=None,performance=None)
    if result['build']['spec']!=receipt['spec'] or result['build']['package']!=receipt['package']:
        raise ValueError('wrong evidence')
    raw=json.dumps(result,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
    if bytes(str(ROOT),'utf-8') in raw:
        raise ValueError('private paths in result')
    with (out/(name+'-high.json.gz')).open('xb') as f:
        f.write(gzip.compress(raw,mtime=0))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('installation')
    p.add_argument('output')
    a=p.parse_args()
    run(a.installation,a.output)
