#pragma once
// Lemmylevni 1.3.1: the scene depth of a 64-bit D3D11 game, for the final-image guides (F5 motion, XeFG) on the D3D11
// frame generation route (Dx11wDx12SC). The same choice as the 32-bit bridge's proxy (tools/dx9-x86/proxy_dxgi.cpp,
// SceneDepth), which found Black Ops II's: the depth buffer at the back buffer's size that took the most draws in a
// frame is the scene's. Its contents are copied at Present, and before a depth clear that ends a larger run of draws
// into it than any before in the frame, so a depth buffer cleared again for a weapon or the HUD keeps the scene's.
// Dx11DepthCrossing then draws the copy into the D3D12 side's texture in the convention [XeFG] DepthInverted asks for
// (nearest 1 by default). A clear to 0 marks reversed Z, a clear to 1 standard Z; standard until a clear is seen.
//
// Only the immediate context of the device Dx11wDx12SC wraps is followed. ResTrack_Dx11's detours on d3d11's context
// methods (resource_tracking/ResTrack_dx11.cpp) report its depth binds, draws and depth clears, also for a game that
// calls them through addresses it kept. Draws on deferred contexts are not seen. Frames carry the depth after 30 frames
// in a row with fresh depth. The route stays armed through 120 missing frames, but a frame without a fresh copy
// carries none. Not used in the 32-bit bridge host, whose depth comes from the proxy. [DlssNr] SceneDepth=false turns it off.
#include <d3d11_4.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <mutex>

class Dx11SceneDepth
{
    template <class T> using ComPtr = Microsoft::WRL::ComPtr<T>;
    static constexpr unsigned Slots = 16;
    // Fewer draws than this into a depth buffer is not a scene (a menu, a loading screen).
    static constexpr UINT MinDraws = 4;
    static constexpr unsigned OnAfter = 30, OffAfter = 120;

    // A depth buffer drawn into this frame. key: its resource as the view's GetResource gives it.
    struct Slot
    {
        ID3D11Resource* key = nullptr;
        ComPtr<ID3D11Texture2D> texture;
        UINT draws = 0, run = 0, binds = 0;
        // Its draws, or its binds where the draws cannot be seen.
        UINT Work() const { return draws ? draws : binds; }
        UINT RunWork() const { return run ? run : binds; }
    };

    std::mutex mutex;
    std::atomic<ID3D11DeviceContext*> tracked { nullptr };
    Slot slots[Slots];
    unsigned used = 0;
    std::atomic<Slot*> current { nullptr };

    // Not owned: Dx11wDx12SC holds it and ends this before it lets it go (EndFor).
    ID3D11Device* device = nullptr;
    UINT width = 0, height = 0;

    // The depth buffer followed, and the copy of its largest run of draws so far this frame.
    ID3D11Resource* selectedKey = nullptr;
    ComPtr<ID3D11Texture2D> selected, backup;
    ComPtr<ID3D11ShaderResourceView> backupView;
    DXGI_FORMAT selectedFormat = DXGI_FORMAT_UNKNOWN;
    UINT selectedSamples = 1;
    bool multisampled = false;
    UINT copied = 0;
    unsigned switches = 0;
    bool reversed = false, reversedLogged = false;
    bool on = false;
    unsigned freshRun = 0, staleRun = 0;
    uint64_t frames = 0, freshFrames = 0;

    // The census for the log: every depth view bound on the followed context between two reports, with its draws and
    // clears, and draws without depth. After 120 and 600 frames, then every 3600, ten times.
    struct Seen
    {
        ID3D11Resource* key = nullptr;
        UINT width = 0, height = 0, format = 0, samples = 0, view = 0, arraySize = 0, bind = 0;
        uint64_t draws = 0, clears = 0, binds = 0;
    };
    static constexpr unsigned SeenSlots = 24;
    Seen seen[SeenSlots];
    unsigned seenUsed = 0, reports = 0;
    std::atomic<Seen*> seenCurrent { nullptr };
    std::atomic<uint64_t> drawsWithoutDepth { 0 };
    uint64_t censusFrames = 0;

    Dx11SceneDepth() = default;

  public:
    struct Frame
    {
        // The copy of the scene depth (its read format), or null when frames carry none.
        ID3D11ShaderResourceView* view = nullptr;
        bool multisampled = false, reversed = false;
    };

    // Never destroyed: the detours may run while the process exits.
    static Dx11SceneDepth& Instance()
    {
        static Dx11SceneDepth* instance = new Dx11SceneDepth;
        return *instance;
    }

