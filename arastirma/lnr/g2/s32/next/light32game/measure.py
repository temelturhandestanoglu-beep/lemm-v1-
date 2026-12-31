"""Diagnostic only. Run under the private test workspace using the local, offline SDK."""
from pathlib import Path
import hashlib, sys, subprocess as sp, shutil, tempfile, json, re
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
import game_deps as g
from game.instrument import wire
SDK=ROOT/'.work/lumen/game'
MODELS={'r17':ROOT/'s32/next/models/r17.lnr','s32':ROOT/'models/s32.g2','g32':ROOT/'s32/models/g32.g2','r32':ROOT/'s32/next/models/r32.lnr'}
PINS={'r17':'db229ea04f367f0a36c6ace9084771f88ab2f4969d32c4a533a33a46c42d2684','s32':'e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b',
      'g32':'6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe',
      'r32':'17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063'}
LEVELS=('easy','fence','maze')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sub(s,k,v):
    if s.count(k)!=1:raise ValueError(k)
    return s.replace(k,v)

CAPTURE=r"""
    capture=ready&&enabled&&(playCount==18||playCount==34||playCount==52);
    if(capture)try{
        snap('X');
        float before[7],after[7]; pair_camera(before);
        int t0=tick;
        auto take=[&](int light,int scale,char tag){
            lnr_native=light;lnr_lights=0;
            g2::capture_reference(frame,width,height,sceneTime,scale,tag);
            pair_camera(after);
            if(!std::equal(before,before+7,after)||tick!=t0||lnr_lights<1)
                throw std::runtime_error("nonstationary or inactive light");
        };
        take(0,1,'D');take(0,2,'L');take(1,1,'N');
        take(1,2,'T');take(1,2,'U');take(0,1,'E');
        snap('B');
        std::cerr<<"pair "<<playCount<<" "<<frame<<" "<<tick<<" "<<sceneTime;
        for(float v: before)std::cerr<<" "<<v;
        std::cerr<<"\n";
    }catch(const std::exception&e){lnr_native=0;fail(e.what());}
"""

def build(home):
    from native import sources
    if {k:sha(p) for k,p in MODELS.items()}!=PINS:raise ValueError('model SHA')
    raw=sources(MODELS['r32'],'r32')
    raw17=sources(MODELS['r17'],'r17')
    raw['runtime17/cpu.cpp']=raw17['runtime/cpu.cpp']
    raw['runtime17/model.h']=raw17['runtime/model.h']
    key='int w=width*scale,h=height*scale;'
    h=sub(raw['game/target.h'],key,key+"""
    GLint alphaBits=0;
    glGetIntegerv(GL_ALPHA_BITS,&alphaBits);""")
    key='glRenderbufferStorage(GL_RENDERBUFFER,GL_RGBA8,w,h);'
    raw['game/target.h']=sub(h,key,r"""
        glRenderbufferStorage(GL_RENDERBUFFER,alphaBits?GL_RGBA8:GL_RGB8,w,h);
        GLint stored=0;
        glGetRenderbufferParameteriv(GL_RENDERBUFFER,GL_RENDERBUFFER_ALPHA_SIZE,&stored);
        fprintf(stderr,"alpha bits %d %c %d %d\n",frame,tag,alphaBits,stored);""")
    cpp=raw['game/bridge.cpp']
    pos=cpp.index('    capture=diagnose')
    cpp=cpp[:pos]+CAPTURE+cpp[cpp.index('    if(enabled&&ready)',pos):]
    cpp=sub(cpp,'extern "C" void nr_scene','extern "C" {extern int lnr_native,lnr_lights; void pair_camera(float*);}\nextern "C" void nr_scene')
    raw['game/bridge.cpp']=cpp
    for k,v in raw.items():
        p=home/k;p.parent.mkdir(exist_ok=True);p.write_text(v)
    tree=home/'stage'
    tree.mkdir()
    for d in ('ball','putt','share','mk','scripts'):shutil.copytree(SDK/'stock'/d,tree/d)
    for f in ('Makefile','offline.o','neverball-version.txt','neverball-build.txt'):shutil.copyfile(SDK/'stock'/f,tree/f)
    wire(tree)
    p=tree/'ball/game_draw.c'
    s=sub(p.read_text(),'static void game_draw_light(', 'int lnr_native=0,lnr_lights=0;\nstatic void game_draw_light(')
    p.write_text(sub(s,'    light_conf();','''    light_conf();
    if (glIsEnabled(GL_LIGHT1)) ++lnr_lights;
    if (!lnr_native) glDisable(GL_LIGHT1);'''))
    with (tree/'ball/game_client.c').open('a') as f:
        f.write('\nvoid pair_camera(float*q){int i; for(i=0;i<3;i++){q[i]=gd.view.p[i];q[3+i]=gd.view.c[i];}q[6]=gd.fade_k;}\n')
    e=g.env(SDK,home/'builder')
    e['GIT_CEILING_DIRECTORIES']=str(home)
    sp.run(['g++','-std=c++17','-pthread','-O3','-c',home/'game/bridge.cpp','-o',tree/'probe.o'],env=e,check=True,cwd=home)
    cmd=['make','-j1','BUILD=release','ENABLE_FETCH=0','ENABLE_NLS=0',
        'SDL_CPPFLAGS=-D_REENTRANT','SDL_LIBS=-lSDL2','PNG_CPPFLAGS=','PNG_LIBS=-l:libpng16.so.16',
        'JPEG_CPPFLAGS=','JPEG_LIBS=-l:libjpeg.so.62','OGL_LIBS=-l:libGL.so.1',
        'OGG_LIBS=-l:libvorbisfile.so.3','neverball','LDFLAGS=offline.o probe.o -pthread -lstdc++ -l:libX11.so.6']
    result=sp.run(cmd,cwd=tree,env=e,capture_output=True)
    if result.returncode:raise ValueError(result.stderr.decode()[-1500:])
    for label,src in [('cpu',home/'runtime/cpu.cpp'),('cpu17',home/'runtime17/cpu.cpp'),('control',ROOT/'runtime/cpu.cpp')]:
        sp.run(['g++','-std=c++17','-O3','-ffp-contract=off',src,'-o',home/label],check=True,cwd=home,env=e)
    meta={k:sha(home/k) for k in [*raw,'stage/ball/game_draw.c','stage/ball/game_client.c','stage/neverball','cpu','cpu17','control']}
    meta.update({'lights':sha(SDK/'stock/data/lights.txt'),'geom':sha(tree/'share/geom.c'),'models':PINS})
    (home/'meta.json').write_text(json.dumps(meta))

