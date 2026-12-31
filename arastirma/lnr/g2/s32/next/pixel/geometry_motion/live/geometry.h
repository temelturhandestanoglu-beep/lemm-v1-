// Pinned Neverball world draw. Auxiliary MRT belongs to this GL context only.
// No readback in live operation. Pose and geometry commit only after swap.
#pragma once
#include <cstdint>
#include <fstream>
namespace g2 {
struct Geo {
    struct Pose {
        unsigned vbo;
        int group;
        GLfloat camera[16],view[16];
    };
    static constexpr int cap=8192;
    Pose pose[2][cap]{};
    int count[2]={},group=0,index=0,w=0,h=0,prior=-1,building=-1;
    bool enabled=false,trace=false;
    GLuint fb[2]={},tex[2]={},depth=0,labels=0,pass=0;
    GLint oldView,oldProjection,shape,valid,record;
    void init(bool diagnostic) {
        trace=diagnostic;
        pass=program(R"geo(#version 330 compatibility
in vec4 oldClip;
in float linearZ;
uniform vec2 sizeXY;
uniform int state;
uniform int identifier;
layout(location=0) out vec4 surface;
layout(location=1) out float tag;
void main(){
    surface=vec4(0);
    tag=0.;
    if(state<0)return;
    tag=float(identifier);
    surface.x=linearZ;
    if(state==0||oldClip.w<=0.||abs(oldClip.z)>oldClip.w)return;
    vec2 prev=(oldClip.xy/oldClip.w+.0)*(.5*sizeXY)+.5*sizeXY;
    vec2 v=(prev-gl_FragCoord.xy)*vec2(1.,-1.);
    surface.yzw=vec3(v,oldClip.w);
}
)geo",R"geo(#version 330 compatibility
uniform mat4 previousView;
uniform mat4 previousProjection;
out vec4 oldClip;
out float linearZ;
void main(){
    gl_Position=ftransform();
    vec4 q=gl_ModelViewMatrix*gl_Vertex;
    linearZ=-q.z;
    oldClip=previousProjection*(previousView*gl_Vertex);
}
)geo");
        oldView=glGetUniformLocation(pass,"previousView");
        oldProjection=glGetUniformLocation(pass,"previousProjection");
        shape=glGetUniformLocation(pass,"sizeXY");
        valid=glGetUniformLocation(pass,"state");
        record=glGetUniformLocation(pass,"identifier");
        glGenFramebuffers(2,fb);
        glGenTextures(2,tex);
        glGenRenderbuffers(1,&depth);
        if(trace)glGenRenderbuffers(1,&labels);
    }
    void release(){
        if(!pass)return;
        glDeleteProgram(pass);
        glDeleteTextures(2,tex);
        glDeleteFramebuffers(2,fb);
        glDeleteRenderbuffers(1,&depth);
        if(trace)glDeleteRenderbuffers(1,&labels);
        pass=depth=labels=0;
    }
    void invalidate(){prior=building=-1;enabled=false;group=0;}
    void resize(int width,int height){
        if(w==width&&h==height)return;
        invalidate();
        Guard g;
        GLint rb,samples;
        glGetIntegerv(GL_RENDERBUFFER_BINDING,&rb);
        glGetIntegerv(GL_SAMPLES,&samples);
        if(samples>1)throw std::runtime_error("geometry requires single sample");
        glBindRenderbuffer(GL_RENDERBUFFER,depth);
        glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH_COMPONENT24,width,height);
        if(trace){
            glBindRenderbuffer(GL_RENDERBUFFER,labels);
            glRenderbufferStorage(GL_RENDERBUFFER,GL_R32F,width,height);
        }
        glBindRenderbuffer(GL_RENDERBUFFER,rb);
        glActiveTexture(GL_TEXTURE0);
        glDisable(GL_SCISSOR_TEST);glColorMask(1,1,1,1);
        glClearColor(0,0,0,0);
        const GLenum mrt[2]={GL_COLOR_ATTACHMENT0,GL_COLOR_ATTACHMENT1};
        for(int k=0;k<2;k++){
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fb[k]);
            glBindTexture(GL_TEXTURE_2D,tex[k]);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
            glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA32F,width,height,0,GL_RGBA,GL_FLOAT,nullptr);
            glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex[k],0);
            glFramebufferRenderbuffer(GL_DRAW_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,depth);
            if(trace)glFramebufferRenderbuffer(GL_DRAW_FRAMEBUFFER,GL_COLOR_ATTACHMENT1,GL_RENDERBUFFER,labels);
            glDrawBuffers(trace?2:1,mrt);
            if(glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)
                throw std::runtime_error("geometry target incomplete");
            glClear(GL_COLOR_BUFFER_BIT);
        }
        check("geo resize");
        w=width;h=height;
    }
    void begin(int frame){
        if(building>=0)throw std::runtime_error("duplicate world render");
        Guard g;
        GLint vp[4];glGetIntegerv(GL_VIEWPORT,vp);
        if(g.fb||vp[0]||vp[1]||vp[2]!=w||vp[3]!=h)throw std::runtime_error("world viewport mismatch");
        building=frame;enabled=true;count[index]=0;
        glDisable(GL_SCISSOR_TEST);glColorMask(1,1,1,1);glDepthMask(GL_TRUE);
        glClearColor(0,0,0,0);glClearDepth(1.);
        // Invalidate previous depth itself, including after a non-world frame.
        if(prior!=frame-1){
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fb[1-index]);glClear(GL_COLOR_BUFFER_BIT);
            count[1-index]=0;
        }
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fb[index]);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glUseProgram(pass);glUniform2f(shape,float(w),float(h));
    }
    void mesh(unsigned vbo,unsigned n,int kind){
        if(!enabled||!group)return;
        if(count[index]==cap)throw std::runtime_error("geometry pose overflow");
        int i=count[index]++;
        Pose& p=pose[index][i];
        p.vbo=vbo;p.group=group;
        glGetFloatv(GL_PROJECTION_MATRIX,p.camera);
        glGetFloatv(GL_MODELVIEW_MATRIX,p.view);
        if(p.camera[11]!=-1.f||p.camera[15]!=0.f)throw std::runtime_error("unknown world projection");
        const Pose* last=nullptr;
        int j=1-index;
        auto match=[&](int k){return pose[j][k].vbo==vbo&&pose[j][k].group==group;};
        if(i<count[j]&&match(i))last=&pose[j][i];
        else for(int k=0;k<count[j];k++)if(match(k)){last=&pose[j][k];break;}
        Guard g;
        // A translucent mesh cannot lend its velocity to its background.
        bool opaque=kind==0 && !glIsEnabled(GL_ALPHA_TEST) && glIsEnabled(GL_DEPTH_TEST)
            && !glIsEnabled(GL_CLIP_PLANE1) && !glIsEnabled(GL_CLIP_PLANE2);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,fb[index]);
        glDisable(GL_BLEND);glDisable(GL_ALPHA_TEST);glDisable(GL_STENCIL_TEST);
        glDisable(GL_CLIP_PLANE1);glDisable(GL_CLIP_PLANE2);
        glUseProgram(pass);
        glUniform1i(valid,opaque?(last?1:0):-1);
        glUniform1i(record,i+1);
        if(last){
            glUniformMatrix4fv(oldView,1,GL_FALSE,last->view);
            glUniformMatrix4fv(oldProjection,1,GL_FALSE,last->camera);
        }
        glDrawElements(GL_TRIANGLES,n,GL_UNSIGNED_SHORT,nullptr);
    }
    void bind(GLuint shader){
        const char* names[]={"GeoNow","GeoPrev"};
        for(int i=0;i<2;i++){
            glActiveTexture(GL_TEXTURE1+i);
            glBindTexture(GL_TEXTURE_2D,tex[index^i]);
            glUniform1i(glGetUniformLocation(shader,names[i]),1+i);
        }
    }
    void commit(int frame){
        if(building==frame&&count[index]){
            prior=frame;index^=1;enabled=false;building=-1;
        }else invalidate();
    }
    void dump(int frame){
        if(!trace||building!=frame)return;
        GLint read;
        glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);
        std::vector<float> buffer(size_t(w)*h*4);
        auto emit=[&](const char* suffix,size_t channels){
            std::ofstream s(std::to_string(frame)+suffix,std::ios::binary);
            if(!s.write((char*)buffer.data(),size_t(w)*h*channels*4))throw std::runtime_error("geometry write");
        };
        glReadPixels(0,0,w,h,GL_DEPTH_COMPONENT,GL_FLOAT,buffer.data());
        emit(".depth",1);
        for(int k:{0,1}){
            glBindFramebuffer(GL_READ_FRAMEBUFFER,fb[index^k]);glReadBuffer(GL_COLOR_ATTACHMENT0);
            glReadPixels(0,0,w,h,GL_RGBA,GL_FLOAT,buffer.data());emit(k?".prev":".now",4);
            if(!k){
                glReadBuffer(GL_COLOR_ATTACHMENT1);
                glReadPixels(0,0,w,h,GL_RED,GL_FLOAT,buffer.data());emit(".tag",1);
                glReadBuffer(GL_COLOR_ATTACHMENT0);
            }
        }
        glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
        std::ofstream s(std::to_string(frame)+".pose");
        s<<std::setprecision(10);
        for(int k:{0,1})for(int i=0;i<count[index^k];i++){
            const Pose&p=pose[index^k][i];
            s<<k<<" "<<i+1<<" "<<p.vbo<<" "<<p.group;
            for(auto v:p.camera)s<<" "<<v;
            for(auto v:p.view)s<<" "<<v;
            s<<"\n";
        }
        check("geometry read");
    }
};
inline Geo geo;
}
