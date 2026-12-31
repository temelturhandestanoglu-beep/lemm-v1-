// Loaded only in the private test build. Diagnostics never feed the renderer.
#include "filter.h"
#include "target.h"
#include <memory>
#include <iostream>
#include <chrono>
#include <cstring>
#include <fstream>
#include <cstdio>
#include <unistd.h>
// X11 calls are used only for diagnostic captures on a dedicated private Xvfb.
extern "C" {
void *glXGetCurrentDisplay(void);
unsigned long XDefaultRootWindow(void*);
void *XGetImage(void*,unsigned long,int,int,unsigned,unsigned,unsigned long,int);
unsigned long XGetPixel(void*,int,int);
int XDestroyImage(void*);
}
namespace {
using Clock=std::chrono::steady_clock;
double now(){return std::chrono::duration<double>(Clock::now().time_since_epoch()).count();}
const char* env(const char* key,const char* fallback=""){auto v=getenv(key);return v?v:fallback;}
int option(const char* key,int fallback=0){return getenv(key)?atoi(getenv(key)):fallback;}
struct Row {
    int frame,tick,w,h,play,on,applied,inputs,rss;
    float x,y,z;
    double end,ms,cpu,copy,features,compose;
};
struct Slot{GLuint q[4]={};int index=-1;};
std::unique_ptr<g2::Filter> filter;
std::vector<Row> trace;
Slot slots[12];
std::string error;
bool ready=false,enabled=false,started=false,capture=false,play=false,done=false;
int tick=0,frame=0,processed=0,playCount=0,inputs=0,width,height,rss,failures=0;
int route=option("G2_ROUTE"),diagnose=option("G2_CAPTURE"),timing=option("G2_TIMING");
int duration=option("G2_SECONDS",10);
int key=SDL_GetKeyFromName("F3");
float pos[3];
double start,previous=0,initMs=0,drawMs=0,activity=0,measured=0;
int measuredSteps=0,lastTick=-1;
SDL_Window* window=nullptr;
void title(){
    if(!window)return;
    char buf[512];
    snprintf(buf,sizeof buf,"Neverball | G2-%s %08x %s | frame %d | %s | %s",filter&&!filter->g?"F":"S",filter?filter->id:0,
        enabled&&ready?"ON":"OFF",processed,ready?"loaded":error.c_str(),SDL_GetKeyName(key));
    SDL_SetWindowTitle(window,buf);
}
void fail(const char* e){
    ready=enabled=false;error=e;failures++;
    std::cerr<<"G2 error: "<<error<<"\n";title();
}
void snap(char name){
    if(!capture)return;
    std::vector<unsigned char> buf(width*height*4);
    glReadPixels(0,0,width,height,GL_RGBA,GL_UNSIGNED_BYTE,buf.data());
    std::ofstream(std::to_string(frame)+name+".rgba",std::ios::binary).write((char*)buf.data(),buf.size());
}
void drain(Slot& s){
    if(s.index<0)return;
    GLint ok=0;glGetQueryObjectiv(s.q[3],GL_QUERY_RESULT_AVAILABLE,&ok);
    if(!ok)return;
    GLuint64 t[4];for(int i=0;i<4;++i)glGetQueryObjectui64v(s.q[i],GL_QUERY_RESULT,&t[i]);
    auto&r=trace.at(s.index);r.copy=(t[1]-t[0])*1e-6;r.features=(t[2]-t[1])*1e-6;r.compose=(t[3]-t[2])*1e-6;
    s.index=-1;
}
void input(int sym,bool down){
    SDL_Event e={};e.type=down?SDL_KEYDOWN:SDL_KEYUP;e.key.state=down?SDL_PRESSED:SDL_RELEASED;
    e.key.keysym.sym=sym;e.key.keysym.scancode=SDL_GetScancodeFromKey(sym);SDL_PushEvent(&e);++inputs;
}
void tap(int sym){input(sym,true);input(sym,false);}
}
extern "C" void nr_tick(const float*p){++tick;std::copy(p,p+3,pos);}
extern "C" int nr_key(SDL_KeyboardEvent* e){
    if(e->keysym.sym!=key)return 0;
    if(e->type==SDL_KEYDOWN&&!e->repeat){
        enabled=ready&&!enabled;
        std::cerr<<"toggle "<<frame<<" "<<enabled<<"\n";title();
    }
    return 1;
}
extern "C" void nr_poll(int state){
    if(!route||!started||done)return;
    static int last=-1,episode=0,flip=0;
    static double entered=0;
    static bool run=false,drive=false,turn=false,resized=false;
    auto t=now();
    if(last!=state){
        if(drive)input(SDLK_UP,false);
        if(turn)input(SDLK_d,false);
        entered=t;last=state;drive=turn=false;episode=0;
    }
    if(t-entered>.15&&!episode){
        if(state==1||state==3)tap(SDLK_RETURN);
        if(state==4)tap(SDLK_r);
        episode=1;
    }
    if(state==2){
        if(!run){run=true; if(route==2)tap(key);}
        double a=t-entered;
        bool d=(a>.25&&a<.65),rot=fmod(a,4)<1.55;
        if(d!=drive)input(SDLK_UP,drive=d);
        if(rot!=turn)input(SDLK_d,turn=rot);
        if(a>14&&episode==1){tap(SDLK_r);episode=2;}
        if(route==3 && ((flip==0 && playCount>=6)||(flip==1 && playCount>=40)||(flip==2 && playCount>=52))){
            tap(key);flip++;
        }
        if(route==4){
            if(!flip || activity>flip*20){tap(key);++flip;}
            if(!resized&&activity>45){SDL_SetWindowSize(window,width+64,height+36);resized=true;}
            if(resized&&activity>90 && width>option("G2_WIDTH",320))
                SDL_SetWindowSize(window,option("G2_WIDTH",320),option("G2_HEIGHT",180));
        }
    }
    bool limit=activity>=duration && playCount>=option("G2_MIN",0);
    if(option("G2_FULL"))limit=measured>=120.5 && measuredSteps>=1005;
    if(limit||t-start>option("G2_DEADLINE",duration*2+60)){
        SDL_Event e={};e.type=SDL_QUIT;SDL_PushEvent(&e);done=true;
    }
}
extern "C" void nr_begin(){
    ++frame;play=capture=false;drawMs=0;
    if(!started){
        started=true;start=now();
        window=SDL_GL_GetCurrentWindow();
        key=SDL_GetKeyFromName(env("G2_KEY","F3"));
        if(key!=SDLK_F1&&key!=SDLK_F2&&key!=SDLK_F3)key=SDLK_F3;
        std::cerr<<"GL "<<glGetString(GL_RENDERER)<<" / "<<glGetString(GL_VERSION)<<" vsync "<<SDL_GL_GetSwapInterval()<<"\n";
        try{
            g2::Model m(env("G2_MODEL"));
            filter=std::make_unique<g2::Filter>();
            filter->init(m);
            if(timing)for(auto&s:slots)glGenQueries(4,s.q);
            SDL_GL_GetDrawableSize(window,&width,&height);
            filter->resize(width,height);
            filter->draw(nullptr); glFinish(); // one prewarm before the first menu clear
            ready=true;
        }catch(const std::exception&e){fail(e.what());}
        initMs=(now()-start)*1000;title();
    }
    SDL_GL_GetDrawableSize(window,&width,&height);
    if(ready)try{filter->resize(width,height);}catch(const std::exception&e){fail(e.what());}
}
extern "C" void nr_scene(float sceneTime){
    play=true;++playCount;
    capture=diagnose&&((playCount>=3&&playCount<=65)||(playCount%160==0&&playCount<800));
    bool target=option("G2_TARGET")&&ready&&enabled&&
        (playCount==24||playCount==60||playCount==160);
    capture=capture||target;
    snap('X');
    if(target)try{
        g2::capture_reference(frame,width,height,sceneTime,1,'D');
        g2::capture_reference(frame,width,height,sceneTime,2,'T');
        g2::capture_reference(frame,width,height,sceneTime,2,'U');
        snap('B');
    }catch(const std::exception& e){std::cerr<<"Reference failure: "<<e.what()<<"\n";}
    if(enabled&&ready){
        auto t=now();
        try{
            Slot&s=slots[frame%12];
            if(timing)drain(s);
            bool record=timing&&s.index<0;
            filter->draw(record?s.q:nullptr);
            if(record)s.index=trace.size();
            processed=frame;
        }catch(const std::exception&e){fail(e.what());}
        drawMs=(now()-t)*1000;
    }
    snap('Y');
}
extern "C" void nr_finish(){snap('Z');}
extern "C" void nr_present(){
    double t=now();
    double dt=previous?t-previous:0;
    previous=t;
    if(play){
        activity+=dt;
        if(playCount>120){
            measured+=dt;
            if(tick!=lastTick && tick>0)++measuredSteps;
        }
        lastTick=tick;
    }
    if(capture && option("G2_PRIVATE_XVFB")){
        auto* display=glXGetCurrentDisplay();
        if(!display)return;
        int x,y;SDL_GetWindowPosition(window,&x,&y);
        void* image=XGetImage(display,XDefaultRootWindow(display),x,y,width,height,0xffffff,2);
        if(!image)return;
        std::vector<unsigned char> rgb(width*height*4,255);
        for(int j=0;j<height;++j)for(int i=0;i<width;++i){
            unsigned long c=XGetPixel(image,i,height-1-j);
            for(int k=0;k<3;++k)rgb[4*(j*width+i)+k]=(c>>(16-8*k))&255;
        }
        XDestroyImage(image);
        std::ofstream(std::to_string(frame)+"P.rgba",std::ios::binary).write((char*)rgb.data(),rgb.size());
    }
    if(route){
        if(frame%120==1){long total=0,r=0;std::ifstream("/proc/self/statm")>>total>>r;rss=int(r*sysconf(_SC_PAGESIZE)/1024);}
        trace.push_back({frame,tick,width,height,play,enabled,processed==frame,inputs,rss,pos[0],pos[1],pos[2],
                     t-start,dt*1000,drawMs,-1,-1,-1});
    }
    if((!route||diagnose)&&play&&frame%15==0)title();
}
extern "C" void nr_stop(){
    if(timing&&filter)for(auto&s:slots){drain(s);glDeleteQueries(4,s.q);}
    filter.reset();
    if(!route)return;
    std::ofstream out("frames.csv");
    out<<"frame,tick,w,h,play,on,applied,inputs,rssKiB,x,y,z,end,ms,cpu,copy,features,compose\n"<<std::setprecision(10);
    for(auto&r:trace)out<<r.frame<<','<<r.tick<<','<<r.w<<','<<r.h<<','<<r.play<<','<<r.on<<','<<r.applied<<','<<r.inputs<<','<<r.rss<<','<<r.x<<','<<r.y<<','<<r.z<<','<<r.end<<','<<r.ms<<','<<r.cpu<<','<<r.copy<<','<<r.features<<','<<r.compose<<'\n';
    std::cerr<<"frames "<<frame<<" play "<<playCount<<" seconds "<<activity<<" tick "<<tick<<" initMs "<<initMs<<" errors "<<failures<<"\n";
}