def launch(home,folder,display,level):
    if (not Path(display['XAUTHORITY']).resolve().is_relative_to(home.resolve()) or
            not display['DISPLAY'].startswith(':') or display['LIBGL_ALWAYS_SOFTWARE']!='1'):
        raise ValueError('Isolated Xvfb required')
    e={k:v for k,v in g.env(SDK,folder).items() if not k.startswith(('G2_','LNR_'))}
    for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE'):
        e[k]=display[k]
    cfg=folder/'.neverball';cfg.mkdir()
    (cfg/'neverballrc').write_text('width 320\nheight 180\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    e.update(XDG_CACHE_HOME=str(home/'cache'),LP_NUM_THREADS='1',G2_ROUTE='2',G2_TIMING='0',G2_MIN='53',
             G2_MODEL=str(MODELS['r32']),G2_DEADLINE='45',G2_WIDTH='320',G2_HEIGHT='180',G2_SECONDS='0')
    with (folder/'run.log').open('xb') as f:
        sp.run([home/'stage/neverball','-d',SDK/'stock/data','-l','map-easy/'+level+'.sol'],
               cwd=folder,env=e,stdout=f,stderr=f,check=True,timeout=60)

def collect(home):
    with g.display(g.env(SDK,home/'server'),home/'display',800,600) as display:
        for level in LEVELS:
            launch(home,home/level,display,level)
            print(level, flush=True)

import numpy as np
from game.proof import codes, floats

def infer(home,name,x):
    model=MODELS[name]
    if sha(model)!=PINS[name]:raise ValueError('model changed')
    raw=sp.check_output([home/{'r32':'cpu','r17':'cpu17'}.get(name,'control'),model,'320','180'],
                        input=x.tobytes(),cwd=home,timeout=45)
    y=np.frombuffer(raw,'<f4').reshape(x.shape)
    if not np.isfinite(y).all() or y.min()<0 or y.max()>1:raise ValueError('bad output')
    return codes(y)