    // The typeless format a depth buffer is copied into and the format it is read as; false for formats that are not
    // depth.
    static bool DepthFormats(DXGI_FORMAT format, DXGI_FORMAT& typeless, DXGI_FORMAT& read)
    {
        switch (format)
        {
        case DXGI_FORMAT_D24_UNORM_S8_UINT:
        case DXGI_FORMAT_R24G8_TYPELESS:
        case DXGI_FORMAT_R24_UNORM_X8_TYPELESS:
            typeless = DXGI_FORMAT_R24G8_TYPELESS;
            read = DXGI_FORMAT_R24_UNORM_X8_TYPELESS;
            return true;
        case DXGI_FORMAT_D32_FLOAT:
        case DXGI_FORMAT_R32_TYPELESS:
        case DXGI_FORMAT_R32_FLOAT:
            typeless = DXGI_FORMAT_R32_TYPELESS;
            read = DXGI_FORMAT_R32_FLOAT;
            return true;
        case DXGI_FORMAT_D32_FLOAT_S8X24_UINT:
        case DXGI_FORMAT_R32G8X24_TYPELESS:
        case DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS:
            typeless = DXGI_FORMAT_R32G8X24_TYPELESS;
            read = DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS;
            return true;
        case DXGI_FORMAT_D16_UNORM:
        case DXGI_FORMAT_R16_TYPELESS:
        case DXGI_FORMAT_R16_UNORM:
            typeless = DXGI_FORMAT_R16_TYPELESS;
            read = DXGI_FORMAT_R16_UNORM;
            return true;
        default:
            return false;
        }
    }

    // A call on the followed immediate context by the game. One pointer compare for every other call.
    bool Followed(ID3D11DeviceContext* c) const { return c != nullptr && c == tracked.load(std::memory_order_relaxed); }

    // Follows this device's immediate context at this back buffer size; anything else starts again.
    void Follow(ID3D11Device* d, ID3D11DeviceContext* c, UINT w, UINT h)
    {
        if (d == device && c == tracked.load() && w == width && h == height)
            return;
        std::lock_guard guard(mutex);
        EndLocked();
        if (!d || !c || !w || !h)
            return;
        device = d;
        width = w;
        height = h;
        tracked = c;
        LOG_INFO("Scene depth: following the game's {}x{} D3D11 depth buffers", w, h);
    }

    void End()
    {
        std::lock_guard guard(mutex);
        EndLocked();
    }
    // The game's textures held here go before its device does.
    void EndFor(ID3D11Device* d)
    {
        std::lock_guard guard(mutex);
        if (d != nullptr && d == device)
            EndLocked();
    }

    // OMSetRenderTargets / OMSetRenderTargetsAndUnorderedAccessViews on the followed context.
    void Bind(ID3D11DepthStencilView* view)
    {
        std::lock_guard guard(mutex);
        const bool live = view && tracked.load();
        current = live ? Find(view) : nullptr;
        if (Slot* slot = current.load())
            ++slot->binds;
        Seen* s = live ? Note(view) : nullptr;
        if (s)
            ++s->binds;
        seenCurrent = s;
    }

    // A draw on the followed context.
    void Count()
    {
        if (Slot* slot = current.load(std::memory_order_relaxed))
        {
            ++slot->draws;
            ++slot->run;
        }
        if (Seen* s = seenCurrent.load(std::memory_order_relaxed))
            ++s->draws;
        else
            drawsWithoutDepth.fetch_add(1, std::memory_order_relaxed);
    }

    // Before ClearDepthStencilView with D3D11_CLEAR_DEPTH on the followed context.
    void Cleared(ID3D11DeviceContext* c, ID3D11DepthStencilView* view, float depth)
    {
        std::lock_guard guard(mutex);
        if (!tracked.load() || !view)
            return;
        if (Seen* s = Note(view))
            ++s->clears;
        Slot* slot = Find(view);
        if (!slot)
            return;
        if (slot->key == selectedKey)
        {
            if (backup && slot->run >= MinDraws && slot->run > copied)
            {
                c->CopyResource(backup.Get(), selected.Get());
                copied = slot->run;
            }
            if (depth == 0.f || depth == 1.f)
                reversed = depth == 0.f;
        }
        slot->run = 0;
    }

