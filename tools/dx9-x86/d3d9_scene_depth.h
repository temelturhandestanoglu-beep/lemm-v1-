#pragma once
// Lemmylevni 1.3.1: the scene depth of a D3D9 game, for OptiScaler's final-image guides (F5 motion, XeFG). Shared by
// the 32-bit D3D9 proxy (proxy.cpp, which hands it to the 64-bit host) and OptiScaler's own D3D9 bridge for 64-bit
// games (OptiScaler/with_dx12/dx9_with_dx12.cpp, through D3D12).
//
// A plain D3D9 depth buffer cannot be read. A depth buffer at the back buffer's size, not multisampled, is therefore
// made an INTZ texture (a depth-stencil format, 24-bit depth and 8-bit stencil, that shaders can read; on AMD, NVIDIA and
// Intel GPUs): the device's automatic one, replaced right after CreateDevice and Reset, and those the game creates
// with CreateDepthStencilSurface. A depth texture the game made INTZ itself is read as it is. Then the choice of the
// 32-bit DXGI proxy (proxy_dxgi.cpp): the INTZ depth buffer that took the most draws in a frame is followed in the next;
// its depth is read at Present, and before a depth clear that ends a larger run of draws into it than any before in
// the frame (a depth buffer cleared again for a weapon or the HUD keeps the scene's). A clear to 0 marks reversed Z, a
// clear to 1 standard Z.
//
// Read means drawn, with a pixel shader, into an A8R8G8B8 render target shared by handle (the format the frame itself
// crosses in): depth in [0, 1] in the convention asked for (nearest 1 for [XeFG] DepthInverted), as a 24-bit integer
// in red (high byte), green and blue. The other side decodes it. The draw keeps the game's state: a state block of all
// state, its render targets, depth buffer and viewport are put back.
//
// The depth route arms after 30 fresh frames and stays armed through 120 missing frames. Each frame carries depth
// only if this frame captured it. Nothing here runs without INTZ support, on a pure device (no state to read back)
// or for a multisampled depth buffer.
#include <d3d9.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <vector>

namespace d3d9depth
{
using Microsoft::WRL::ComPtr;
constexpr D3DFORMAT Intz = static_cast<D3DFORMAT>(MAKEFOURCC('I', 'N', 'T', 'Z'));

using CreateDepthCall = HRESULT(STDMETHODCALLTYPE*)(IDirect3DDevice9*, UINT, UINT, D3DFORMAT, D3DMULTISAMPLE_TYPE,
                                                     DWORD, BOOL, IDirect3DSurface9**, HANDLE*);

class SceneDepth
{
    static constexpr unsigned Slots = 8;
    static constexpr UINT MinDraws = 4;
    static constexpr unsigned OnAfter = 30, OffAfter = 120;

    struct Slot
    {
        IDirect3DSurface9* key = nullptr;
        ComPtr<IDirect3DTexture9> texture;
        UINT draws = 0, run = 0;
    };

    std::recursive_mutex mutex;
    IDirect3DDevice9* device = nullptr; // followed; not owned
    UINT width = 0, height = 0;
    bool supported = false, pure = false, replaceLogged = false;
    UINT targets = 1;

    // The automatic depth buffer's replacement, held here; the game's own replacements are the game's.
    ComPtr<IDirect3DTexture9> autoTexture;
    ComPtr<IDirect3DSurface9> autoSurface;

    Slot slots[Slots];
    unsigned used = 0;
    Slot* current = nullptr;
    bool inScene = false;

    IDirect3DSurface9* selectedKey = nullptr;
    ComPtr<IDirect3DTexture9> selected;
    UINT copied = 0;
    bool reversed = false, reversedLogged = false;
    bool on = false, failed = false, accepted = true;
    bool sharedQuarantined = false;
    unsigned freshRun = 0, staleRun = 0;
    uint64_t frames = 0, freshFrames = 0, switches = 0;