def evaluate(home,folder,line):
    play,frame,tick,scene_time,*cam=map(float,line.split()[1:])
    tags='XDLNTUEBY'
    paths={k:folder/f'{int(frame)}{k}.rgba' for k in tags}
    a={}
    for k,p in paths.items():
        scale=2 if k in 'LTU' else 1
        a[k]=np.fromfile(p,'u1').reshape(180*scale,320*scale,4)[::-1].copy()
    def diff(k,j):
        d=np.abs(a[k].astype('i2')-a[j])
        return [int(d[:,:,:3].max()),int(d[:,:,3].max())]
    checks={k:diff(*k) for k in ('XD','DE','XE','XB','TU','XY')}
    alphas=re.findall(r'^alpha bits '+str(int(frame))+r' ([A-Z]) (\d+) (\d+)$',(folder/'run.log').read_text(),re.M)
    checks['alpha_bits']={tag:[int(w),int(h)] for tag,w,h in alphas}
    checks['alpha_storage_ok']=(''.join(tag for tag,_,_ in alphas)=='DLNTUE' and
        len({w for _,w,h in alphas})==1 and all(w==h for _,w,h in alphas))
    for k in tags:
        checks[k+'_alpha_range']=[int(a[k][:,:,3].min()),int(a[k][:,:,3].max())]
    def lin(k):
        x=floats(a[k][:,:,:3])
        if k in 'TLU':return x.reshape(180,2,320,2,3).mean((1,3))
        return x
    x,l,t,n,y=map(lin,'XLTNY')
    cap=lambda d:np.abs(d).max(2)
    mask=(cap(t-l)>=.01)&(cap(l-x)<=.01)&(cap(t-n)<=.01)
    out={k:infer(home,k,x) for k in PINS}
    err=np.abs(out['r32'].astype('i2')-a['Y'][:,:,:3])
    checks.update(r32_rgb8_max=int(err.max()),r32_rgb8_mae=float(err.mean()))
    checks['valid']=(all(checks[k][0]==0 for k in ('XD','XE','XB','DE','TU')) and
                     checks['alpha_storage_ok'] and all(checks[k][1]==0 for k in ('XD','XE','XB','DE','TU','XY')) and
                     len(cam)==7 and cam[6]==0 and bool(mask.any()) and int(err.max())<=1)
    pred={'x':x,'r32':y,**{k:floats(out[k]) for k in ('r17','s32','g32')}}
    mean=lambda a:float(a.mean(dtype=np.float64)) if a.size else None
    mae=lambda diff:mean(np.abs(diff))
    stats={'N-X':mae(n-x),'T-L':mae(t-l),'N-X_rgb_mean':mean(n-x),
           'T-L_rgb_mean':mean(t-l),'interior_fraction':mean(mask)}
    for name,u in pred.items():
        for target,b in [('N',n),('L',l),('T',t)]:
            stats[name+'_'+target]=mae(u-b)
            stats[name+'_'+target+'_inside']=mae((u-b)[mask])
        stats[name+'_delta_mae']=mae((u-x)-(t-l))
        stats[name+'_delta_mean']=mean(u-x)
    return dict(level=folder.name,play=int(play),frame=int(frame),tick=int(tick),
                time=scene_time,eye_target_fade=cam,checks=checks,metrics=stats,
                sha256={k:sha(p) for k,p in paths.items()})

def aggregate(rows):
    if len(rows)!=9:return None
    for r in rows:
        c=r['checks']
        if not c['valid'] or not c['alpha_storage_ok'] or c['XY'][1]!=0 or c['r32_rgb8_max']>1:return None
        if r['eye_target_fade'][6] or set(c['alpha_bits'])!=set('DLNTUE'):return None
        if len({a for a,b in c['alpha_bits'].values()})!=1 or any(a!=b for a,b in c['alpha_bits'].values()):return None
        for k in ['XD','XE','XB','DE','TU']:
            if c[k]!=[0,0] or r['sha256'][k[0]]!=r['sha256'][k[1]]:return None
    def average(v):return {k:sum(a[k] for a in v)/len(v) for k in v[0]}
    per={}
    for level in LEVELS:
        part=[r for r in rows if r['level']==level]
        if [r['play'] for r in part]!=[18,34,52] or len({r['tick'] for r in part})!=3:return None
        per[level]=average([r['metrics'] for r in part])
    return {'levels':per,'mean':average(list(per.values()))}

def analyse(home,path):
    meta=json.loads((home/'meta.json').read_text())
    rows=[]
    for level in LEVELS:
        folder=home/level
        log=(folder/'run.log').read_text()
        if not re.search(r'^frames .* errors 0$',log,re.M):raise ValueError('runtime error')
        for line in log.splitlines():
            if line.startswith('pair '):rows.append(evaluate(home,folder,line))
    result=dict(open_dev=True,renderer='Mesa llvmpipe',pins=meta,
                plan_sha256=sha(Path(__file__).with_name('plan.md')),rows=rows,aggregate=aggregate(rows))
    with path.open('x') as f:json.dump(result,f,indent=1,allow_nan=False)

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('measure.py new-evidence.json')
    out=Path(sys.argv[1]).resolve()
    if out.exists():raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=ROOT/'.work/lumen') as d:
        home=Path(d)
        build(home)
        collect(home)
        analyse(home,out)
