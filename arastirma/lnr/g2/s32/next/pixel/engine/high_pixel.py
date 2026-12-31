"""Matched high-resolution presentation diagnostics. Private Linux Xvfb only."""
from pathlib import Path
import csv,os,struct,subprocess as sp,tempfile,re
import numpy as np
from . import runner as e
from high import high_probe14 as h
from game.instrument import wire
from game import proof
import client
PLAN=((2560,'skip'),(2560,'late'),(1920,'recover'),(2560,'recover'),(1920,'safe'),(2560,'safe'))
STREAM=r"""
void bytes_out(const void* v,size_t n){
    int fd=option("LNR_FD",-1);
    if(fd<3)throw std::runtime_error("private diagnostic fd");
    auto p=(const char*)v;
    while(n){
        auto done=::write(fd,p,n);
        if(done<=0)throw std::runtime_error("capture write");
        p+=done;n-=done;
    }
}
void capture_rgba(char name,const std::vector<unsigned char>& v){
    int header[]={frame,playCount,tick,name,(int)v.size()};
    bytes_out(header,sizeof header);
    bytes_out(v.data(),v.size());
}
"""

def build(pack,root):
    rec=e.verify(pack)
    spec=rec['spec']
    raw=e.local_sources(pack/'weights.lnr',spec['name'])
    if e.spec_for(pack/'weights.lnr',spec['name'],raw)!=spec:raise ValueError('different source')
    cpp=raw['game/bridge.cpp']
    cpp=h.sub(cpp,'extern "C" void nr_poll',h.HEADER+'extern "C" void nr_poll')
    cpp=h.sub(cpp,'if(t-entered>.15&&!episode)','if(t-entered>.15&&!episode&&!(waitFade&&state==3&&probe_fade()>0.f))')
    cpp=cpp[:cpp.index('    bool limit=')]+h.DRIVE+cpp[cpp.index('    if(limit||t-start>'):]
    cpp=cpp[:cpp.index('    if(capture && option("G2_PRIVATE_XVFB"))')]+h.PRIVATE+cpp[cpp.index('    if(route){'):]
    cpp=h.sub(cpp,'window=SDL_GL_GetCurrentWindow();','window=SDL_GL_GetCurrentWindow();SDL_SetWindowPosition(window,8,8);')
    cpp=h.sub(cpp,"    snap('X');","    capture=playCount<=(live?7:4);snap('X');")
    cpp=h.sub(cpp,"nr_finish(){snap('Z');}", """nr_finish(){
        snap('Z');
        if(live&&late&&play&&playCount==4&&!lowered){
            requestSize(320,180);lowered=true;
        }
    }""")
    cpp=h.sub(cpp,'void snap(char name){',STREAM+'void snap(char name){')
    cpp=h.sub(cpp,'std::ofstream(std::to_string(frame)+name+".rgba",std::ios::binary).write((char*)buf.data(),buf.size());','capture_rgba(name,buf);')
    cpp=h.sub(cpp,'std::ofstream(std::to_string(frame)+"P.rgba",std::ios::binary).write((char*)rgb.data(),rgb.size());',"capture_rgba('P',rgb);")
    raw['game/bridge.cpp']=cpp
    for k,v in raw.items():
        p=root/k;p.parent.mkdir(exist_ok=True);p.write_text(v)
    tree=root/'stage'
    e.copy_tree(tree)
    wire(tree)
    e.objects(tree)
    with (tree/'ball/game_client.c').open('a') as f:f.write('\nfloat probe_fade(void){return gd.fade_k;}\n')
    h.patch_main(tree)
    env=e.g.env(e.SDK,root/'builder')
    env['GIT_CEILING_DIRECTORIES']=str(root)
    sp.run(['g++','-std=c++17','-pthread','-O3','-ffp-contract=off','-c',root/'game/bridge.cpp','-o',tree/'probe.o'],env=env,check=True,cwd=root)
    (tree/'offline.c').write_text('unsigned long FETCH_EVENT = ~0UL;\n')
    sp.run(['cc','-c','offline.c','-o','offline.o'],cwd=tree,env=env,check=True)
    cmd=['make','-j1','BUILD=release','ENABLE_FETCH=0','ENABLE_NLS=0',
        'SDL_CPPFLAGS=-D_REENTRANT','SDL_LIBS=-lSDL2','PNG_CPPFLAGS=','PNG_LIBS=-l:libpng16.so.16',
        'JPEG_CPPFLAGS=','JPEG_LIBS=-l:libjpeg.so.62','OGL_LIBS=-l:libGL.so.1',
        'OGG_LIBS=-l:libvorbisfile.so.3','neverball','LDFLAGS=offline.o probe.o -pthread -lstdc++ -l:libX11.so.6']
    result=sp.run(cmd,cwd=tree,env=env,capture_output=True)
    if result.returncode:raise ValueError(result.stderr.decode()[-1500:])
    return dict(package=rec['package'],sha=spec['sha256'],name=spec['name'],
        shader=spec['source']['game/filter.h'],bridge=e.sha(root/'game/bridge.cpp'),
        main=e.sha(tree/'ball/main.c'),exe=e.sha(tree/'neverball'),cpu=e.sha(pack/'cpu'))

