"""Live pre-HUD geometry. Use separate Linux/Windows builds with one pinned learner."""
from pathlib import Path
import inspect,re,sys,tempfile,subprocess as sp
HERE=Path(__file__).resolve().parent
G=HERE.parent
P=G.parent
N=P.parent
ROOT=N.parents[1]
WORK=ROOT/'.work/geometry_motion/game'
sys.path[:0]=list(map(str,[HERE,G,P,N,N.parent,ROOT]))
from engine import native_pixel,runner
from stride.p17d3 import isolate
from wire_geo import append_geometry
from engine.runner import unique,sha,digest,encode
from game.instrument import wire
from screen import acquire,annotate
from game import proof
import numpy as np

def instrument(paired=False):
    s=(ROOT/'game/instrument.py').read_text()
    marker="if __name__=='__main__':"
    return unique(s,marker,'    append_geometry(src)\n'+marker).replace('def wire(src):',
           inspect.getsource(append_geometry)+'\ndef wire(src):')

def geo_filter(gl):
    gl=unique(gl,'program(const std::string& code)','program(const std::string& code,const char* vertex=nullptr)')
    gl=unique(gl,'shader(GL_VERTEX_SHADER,"','shader(GL_VERTEX_SHADER,vertex?vertex:"')
    gl=unique(gl,'struct Filter {','}\n'+(HERE/'geometry.h').read_text()+'\nnamespace g2 {\nstruct Filter {')
    gl=unique(gl,'glUseProgram(stages[step]);','glUseProgram(stages[step]);geo.bind(stages[step]);')
    return gl

HOOKS=r"""
static bool in_world=false;
extern "C" void geo_begin(){
    if(!ready||!enabled)return;
    try{g2::geo.begin(frame);}catch(const std::exception&e){g2::geo.invalidate();fail(e.what());}
}
extern "C" void geo_group(int id){
    if(!g2::geo.enabled)return;
    if(id<0)in_world=(id==-1);
    g2::geo.group=(id>0&&in_world)?id:0;
}
extern "C" void geo_mesh(unsigned vbo,unsigned n,int kind){
    if(g2::geo.group)try{g2::geo.mesh(vbo,n,kind);}
    catch(const std::exception&e){g2::geo.invalidate();fail(e.what());}
}
"""

