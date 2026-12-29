// Observation around SwapBuffers only. No changes to OptiScaler or to the context.
#define NOMINMAX
#include <windows.h>
#include <GL/gl.h>
#include <cstdio>

static BOOL CountSwap(HDC dc)
{
    static unsigned calls = 0;
    ++calls;
    if (calls == 1)
        std::printf("DRIVER name=%s version=%s shader_entry=%d\n", glGetString(GL_RENDERER),
                    glGetString(GL_VERSION), wglGetProcAddress("glCreateShader") != nullptr);
    if (calls <= 3)
    {
        std::printf("SWAP %u begin\n", calls);
        std::fflush(stdout);
    }
    BOOL ok = SwapBuffers(dc);
    if (calls <= 3) std::printf("SWAP %u return=%d\n", calls, int(ok));
    return ok;
}

#define SwapBuffers CountSwap
#include "gl222.cpp"
