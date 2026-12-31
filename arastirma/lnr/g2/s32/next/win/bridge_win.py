"""Windows port applied only to a fresh LNG3 export."""
EVENTS=r'''
int cameraChanges=0,directionChanges=0,focusLoss=0,focusGain=0,pauseCount=0;
bool finalCapture=false;
void adapter(){
    if(!SDL_GL_ExtensionSupported("GL_EXT_memory_object_win32"))return;
    using GetBytes=void (APIENTRY *)(GLenum,GLubyte*);
    auto fn=reinterpret_cast<GetBytes>(SDL_GL_GetProcAddress("glGetUnsignedBytevEXT"));
    if(!fn)return;
    GLubyte id[8]={};
    fn(0x9599,id); // GL_DEVICE_LUID_EXT
    if(glGetError()!=GL_NO_ERROR)return;
    char text[17]={};
    for(int i=0;i<8;i++)snprintf(text+i*2,3,"%02x",unsigned(id[7-i]));
    std::cerr<<"WGL adapter "<<text<<"\n";
}
'''
HOOKS=r'''
extern "C" void nr_focus(int gained){
    if(!started||playCount<1)return;
    if(gained){if(focusGain<focusLoss)++focusGain;}
    else if(focusGain==focusLoss)++focusLoss;
}
extern "C" void nr_view(const float* p,const float* d){
    static float point[3],heading[3];
    static bool seen=false;
    if(seen&&playCount>120){
        if(!std::equal(p,p+3,point))cameraChanges++;
        if(!std::equal(d,d+3,heading))directionChanges++;
    }
    std::copy(p,p+3,point);std::copy(d,d+3,heading);seen=true;
}
'''
FRONT=r'''    if (capture) {
        GLint previousBuffer=GL_BACK;
        glGetIntegerv(GL_READ_BUFFER,&previousBuffer);
        glReadBuffer(GL_FRONT);
        if(glGetError()==GL_NO_ERROR)snap('P');
        else std::cerr<<"LNR front unavailable\n";
        glReadBuffer(previousBuffer);
        if(glGetError()!=GL_NO_ERROR)std::cerr<<"LNR front error\n";
    }
'''
WIRE=r'''
    add('game_server.c','nr_tick(vary.uv->p);',after="""
    extern void nr_view(const float*,const float*);
    nr_view(view.p,view.e[2]);""")
    add('main.c','case SDL_WINDOWEVENT_FOCUS_LOST:',before="""
            case SDL_WINDOWEVENT_FOCUS_GAINED:
                nr_focus(1);
                break;
            """,after='\n                nr_focus(0);')
    add('main.c','extern void nr_poll(int), nr_stop(void);',after='\nextern void nr_focus(int);')
    add('main.c','curr_state()==&st_fail?4:',after='curr_state()==&st_pause?5:')
'''


def once(s,old,new):
    if s.count(old)!=1:
        raise ValueError('Unrecognized upstream '+old[:70])
    return s.replace(old,new)


def cut(s,a,b,text):
    i=s.index(a)
    return s[:i]+text+s[s.index(b,i):]


def port(data,instrument):
    cpp=data['game/bridge.cpp']
    cpp='#include "port.h"\n'+cut(cpp,'#include <unistd.h>','namespace {','')
    cpp=once(cpp,'void title(){',EVENTS+'void title(){')
    cpp=once(cpp,'extern "C" void nr_tick',HOOKS+'extern "C" void nr_tick')
    cpp=once(cpp,'require_model(env("G2_MODEL"));','winport::load(); adapter(); require_model(env("G2_MODEL"));')
    cpp=once(cpp,'        std::cerr<<"GL ',r'''        if(*env("LNR_SESSION"))std::cerr<<"LNR session "<<env("LNR_SESSION")<<" "<<env("LNR_PLAN")<<"\n";
        std::cerr<<"GL ''')
    cpp=cut(cpp,'    if(capture && option("G2_PRIVATE_XVFB"))','    if(route){',FRONT)
    cpp=cut(cpp,'        if(frame%120==1){long total=', '        const Row sample=',
            '        if(frame%120==1)rss=winport::rss_kib();\n')
    cpp=once(cpp,'    if(limit||t-start>', '    if(route==3)limit=finalCapture;\n    if(limit||t-start>')
    cpp=once(cpp,'    snap(\'X\');','''    if(diagnose&&playCount>=option("G2_MIN",0)&&activity>=duration){
        capture=true;finalCapture=true;
    }
    snap('X');''')
    cpp=once(cpp,'measured>=120.5','measured>=128')
    cpp=once(cpp,'if(state==4)tap(SDLK_r);','''if(state==4)tap(SDLK_r);
        if(state==5&&route==4){++pauseCount;tap(SDLK_RETURN);}''')
    cpp=once(cpp,'    std::cerr<<"frames "',r'''    std::cerr<<"LNR telemetry "<<cameraChanges<<" "<<directionChanges<<" "<<focusLoss<<" "<<focusGain<<" "<<pauseCount<<"\n";
    std::cerr<<"frames "''')
    cpp=once(cpp,'winport::load(); adapter();', '''winport::load(); adapter();
            if(timing)trace.reserve(1000000);''')
    cpp=once(cpp,'} else trace.push_back(sample);','''} else if(timing&&trace.size()>=1000000){
            if(!failures)fail("timing recorder full");
        } else trace.push_back(sample);''')
    data['game/bridge.cpp']=cpp
    cpu=data['runtime/cpu.cpp']
    model='    g2::Model m(argv[1]);'
    if '    const g2::Model m(argv[1]);' in cpu:
        model='    const g2::Model m(argv[1]);'
    cpu=once(cpu,model,'    _setmode(_fileno(stdin),_O_BINARY); _setmode(_fileno(stdout),_O_BINARY);\n'+model)
    data['runtime/cpu.cpp']='#include <cstdio>\n#include <io.h>\n#include <fcntl.h>\n'+cpu
    data['game/instrument.py']=once(instrument,"if __name__=='__main__':",WIRE+"\nif __name__=='__main__':")
    return data
