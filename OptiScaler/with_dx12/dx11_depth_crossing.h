#pragma once
// Real depth for the D3D11 frame generation route (Dx11wDx12SC): the depth buffer bound on the D3D11 immediate context
// at Present, drawn into an R32_FLOAT texture the frame generation queue's D3D12 device reads, and handed to
// AmdPresentExperimental::Render as the frame's depth for the final-image guides (optical flow, XeFG), as Bridge11 does
// on the route without frame generation.
//
// In the 32-bit bridge host (tools/dx9-x86/host.cpp, OptiScalerDx9Host.exe) the depth buffer bound at Present is the
// game's scene depth, found by the 32-bit proxy and turned to nearest 1 as [XeFG] DepthInverted (on by default) reads
// it; a frame without scene depth has none bound (Capture). A native D3D11 game's depth buffer bound at Present is not
// known to be its scene's: Lemmylevni 1.3.1 takes Dx11SceneDepth's copy instead (CaptureView, dx11_scene_depth.h),
// turned around here when its convention is not the one [XeFG] DepthInverted asks for.
//
// The texture is drawn on the D3D11 immediate context before Dx11wDx12SC's fence signal, and the queues that read it
// wait on that fence. A ring of three textures: before one is drawn again, the D3D11 context waits on the GPU for the
// D3D12 queue to be done with the frame that last read it (a shared fence signalled after each Render that used it).
#include <misc/GpuRetirement.h>
#include <dlssnr/amd/AmdPreSr.h>
#include <d3d11_4.h>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstring>
#include <filesystem>
#include <stdexcept>

class Dx11DepthCrossing
{
    template <class T> using ComPtr = Microsoft::WRL::ComPtr<T>;
    static constexpr UINT Ring = 3;
    struct Slot
    {
        ComPtr<ID3D11Texture2D> texture11;
        ComPtr<ID3D11RenderTargetView> target;
        ComPtr<ID3D12Resource> texture12;
        HANDLE handle = nullptr;
        // The fence value signalled after the last frame that read this texture; 0 when none has.
        UINT64 read = 0;
    };
    Slot slots[Ring];
    UINT next = 0, last = Ring, width = 0, height = 0;
    // Not owned: the swapchain that owns this outlives it with both devices.
    ID3D11Device* device11 = nullptr;
    ID3D12Device* device12 = nullptr;
    ComPtr<ID3D11DeviceContext> deferred;
    ComPtr<ID3D11VertexShader> vs;
    // [0] the depth as it is, [1] turned around (1 - z); [2] and [3] the same for a multisampled depth buffer's first
    // sample.
    ComPtr<ID3D11PixelShader> ps[4];
    ComPtr<ID3D12Fence> fence12;
    ComPtr<ID3D11Fence> fence11;
    HANDLE fenceHandle = nullptr;
    UINT64 fenceValue = 0;
    bool failed = false;

    static void Check(HRESULT hr, const char* what)
    {
        if (FAILED(hr))
            throw std::runtime_error(what);
    }