    // The shared texture the depth is drawn into, and what draws it.
    ComPtr<IDirect3DTexture9> target;
    ComPtr<IDirect3DSurface9> targetSurface;
    HANDLE handle = nullptr;
    ComPtr<IDirect3DPixelShader9> shader;
    ComPtr<IDirect3DStateBlock9> block;

    static inline thread_local bool own = false;
    struct Mine
    {
        bool before;
        Mine() : before(own) { own = true; }
        ~Mine() { own = before; }
    };

    void Log(const char* format, ...)
    {
        if (!log)
            return;
        char text[512];
        va_list args;
        va_start(args, format);
        vsnprintf(text, sizeof(text), format, args);
        va_end(args);
        log(text);
    }

    static bool DepthFormat(D3DFORMAT f)
    {
        return f == D3DFMT_D24S8 || f == D3DFMT_D24X8 || f == D3DFMT_D16 || f == D3DFMT_D24X4S4 || f == D3DFMT_D15S1 ||
               f == D3DFMT_D32 || f == D3DFMT_D24FS8;
    }

    void ReleaseLocked()
    {
        current = nullptr;
        for (auto& s : slots)
            s = {};
        used = 0;
        selectedKey = nullptr;
        selected.Reset();
        copied = 0;
        on = false;
        freshRun = staleRun = 0;
        if (!sharedQuarantined)
        {
            targetSurface.Reset();
            target.Reset();
            handle = nullptr;
        }
        block.Reset();
        inScene = false;
    }

    Slot* FindKey(IDirect3DSurface9* key, bool add)
    {
        for (unsigned i = 0; i < used; ++i)
            if (slots[i].key == key)
                return &slots[i];
        if (!add || !key || used == Slots)
            return nullptr;
        D3DSURFACE_DESC desc {};
        if (FAILED(key->GetDesc(&desc)) || desc.Format != Intz || desc.Width != width || desc.Height != height ||
            desc.MultiSampleType != D3DMULTISAMPLE_NONE)
            return nullptr;
        ComPtr<IDirect3DTexture9> texture;
        if (FAILED(key->GetContainer(IID_PPV_ARGS(&texture))) || !texture)
            return nullptr;
        Slot& s = slots[used++];
        s = {};
        s.key = key;
        s.texture = texture;
        return &s;
    }

    bool Shader()
    {
        if (shader)
            return true;
        using Compile = HRESULT(WINAPI*)(LPCVOID, SIZE_T, LPCSTR, const D3D_SHADER_MACRO*, ID3DInclude*, LPCSTR, LPCSTR,
                                         UINT, UINT, ID3DBlob**, ID3DBlob**);
        static std::vector<char> code;
        static bool tried = false;
        if (!tried)
        {
            tried = true;
            const HMODULE module = LoadLibraryW(L"d3dcompiler_47.dll");
            const auto compile = module ? reinterpret_cast<Compile>(GetProcAddress(module, "D3DCompile")) : nullptr;
            // c0.x: 1 turns the depth around. The 24-bit integer goes out as red (high), green and blue bytes.
            static constexpr char text[] =
                "sampler2D z : register(s0); float4 c : register(c0);"
                "float4 main(float2 uv : TEXCOORD0) : COLOR {"
                "float d = tex2D(z, uv).r; d = saturate(lerp(d, 1 - d, c.x));"
                "float x = floor(d * 16777215.0 + 0.5);"
                "float r = floor(x / 65536.0); float g = floor((x - r * 65536.0) / 256.0);"
                "float b = x - r * 65536.0 - g * 256.0;"
                "return float4(r, g, b, 255.0) / 255.0; }";
            ComPtr<ID3DBlob> blob, errors;
            if (compile && SUCCEEDED(compile(text, sizeof(text) - 1, "Lemmylevni D3D9 depth", nullptr, nullptr, "main",
                                             "ps_2_0", 0, 0, &blob, &errors)))
            {
                const auto bytes = static_cast<const char*>(blob->GetBufferPointer());
                code.assign(bytes, bytes + blob->GetBufferSize());
            }
            else
                Log("depth (D3D9): d3dcompiler_47.dll %s; no scene depth", compile ? "could not compile" : "missing");
        }
        return !code.empty() &&
               SUCCEEDED(device->CreatePixelShader(reinterpret_cast<const DWORD*>(code.data()), &shader));
    }

