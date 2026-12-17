// Lemmylevni 2.1.14 (P0): the image guard's light HUD pass (Changes) failing on its own, by fault injection on D3D12
// WARP.
//   pipeline: ID3D12Device::CreateComputePipelineState refuses the Changes bytecode (a hook on the device's vtable);
//   shader:   D3DCompile refuses the Changes entry (the build without embedded bytecode compiles its HLSL at run time).
// A guard whose Changes cannot be made must stay on: from that same frame it runs Blocks, and every output and HUD
// mask equals that of a guard whose Changes works. Record never throws, and Changes is tried exactly once, however
// many frames, settings changes, resets, invalidations and idle periods follow. A failure of an essential program
// (Blocks) still turns the guard off as before: Record throws once, then returns NR's answer unchanged.
//   guard_changes214
// CI builds it twice: without LEMMY_GUARD_DXBC (both faults) and with the embedded bytecode the product uses
// (LEMMY_GUARD_DXBC from tools/gen_nr_guard.ps1; the pipeline faults). Exit code 0 only if every check holds.
#include "warp214.h"
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

using Warp214::ComPtr;
using Warp214::Fail;

namespace Fault
{
enum class What
{
    None,
    ChangesPipeline,
    ChangesShader,
    BlocksPipeline
};
What armed = What::None;
bool active = false; // inside the injected guard's Record only
int changesCompiles = 0, changesPipelines = 0, blocksPipelines = 0, referenceChangesPipelines = 0;
std::map<std::string, std::vector<unsigned char>> code; // runtime-compiled bytecode per entry
void Reset(What w)
{
    armed = w;
    active = false;
    changesCompiles = changesPipelines = blocksPipelines = referenceChangesPipelines = 0;
}
} // namespace Fault

#ifndef LEMMY_GUARD_DXBC
static HRESULT WINAPI HookedCompile(LPCVOID src, SIZE_T size, LPCSTR name, const D3D_SHADER_MACRO* defines,
                                    ID3DInclude* include, LPCSTR entry, LPCSTR target, UINT f1, UINT f2,
                                    ID3DBlob** out, ID3DBlob** errors)
{
    const bool changes = entry && std::strcmp(entry, "Changes") == 0;
    if (changes && Fault::active)
    {
        ++Fault::changesCompiles;
        if (Fault::armed == Fault::What::ChangesShader)
        {
            if (out)
                *out = nullptr;
            if (errors)
                *errors = nullptr;
            return E_FAIL;
        }
    }
    const HRESULT hr = D3DCompile(src, size, name, defines, include, entry, target, f1, f2, out, errors);
    if (SUCCEEDED(hr) && out && *out && entry && !defines)
    {
        const auto* p = static_cast<const unsigned char*>((*out)->GetBufferPointer());
        Fault::code[entry].assign(p, p + (*out)->GetBufferSize());
    }
    return hr;
}
#define D3DCompile HookedCompile
#endif
#include "../OptiScaler/dlssnr/amd/GoruntuKoruma.h"
#ifndef LEMMY_GUARD_DXBC
#undef D3DCompile
#endif

static bool SameCode(const D3D12_SHADER_BYTECODE& cs, const unsigned char* p, size_t n)
{
    return cs.pShaderBytecode && cs.BytecodeLength == n && std::memcmp(cs.pShaderBytecode, p, n) == 0;
}
static bool IsEntry(const D3D12_COMPUTE_PIPELINE_STATE_DESC* d, const char* entry)
{
#ifdef LEMMY_GUARD_DXBC
    if (!std::strcmp(entry, "Changes"))
        return SameCode(d->CS, LemmyGuardDxbc::Changes, sizeof(LemmyGuardDxbc::Changes));
    if (!std::strcmp(entry, "Blocks"))
        return SameCode(d->CS, LemmyGuardDxbc::Blocks, sizeof(LemmyGuardDxbc::Blocks));
    return false;
#else
    const auto it = Fault::code.find(entry);
    return it != Fault::code.end() && SameCode(d->CS, it->second.data(), it->second.size());
#endif
}

using CreateComputePipeline = HRESULT(STDMETHODCALLTYPE*)(ID3D12Device*, const D3D12_COMPUTE_PIPELINE_STATE_DESC*,
                                                           REFIID, void**);