    void Create(ID3D11Device5* d11, ID3D12Device* d12, UINT w, UINT h)
    {
        device11 = d11;
        device12 = d12;
        width = w;
        height = h;
        for (auto& slot : slots)
        {
            D3D11_TEXTURE2D_DESC desc {};
            desc.Width = w;
            desc.Height = h;
            desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
            desc.Format = DXGI_FORMAT_R32_FLOAT;
            desc.Usage = D3D11_USAGE_DEFAULT;
            desc.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
            desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED;
            Check(d11->CreateTexture2D(&desc, nullptr, &slot.texture11), "depth texture");
            Check(d11->CreateRenderTargetView(slot.texture11.Get(), nullptr, &slot.target), "depth target");
            ComPtr<IDXGIResource1> share;
            Check(slot.texture11.As(&share), "depth share");
            Check(share->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE, nullptr,
                                            &slot.handle),
                  "depth handle");
            Check(d12->OpenSharedHandle(slot.handle, IID_PPV_ARGS(&slot.texture12)), "depth on D3D12");
            slot.read = 0;
        }
        Check(d12->CreateFence(0, D3D12_FENCE_FLAG_SHARED, IID_PPV_ARGS(&fence12)), "depth fence");
        Check(d12->CreateSharedHandle(fence12.Get(), nullptr, GENERIC_ALL, nullptr, &fenceHandle), "depth fence handle");
        Check(d11->OpenSharedFence(fenceHandle, IID_PPV_ARGS(&fence11)), "depth fence on D3D11");
        fenceValue = 0;
        Check(d11->CreateDeferredContext(0, &deferred), "depth context");
        static constexpr char vsText[] = "float4 main(uint id:SV_VertexID):SV_Position {"
                                         "float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}";
        static constexpr const char* psText[4] = {
            "Texture2D<float> z:register(t0);"
            "float main(float4 p:SV_Position):SV_Target{return z.Load(int3(p.xy,0));}",
            "Texture2D<float> z:register(t0);"
            "float main(float4 p:SV_Position):SV_Target{return 1-z.Load(int3(p.xy,0));}",
            "Texture2DMS<float> z:register(t0);"
            "float main(float4 p:SV_Position):SV_Target{return z.Load(int2(p.xy),0);}",
            "Texture2DMS<float> z:register(t0);"
            "float main(float4 p:SV_Position):SV_Target{return 1-z.Load(int2(p.xy),0);}" };
        ComPtr<ID3DBlob> blob, errors;
        Check(D3DCompile(vsText, sizeof(vsText), "Depth crossing VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &blob,
                         &errors),
              "depth VS");
        Check(d11->CreateVertexShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &vs), "depth VS");
        for (int i = 0; i < 4; ++i)
        {
            Check(D3DCompile(psText[i], std::strlen(psText[i]), "Depth crossing PS", nullptr, nullptr, "main",
                             "ps_5_0", 0, 0, &blob, &errors),
                  "depth PS");
            Check(d11->CreatePixelShader(blob->GetBufferPointer(), blob->GetBufferSize(), nullptr, &ps[i]),
                  "depth PS");
        }
        next = 0;
        last = Ring;
    }

  public:
    Dx11DepthCrossing() = default;
    Dx11DepthCrossing(const Dx11DepthCrossing&) = delete;
    Dx11DepthCrossing& operator=(const Dx11DepthCrossing&) = delete;
    ~Dx11DepthCrossing() { Release(); }

    // This process is the 32-bit bridge's host.
    static bool BridgeHost()
    {
        static const bool host = []
        {
            wchar_t path[MAX_PATH] {};
            GetModuleFileNameW(nullptr, path, MAX_PATH);
            return _wcsicmp(std::filesystem::path(path).filename().c_str(), L"OptiScalerDx9Host.exe") == 0;
        }();
        return host;
    }

    // This frame's depth on device12 (COMMON state), or null: no depth buffer bound, or one that does not fit the
    // frame (another size, multisampled, not readable). Run on the D3D11 immediate context before the fence signal
    // the D3D12 side waits on.
    ID3D12Resource* Capture(ID3D11Device5* d11, ID3D11DeviceContext4* immediate, ID3D12Device* d12, UINT w, UINT h,
                           bool wantReversed)
    {
        last = Ring;
        if (failed || !d11 || !immediate || !d12)
            return nullptr;
        ComPtr<ID3D11DepthStencilView> dsv;
        immediate->OMGetRenderTargets(0, nullptr, &dsv);
        if (!dsv)
            return nullptr;
        ComPtr<ID3D11Resource> resource;
        dsv->GetResource(&resource);
        ComPtr<ID3D11Texture2D> source;
        if (FAILED(resource.As(&source)))
            return nullptr;
        D3D11_TEXTURE2D_DESC desc {};
        source->GetDesc(&desc);
        const DXGI_FORMAT read = AmdPreSr::DepthReadFormat(desc.Format);
        if (desc.Width != w || desc.Height != h || desc.SampleDesc.Count != 1 ||
            !(desc.BindFlags & D3D11_BIND_SHADER_RESOURCE) || read == DXGI_FORMAT_UNKNOWN)
            return nullptr;
        try
        {
            Ensure(d11, d12, w, h, "the bridge host's");
            D3D11_SHADER_RESOURCE_VIEW_DESC view {};
            view.Format = read;
            view.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D;
            view.Texture2D.MipLevels = 1;
            ComPtr<ID3D11ShaderResourceView> srv;
            Check(d11->CreateShaderResourceView(source.Get(), &view, &srv), "depth view");
            // The x86 bridge wire always stores nearest=1. Match the convention
            // used by PrepareGuides rather than mislabelling those pixels.
            return Draw(immediate, srv.Get(), wantReversed ? 0 : 1);
        }
        catch (const std::exception& e)
        {
            LOG_WARN("Dx11wDx12SC: scene depth does not cross to D3D12 ({}); guides use estimated depth", e.what());
            failed = true;
            Release();
            return nullptr;
        }
    }

    // Lemmylevni 1.3.1: this frame's depth on device12 (COMMON state) from Dx11SceneDepth's copy of a 64-bit game's
    // scene depth (view: its read format, single or multisampled), turned around when invert. Same order as Capture.
    ID3D12Resource* CaptureView(ID3D11Device5* d11, ID3D11DeviceContext4* immediate, ID3D12Device* d12, UINT w, UINT h,
                                ID3D11ShaderResourceView* view, bool multisampled, bool invert)
    {
        last = Ring;
        if (failed || !d11 || !immediate || !d12 || !view)
            return nullptr;
        try
        {
            Ensure(d11, d12, w, h, "the game's");
            return Draw(immediate, view, (multisampled ? 2u : 0u) + (invert ? 1u : 0u));
        }
        catch (const std::exception& e)
        {
            LOG_WARN("Dx11wDx12SC: scene depth does not cross to D3D12 ({}); guides use estimated depth", e.what());
            failed = true;
            Release();
            return nullptr;
        }
    }

  private:
    void Ensure(ID3D11Device5* d11, ID3D12Device* d12, UINT w, UINT h, const char* whose)
    {
        if (static_cast<ID3D11Device*>(d11) == device11 && d12 == device12 && w == width && h == height)
            return;
        Release();
        Create(d11, d12, w, h);
        LOG_INFO("Dx11wDx12SC: {} scene depth crosses to D3D12 ({}x{})", whose, w, h);
    }

    ID3D12Resource* Draw(ID3D11DeviceContext4* immediate, ID3D11ShaderResourceView* srv, UINT shader)
    {
        const UINT index = next;
        Slot& slot = slots[index];
        // The D3D12 queue's read of this texture three frames ago is done before it is drawn again.
        if (slot.read)
            Check(immediate->Wait(fence11.Get(), slot.read), "depth wait");
        const D3D11_VIEWPORT viewport { 0, 0, float(width), float(height), 0, 1 };
        ID3D11RenderTargetView* targets[] { slot.target.Get() };
        ID3D11ShaderResourceView* views[] { srv };
        deferred->RSSetViewports(1, &viewport);
        deferred->OMSetRenderTargets(1, targets, nullptr);
        deferred->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        deferred->VSSetShader(vs.Get(), nullptr, 0);
        deferred->PSSetShader(ps[shader].Get(), nullptr, 0);
        deferred->PSSetShaderResources(0, 1, views);
        deferred->Draw(3, 0);
        ComPtr<ID3D11CommandList> commands;
        Check(deferred->FinishCommandList(FALSE, &commands), "depth commands");
        // TRUE: the immediate context's state (the depth buffer bound) is as it was.
        immediate->ExecuteCommandList(commands.Get(), TRUE);
        next = (index + 1) % Ring;
        last = index;
        return slot.texture12.Get();
    }

  public:

    // After the Render that read this frame's depth was queued on queue.
    void Used(ID3D12CommandQueue* queue)
    {
        if (last >= Ring || !fence12 || !queue)
            return;
        if (SUCCEEDED(queue->Signal(fence12.Get(), fenceValue + 1)))
            slots[last].read = ++fenceValue;
        last = Ring;
    }

    // The D3D12 textures go once the queue is past every frame that read them.
    void Release()
    {
        if (fence12 && fenceValue)
        {
            auto* batch = new GpuRetirement::Batch(fence12.Get(), fenceValue);
            for (auto& slot : slots)
            {
                ID3D12Resource* texture12 = slot.texture12.Detach();
                ID3D11Texture2D* texture11 = slot.texture11.Detach();
                batch->Take(texture12);
                batch->Take(texture11);
                batch->TakeHandle(slot.handle);
            }
            batch->Schedule();
        }
        for (auto& slot : slots)
        {
            slot.target.Reset();
            slot.texture12.Reset();
            slot.texture11.Reset();
            if (slot.handle)
                CloseHandle(slot.handle);
            slot.handle = nullptr;
            slot.read = 0;
        }
        if (fenceHandle)
            CloseHandle(fenceHandle);
        fenceHandle = nullptr;
        fence11.Reset();
        fence12.Reset();
        fenceValue = 0;
        deferred.Reset();
        vs.Reset();
        for (auto& shader : ps)
            shader.Reset();
        device11 = nullptr;
        device12 = nullptr;
        width = height = 0;
        next = 0;
        last = Ring;
    }
};
