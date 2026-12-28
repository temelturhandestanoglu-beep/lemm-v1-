// Compile the twelve original inputs independently of the build-time generator.
// The embedded programs must be the exact bytes returned by the same D3DCompiler.
#ifndef LEMMY_GUARD_DXBC
#error Build this comparison with the product LEMMY_GUARD_DXBC flag
#endif
#include <windows.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <chrono>
#include <cstdio>
#include <cstring>
#include "LemmyGuardDxbc.h"
#include "../../OptiScaler/dlssnr/amd/Foveation.h"
#include "../../OptiScaler/dlssnr/amd/BoilFilter.h"
#include "../../OptiScaler/dlssnr/amd/GuideRepair.h"
#pragma comment(lib, "d3dcompiler.lib")

template<size_t N>
static bool Match(const char* name, const char* entry, const char* source, size_t length, UINT flags,
                  const unsigned char (&embedded)[N], const char* define = nullptr)
{
    using Clock = std::chrono::steady_clock;
    Microsoft::WRL::ComPtr<ID3DBlob> code, errors;
    const D3D_SHADER_MACRO macros[] = { { define, "1" }, {} };
    const char* label = define ? define : entry;
    const auto start = Clock::now();
    const HRESULT hr = D3DCompile(source, length, name, define ? macros : nullptr, nullptr, entry, "cs_5_0",
                                  flags, 0, &code, &errors);
    const double ms = std::chrono::duration<double, std::milli>(Clock::now() - start).count();
    if (FAILED(hr))
    {
        std::fprintf(stderr, "FAIL %s %s compile 0x%08lx %s\n", name, label, static_cast<unsigned long>(hr),
                     errors ? static_cast<const char*>(errors->GetBufferPointer()) : "");
        return false;
    }
    if (code->GetBufferSize() != N || std::memcmp(code->GetBufferPointer(), embedded, N))
    {
        std::fprintf(stderr, "FAIL %s %s different DXBC, runtime %zu bytes, embedded %zu bytes\n",
                     name, label, code->GetBufferSize(), N);
        return false;
    }
    std::printf("PASS %s %s matched %zu bytes, test compiler wall time %.3f ms\n", name, label, N, ms);
    return true;
}

int main()
{
    namespace DXBC = LemmyGuardDxbc;
    using AmdPreSr::BoilFilterShader;
    using AmdPreSr::Foveation::Shader;
    using AmdPreSr::GhostShader503;
    using AmdPresentExperimental::GuideRepairShader;
    constexpr UINT opt = D3DCOMPILE_OPTIMIZATION_LEVEL3;
    // Foveation and Boil included the terminating zero. #503 and GuideRepair excluded it.
    bool ok = Match("foveated NR", "WarpColour", Shader, sizeof(Shader), opt, DXBC::FoveationWarpColour);
    ok &= Match("foveated NR", "WarpGuides", Shader, sizeof(Shader), opt, DXBC::FoveationWarpGuides);
    ok &= Match("foveated NR", "UnwarpResult", Shader, sizeof(Shader), opt, DXBC::FoveationUnwarpResult);
    ok &= Match("NR boiling filter", "Prepare", BoilFilterShader, sizeof(BoilFilterShader), 0, DXBC::BoilPrepare);
    ok &= Match("NR boiling filter", "Filter", BoilFilterShader, sizeof(BoilFilterShader), 0, DXBC::BoilFilter);
    ok &= Match("Silver #503", "ReduceGhost503", GhostShader503, sizeof(GhostShader503) - 1, 0, DXBC::GhostReduce503);
    auto guide = [](const char* define, const auto& bytes)
    {
        return Match("Guide repair", "main", GuideRepairShader, std::strlen(GuideRepairShader),
                     D3DCOMPILE_OPTIMIZATION_LEVEL3, bytes, define);
    };
    ok &= guide("LUMA", DXBC::GuideLUMA);
    ok &= guide("FIT", DXBC::GuideFIT);
    ok &= guide("FILL", DXBC::GuideFILL);
    ok &= guide("APPLY", DXBC::GuideAPPLY);
    ok &= guide("WHOLE", DXBC::GuideWHOLE);
    ok &= guide("LIGHT", DXBC::GuideLIGHT);
    return ok ? 0 : 1;
}