static CreateComputePipeline realCreate = nullptr;
static HRESULT STDMETHODCALLTYPE HookedCreate(ID3D12Device* self, const D3D12_COMPUTE_PIPELINE_STATE_DESC* d,
                                              REFIID riid, void** out)
{
    if (d && IsEntry(d, "Changes"))
    {
        if (!Fault::active)
            ++Fault::referenceChangesPipelines;
        else
        {
            ++Fault::changesPipelines;
            if (Fault::armed == Fault::What::ChangesPipeline)
            {
                if (out)
                    *out = nullptr;
                return E_OUTOFMEMORY;
            }
        }
    }
    if (d && Fault::active && IsEntry(d, "Blocks"))
    {
        ++Fault::blocksPipelines;
        if (Fault::armed == Fault::What::BlocksPipeline)
        {
            if (out)
                *out = nullptr;
            return E_OUTOFMEMORY;
        }
    }
    return realCreate(self, d, riid, out);
}
static void HookPipelines(ID3D12Device* device)
{
    // IUnknown (3 slots) and ID3D12Object (4) come first, then GetNodeCount, CreateCommandQueue,
    // CreateCommandAllocator, CreateGraphicsPipelineState: CreateComputePipelineState is slot 11. The reference guard
    // counts its own Changes pipeline through this hook, so a wrong slot fails the test instead of passing it.
    void** table = *reinterpret_cast<void***>(device);
    DWORD old = 0;
    if (!VirtualProtect(&table[11], sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
        Fail("VirtualProtect on the device's table");
    realCreate = reinterpret_cast<CreateComputePipeline>(table[11]);
    table[11] = reinterpret_cast<void*>(&HookedCreate);
    VirtualProtect(&table[11], sizeof(void*), old, &old);
}

struct Step
{
    float tone = 0, colour = 0, hud = 0;
    bool dither = false, temporal = false, reset = false, invalidate = false;
    UINT idle = 0;
};
static std::vector<Step> Sequence(bool toneFirst)
{
    std::vector<Step> s;
    auto add = [&](int n, Step st)
    {
        for (int i = 0; i < n; ++i)
        {
            s.push_back(st);
            st.reset = st.invalidate = false;
            st.idle = 0;
        }
    };
    Step tone;
    tone.tone = .35f;
    tone.colour = .25f;
    tone.hud = .4f;
    tone.dither = tone.temporal = true;
    if (toneFirst)
        add(6, tone); // tone/colour on: Blocks in both guards, Changes not asked for yet
    Step hud;
    hud.hud = 1;
    hud.temporal = true;
    add(8, hud); // HUD and temporal history without tone/colour: Changes, or Blocks in its place
    hud.temporal = false;
    add(4, hud);
    Step reset = hud;
    reset.hud = .5f;
    reset.dither = true;
    reset.reset = true;
    add(3, reset);
    Step idle = hud;
    idle.temporal = true;
    idle.idle = 3; // history restarts, textures kept
    add(3, idle);
    idle.idle = 10; // more idle frames than descriptor sets: textures released and made again
    add(2, idle);
    Step invalid = hud;
    invalid.temporal = true;
    invalid.invalidate = true;
    add(3, invalid);
    Step colourOnly;
    colourOnly.tone = .35f;
    colourOnly.colour = .25f;
    add(4, colourOnly);
    Step temporal;
    temporal.temporal = true; // temporal history alone, still without tone/colour
    add(4, temporal);
    hud.dither = true;
    hud.temporal = true;
    add(4, hud);
    return s;
}

static void Scenario(Warp214::Gpu& g, const char* name, Fault::What what, UINT w, UINT h, bool toneFirst)
{
    Fault::Reset(what);
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    const auto shown = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    auto frame = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    auto answer = g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, read);
    AmdPreSr::GoruntuKoruma reference(g.device.Get()), injected(g.device.Get());
    Warp214::Scene scene(w, h, 7);
    Warp214::Readback outRef, outInj, maskRef, maskInj;
    const auto steps = Sequence(toneFirst);
    std::vector<unsigned char> f, n;
    UINT compared = 0, masks = 0, threw = 0, passed = 0;
    for (UINT i = 0; i < steps.size(); ++i)
    {
        const Step& st = steps[i];
        scene.Make(i, f, n);
        g.Upload(g.cmd.Get(), frame.Get(), read, f.data());
        g.Upload(g.cmd.Get(), answer.Get(), read, n.data());
        AmdPreSr::GoruntuKoruma::Settings s;
        s.tone = st.tone;
        s.colour = st.colour;
        s.hud = st.hud;
        s.dither = st.dither;
        s.temporal = st.temporal;
        for (UINT k = 0; k < st.idle; ++k)
        {
            reference.Idle();
            injected.Idle();
        }
        if (st.invalidate)
        {
            reference.Invalidate();
            injected.Invalidate();
        }
        const bool reset = i == 0 || st.reset;
        ID3D12Resource* a = nullptr;
        try
        {
            a = reference.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, s, reset, false);
        }
        catch (const std::exception& e)
        {
            Fail(std::string(name) + ": the working guard threw: " + e.what());
        }
        ID3D12Resource* b = nullptr;
        Fault::active = true;
        try
        {
            b = injected.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, s, reset, false);
        }
        catch (const std::exception& e)
        {
            Fault::active = false;
            if (what != Fault::What::BlocksPipeline)
                Fail(std::string(name) + ": Record threw on frame " + std::to_string(i) + ": " + e.what());
            ++threw;
            b = nullptr;
        }
        Fault::active = false;
        if (a == answer.Get())
            Fail(std::string(name) + ": the working guard did not run on frame " + std::to_string(i));
        if (what == Fault::What::BlocksPipeline)
        {
            // An essential program: the guard is off from the failing frame on, NR's answer passes unchanged.
            if (b && b != answer.Get())
                Fail(std::string(name) + ": a guard without Blocks still changed the image");
            passed += b == answer.Get();
            g.Run();
            continue;
        }
        if (b == answer.Get())
            Fail(std::string(name) + ": the guard turned itself off on frame " + std::to_string(i));
        g.Record(g.cmd.Get(), a, shown, outRef);
        g.Record(g.cmd.Get(), b, shown, outInj);
        ID3D12Resource* ma = reference.HudMask(w, h);
        ID3D12Resource* mb = injected.HudMask(w, h);
        if (!ma != !mb)
            Fail(std::string(name) + ": one guard has a HUD mask on frame " + std::to_string(i) + ", the other not");
        if (ma)
        {
            g.Record(g.cmd.Get(), ma, shown, maskRef);
            g.Record(g.cmd.Get(), mb, shown, maskInj);
        }
        g.Run();
        const auto diff = Warp214::Diff(g.Bytes(outRef), g.Bytes(outInj), w, 8);
        if (!diff.empty())
            Fail(std::string(name) + ": output of frame " + std::to_string(i) + " differs: " + diff);
        ++compared;
        if (ma)
        {
            const auto maskDiff = Warp214::Diff(g.Bytes(maskRef), g.Bytes(maskInj), w, 2);
            if (!maskDiff.empty())
                Fail(std::string(name) + ": HUD mask of frame " + std::to_string(i) + " differs: " + maskDiff);
            ++masks;
        }
    }
    char line[512];
    if (what == Fault::What::BlocksPipeline)
    {
        if (threw != 1 || passed + 1 != steps.size())
            Fail(std::string(name) + ": expected one exception and then NR's answer unchanged, got " +
                 std::to_string(threw) + " exception(s) and " + std::to_string(passed) + " unchanged frames");
        if (injected.ChangesUnavailable())
            Fail(std::string(name) + ": Changes reported unavailable although the guard failed before it");
        std::snprintf(line, sizeof line,
                      "PASS %s %ux%u: Blocks refused, Record threw once and the guard passed NR's answer unchanged "
                      "for %u frames (unchanged 2.1.13 behaviour for essential programs)",
                      name, w, h, passed);
        std::printf("%s\n", line);
        return;
    }
    if (Fault::referenceChangesPipelines < 1)
        Fail(std::string(name) + ": the working guard never made Changes; the hook did not see its pipeline");
    if (!injected.ChangesUnavailable() || injected.ChangesError().empty() || reference.ChangesUnavailable())
        Fail(std::string(name) + ": ChangesUnavailable/ChangesError do not report the failure");
    const int attempts = what == Fault::What::ChangesShader ? Fault::changesCompiles : Fault::changesPipelines;
    if (attempts != 1)
        Fail(std::string(name) + ": Changes was tried " + std::to_string(attempts) + " times, not once");
    if (what == Fault::What::ChangesShader && Fault::changesPipelines != 0)
        Fail(std::string(name) + ": a pipeline was made from a refused shader");
    std::snprintf(line, sizeof line,
                  "PASS %s %ux%u: %u frames, outputs and %u HUD masks identical to a guard whose Changes works; "
                  "guard stayed on; Changes tried once (compiles %d, pipelines %d); reported: %s",
                  name, w, h, compared, masks, Fault::changesCompiles, Fault::changesPipelines,
                  injected.ChangesError().c_str());
    std::printf("%s\n", line);
}

