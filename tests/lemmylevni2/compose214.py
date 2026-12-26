"""Lemmylevni 2.1.16: the final compose (including BGRA8) with the product's own Compose and ComposeCopies on WARP.

ComposeBgra, ComposeCopies and Compose, the constructor's compose program and Texture are cut out of both headers
(b78b5356 for 2.1.13 and the current one) and compiled into one test, with the output texture made as Frame's
`if (!input)` block makes it. For RGBA8, RGB10A2 and BGRA8 frames at 1920x1080, 2560x1440, 3840x2160 and an odd
1283x721, with the backbuffer in PRESENT (as every caller gives it) or, for the copy and the shader, RENDER_TARGET, both
versions compose into their own copy of the same backbuffer from:
  the runtime's answer in NON_PIXEL_SHADER_RESOURCE (runtimeAnswer, direct copy for matching UNORM formats),
  a larger runtime answer (only the frame's extent is copied), an answer of another format (the shader in both), and
  an RGBA16F texture of the stabilizer or the image guard in NON_PIXEL|PIXEL_SHADER_RESOURCE (the shader in both),
three frames in a row on one context. The backbuffers must be equal bit for bit, and equal to the answer's codes where
the answer has the frame's format. A matching BGRA8 answer must not construct a draw pipeline.

States: with the D3D12 debug layer every barrier's state-before is checked against the state the layer tracks, across
lists too; ID3D12DebugCommandList::AssertResourceState checks after each compose that the answer is back in
NON_PIXEL_SHADER_RESOURCE, the backbuffer in its own state and `output` in COMMON; a following list then moves the
answer from NON_PIXEL_SHADER_RESOURCE as the next frame's runtime would. GPU-based validation (on by default here)
checks the state of every texture a shader reads through a descriptor. WARP214_AGILITY_DIR provides the layer.

  python tests/lemmylevni2/compose214.py [--no-gbv] [<2.1.13 PresentExperimental.h>]   (Windows, MSVC environment)
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
BASE = 'b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c'


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i + len(start))]


def pieces(text):
    text = text.lstrip('\ufeff').replace('\r\n', '\n')
    frame = cut(text, '    bool Frame(ID3D12Resource* back,', '    ComPtr<ID3D12DescriptorHeap> composeHeap;')
    create = cut(frame, '        if (!input)\n        {\n', '        if (desc.Width != width')
    # The one line of Frame's texture set the compose uses.
    assert ('            if (format != DXGI_FORMAT_B8G8R8A8_UNORM)\n'
            '                output = Texture(format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);\n') in create
    return {
        'CTOR': cut(text, '        D3D12_DESCRIPTOR_HEAP_DESC hd {};\n        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;\n'
                    '        hd.NumDescriptors = 2;', '    ComPtr<ID3D12Resource> Texture('),
        'TEXTURE': cut(text, '    ComPtr<ID3D12Resource> Texture(DXGI_FORMAT f,', '    // Bind these views once per resource set.'),
        'COMPOSE': cut(text, '    void ComposeBgra(ID3D12Resource* back, D3D12_RESOURCE_STATES backState)',
                       '};\ninline Context* context = nullptr;'),
        'CHECK': cut(text, 'inline void Check(HRESULT h)\n', '// The backbuffers NR takes'),
        'TRANSITION': cut(text, 'inline void Transition(ID3D12GraphicsCommandList* c, ID3D12Resource* r,', '\n}\n') + '\n}\n',
    }


PRELUDE = r'''
#include "warp214.h"
#include "AmdPreSr.h"
#include "PresentShaders212.h"
#include <array>
#include <random>
#include <stdexcept>
#include <string>
using Microsoft::WRL::ComPtr;
namespace DlssNr::Perf212
{
enum class Stage { Allocate };
struct Scope { explicit Scope(Stage) {} };
}
@CHECK@
@TRANSITION@
'''

CONTEXT = r'''
struct @NAME@
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12DescriptorHeap> heap, clearCpu, rtvHeap, composeHeap;
    ComPtr<ID3D12RootSignature> root, graphicsRoot;
    ComPtr<ID3D12PipelineState> pipeline, graphicsPipeline;
    ComPtr<ID3D12Resource> output;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    bool wrap = true; // 2.1.13 only: the read state around its BGRA8 draw (see source())
    @NAME@(Warp214::Gpu& g, ID3D12Device* d) : device(d), queue(g.queue)
    {
        Check(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)));
        Check(d->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&cmd)));
        Check(cmd->Close());
@CTOR@
@TEXTURE@
@COMPOSE@
    // Frame's texture set, as far as the compose uses it.
    void Size(UINT w, UINT h, DXGI_FORMAT f)
    {
        width = w;
        height = h;
        format = f;
        output.Reset();
        if (format != DXGI_FORMAT_B8G8R8A8_UNORM)
            output = Texture(format, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    }
    void Call(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, ID3D12Resource* result, bool runtimeAnswer,
              D3D12_RESOURCE_STATES resultState)
    {
        @CALL@
    }
};
'''

MAIN = r'''
static void Assert(Warp214::Gpu& g, ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES s,
                   const std::string& what)
{
    ComPtr<ID3D12DebugCommandList> debug;
    if (!g.debugLayer || FAILED(c->QueryInterface(IID_PPV_ARGS(&debug))))
        return;
    if (!debug->AssertResourceState(r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, s))
        Warp214::Fail(what + ": AssertResourceState refused");
}

struct Kind
{
    const char* name;
    DXGI_FORMAT format; // of the answer; UNKNOWN: the frame's
    int extraW, extraH;
    bool runtime;       // the runtime's own answer (Compose's runtimeAnswer)
    bool both;          // rests in NON_PIXEL|PIXEL_SHADER_RESOURCE (the image guard's output), else NON_PIXEL only
};

static UINT g_copies = 0, g_shader = 0, g_draw = 0, g_cases = 0, g_asserts = 0;

static void Case(Warp214::Gpu& g, Ctx213& a, Ctx214& b, UINT w, UINT h, DXGI_FORMAT frame, D3D12_RESOURCE_STATES backState,
                 const Kind& k, std::mt19937& rng)
{
    const DXGI_FORMAT af = k.format == DXGI_FORMAT_UNKNOWN ? frame : k.format;
    const UINT aw = w + k.extraW, ah = h + k.extraH;
    const auto answerState = k.both ? D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |
                                          D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE
                                    : D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    char label[200];
    std::snprintf(label, sizeof label, "%ux%u frame %d answer %s (%d, %ux%u) back state 0x%x", w, h, int(frame), k.name,
                  int(af), aw, ah, unsigned(backState));
    auto answer = g.Texture(aw, ah, af, D3D12_RESOURCE_FLAG_NONE, answerState);
    auto backA = g.Texture(w, h, frame, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET, backState);
    auto backB = g.Texture(w, h, frame, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET, backState);
    const UINT texel = Warp214::TexelBytes(af);
    std::vector<unsigned char> bytes(size_t(aw) * ah * texel), garbage(size_t(w) * h * 4);
    for (auto& v : bytes)
        v = (unsigned char) rng();
    if (af == DXGI_FORMAT_B8G8R8A8_UNORM)
    {
        // Every byte value in every channel, with distinct B/R and nonconstant alpha. Keep the random tail.
        for (UINT i = 0; i < 256; ++i)
        {
            bytes[4 * i + 0] = static_cast<unsigned char>(i);
            bytes[4 * i + 1] = static_cast<unsigned char>(i ^ 0xa5u);
            bytes[4 * i + 2] = static_cast<unsigned char>(255 - i);
            bytes[4 * i + 3] = static_cast<unsigned char>(i ^ 0x5au);
        }
    }
    if (af == DXGI_FORMAT_R16G16B16A16_FLOAT)
        for (size_t i = 0; i < bytes.size(); i += 2)
        {
            // Finite halves in [0, 1]: what the guard and the stabilizer write.
            const uint16_t v = uint16_t((rng() % 1024) | (uint16_t(rng() % 15) << 10));
            std::memcpy(&bytes[i], &v, 2);
        }
    for (auto& v : garbage)
        v = (unsigned char) rng();
    g.Upload(g.cmd.Get(), answer.Get(), answerState, bytes.data());
    g.Upload(g.cmd.Get(), backA.Get(), backState, garbage.data());
    g.Upload(g.cmd.Get(), backB.Get(), backState, garbage.data());
    g.Run();
    const bool flag = k.runtime;
    const bool copies = b.ComposeCopies(answer.Get(), flag);
    // The tested frames are the three typed UNORM formats supported by the direct path.
    const bool expected = k.runtime && af == frame;
    if (copies != expected)
        Warp214::Fail(std::string(label) + ": ComposeCopies chose " + (copies ? "the copy" : "the shader"));
    (copies ? g_copies : frame == DXGI_FORMAT_B8G8R8A8_UNORM ? g_draw : g_shader) += 3;
    Warp214::Readback ra, rb;
    for (int f = 0; f < 3; ++f)
    {
        // Three frames on one context: `output` and the answer go round their states each time.
        for (int v = 0; v < 2; ++v)
        {
            auto* c = v ? b.cmd.Get() : a.cmd.Get();
            auto* alloc = v ? b.allocator.Get() : a.allocator.Get();
            ID3D12Resource* back = v ? backB.Get() : backA.Get();
            Warp214::Check(alloc->Reset(), "allocator");
            Warp214::Check(c->Reset(alloc, nullptr), "list");
            if (v)
            {
                b.Call(back, backState, answer.Get(), flag, answerState);
                // The two eligible BGRA cases run first on a fresh context for each size.
                if (copies && frame == DXGI_FORMAT_B8G8R8A8_UNORM &&
                    (b.graphicsPipeline || b.rtvHeap || b.composeHeap))
                    Warp214::Fail(std::string(label) + ": direct BGRA copy created draw resources");
            }
            else
                a.Call(back, backState, answer.Get(), flag, answerState);
            Assert(g, c, answer.Get(), answerState, std::string(label) + ": the answer after the compose");
            Assert(g, c, back, backState, std::string(label) + ": the backbuffer after the compose");
            if (frame != DXGI_FORMAT_B8G8R8A8_UNORM)
                Assert(g, c, (v ? b.output : a.output).Get(), D3D12_RESOURCE_STATE_COMMON,
                       std::string(label) + ": output after the compose");
            g_asserts += frame == DXGI_FORMAT_B8G8R8A8_UNORM ? 2u : 3u;
            if (f == 2)
                g.Record(c, back, backState, v ? rb : ra);
            Warp214::Check(c->Close(), "Close");
            ID3D12CommandList* lists[] = { c };
            g.queue->ExecuteCommandLists(1, lists);
            g.Wait();
            g.Messages();
            ++g.validated;
        }
        // The next frame's runtime moves its answer out of NON_PIXEL_SHADER_RESOURCE: the layer checks that the
        // compose left it there.
        Warp214::Barrier(g.cmd.Get(), answer.Get(), answerState, D3D12_RESOURCE_STATE_COPY_DEST);
        Warp214::Barrier(g.cmd.Get(), answer.Get(), D3D12_RESOURCE_STATE_COPY_DEST, answerState);
        g.Run();
    }
    const auto x = g.Bytes(ra), y = g.Bytes(rb);
    const auto d = Warp214::Diff(x, y, w, 4);
    if (!d.empty())
        Warp214::Fail(std::string(label) + ": 2.1.16's backbuffer differs from 2.1.13's, " + d);
    if (af == frame)
    {
        // The answer's own codes over the frame's extent.
        std::vector<unsigned char> codes(size_t(w) * h * 4);
        for (UINT row = 0; row < h; ++row)
            std::memcpy(&codes[size_t(row) * w * 4], &bytes[size_t(row) * aw * 4], size_t(w) * 4);
        const auto e = Warp214::Diff(x, codes, w, 4);
        if (!e.empty())
            Warp214::Fail(std::string(label) + ": the backbuffer does not hold the answer's codes, " + e);
    }
    ++g_cases;
}

// RED/GREEN for the BGRA8 draw's state, under GPU-based validation: 2.1.13 reads the runtime's answer, resting in
// NON_PIXEL_SHADER_RESOURCE, in a pixel shader (an error); the fallback draw now restores the pixel read state around the draw.
static void RedGreen(Warp214::Gpu& g)
{
    const UINT w = 64, h = 32;
    const auto npsr = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    int errors[2] = {};
    for (int v = 0; v < 2; ++v)
    {
        auto answer = g.Texture(w, h, DXGI_FORMAT_B8G8R8A8_UNORM, D3D12_RESOURCE_FLAG_NONE, npsr);
        auto back = g.Texture(w, h, DXGI_FORMAT_B8G8R8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET);
        Ctx213 a(g, g.device.Get());
        Ctx214 b(g, g.device.Get());
        a.wrap = false;
        a.Size(w, h, DXGI_FORMAT_B8G8R8A8_UNORM);
        b.Size(w, h, DXGI_FORMAT_B8G8R8A8_UNORM);
        auto* c = v ? b.cmd.Get() : a.cmd.Get();
        auto* alloc = v ? b.allocator.Get() : a.allocator.Get();
        Warp214::Check(alloc->Reset(), "allocator");
        Warp214::Check(c->Reset(alloc, nullptr), "list");
        if (v)
            // Keep the draw under validation even though a runtime answer of this format now takes the copy.
            b.Call(back.Get(), D3D12_RESOURCE_STATE_COMMON, answer.Get(), false, npsr);
        else
            a.Call(back.Get(), D3D12_RESOURCE_STATE_COMMON, answer.Get(), true, npsr);
        Warp214::Check(c->Close(), "Close");
        ID3D12CommandList* lists[] = { c };
        g.queue->ExecuteCommandLists(1, lists);
        g.Wait();
        // One more submission: GPU-based validation reports when it reads its records back.
        Warp214::Check(g.cmd->Close(), "Close");
        ID3D12CommandList* more[] = { g.cmd.Get() };
        g.queue->ExecuteCommandLists(1, more);
        g.Wait();
        Warp214::Check(g.allocator->Reset(), "allocator");
        Warp214::Check(g.cmd->Reset(g.allocator.Get(), nullptr), "list");
        errors[v] = g.Messages("Incompatible resource state") ? 1 : 0;
    }
    if (!errors[0])
        Warp214::Fail("RedGreen: 2.1.13's BGRA8 draw was expected to read NON_PIXEL_SHADER_RESOURCE in a pixel shader");
    if (errors[1])
        Warp214::Fail("RedGreen: 2.1.16's BGRA8 draw still reads a texture outside PIXEL_SHADER_RESOURCE");
    std::printf("PASS RED/GREEN BGRA8 draw state: 2.1.13 reported by GPU-based validation, 2.1.16 clean\n");
}

int main(int argc, char** argv)
{
    const bool gbv = !(argc > 1 && !std::strcmp(argv[1], "--no-gbv"));
    Warp214::Gpu g;
    g.Init(true, gbv);
    std::printf("compose214: %s\n", g.Mode());
    std::mt19937 rng(214);
    const Kind kinds[] = {
        { "runtime answer", DXGI_FORMAT_UNKNOWN, 0, 0, true, false },
        { "larger runtime answer", DXGI_FORMAT_UNKNOWN, 32, 16, true, false },
        { "runtime answer of another format", DXGI_FORMAT_R8G8B8A8_UNORM, 0, 0, true, false },
        { "stabilizer/foveation RGBA16F", DXGI_FORMAT_R16G16B16A16_FLOAT, 0, 0, false, false },
        { "image guard RGBA16F", DXGI_FORMAT_R16G16B16A16_FLOAT, 0, 0, false, true },
    };
    if (g.gpuBased)
        RedGreen(g);
    const std::pair<UINT, UINT> sizes[] = { { 1283, 721 }, { 1920, 1080 }, { 2560, 1440 }, { 3840, 2160 } };
    for (auto [w, h] : sizes)
        for (DXGI_FORMAT frame : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM })
        {
            Ctx213 a(g, g.device.Get());
            Ctx214 b(g, g.device.Get());
            a.Size(w, h, frame);
            b.Size(w, h, frame);
            for (auto backState : { D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET })
                for (const Kind& k : kinds)
                {
                    // Every caller hands Frame the backbuffer in PRESENT or COMMON (both 0). ComposeBgra moves it to
                    // RENDER_TARGET itself, so a backbuffer already there is no case of the product's (its barrier
                    // would go from a state to the same one).
                    if (frame == DXGI_FORMAT_B8G8R8A8_UNORM && backState == D3D12_RESOURCE_STATE_RENDER_TARGET)
                        continue;
                    if (k.format == frame)
                        continue; // "another format" only where it is another
                    if ((w == 3840 || w == 2560) && backState == D3D12_RESOURCE_STATE_RENDER_TARGET && k.extraW)
                        continue;
                    Case(g, a, b, w, h, frame, backState, k, rng);
                }
            std::printf("PASS %ux%u format %d: 2.1.13 and 2.1.16 backbuffers identical\n", w, h, int(frame));
            std::fflush(stdout);
        }
    std::printf("PASS compose214: %u cases x 3 frames; 2.1.16 copied %u, ran the shader %u and drew %u frames; %u state "
                "assertions; %s, %llu submissions validated, %llu warnings\n",
                g_cases, g_copies, g_shader, g_draw, g_asserts, g.Mode(), static_cast<unsigned long long>(g.validated),
                static_cast<unsigned long long>(g.warnings));
    return 0;
}
'''


def source(old, new):
    out = PRELUDE.replace('@CHECK@', new['CHECK']).replace('@TRANSITION@', new['TRANSITION'])
    # 2.1.13's BGRA8 draw reads a NON_PIXEL_SHADER_RESOURCE texture in a pixel shader (RedGreen shows the error). For the
    # image comparison its call gets the read state around it here; the compose itself is the header's.
    ref = ('(void) runtimeAnswer;\n'
           '        constexpr auto both = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | '
           'D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;\n'
           '        const bool lift = wrap && format == DXGI_FORMAT_B8G8R8A8_UNORM && '
           '!(resultState & D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);\n'
           '        if (lift) Transition(cmd.Get(), result, resultState, both);\n'
           '        Compose(back, backState, result);\n'
           '        if (lift) Transition(cmd.Get(), result, both, resultState);')
    for name, p, call in (('Ctx213', old, ref),
                          ('Ctx214', new, '(void) wrap; Compose(back, backState, result, runtimeAnswer, resultState);')):
        ctx = CONTEXT.replace('@NAME@', name).replace('@CALL@', call)
        for key in ('CTOR', 'TEXTURE', 'COMPOSE'):
            ctx = ctx.replace('@' + key + '@', p[key])
        out += ctx
    return out + MAIN


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-gbv', action='store_true')
    ap.add_argument('--emit')
    ap.add_argument('prior', nargs='?')
    args = ap.parse_args()
    if args.prior:
        old_text = Path(args.prior).read_text(encoding='utf-8-sig')
    else:
        old_text = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/PresentExperimental.h'],
                                           cwd=ROOT).decode('utf-8-sig')
    new = pieces((AMD / 'PresentExperimental.h').read_text(encoding='utf-8-sig'))
    old = pieces(old_text)
    assert 'bool ComposeCopies(' in new['COMPOSE'] and 'ComposeCopies' not in old['COMPOSE']
    code = source(old, new)
    if args.emit:
        Path(args.emit).write_text(code, encoding='utf-8')
        return
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp / 'compose214.cpp').write_text(code, encoding='utf-8')
        exe = tmp / 'compose214.exe'
        subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                        '/I' + str(ROOT / 'tests'), '/I' + str(AMD), str(tmp / 'compose214.cpp'), '/Fe:' + str(exe),
                        '/Fo:' + str(tmp) + os.sep], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        agility = os.environ.get('WARP214_AGILITY_DIR')
        if agility:
            shutil.copytree(agility, tmp / 'D3D12')
        r = subprocess.run([str(exe)] + (['--no-gbv'] if args.no_gbv else []), cwd=tmp, capture_output=True,
                           text=True, timeout=2400)
        sys.stdout.write(r.stdout)
        if r.returncode:
            sys.stdout.write(r.stderr)
            raise SystemExit(f'FAIL compose214: exit {r.returncode}')


if __name__ == '__main__':
    main()
