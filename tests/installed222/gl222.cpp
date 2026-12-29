// Keep the upstream window checks, including all watchdog and timing limits.
#define main RunWindows222
#include "../gl_window_smoke.cpp"
#undef main
#include <filesystem>

int main(int argc, char** argv)
{
    wchar_t actual[MAX_PATH]{};
    const auto dll = GetModuleHandleW(L"opengl32.dll");
    if (!dll || !GetModuleFileNameW(dll, actual, MAX_PATH)) return Fail("no OpenGL module");
    const auto local = std::filesystem::current_path() / L"opengl32.dll";
    const bool installed = std::filesystem::exists(local);
    if (installed && !std::filesystem::equivalent(actual, local)) return Fail("proxy not loaded");
    std::printf("GL_TEST bits=%u installed=%u mode=%s\n", unsigned(8*sizeof(void*)), unsigned(installed), argv[1]);
    return RunWindows222(argc, argv);
}