    // At the game's Present, on the followed immediate context, before the frame crosses to D3D12.
    Frame Present(ID3D11DeviceContext* c)
    {
        std::lock_guard guard(mutex);
        if (!tracked.load() || c != tracked.load())
            return {};
        // The depth buffer of this frame: the one at the back buffer's size that took the most draws. One of the kind
        // already followed takes the place of the old in the same copy; one of another kind gets a copy of its own.
        const Slot* best = nullptr;
        for (unsigned i = 0; i < used; ++i)
            if (Candidate(slots[i]) && (!best || slots[i].Work() > best->Work()))
                best = &slots[i];
        if (best && best->Work() >= MinDraws && best->key != selectedKey)
        {
            D3D11_TEXTURE2D_DESC desc {};
            best->texture->GetDesc(&desc);
            if (backup && desc.Format == selectedFormat && desc.SampleDesc.Count == selectedSamples)
            {
                selected = best->texture;
                selectedKey = best->key;
                ++switches;
            }
            else
                Select(*best);
            copied = 0;
        }
        bool fresh = false;
        if (selected && backup)
        {
            const Slot* slot = FindKey(selectedKey, false);
            if (slot && slot->RunWork() >= MinDraws && slot->RunWork() > copied)
            {
                c->CopyResource(backup.Get(), selected.Get());
                copied = slot->RunWork();
            }
            fresh = copied >= MinDraws;
            if (fresh && !reversedLogged)
            {
                LOG_INFO("Scene depth: the game draws {} Z", reversed ? "reversed (cleared to 0)" : "standard");
                reversedLogged = true;
            }
        }
        // A new frame. The depth buffer bound now stays bound into it.
        ComPtr<ID3D11Texture2D> keep;
        ID3D11Resource* keepKey = nullptr;
        if (Slot* now = current.load())
        {
            keep = now->texture;
            keepKey = now->key;
        }
        current = nullptr;
        for (unsigned i = 0; i < used; ++i)
            slots[i] = {};
        used = 0;
        if (keep)
        {
            Slot& slot = slots[used++];
            slot.key = keepKey;
            slot.texture = std::move(keep);
            current = &slot;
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
                LOG_INFO("Scene depth: frames carry the game's depth");
            }
        }
        else
        {
            freshRun = 0;
            if (on && ++staleRun > OffAfter)
            {
                on = false;
                LOG_INFO("Scene depth: no scene depth for {} frames; frames carry none", OffAfter);
            }
        }
        ++censusFrames;
        if (reports < 10 && (frames == 120 || frames == 600 || frames % 3600 == 0))
        {
            ++reports;
            Report();
        }
        if (frames % 3600 == 0)
        {
            LOG_INFO("Scene depth: {} of the last 3600 frames had fresh depth, {} moves between depth buffers; frames "
                     "{} carry it",
                     freshFrames, switches, on ? "now" : "do not");
            freshFrames = 0;
            switches = 0;
        }
        if (!on || !fresh || !backupView)
            return {};
        return { backupView.Get(), multisampled, reversed };
    }

  private:
    void EndLocked()
    {
        tracked = nullptr;
        current = nullptr;
        for (auto& slot : slots)
            slot = {};
        used = 0;
        selectedKey = nullptr;
        selected.Reset();
        backup.Reset();
        backupView.Reset();
        selectedFormat = DXGI_FORMAT_UNKNOWN;
        selectedSamples = 1;
        multisampled = false;
        copied = 0;
        switches = 0;
        reversed = reversedLogged = false;
        device = nullptr;
        width = height = 0;
        on = false;
        freshRun = staleRun = 0;
        frames = freshFrames = 0;
        seenUsed = reports = 0;
        seenCurrent = nullptr;
        drawsWithoutDepth = 0;
        censusFrames = 0;
    }

    Slot* FindKey(ID3D11Resource* key, bool add)
    {
        for (unsigned i = 0; i < used; ++i)
            if (slots[i].key == key)
                return &slots[i];
        if (!add || !key || used == Slots)
            return nullptr;
        Slot& slot = slots[used];
        if (FAILED(key->QueryInterface(IID_PPV_ARGS(&slot.texture))))
            return nullptr;
        slot.key = key;
        slot.draws = slot.run = slot.binds = 0;
        ++used;
        return &slot;
    }
    // The slot of a view of a whole 2D depth buffer; none for other views.
    Slot* Find(ID3D11DepthStencilView* view)
    {
        D3D11_DEPTH_STENCIL_VIEW_DESC desc {};
        view->GetDesc(&desc);
        if (!(desc.ViewDimension == D3D11_DSV_DIMENSION_TEXTURE2D && !desc.Texture2D.MipSlice) &&
            desc.ViewDimension != D3D11_DSV_DIMENSION_TEXTURE2DMS)
            return nullptr;
        ComPtr<ID3D11Resource> resource;
        view->GetResource(&resource);
        return FindKey(resource.Get(), true);
    }

    bool Candidate(const Slot& slot) const
    {
        D3D11_TEXTURE2D_DESC desc {};
        slot.texture->GetDesc(&desc);
        DXGI_FORMAT typeless {}, read {};
        return desc.Width == width && desc.Height == height && desc.ArraySize == 1 && desc.MipLevels == 1 &&
               DepthFormats(desc.Format, typeless, read);
    }

    void Select(const Slot& slot)
    {
        D3D11_TEXTURE2D_DESC desc {};
        slot.texture->GetDesc(&desc);
        DXGI_FORMAT typeless {}, read {};
        DepthFormats(desc.Format, typeless, read);
        selected.Reset();
        selectedKey = nullptr;
        backup.Reset();
        backupView.Reset();
        D3D11_TEXTURE2D_DESC copy {};
        copy.Width = desc.Width;
        copy.Height = desc.Height;
        copy.MipLevels = copy.ArraySize = 1;
        copy.SampleDesc = desc.SampleDesc;
        copy.Format = typeless;
        copy.Usage = D3D11_USAGE_DEFAULT;
        copy.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        D3D11_SHADER_RESOURCE_VIEW_DESC view {};
        view.Format = read;
        view.ViewDimension = desc.SampleDesc.Count > 1 ? D3D11_SRV_DIMENSION_TEXTURE2DMS : D3D11_SRV_DIMENSION_TEXTURE2D;
        view.Texture2D.MipLevels = 1;
        multisampled = desc.SampleDesc.Count > 1;
        if (FAILED(device->CreateTexture2D(&copy, nullptr, &backup)) ||
            FAILED(device->CreateShaderResourceView(backup.Get(), &view, &backupView)))
        {
            LOG_WARN("Scene depth: no copy for a {}x{} depth buffer of format {}", desc.Width, desc.Height,
                     static_cast<UINT>(desc.Format));
            backup.Reset();
            backupView.Reset();
            return;
        }
        selected = slot.texture;
        selectedKey = slot.key;
        selectedFormat = desc.Format;
        selectedSamples = desc.SampleDesc.Count;
        reversedLogged = false;
        LOG_INFO("Scene depth: following a {}x{} depth buffer of format {}, {} samples ({} draws, or binds where draws "
                 "are not seen, in the last frame)",
                 desc.Width, desc.Height, static_cast<UINT>(desc.Format), desc.SampleDesc.Count, slot.Work());
    }

    Seen* Note(ID3D11DepthStencilView* view)
    {
        ComPtr<ID3D11Resource> resource;
        view->GetResource(&resource);
        for (unsigned i = 0; i < seenUsed; ++i)
            if (seen[i].key == resource.Get())
                return &seen[i];
        if (seenUsed == SeenSlots)
            return nullptr;
        Seen& s = seen[seenUsed++];
        s = {};
        s.key = resource.Get();
        D3D11_DEPTH_STENCIL_VIEW_DESC vd {};
        view->GetDesc(&vd);
        s.view = vd.ViewDimension;
        ComPtr<ID3D11Texture2D> texture;
        if (SUCCEEDED(resource.As(&texture)))
        {
            D3D11_TEXTURE2D_DESC d {};
            texture->GetDesc(&d);
            s.width = d.Width;
            s.height = d.Height;
            s.format = d.Format;
            s.samples = d.SampleDesc.Count;
            s.arraySize = d.ArraySize;
            s.bind = d.BindFlags;
        }
        return &s;
    }

    void Report()
    {
        LOG_INFO("Scene depth census over {} frames (back buffer {}x{}): per frame {:.1f} draws without depth",
                 censusFrames, width, height, double(drawsWithoutDepth) / censusFrames);
        unsigned order[SeenSlots];
        for (unsigned i = 0; i < seenUsed; ++i)
            order[i] = i;
        std::sort(order, order + seenUsed, [&](unsigned a, unsigned b) { return seen[a].draws > seen[b].draws; });
        for (unsigned k = 0; k < seenUsed && k < 10; ++k)
        {
            const Seen& s = seen[order[k]];
            LOG_INFO("  depth view {}x{} format {} samples {} array {} view-dimension {} bind 0x{:x}: per frame {:.1f} "
                     "draws, {:.2f} clears, {:.1f} binds{}",
                     s.width, s.height, s.format, s.samples, s.arraySize, s.view, s.bind,
                     double(s.draws) / censusFrames, double(s.clears) / censusFrames, double(s.binds) / censusFrames,
                     s.width == width && s.height == height ? " (back buffer size)" : "");
        }
        if (!seenUsed)
            LOG_INFO("  no depth view bound on the followed context");
        // The depth view bound now stays bound into the next report's frames.
        Seen* bound = seenCurrent.load();
        Seen keep = bound ? *bound : Seen {};
        keep.draws = keep.clears = keep.binds = 0;
        seenUsed = 0;
        seenCurrent = nullptr;
        if (bound)
        {
            seen[0] = keep;
            seenUsed = 1;
            seenCurrent = &seen[0];
        }
        drawsWithoutDepth = 0;
        censusFrames = 0;
    }
};
