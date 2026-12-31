// Diagnostic execution of the game shader on FP32 or RGBA8 source rectangles.
// Test-only readbacks. No user window and no screen capture.
#include "game/filter.h"
#include <iostream>
int main(int argc,char**argv) try{
    if(argc!=5)throw std::runtime_error("probe model width height trace|screen");
    int w=std::stoi(argv[2]),h=std::stoi(argv[3]);
    bool trace=std::string(argv[4])=="trace";
    if(w<1||h<1||w>4096||h>4096)throw std::runtime_error("dimensions");
    g2::Model model(argv[1]);
    if(SDL_Init(SDL_INIT_VIDEO))throw std::runtime_error(SDL_GetError());
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK,SDL_GL_CONTEXT_PROFILE_COMPATIBILITY);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION,3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION,3);
    auto window=SDL_CreateWindow("LNR local unit test",0,0,w,h,SDL_WINDOW_OPENGL|SDL_WINDOW_HIDDEN);
    if(!window)throw std::runtime_error(SDL_GetError());
    auto ctx=SDL_GL_CreateContext(window);
    if(!ctx)throw std::runtime_error(SDL_GetError());
    std::cerr<<glGetString(GL_RENDERER)<<" / "<<glGetString(GL_VERSION)<<"\n";
    std::string text=g2::fast_shader(model);
    if(trace)text.insert(text.find('\n')+1,"#define PIXEL_TRACE 1\n");
    GLuint program=g2::program(text);
    glUseProgram(program);
    glUniform1i(glGetUniformLocation(program,"X"),0);
    GLuint tex[2]={},fb=0;
    glGenTextures(2,tex);
    glGenFramebuffers(1,&fb);
    glBindFramebuffer(GL_FRAMEBUFFER,fb);
    GLenum type=trace?GL_FLOAT:GL_UNSIGNED_BYTE,fmt=trace?GL_RGBA32F:GL_RGBA8;
    for(int i=1;i>=0;--i){
        glBindTexture(GL_TEXTURE_2D,tex[i]);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        glTexImage2D(GL_TEXTURE_2D,0,fmt,w,h,0,GL_RGBA,type,nullptr);
        if(i)glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex[i],0);
    }
    if(glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)throw std::runtime_error("bad framebuffer");
    glDisable(GL_DITHER);
    glViewport(0,0,w,h);
    glDrawBuffer(GL_COLOR_ATTACHMENT0);
    glReadBuffer(GL_COLOR_ATTACHMENT0);
    std::vector<char> buffer(size_t(w)*h*(trace?16:4));
    auto group=glGetUniformLocation(program,"groupIndex");
    int count=!trace?1:model.version==15?11:13;
    while(std::cin.peek()!=EOF){
        if(!std::cin.read(buffer.data(),buffer.size()))throw std::runtime_error("input size");
        glTexSubImage2D(GL_TEXTURE_2D,0,0,0,w,h,GL_RGBA,type,buffer.data());
        for(int j=0;j<count;j++){
            if(trace)glUniform1i(group,j);
            glBegin(GL_TRIANGLES);glVertex2f(-1,-1);glVertex2f(3,-1);glVertex2f(-1,3);glEnd();
            glReadPixels(0,0,w,h,GL_RGBA,type,buffer.data());
            g2::check("shader probe");
            if(!std::cout.write(buffer.data(),buffer.size()))throw std::runtime_error("output");
        }
    }
    glDeleteFramebuffers(1,&fb);
    glDeleteTextures(2,tex);
    glDeleteProgram(program);
    SDL_GL_DeleteContext(ctx);
    SDL_DestroyWindow(window);SDL_Quit();
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