    bool Target()
    {
        if (target)
            return handle != nullptr;
        HANDLE shared = nullptr;
        if (FAILED(device->CreateTexture(width, height, 1, D3DUSAGE_RENDERTARGET, D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT,
                                         &target, &shared)) ||
            !shared || FAILED(target->GetSurfaceLevel(0, &targetSurface)))
        {
            Log("depth (D3D9): no %ux%u render target shared by handle; no scene depth", width, height);
            target.Reset();
            targetSurface.Reset();
            failed = true;
            return false;
        }
        handle = shared;
        if (FAILED(device->CreateStateBlock(D3DSBT_ALL, &block)))
        {
            Log("depth (D3D9): no state block; no scene depth");
            failed = true;
            return false;
        }
        return true;
    }

    // The followed depth texture drawn into the shared target, the game's state kept.
    bool Convert()
    {
        if (failed || !selected || !Shader() || !Target())
            return false;
        Mine mine;
        ComPtr<IDirect3DSurface9> savedTargets[4], savedDepth;
        D3DVIEWPORT9 viewport {};
        if (FAILED(block->Capture()) || FAILED(device->GetViewport(&viewport)))
            return false;
        for (UINT i = 0; i < targets; ++i)
            device->GetRenderTarget(i, &savedTargets[i]);
        device->GetDepthStencilSurface(&savedDepth);
        const bool scene = inScene;
        if (!scene)
            device->BeginScene();

        device->SetRenderTarget(0, targetSurface.Get());
        for (UINT i = 1; i < targets; ++i)
            device->SetRenderTarget(i, nullptr);
        device->SetDepthStencilSurface(nullptr);
        const D3DVIEWPORT9 full { 0, 0, width, height, 0.f, 1.f };
        device->SetViewport(&full);
        device->SetVertexShader(nullptr);
        device->SetPixelShader(shader.Get());
        device->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
        device->SetTexture(0, selected.Get());
        device->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT);
        device->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT);
        device->SetSamplerState(0, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
        device->SetSamplerState(0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
        device->SetSamplerState(0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
        device->SetSamplerState(0, D3DSAMP_SRGBTEXTURE, FALSE);
        for (const D3DRENDERSTATETYPE off :
             { D3DRS_ZENABLE, D3DRS_ZWRITEENABLE, D3DRS_ALPHABLENDENABLE, D3DRS_ALPHATESTENABLE, D3DRS_STENCILENABLE,
               D3DRS_SCISSORTESTENABLE, D3DRS_FOGENABLE, D3DRS_SRGBWRITEENABLE, D3DRS_LIGHTING, D3DRS_CLIPPLANEENABLE,
               D3DRS_SEPARATEALPHABLENDENABLE })
            device->SetRenderState(off, FALSE);
        device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        device->SetRenderState(D3DRS_FILLMODE, D3DFILL_SOLID);
        device->SetRenderState(D3DRS_COLORWRITEENABLE, 0xF);
        const float invert[4] { wantNearestOne != reversed ? 1.f : 0.f, 0, 0, 0 };
        device->SetPixelShaderConstantF(0, invert, 1);
        struct Vertex
        {
            float x, y, z, w, u, v;
        };
        const float w = float(width), h = float(height);
        const Vertex quad[4] { { -0.5f, -0.5f, 0, 1, 0, 0 },
                               { w - 0.5f, -0.5f, 0, 1, 1, 0 },
                               { -0.5f, h - 0.5f, 0, 1, 0, 1 },
                               { w - 0.5f, h - 0.5f, 0, 1, 1, 1 } };
        const bool drawn = SUCCEEDED(device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, quad, sizeof(Vertex)));

        device->SetTexture(0, nullptr);
        if (!scene)
            device->EndScene();
        block->Apply();
        // Render target 0 cannot be unset; the others go back as they were, unset included.
        if (savedTargets[0])
            device->SetRenderTarget(0, savedTargets[0].Get());
        for (UINT i = 1; i < targets; ++i)
            device->SetRenderTarget(i, savedTargets[i].Get());
        device->SetDepthStencilSurface(savedDepth.Get());
        device->SetViewport(&viewport);
        return drawn;
    }

    void Replace(const D3DPRESENT_PARAMETERS* params)
    {
        if (!enabled || !supported || pure || !params || !params->EnableAutoDepthStencil ||
            params->MultiSampleType != D3DMULTISAMPLE_NONE || !DepthFormat(params->AutoDepthStencilFormat))
            return;
        Mine mine;
        if (FAILED(device->CreateTexture(width, height, 1, D3DUSAGE_DEPTHSTENCIL, Intz, D3DPOOL_DEFAULT, &autoTexture,
                                         nullptr)) ||
            FAILED(autoTexture->GetSurfaceLevel(0, &autoSurface)) ||
            FAILED(device->SetDepthStencilSurface(autoSurface.Get())))
        {
            Log("depth (D3D9): the automatic depth buffer could not become INTZ");
            autoSurface.Reset();
            autoTexture.Reset();
            return;
        }
        current = FindKey(autoSurface.Get(), true);
        Log("depth (D3D9): the automatic %ux%u depth buffer (format %u) is an INTZ texture", width, height,
            static_cast<UINT>(params->AutoDepthStencilFormat));
    }

    void Measure()
    {
        ComPtr<IDirect3DSurface9> back;
        D3DSURFACE_DESC desc {};
        width = height = 0;
        if (SUCCEEDED(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back)) && SUCCEEDED(back->GetDesc(&desc)))
        {
            width = desc.Width;
            height = desc.Height;
        }
    }

