"""Compare ordinary and prepared guard outputs and HUD masks on D3D12 WARP, including real PSO adoption.

Run from an x64 MSVC prompt with the directory produced by tools/gen_nr_guard.ps1 as the only argument.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard214 import namespaced  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'

HARNESS = r'''
#include "warp214.h"
#include "guard_public.h"

using G = Guard217::GoruntuKoruma;
using Warp214::Fail;
struct Option
{
    UINT value = 0;
    UINT value_or_default() const { return value; }
};
struct Options
{
    bool LemmyMatchMigrated = false;
    Option MochizukiRenoSourceEncoding, LemmyToneFidelity, LemmyColourFidelity, LemmyAdaptiveBlack, LemmyLightColour;
    Option LemmyHudGuard, LemmyGuardTemporal, LemmyDither, LemmyGuardHalo, LemmyLevelMatch;
};

static void Test(Warp214::Gpu& gpu, UINT path)
{
    constexpr UINT w = 323, h = 193;
    const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    const auto shown = read | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    const auto format = DXGI_FORMAT_R8G8B8A8_UNORM;
    auto frame = gpu.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, read);
    auto answer = gpu.Texture(w, h, format, D3D12_RESOURCE_FLAG_NONE, read);
    Warp214::Scene scene(w, h, 23);
    Warp214::Readback output[2], mask[2];
    std::vector<unsigned char> f, n;
    const bool sr = path == 0;
    G::Settings s;
    Options cfg;
    if (path == 1 || path == 5)
    {
        cfg.LemmyGuardHalo.value = 1;
        s.halo = true;
    }
    if (path == 2 || path == 3)
    {
        cfg.LemmyHudGuard.value = cfg.LemmyGuardTemporal.value = 1;
        s.hud = 1;
        s.temporal = true;
        if (path == 3)
        {
            cfg.LemmyMatchMigrated = true;
            cfg.LemmyLightColour.value = 1;
            s.lightColour = true;
        }
    }
    if (path >= 4)
    {
        cfg.LemmyLevelMatch.value = 1;
        s.levelMatch = 1;
    }
    AmdPreSr::Frame input {};
    input.width = w;
    input.height = h;
    input.colour = frame.Get();
    // Exercise the same production entry points for both arms of the comparison.
    constexpr auto key = L"LEMMY_GUARD_WARMUP";
    if (!SetEnvironmentVariableW(key, L"0"))
        Fail("disable guard preparation");
    G reference(gpu.device.Get());
    if (sr)
        reference.PrepareSurface();
    else
        reference.PreparePresent(cfg, format);
    if (reference.pending || AmdPreSr::Warm217::busy.load() || AmdPreSr::Warm217::Enabled())
        Fail("guard opt-out created background work");
    if (!SetEnvironmentVariableW(key, nullptr) || !AmdPreSr::Warm217::Enabled())
        Fail("missing override must select automatic guard preparation");
    std::unique_ptr<G> prepared;
    for (UINT i = 0; i < 10; ++i)
    {
        scene.Make(i, f, n);
        auto* cmd = gpu.cmd.Get();
        gpu.Upload(cmd, frame.Get(), read, f.data());
        gpu.Upload(cmd, answer.Get(), read, n.data());
        auto record = [&](G& guard, UINT index)
        {
            auto* image = sr ? guard.RecordSurface(cmd, input, answer.Get(), 1)
                             : guard.Record(cmd, frame.Get(), answer.Get(), w, h, s, i == 0 || i == 8, false);
            if (!image || image == answer.Get() || image->GetDesc().Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
                guard.MatchUnavailable() || guard.ChangesUnavailable() || guard.sceneFailed)
                Fail("guard unexpectedly skipped");
            gpu.Record(cmd, image, sr ? read : shown, output[index]);
            if (s.hud > 0)
            {
                auto* hud = guard.HudMask(w, h);
                if (!hud)
                    Fail("missing HUD mask");
                gpu.Record(cmd, hud, shown, mask[index]);
            }
        };
        record(reference, 0);
        if (!i)
        {
            // Test only. Production never waits. Allow a fresh test instance if the system pool missed the window.
            std::shared_ptr<G::Preparation> job;
            std::shared_ptr<AmdPreSr::ToneMatch::Preparation> tone; // follows the guard's own programs in one task
            for (int trial = 0; trial < 3; ++trial)
            {
                prepared = std::make_unique<G>(gpu.device.Get());
                if (sr)
                    prepared->PrepareSurface();
                else
                    prepared->PreparePresent(cfg, format);
                job = prepared->pending;
                tone = prepared->toneMatch ? prepared->toneMatch->pending : nullptr;
                if (bool(job) != (path != 4) || bool(tone) != (path >= 4))
                    Fail("guard warmup was not queued");
                const auto start = GetTickCount64();
                while (AmdPreSr::Warm217::busy.load(std::memory_order_acquire))
                {
                    if (GetTickCount64() - start > 30000)
                        Fail("guard warmup callback did not finish");
                    Sleep(1);
                }
                if (job ? (job->published.load() & job->plan) != 0 : tone->made.load() > 1)
                    break;
            }
            const unsigned ready = job ? job->published.load() : 0u;
            const UINT made = tone ? tone->made.load() : 0u;
            if (job ? !(ready & G::Root) || !(ready & job->plan) || job->staging->heap || job->staging->output
                    : made < 2)
                Fail("no PSO prepared or unexpected frame resource in worker");
            record(*prepared, 1);
            if (prepared->pending || (job && prepared->root.Get() != job->staging->root.Get()))
                Fail("prepared root was not adopted");
            if (tone && (prepared->toneMatch->pending || prepared->toneMatch->failed))
                Fail("prepared match was not taken over");
            for (UINT part = 0; part < made; ++part)
            {
                const auto& a = tone->programs;
                const auto& b = prepared->toneMatch->programs;
                if (part ? !a.pass[part - 1] || a.pass[part - 1].Get() != b.pass[part - 1].Get()
                         : !a.root || a.root.Get() != b.root.Get())
                    Fail("prepared match program was not adopted");
            }
            UINT count = 0;
            auto adopted = [&](unsigned bit, auto member)
            {
                if (!(ready & bit))
                    return;
                const auto* p = (job->staging.get()->*member).Get();
                if (!p || (prepared.get()->*member).Get() != p)
                    Fail("prepared PSO was not adopted");
                ++count;
            };
            if (job)
            {
                adopted(G::Surface, &G::surface);
                adopted(G::Blocks, &G::blocks);
                adopted(G::Share, &G::shares);
                adopted(G::Apply, &G::apply);
                adopted(G::Changes, &G::changes);
                adopted(G::Scene, &G::sceneApply);
            }
            std::printf("path %u: adopted %u PSOs, plan %u, ready %u; match parts %u of 8\n", path, count,
                        job ? job->plan : 0u, ready, made);
        }
        else
            record(*prepared, 1);
        gpu.Run();
        auto compare = [&](Warp214::Readback* rb)
        {
            const auto diff = Warp214::Diff(gpu.Bytes(rb[0]), gpu.Bytes(rb[1]), w, rb[0].texel);
            if (!diff.empty())
                Fail("warm217 path " + std::to_string(path) + " frame " + std::to_string(i) + " " + diff);
        };
        compare(output);
        if (s.hud > 0)
            compare(mask);
    }
}

int main()
{
    constexpr auto key = L"LEMMY_GUARD_WARMUP";
    if (!SetEnvironmentVariableW(key, L"1") || !AmdPreSr::Warm217::Enabled())
        Fail("explicit guard enable");
    if (!SetEnvironmentVariableW(key, L"x") || AmdPreSr::Warm217::Enabled() ||
        !SetEnvironmentVariableW(key, L"11") || AmdPreSr::Warm217::Enabled())
        Fail("invalid override must disable guard preparation");
    Warp214::Gpu gpu;
    gpu.Init(true, false);
    for (UINT path = 0; path < 6; ++path)
        Test(gpu, path);
    gpu.Messages();
    std::printf("PASS warm217 WARP: 60 FP16 frames and 20 HUD masks bit-identical, default vs opt-out, %s\n", gpu.Mode());
}
'''


def main():
    dxbc = Path(sys.argv[1]).resolve()
    assert (dxbc / 'LemmyGuardDxbc.h').is_file()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        current = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
        (tmp / 'guard_public.h').write_text(namespaced(current, 'Guard217'), encoding='utf-8')
        # Found before the product's own copy: it is next to the header that includes it.
        match = (AMD / 'ToneMatch.h').read_text(encoding='utf-8-sig').replace('\r\n', '\n')
        assert match.count('class ToneMatch\n{\n') == 1
        match = match.replace('class ToneMatch\n{\n', 'struct ToneMatch\n{\n').replace('\n  private:\n', '\n  public:\n')
        (tmp / 'ToneMatch.h').write_text(match, encoding='utf-8')
        (tmp / 'run.cpp').write_text(HARNESS, encoding='utf-8')
        exe = tmp / 'warm217.exe'
        subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                        '/DLEMMY_GUARD_DXBC', '/I' + str(dxbc), '/I' + str(AMD), '/I' + str(ROOT / 'tests'),
                        'run.cpp', '/Fe:' + str(exe)], cwd=tmp, check=True)
        if agility := os.environ.get('WARP214_AGILITY_DIR'):
            shutil.copytree(agility, tmp / 'D3D12')
        subprocess.run([str(exe)], cwd=tmp, check=True, timeout=240)


if __name__ == '__main__':
    main()