def geo_bridge(cpp,paired=False):
    cpp=unique(cpp,'filter->init(m);','g2::geo.init(diagnose!=0); filter->init(m);')
    assert cpp.count('filter->resize(width,height);')==2
    cpp=cpp.replace('filter->resize(width,height);','filter->resize(width,height);g2::geo.resize(width,height);')
    cpp=unique(cpp,'    filter.reset();','    g2::geo.release();filter.reset();')
    cpp=unique(cpp,'    play=true;++playCount;', '''    play=true;++playCount;
    g2::geo.enabled=false;g2::geo.group=0;
    if(ready&&enabled&&(!g2::geo.count[g2::geo.index]||g2::geo.building!=frame))fail("missing geometry");''')
    cpp=unique(cpp,'extern "C" void nr_scene',HOOKS+'\nextern "C" void nr_scene')
    cpp=unique(cpp,'extern "C" void nr_present(){','''extern "C" void nr_present(){
    if(ready&&enabled&&play)g2::geo.commit(frame);else g2::geo.invalidate();''')
    cpp=unique(cpp,'enabled=ready&&!enabled;', 'g2::geo.invalidate();enabled=ready&&!enabled;')
    start=cpp.index('    capture=diagnose')
    end=cpp.index('    if(enabled&&ready)',start)
    if paired:
        cap=unique(acquire.base.CAPTURE,'(playCount==18||playCount==34||playCount==52)',
            '(option("G2_TRACK")?(playCount>=26&&playCount<=31):(playCount==18||playCount==34||playCount==52))')
        cap=unique(cap,'lnr_native=light;','lnr_native=light;lnr_probe=tag;')
        cap=unique(cap,"take(0,1,'E');",
            "take(0,1,'H');take(0,1,'M');take(0,1,'S');take(0,1,'E');lnr_probe=0;")
        cpp=cpp[:start]+cap+cpp[end:]
        cpp=unique(cpp,'extern "C" void nr_scene','extern "C" {extern int lnr_native,lnr_lights,lnr_probe; void pair_camera(float*);}\nextern "C" void nr_scene')
        cpp=unique(cpp,'(a>.25&&a<.65)','(!option("G2_TRACK")&&a>.25&&a<.65)')
    else:
        cpp=cpp[:start]+'''    capture=diagnose&&(playCount<=3||playCount==7||playCount==8||playCount==9||playCount==24||
        playCount==41||playCount==53||playCount==60||playCount==160);
'''+cpp[cpp.index('    bool target=',start):]
        cpp=unique(cpp,'(option("G2_TARGET")||route==6)','(option("G2_TARGET")||route==6||diagnose)')
    cpp=unique(cpp,'    if(enabled&&ready){','''    if(capture&&enabled)try{g2::geo.dump(frame);}catch(const std::exception&e){fail(e.what());}
    if(enabled&&ready){''')
    if paired:
        key='    capture=ready&&enabled&&'
        cpp=unique(cpp,key,"""    if(ready&&enabled&&option("G2_TRACK")&&playCount==18)try{
        for(int tag: {'H','M','S'}){
            lnr_probe=tag;
            g2::capture_reference(frame,width,height,sceneTime,1,tag);
        }
        lnr_probe=0;
    }catch(const std::exception&e){lnr_probe=0;fail(e.what());}
"""+key)
    else:
        # Private diagnostic modes are absent from the Windows export.
        marker="    snap('X');"
        cpp=unique(cpp,marker,"""#ifndef _WIN32
    if(diagnose&&option("G2_HIGH_FRAME")>0)capture=playCount==option("G2_HIGH_FRAME");
#endif
"""+marker)
    cpp=unique(cpp,'            filter->draw(record?s.q:nullptr);',"""#ifndef _WIN32
            if(!option("G2_GEOMETRY_ONLY"))
#endif
            filter->draw(record?s.q:nullptr);""")
    return cpp

def geo_sources(model,label,paired=False):
    if label=='p07m':
        if sha(model)!='e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e':raise ValueError('P07m')
        src=native_pixel.sources(model,label)
    else:
        import dnative
        src=dnative.sources(model,label)
    src['game/filter.h']=geo_filter(src['game/filter.h'])
    src['game/bridge.cpp']=geo_bridge(src['game/bridge.cpp'],paired)
    h=src['game/target.h']
    key='int w=width*scale,h=height*scale;'
    h=unique(h,key,key+'GLint alpha=0;glGetIntegerv(GL_ALPHA_BITS,&alpha);')
    storage='GL_RENDERBUFFER,alpha?GL_RGBA8:GL_RGB8,w,h);'
    if paired:storage+=r'''
        GLint stored=0;glGetRenderbufferParameteriv(GL_RENDERBUFFER,GL_RENDERBUFFER_ALPHA_SIZE,&stored);
        fprintf(stderr,"alpha bits %d %c %d %d\n",frame,tag,alpha,stored);'''
    src['game/target.h']=unique(h,'GL_RENDERBUFFER,GL_RGBA8,w,h);',storage)
    return src