  public:
    void (*log)(const char*) = nullptr;
    bool enabled = true;
    // Used only by the isolated x86 host route. A timed-out reader may retain
    // this target across a game Reset; never overwrite or release it until the
    // helper process exit is observed by the bridge.
    void QuarantineShared(bool hostMayOwnTarget = true)
    {
        std::lock_guard guard(mutex);
        sharedQuarantined = true;
        enabled = false; // the bridge remains native until the next game process
        if (!hostMayOwnTarget)
        {
            targetSurface.Reset();
            target.Reset();
            handle = nullptr;
        }
        // All other capture objects are private to the game. Keep only the
        // target actually exposed to the isolated host, including partial post.
        ReleaseLocked();
    }
    void ReleaseQuarantinedShared()
    {
        std::lock_guard guard(mutex);
        if (!sharedQuarantined) return;
        sharedQuarantined = false;
        targetSurface.Reset();
        target.Reset();
        handle = nullptr;
    }
    // The convention the other side reads: 1 nearest ([XeFG] DepthInverted, on by default).
    bool wantNearestOne = true;

    // Set while this calls the device itself: the hooks pass those calls through.
    static bool Inside() { return own; }

    // A device the game created: followed from now, its automatic depth buffer made INTZ.
    void Created(IDirect3DDevice9* d, const D3DPRESENT_PARAMETERS* params)
    {
        std::lock_guard guard(mutex);
        if (!enabled || !d)
            return;
        autoSurface.Reset();
        autoTexture.Reset();
        ReleaseLocked();
        device = d;
        failed = false;
        D3DDEVICE_CREATION_PARAMETERS creation {};
        D3DDISPLAYMODE mode {};
        D3DCAPS9 caps {};
        ComPtr<IDirect3D9> api;
        supported = SUCCEEDED(d->GetCreationParameters(&creation)) && SUCCEEDED(d->GetDirect3D(&api)) &&
                    SUCCEEDED(api->GetAdapterDisplayMode(creation.AdapterOrdinal, &mode)) &&
                    SUCCEEDED(api->CheckDeviceFormat(creation.AdapterOrdinal, creation.DeviceType, mode.Format,
                                                     D3DUSAGE_DEPTHSTENCIL, D3DRTYPE_TEXTURE, Intz));
        pure = (creation.BehaviorFlags & D3DCREATE_PUREDEVICE) != 0;
        targets = SUCCEEDED(d->GetDeviceCaps(&caps)) && caps.NumSimultaneousRTs ? (caps.NumSimultaneousRTs > 4 ? 4u
                                                                                       : caps.NumSimultaneousRTs)
                                                                                  : 1u;
        Measure();
        Log("depth (D3D9): following the game's %ux%u depth buffers (INTZ %s%s)", width, height,
            supported ? "supported" : "not supported", pure ? ", pure device: no scene depth" : "");
        Replace(params);
    }

