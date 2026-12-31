"""Auxiliary route controls restricted to the isolated Linux measurement build."""
from package32 import unique
import inspect

def transform(cpp):
    cpp=unique(cpp,'extern "C" void nr_poll','static int resets=0;\nextern "C" void nr_poll')
    cpp=unique(cpp,'static bool in_world=false;', '''static bool in_world=false;
static float viewBasis[2][16]={};
static void dump_basis(){
    if(!g2::geo.trace)return;
    std::ofstream out(std::to_string(frame)+".basis");
    out<<std::setprecision(10);
    for(int k=0;k<2;k++){
        for(float v:viewBasis[g2::geo.index^k])out<<v<<" ";
        out<<"\\n";
    }
}''')
    cpp=unique(cpp,'if(id<0)in_world=(id==-1);','''if(id<0)in_world=(id==-1);
    if(id==1&&in_world&&g2::geo.trace)glGetFloatv(GL_MODELVIEW_MATRIX,viewBasis[g2::geo.index]);''')
    cpp=unique(cpp,'g2::geo.dump(frame);','g2::geo.dump(frame);dump_basis();')
    # These route controls do not change ordinary play or the selected GLSL.
    cpp=unique(cpp,'if(!route||!started||done)return;', '''if(!route||!started||done)return;
    static int stateLast=-1;
    if(stateLast!=state){g2::geo.invalidate();stateLast=state;++resets;}''')
    cpp=unique(cpp,'    std::cerr<<"frames "',r'''    std::cerr<<"geometry state transitions "<<resets<<"\n";
    std::cerr<<"frames "''')
    # Instrumented source control bypasses all model, GL setup and draw work.
    cpp=unique(cpp,'require_model(env("G2_MODEL"));','''if(option("G2_ORIGINAL")&&route==1){
                initMs=(now()-start)*1000;
                SDL_GL_GetDrawableSize(window,&width,&height);return;
            }
            require_model(env("G2_MODEL"));''')
    cpp=unique(cpp,'    if(state==2){','''    if(route==7){
        static int step=0;
        if(state==2){
            if(!step){tap(key);step++;}
            if(step==1&&playCount>=8){SDL_SetWindowSize(window,400,225);step++;}
            if(step==2&&playCount>=13){SDL_SetWindowSize(window,320,180);step++;}
            if(step==3&&playCount>=20){tap(SDLK_ESCAPE);step++;}
            if(step==5&&playCount>=30){tap(SDLK_r);step++;}
        }
        if(state!=2&&step==4&&t-entered>.25){tap(SDLK_ESCAPE);++step;}
    }
    if(state==2){''')
    cpp=unique(cpp,'if(diagnose&&option("G2_HIGH_FRAME")>0)', '''if(route==7)capture=playCount==7||playCount==10||playCount==15||playCount==21||
        playCount==22||playCount==32||playCount==38;
    if(diagnose&&option("G2_HIGH_FRAME")>0)''')
    return cpp

def launcher(g):
    # Private environment. Never pass arbitrary launcher variables through to a game.
    source=inspect.getsource(g.launch)
    source=unique(source,'geometry_only=False):','geometry_only=False,original=False):')
    source=unique(source,'    if high:',"""    if original:e.update(G2_ORIGINAL='1',G2_TIMING='0')
    if high:""")
    env=dict(vars(g))
    exec(compile(source,'<isolated-original>','exec'),env)
    return env['launch']
