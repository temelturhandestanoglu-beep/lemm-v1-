// GLSL 3.30 compatibility. Weights become shader constants once per session.
#pragma once
#define GL_GLEXT_PROTOTYPES 1
#include <SDL.h>
#include <SDL_opengl.h>
#include "../runtime/model.h"
#include <sstream>
#include <iomanip>
#include <array>
namespace g2 {
inline void check(const char* label){
    auto e=glGetError();
    if(e!=GL_NO_ERROR)throw std::runtime_error(std::string(label)+" GL "+std::to_string(e));
}
inline GLuint program(const std::string& code){
    GLuint p=glCreateProgram();
    try{
        auto shader=[&](GLenum type,const char* s){
            GLuint sh=glCreateShader(type);
            glShaderSource(sh,1,&s,nullptr);
            glCompileShader(sh);
            GLint ok;glGetShaderiv(sh,GL_COMPILE_STATUS,&ok);
            if(!ok){
                char buf[1024]={};glGetShaderInfoLog(sh,sizeof buf,nullptr,buf);glDeleteShader(sh);
                throw std::runtime_error(buf);
            }
            glAttachShader(p,sh);glDeleteShader(sh);
        };
        shader(GL_VERTEX_SHADER,"#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}");
        shader(GL_FRAGMENT_SHADER,code.c_str());
        glLinkProgram(p);
        GLint ok;glGetProgramiv(p,GL_LINK_STATUS,&ok);
        if(!ok)throw std::runtime_error("shader link");
        return p;
    }catch(...){glDeleteProgram(p);throw;}
}
inline std::string gen(const Model&m,int stage){
    const int w=m.w, groups=w/4, in=stage?w:3;
    auto p=m.p.data()+(stage?w*28:0);
    auto bias=p+w*in*9;
    std::ostringstream s;s.imbue(std::locale::classic());
    s<<std::setprecision(9)<<std::scientific<<R"(#version 330 compatibility
uniform sampler2D X;
vec3 lin(vec3 u){return mix(u/12.92,pow((u+0.055)/1.055,vec3(2.4)),greaterThan(u,vec3(0.04045)));}
vec3 enc(vec3 u){return mix(12.92*u,1.055*pow(u,vec3(1./2.4))-.055,greaterThan(u,vec3(0.0031308)));}
)";
    if(stage)s<<"uniform sampler2D A["<<groups<<"];layout(location=0)out vec4 Y;\n";
    else s<<"layout(location=0)out vec4 H["<<groups<<"];\n";
    s<<"void main(){ivec2 q=ivec2(gl_FragCoord.xy),hi=textureSize(X,0)-1;\n";
    for(int o=0;o<w;++o)s<<"float b"<<o<<"="<<bias[o]<<";\n";
    for(int z=0;z<9;++z){
        s<<"{ivec2 j=clamp(q+ivec2("<<z%3-1<<","<<1-z/3<<"),ivec2(0),hi);";
        for(int k=0;k<in;k+=4){
            if(stage)s<<"{vec4 t=texelFetch(A["<<k/4<<"],j,0);";
            else s<<"{vec3 t=lin(texelFetch(X,j,0).rgb);";
            for(int o=0;o<w;++o){
                s<<"b"<<o<<"+=dot(t,vec"<<(stage?4:3)<<"(";
                for(int i=k;i<std::min(k+4,in);++i)s<<(i==k?"":",")<<p[(o*in+i)*9+z];
                s<<"));\n";
            }
            s<<"}";
        }
        s<<"}\n";
    }
    if(stage){
        s<<"vec4 x=texelFetch(X,q,0);vec3 d=vec3(";
        for(int i=0;i<3;++i){
            s<<(i?",":"")<<bias[4*w+i];
            for(int k=0;k<w;++k)s<<"+max(0.,b"<<k<<")*("<<bias[w+i*w+k]<<")";
        }
        s<<");Y=vec4(enc(clamp(lin(x.rgb)+d,0.,1.)),x.a);";
    }else{
        for(int g=0;g<groups;++g){
            s<<"H["<<g<<"]=max(vec4(";
            for(int k=0;k<4;++k)s<<(k?",":"")<<"b"<<4*g+k;
            s<<"),vec4(0));";
        }
    }
    return s.str()+"}";
}
inline std::string fast_shader(const Model&m){
    std::ostringstream s; s.imbue(std::locale::classic());
    s<<std::scientific<<std::setprecision(9)<<R"(#version 330 compatibility
uniform sampler2D X;
layout(location=0)out vec4 Y;
vec3 lin(vec3 u){return mix(u/12.92,pow((u+0.055)/1.055,vec3(2.4)),greaterThan(u,vec3(0.04045)));}
vec3 enc(vec3 u){return mix(12.92*u,1.055*pow(u,vec3(1./2.4))-.055,greaterThan(u,vec3(0.0031308)));}
vec3 tap(ivec2 p){return lin(texelFetch(X,clamp(p,ivec2(0),textureSize(X,0)-1),0).rgb);}
void main(){
    ivec2 q=ivec2(gl_FragCoord.xy);
    vec4 src=texelFetch(X,q,0);
    vec3 x=lin(src.rgb),l=tap(q-ivec2(1,0)),r=tap(q+ivec2(1,0));
    vec3 t=tap(q+ivec2(0,1)),b=tap(q-ivec2(0,1));
    vec3 d=.25*(l+r+t+b)-x,u=abs(d),v=abs(l-r)+abs(t-b),a=abs((l+r)-(t+b));
    vec3 g=vec3()"<<m.p[40]<<");\n";
    for(int k=0;k<8;++k){
        s<<"g+=("<<m.p[32+k]<<")*max(vec3(0),u*("<<m.p[k*3]<<")+v*("<<m.p[k*3+1]<<")+a*("<<m.p[k*3+2]<<")+("<<m.p[24+k]<<"));\n";
    }
    s<<"Y=vec4(enc(clamp(x+d*clamp(g,0.,1.),0.,1.)),src.a);}";
    return s.str();
}
struct Guard {
    GLint fb,prog,active;
    Guard(){
        glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&fb);
        glGetIntegerv(GL_CURRENT_PROGRAM,&prog);
        glGetIntegerv(GL_ACTIVE_TEXTURE,&active);
        glPushAttrib(GL_ALL_ATTRIB_BITS);
    }
    ~Guard(){
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fb); glUseProgram(prog);
        glActiveTexture(active); glPopAttrib();
    }
};
struct Filter {
    GLuint tex[9]={},fbo=0,stages[2]={};
    int width=0,height=0,g=0;
    unsigned id=0;
    ~Filter(){
        for(auto p:stages)if(p)glDeleteProgram(p);
        if(fbo)glDeleteFramebuffers(1,&fbo);
        glDeleteTextures(9,tex);
    }
    void init(const Model&m){
        Guard state;
        g=m.version==3?0:m.w/4;id=m.id;
        GLint n;glGetIntegerv(GL_MAX_DRAW_BUFFERS,&n);
        if(n<g || !SDL_GL_ExtensionSupported("GL_ARB_compatibility"))throw std::runtime_error("needs GL compatibility and MRT");
        for(int i=g?0:1;i<2;++i){
            auto p=stages[i]=program(g?gen(m,i):fast_shader(m));
            glUseProgram(p);
            glUniform1i(glGetUniformLocation(p,"X"),0);
            if(i&&g){
                GLint slots[8]={1,2,3,4,5,6,7,8};
                glUniform1iv(glGetUniformLocation(p,"A[0]"),g,slots);
            }
        }
        glGenTextures(g+1,tex);
        glGenFramebuffers(1,&fbo);
        check("init");
    }
    void resize(int w,int h){
        if(w<1||h<1||w>4096||h>4096||int64_t(w)*h>4096*2160)throw std::runtime_error("unsupported resolution");
        if(width==w&&height==h)return;
        Guard state;
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fbo);
        GLenum buffers[8];
        glActiveTexture(GL_TEXTURE0);
        for(int j=0;j<=g;++j){
            glBindTexture(GL_TEXTURE_2D,tex[j]);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
            glTexImage2D(GL_TEXTURE_2D,0,j?GL_RGBA32F:GL_RGBA8,w,h,0,GL_RGBA,j?GL_FLOAT:GL_UNSIGNED_BYTE,nullptr);
            if(j){
                buffers[j-1]=GL_COLOR_ATTACHMENT0+j-1;
                glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER,buffers[j-1],GL_TEXTURE_2D,tex[j],0);
            }
        }
        if(g)glDrawBuffers(g,buffers);
        if(g&&glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)throw std::runtime_error("MRT incomplete");
        check("size");width=w;height=h;
    }
    void draw(GLuint* stamps){
        Guard state;
        if(state.fb!=0) throw std::runtime_error("unexpected render target");
        for(auto flag:{GL_BLEND,GL_DEPTH_TEST,GL_STENCIL_TEST,GL_CULL_FACE,GL_SCISSOR_TEST,GL_ALPHA_TEST,GL_DITHER,GL_FRAMEBUFFER_SRGB})
            glDisable(flag);
        glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
        glViewport(0,0,width,height);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D,tex[0]);
        if(stamps)glQueryCounter(stamps[0],GL_TIMESTAMP);
        glCopyTexSubImage2D(GL_TEXTURE_2D,0,0,0,0,0,width,height);
        if(stamps)glQueryCounter(stamps[1],GL_TIMESTAMP);
        check("scene copy");
        if(!g&&stamps)glQueryCounter(stamps[2],GL_TIMESTAMP);
        for(int step=g?0:1;step<2;++step){
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER,step?0:fbo);
            if(step) for(int j=1;j<=g;++j){
                glActiveTexture(GL_TEXTURE0+j);glBindTexture(GL_TEXTURE_2D,tex[j]);
            }
            glUseProgram(stages[step]);
            glBegin(GL_TRIANGLES);glVertex2f(-1,-1);glVertex2f(3,-1);glVertex2f(-1,3);glEnd();
            check(step?"residual":"feature");
            if(stamps)glQueryCounter(stamps[2+step],GL_TIMESTAMP);
        }
    }
};
}