    // Before the device resets: everything of the default pool held here goes, as the game's must.
    void BeforeReset(IDirect3DDevice9* d)
    {
        std::lock_guard guard(mutex);
        if (d != device)
            return;
        {
            Mine mine;
            ComPtr<IDirect3DSurface9> bound;
            if (autoSurface && SUCCEEDED(d->GetDepthStencilSurface(&bound)) && bound.Get() == autoSurface.Get())
                d->SetDepthStencilSurface(nullptr);
        }
        autoSurface.Reset();
        autoTexture.Reset();
        ReleaseLocked();
    }
    void AfterReset(IDirect3DDevice9* d, const D3DPRESENT_PARAMETERS* params, HRESULT result)
    {
        std::lock_guard guard(mutex);
        if (d != device || FAILED(result))
            return;
        failed = false;
        Measure();
        Replace(params);
    }
    void Released(IDirect3DDevice9* d)
    {
        std::lock_guard guard(mutex);
        if (d != device)
            return;
        autoSurface.Reset();
        autoTexture.Reset();
        ReleaseLocked();
        device = nullptr;
    }

    // CreateDepthStencilSurface of the followed device: a back-buffer-sized, single-sampled one is an INTZ texture's.
    HRESULT CreateDepth(CreateDepthCall original, IDirect3DDevice9* d, UINT w, UINT h, D3DFORMAT format,
                        D3DMULTISAMPLE_TYPE samples, DWORD quality, BOOL discard, IDirect3DSurface9** out,
                        HANDLE* sharedHandle)
    {
        {
            std::lock_guard guard(mutex);
            if (enabled && !own && d == device && supported && !pure && out && !sharedHandle && w == width &&
                h == height && samples == D3DMULTISAMPLE_NONE && DepthFormat(format))
            {
                Mine mine;
                ComPtr<IDirect3DTexture9> texture;
                if (SUCCEEDED(d->CreateTexture(w, h, 1, D3DUSAGE_DEPTHSTENCIL, Intz, D3DPOOL_DEFAULT, &texture,
                                               nullptr)) &&
                    SUCCEEDED(texture->GetSurfaceLevel(0, out)))
                {
                    if (!replaceLogged)
                        Log("depth (D3D9): the game's %ux%u depth buffers (format %u) are INTZ textures", w, h,
                            static_cast<UINT>(format));
                    replaceLogged = true;
                    return D3D_OK;
                }
            }
        }
        return original(d, w, h, format, samples, quality, discard, out, sharedHandle);
    }

    // SetDepthStencilSurface of the followed device by the game.
    void Bind(IDirect3DDevice9* d, IDirect3DSurface9* surface)
    {
        if (own || d != device)
            return;
        std::lock_guard guard(mutex);
        current = surface && supported ? FindKey(surface, true) : nullptr;
    }
    void Draw(IDirect3DDevice9* d)
    {
        if (own || d != device)
            return;
        if (Slot* s = current)
        {
            ++s->draws;
            ++s->run;
        }
    }
    void Scene(IDirect3DDevice9* d, bool begin)
    {
        if (!own && d == device)
            inScene = begin;
    }
    // Before Clear of the followed device by the game.
    void Clear(IDirect3DDevice9* d, DWORD flags, float z)
    {
        if (own || d != device || !(flags & D3DCLEAR_ZBUFFER))
            return;
        std::lock_guard guard(mutex);
        if (sharedQuarantined) return;
        Slot* s = current;
        if (!s)
            return;
        if (s->key == selectedKey)
        {
            if (s->run >= MinDraws && s->run > copied && Convert())
                copied = s->run;
            if (z == 0.f || z == 1.f)
                reversed = z == 0.f;
        }
        s->run = 0;
    }