def paired_patch(tree):
    p=tree/'ball/game_draw.c'
    s=unique(p.read_text(),'static void game_draw_light(', 'int lnr_native=0,lnr_lights=0;\nstatic void game_draw_light(')
    p.write_text('#include <stdlib.h>\n'+unique(s,'    light_conf();','''    light_conf();
    if (glIsEnabled(GL_LIGHT1)) ++lnr_lights;
    if (!lnr_native && getenv("G2_SINGLE") && getenv("G2_PRIVATE_XVFB") && !getenv("G2_BOTH")) glDisable(GL_LIGHT1);'''))
    with (tree/'ball/game_client.c').open('a') as f:
        f.write('\nvoid pair_camera(float*q){int i; for(i=0;i<3;i++){q[i]=gd.view.p[i];q[3+i]=gd.view.c[i];}q[6]=gd.fade_k;}\n')
    annotate.patch(tree)

def components(paired=False,cached=True):
    e=isolate(runner)
    e.WORK=WORK/'build'
    e.SETTINGS=dict(e.SETTINGS,surface='RGBA32F D Vx Vy Zprev',history='one presented geometry',
          paired=paired,cached=cached,builder=sha(Path(__file__)),instrument=digest(instrument().encode()))
    e.local_sources=lambda p,l:geo_sources(p,l,paired)
    def wire_local(tree):
        wire(tree)
        append_geometry(tree)
        if paired:paired_patch(tree)
    def objects(tree):
        if not cached:return None
        key=runner.objects(tree)
        # Legacy cache includes solid_draw. Always invalidate the isolated COPY.
        p=tree/'share/solid_draw.o'
        if key:p.unlink()
        for f in ['ball/game_draw.o','ball/main.o','share/solid_draw.o','ball/st_play.o','ball/game_client.o','ball/game_server.o']:
            if (tree/f).exists():raise ValueError('stale object '+f)
        return key
    e.wire_local,e.objects=wire_local,objects
    text=unique(inspect.getsource(runner.build),'    from game.instrument import wire','    wire=wire_local')
    exec(compile(text,'<pinned-engine>','exec'),vars(e))
    def identity(model,label):
        if label=='p07m':return runner.parse(model,label)
        import gmformat
        return gmformat.parse(model,label)
    e.parse=identity
    return e

def launch(home,folder,display,level,paired=False,both=True,ball='basic-ball',width=320,height=180,min_play=None,route=None,diag=True,high=0,geometry_only=False):
    if (not Path(display['XAUTHORITY']).resolve().is_relative_to(folder.parent.resolve()) or
         not display['DISPLAY'].startswith(':') or display['LIBGL_ALWAYS_SOFTWARE']!='1'):
        raise ValueError('private Xvfb required')
    e={k:v for k,v in runner.g.env(runner.SDK,folder).items() if not k.startswith(('G2_','LNR_'))}
    for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE'):
        e[k]=display[k]
    cfg=folder/'.neverball';cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {width}\nheight {height}\nball_file ball/{ball}/{ball}\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    e.update(XDG_CACHE_HOME=str(WORK/'cache'),LP_NUM_THREADS='1',G2_ROUTE=str(route or (2 if paired else 3)),
             G2_TIMING='0' if diag else '1',G2_MIN=str(min_play or (53 if paired else 168)),
             G2_CAPTURE=str(int(diag)),G2_PRIVATE_XVFB='1',G2_MODEL=str(home/'weights.lnr'),G2_DEADLINE='150',
             G2_WIDTH=str(width),G2_HEIGHT=str(height),G2_SECONDS='0')
    if high:e['G2_HIGH_FRAME']=str(high)
    if geometry_only:e.update(G2_GEOMETRY_ONLY='1',G2_TIMING='0')
    if both:e['G2_BOTH']='1'
    elif paired:e['G2_SINGLE']='1'
    if paired and level in acquire.TRACK:e.update(G2_TRACK='1',G2_MIN='35')
    with (folder/'run.log').open('xb') as f:
        sp.run([home/'neverball','-d',runner.SDK/'stock/data','-l',level+'.sol'],
               cwd=folder,env=e,stdout=f,stderr=f,check=True,timeout=170)
    log=(folder/'run.log').read_text()
    if not re.search(r'^frames .* errors 0$',log,re.M):
        raise ValueError(log[-1400:])