def launch(pack,root,folder,disp,width,mode,stream):
    if (not Path(disp['XAUTHORITY']).resolve().is_relative_to(root.resolve()) or
            not disp['DISPLAY'].startswith(':') or disp['LIBGL_ALWAYS_SOFTWARE']!='1'):
        raise ValueError('Isolated Xvfb required')
    env={k:v for k,v in e.g.env(e.SDK,folder).items() if not k.startswith(('G2_','LNR_'))}
    for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE'):env[k]=disp[k]
    live=mode in ('late','safe')
    w,b=(320,180) if live else (width,width*9//16)
    cfg=folder/'.neverball';cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {w}\nheight {b}\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    env.update(XDG_CACHE_HOME=str(root/'cache'),LP_NUM_THREADS='1',G2_PRIVATE_XVFB='1',G2_ROUTE='2',G2_TIMING='0',
               G2_MODEL=str(pack/'weights.lnr'),G2_DEADLINE='90',G2_WIDTH=str(w),G2_HEIGHT=str(b),
               LNR_LIVE=str(int(live)),LNR_LATE=str(int(mode=='late')),LNR_WIDTH=str(width),
               LNR_FADE=str(int(mode!='skip')),LNR_FD=str(stream.fileno()))
    if mode=='skip':env['LNR_SKIP']='1'
    if mode in ('recover','safe','late'):env['LNR_RECOVER']='1'
    with (folder/'run.log').open('xb') as log:
        sp.run([root/'stage/neverball','-d',e.SDK/'stock/data','-l','map-easy/easy.sol'],cwd=folder,env=env,
               pass_fds=(stream.fileno(),),stdout=log,stderr=log,check=True,timeout=110)

def check_cpu(pack,x,y,full):
    h,w=x.shape[:2]
    if not full:
        a,b=h//2,w//2
        x,y=[v[a-78:a+78,b-78:b+78]for v in (x,y)]
    v,u=x.shape[:2]
    cpu=sp.check_output([pack/'cpu',pack/'weights.lnr',str(u),str(v)],
                         input=proof.floats(x[:,:,:3]).tobytes(),timeout=180)
    out=np.frombuffer(cpu,'<f4').reshape(v,u,3)
    if not np.isfinite(out).all():raise ValueError('nonfinite')
    diff=abs(proof.codes(out).astype('i2')-y[:,:,:3]).max(2)
    def peak(area):return int(area.max()) if area.size else None
    values=dict(center=peak(diff[v//2-48:v//2+48,u//2-48:u//2+48]))
    if full:
        gx=abs(x[1:,1:,:3].astype('i2')-x[1:,:-1,:3]).max(2)
        gy=abs(x[1:,1:,:3].astype('i2')-x[:-1,1:,:3]).max(2)
        high=np.maximum(gx,gy)>=64
        values.update(all=peak(diff),borders=max(peak(diff[[0,-1]]),peak(diff[:,[0,-1]])),
            corners=peak(diff[np.ix_([0,v-1],[0,u-1])]),seams=max(peak(diff[::32]),peak(diff[:,::32])),
            high_contrast=peak(diff[1:,1:][high]),contrast_pixels=int(high.sum()))
    return values

def observe(pack,folder,mode,width,stream,meta):
    log=(folder/'run.log').read_text(errors='replace')
    with (folder/'frames.csv').open() as f:rows=list(csv.DictReader(f))
    play=[r for r in rows if int(r['play'])]
    active=next((r['frame']for r in play if int(r['applied'])),None)
    ending=re.findall(r'^frames (\d+) play (\d+) seconds [^ ]+ tick (\d+) initMs [^ ]+ errors 0$',log,re.M)
    if (len(ending)!=1 or ending[0][:2]!=(str(len(rows)),str(len(play))) or
        'LNR loaded '+meta['sha']+' '+meta['name']+' ' not in log or
        'LNR evaluated '+meta['sha']+' '+str(active) not in log or
        'G2 error:' in log or 'GL llvmpipe' not in log):raise ValueError('driver or counters')
    stream.seek(0)
    records=[]
    names='ordinal frame tick fade lost width height sw sh dw dh xw xh vw vh fw fh context error'.split()
    for raw in log.splitlines():
        if not raw.startswith('sample '):continue
        obs={k:float(v)if k=='fade'else int(v)for k,v in zip(names,raw.split()[1:],strict=True)}
        i,w,b=obs['frame'],obs['width'],obs['height']
        row=rows[i-1]
        if (int(row['frame'])!=i or int(row['tick'])!=obs['tick'] or row['play']!='1'
            or row['on']!=row['applied'] or int(row['w'])!=w or int(row['h'])!=b
            or obs['ordinal']!=len(records)+1):raise ValueError('presentation mismatch')
        hashes={}
        def load(key):
            shape=(obs['xh'],obs['xw'])if key=='P' else (b,w)
            count=shape[0]*shape[1]*4
            if struct.unpack('<5i',stream.read(20))!=(i,obs['ordinal'],obs['tick'],ord(key),count):
                raise ValueError('sample binding')
            data=stream.read(count)
            hashes[key]=e.digest(data)
            return np.frombuffer(data,'u1').reshape(*shape,4)[::-1]
        x,y,z,p=map(load,'XYZP')
        aligned=all((obs[k+'w'],obs[k+'h'])==(w,b)for k in 'sdxvf')
        same=z.shape==p.shape
        u,v=min(len(z),len(p)),min(z.shape[1],p.shape[1])
        diff=abs(z[:u,:v,:3].astype('i2')-p[:u,:v,:3])
        peak=int(diff.max())
        on=bool(int(row['applied']))
        black=not bool(x[:,:,:3].any())
        alpha=np.array_equal(x[:,:,3],y[:,:,3])
        sel=np.s_[b//4:3*b//4,w//4:3*w//4,:3]
        center=int(((x[sel]!=y[sel]).any(2)&(y[sel]==z[sel]).all(2)).sum())
        cpu=check_cpu(pack,x,y,mode=='recover' and obs['ordinal']==3) if on else None
        valid=bool(not black and aligned and obs['context'] and not obs['error'] and same and not peak
            and alpha and (cpu.get('all',cpu['center'])<=1 and center>=64 if on else np.array_equal(x,y)))
        obs.update(on=on,aligned=aligned,black=black,max_input=int(x[:,:,:3].max()),cpu_max_code=cpu,
            visible_center=center,xy_alpha=alpha,zp_rgba=bool(same and np.array_equal(z,p)),
            zp_rgb_max=peak if same else None,overlap_rgb_max=peak,overlap_errors=int((diff!=0).any(2).sum()),
            hashes=hashes,valid=valid,interval_ms=float(row['ms']))
        records.append(obs)
    if stream.read(1):raise ValueError('unbound records')
    return h.summarize(mode,width,rows,play,records,log,e.sha(folder/'frames.csv'))

def run(pack,out,plan=PLAN):
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=e.WORK) as tmp:
        root=Path(tmp)
        with e.lock(True):
            meta=build(pack,root)
            for filename,tag in [('cpu','cpu'),('weights.lnr','sha')]:
                payload=(pack/filename).read_bytes()
                if e.digest(payload)!=meta[tag]:raise ValueError('changed diagnostic payload')
                (root/filename).write_bytes(payload)
            (root/'cpu').chmod(0o700)
        pack=root
        (out/'probe.json').write_bytes(e.encode(meta))
        for width,mode in plan:
            if (width,mode)not in PLAN:raise ValueError('unsupported mode')
            folder=root/(mode+str(width))
            with os.fdopen(os.memfd_create('pixel-private'),'w+b') as stream:
                with client.exclusive(timeout=600),e.g.display(e.g.env(e.SDK,root/('server'+folder.name)),
                    root/('xvfb'+folder.name),2640,1520)as display:
                    launch(pack,root,folder,display,width,mode,stream)
                result=observe(pack,folder,mode,width,stream,meta)
            (out/(folder.name+'.json')).write_bytes(e.encode(result))
            print(width,mode,result['all_checked'],[v['valid'] for v in result['samples']],flush=True)

if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]))
