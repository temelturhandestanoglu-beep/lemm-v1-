// Optional, synchronous reference capture in a separate color + depth/stencil FBO.
// Called only on selected diagnostic frames. No additional simulation or presentation.
#pragma once
extern "C" void nr_redraw(float time);
namespace g2 {
inline void capture_reference(int frame, int width, int height, float time, int scale, char tag) {
    int w=width*scale,h=height*scale;
    if(width<=0 || height<=0 || w>8192 || h>8192)
        throw std::runtime_error("reference size");
    std::vector<unsigned char> bytes(size_t(w)*h*4);
    bool ok=false;
    {
        Guard guard;
        GLint read,rb,mode;
        glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);
        glGetIntegerv(GL_RENDERBUFFER_BINDING,&rb);
        glGetIntegerv(GL_MATRIX_MODE,&mode);
        glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS);
        glMatrixMode(GL_PROJECTION);glPushMatrix();
        glMatrixMode(GL_MODELVIEW);glPushMatrix();
        GLuint fbo=0,b[2]={};
        glGenFramebuffers(1,&fbo);
        glBindFramebuffer(GL_FRAMEBUFFER,fbo);
        // Match Mesa default-framebuffer rasterization and texture gradients.
        if(SDL_GL_ExtensionSupported("GL_MESA_framebuffer_flip_y")){
            auto flip = reinterpret_cast<PFNGLFRAMEBUFFERPARAMETERIPROC>(
                SDL_GL_GetProcAddress("glFramebufferParameteri"));
            if(flip)flip(GL_FRAMEBUFFER,GL_FRAMEBUFFER_FLIP_Y_MESA,GL_TRUE);
        }
        glGenRenderbuffers(2,b);
        glBindRenderbuffer(GL_RENDERBUFFER,b[0]);
        glRenderbufferStorage(GL_RENDERBUFFER,GL_RGBA8,w,h);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_RENDERBUFFER,b[0]);
        glBindRenderbuffer(GL_RENDERBUFFER,b[1]);
        glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH24_STENCIL8,w,h);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_STENCIL_ATTACHMENT,GL_RENDERBUFFER,b[1]);
        glReadBuffer(GL_COLOR_ATTACHMENT0);
        glDrawBuffer(GL_COLOR_ATTACHMENT0);
        ok=glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE;
        if(ok){
            glViewport(0,0,w,h);
            nr_redraw(time);
            glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,bytes.data());
        }
        glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,guard.fb);
        glBindRenderbuffer(GL_RENDERBUFFER,rb);
        glDeleteRenderbuffers(2,b);
        glDeleteFramebuffers(1,&fbo);
        glMatrixMode(GL_MODELVIEW);glPopMatrix();
        glMatrixMode(GL_PROJECTION);glPopMatrix();
        glMatrixMode(mode);glPopClientAttrib();
    }
    check("reference draw");
    if(!ok)throw std::runtime_error("incomplete reference target");
    std::ofstream file(std::to_string(frame)+tag+".rgba",std::ios::binary);
    if(!file.write(reinterpret_cast<char*>(bytes.data()),bytes.size()))
        throw std::runtime_error("cannot save measurement");
}
}
