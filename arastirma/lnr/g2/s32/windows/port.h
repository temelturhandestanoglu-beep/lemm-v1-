#pragma once
#define NOMINMAX 1
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include <stdexcept>
#include <string>
#include <SDL.h>
#define GL_GLEXT_PROTOTYPES 1
#include <SDL_opengl.h>

// Windows exports only OpenGL 1.1 by name. Resolve the newer entry points
// for the active SDL context, before the menu and before the first toggle.
#define LOADERS(X) \
 X(ActiveTexture) X(AttachShader) X(BindFramebuffer) X(BindRenderbuffer) \
 X(CheckFramebufferStatus) X(CompileShader) X(CreateProgram) X(CreateShader) \
 X(DeleteFramebuffers) X(DeleteProgram) X(DeleteQueries) X(DeleteRenderbuffers) \
 X(DeleteShader) X(DrawBuffers) X(FramebufferRenderbuffer) X(FramebufferTexture2D) \
 X(GenFramebuffers) X(GenQueries) X(GenRenderbuffers) X(GetProgramiv) \
 X(GetQueryObjectiv) X(GetQueryObjectui64v) X(GetShaderInfoLog) X(GetShaderiv) \
 X(GetUniformLocation) X(LinkProgram) X(QueryCounter) X(RenderbufferStorage) \
 X(ShaderSource) X(Uniform1i) X(Uniform1iv) X(UseProgram)

namespace winport {
#define DECLARE(name) inline decltype(&gl##name) p##name = nullptr;
LOADERS(DECLARE)
#undef DECLARE

inline void load(){
    // Keep a second deny-sharing handle alive even if the parent vanishes.
    static HANDLE owner=CreateFileW(L"../playing.lock", GENERIC_READ|GENERIC_WRITE, 0,
        nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL|FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
    if(owner==INVALID_HANDLE_VALUE) throw std::runtime_error("session busy");

#define RESOLVE(name) \
    p##name = reinterpret_cast<decltype(p##name)>(SDL_GL_GetProcAddress("gl" #name)); \
    if (!p##name) throw std::runtime_error("OpenGL entry missing: gl" #name);
    LOADERS(RESOLVE)
#undef RESOLVE
}
inline int rss_kib(){
    PROCESS_MEMORY_COUNTERS mem{};
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &mem, sizeof(mem))) return -1;
    return static_cast<int>(mem.WorkingSetSize / 1024);
}
}
#undef LOADERS
#define glActiveTexture winport::pActiveTexture
#define glAttachShader winport::pAttachShader
#define glBindFramebuffer winport::pBindFramebuffer
#define glBindRenderbuffer winport::pBindRenderbuffer
#define glCheckFramebufferStatus winport::pCheckFramebufferStatus
#define glCompileShader winport::pCompileShader
#define glCreateProgram winport::pCreateProgram
#define glCreateShader winport::pCreateShader
#define glDeleteFramebuffers winport::pDeleteFramebuffers
#define glDeleteProgram winport::pDeleteProgram
#define glDeleteQueries winport::pDeleteQueries
#define glDeleteRenderbuffers winport::pDeleteRenderbuffers
#define glDeleteShader winport::pDeleteShader
#define glDrawBuffers winport::pDrawBuffers
#define glFramebufferRenderbuffer winport::pFramebufferRenderbuffer
#define glFramebufferTexture2D winport::pFramebufferTexture2D
#define glGenFramebuffers winport::pGenFramebuffers
#define glGenQueries winport::pGenQueries
#define glGenRenderbuffers winport::pGenRenderbuffers
#define glGetProgramiv winport::pGetProgramiv
#define glGetQueryObjectiv winport::pGetQueryObjectiv
#define glGetQueryObjectui64v winport::pGetQueryObjectui64v
#define glGetShaderInfoLog winport::pGetShaderInfoLog
#define glGetShaderiv winport::pGetShaderiv
#define glGetUniformLocation winport::pGetUniformLocation
#define glLinkProgram winport::pLinkProgram
#define glQueryCounter winport::pQueryCounter
#define glRenderbufferStorage winport::pRenderbufferStorage
#define glShaderSource winport::pShaderSource
#define glUniform1i winport::pUniform1i
#define glUniform1iv winport::pUniform1iv
#define glUseProgram winport::pUseProgram