int main()
{
    Warp214::Gpu g;
    g.Init(true, false);
    HookPipelines(g.device.Get());
#ifdef LEMMY_GUARD_DXBC
    const char* build = "embedded bytecode (LEMMY_GUARD_DXBC, as the product)";
#else
    const char* build = "runtime-compiled HLSL";
#endif
    std::printf("guard_changes214: %s, WARP, %s\n", build, g.Mode());
    Scenario(g, "Changes pipeline refused", Fault::What::ChangesPipeline, 643, 367, false);
    Scenario(g, "Changes pipeline refused", Fault::What::ChangesPipeline, 1920, 1080, false);
    Scenario(g, "Changes pipeline refused after tone/colour frames", Fault::What::ChangesPipeline, 643, 367, true);
#ifndef LEMMY_GUARD_DXBC
    Scenario(g, "Changes shader refused", Fault::What::ChangesShader, 643, 367, false);
    Scenario(g, "Changes shader refused after tone/colour frames", Fault::What::ChangesShader, 323, 193, true);
#endif
    Scenario(g, "Blocks pipeline refused", Fault::What::BlocksPipeline, 323, 193, false);
    std::printf("PASS guard_changes214 (%s; %llu submissions validated, %llu warnings)\n", g.Mode(),
                static_cast<unsigned long long>(g.validated), static_cast<unsigned long long>(g.warnings));
    return 0;
}