    // At the game's Present, before the frame is handed over: true when this frame carries the depth (Handle()).
    bool Present(IDirect3DDevice9* d)
    {
        std::lock_guard guard(mutex);
        if (sharedQuarantined || !enabled || d != device || !supported || pure)
            return false;
        const Slot* best = nullptr;
        for (unsigned i = 0; i < used; ++i)
            if (!best || slots[i].draws > best->draws)
                best = &slots[i];
        if (best && best->draws >= MinDraws && best->key != selectedKey)
        {
            if (selected)
                ++switches;
            selected = best->texture;
            selectedKey = best->key;
            reversedLogged = false;
            copied = 0;
            Log("depth (D3D9): following a %ux%u INTZ depth buffer (%u draws in the last frame)", width, height,
                best->draws);
        }
        bool fresh = false;
        if (selected)
        {
            const Slot* s = FindKey(selectedKey, false);
            if (s && s->run >= MinDraws && s->run > copied && Convert())
                copied = s->run;
            fresh = copied >= MinDraws;
            if (fresh && !reversedLogged)
            {
                Log("depth (D3D9): the game draws %s Z", reversed ? "reversed (cleared to 0)" : "standard");
                reversedLogged = true;
            }
        }
        // A new frame; the depth buffer bound now stays bound into it.
        ComPtr<IDirect3DTexture9> keep;
        IDirect3DSurface9* keepKey = nullptr;
        if (current)
        {
            keep = current->texture;
            keepKey = current->key;
        }
        current = nullptr;
        for (unsigned i = 0; i < used; ++i)
            slots[i] = {};
        used = 0;
        if (keep)
        {
            Slot& s = slots[used++];
            s.key = keepKey;
            s.texture = keep;
            current = &s;
        }
        copied = 0;
        ++frames;
        freshFrames += fresh ? 1 : 0;
        if (fresh)
        {
            staleRun = 0;
            if (!on && ++freshRun >= OnAfter)
            {
                on = true;
                Log("depth (D3D9): frames carry the game's depth");
            }
        }
        else
        {
            freshRun = 0;
            if (on && ++staleRun > OffAfter)
            {
                on = false;
                Log("depth (D3D9): no scene depth for %u frames; frames carry none", OffAfter);
            }
        }
        if (frames % 3600 == 0)
        {
            Log("depth (D3D9): %llu of the last 3600 frames had fresh depth, %llu moves between depth buffers",
                static_cast<unsigned long long>(freshFrames), static_cast<unsigned long long>(switches));
            freshFrames = switches = 0;
        }
        // Hysteresis keeps the route armed; it does not make an old shared texture current.
        return on && fresh && accepted && handle;
    }

    // The shared target, made now if it is not yet (for the other side to open before the first frame), or null.
    HANDLE Prepare()
    {
        std::lock_guard guard(mutex);
        if (sharedQuarantined || !enabled || !device || !supported || pure || failed || !width || !height)
            return nullptr;
        Mine mine;
        return Shader() && Target() ? handle : nullptr;
    }
    // Whether the other side took it; until it did, frames carry no depth.
    void Answered(bool taken)
    {
        std::lock_guard guard(mutex);
        if (taken != accepted)
        {
            freshRun = staleRun = 0;
            on = false;
        }
        accepted = taken;
    }
    HANDLE Handle()
    {
        std::lock_guard guard(mutex);
        return handle;
    }
    UINT Width() const { return width; }
    UINT Height() const { return height; }
};
} // namespace d3d9depth
