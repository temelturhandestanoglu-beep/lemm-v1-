#include "pch.h"
#include <framegen/xefg/XeFG_Dx12.h>
#include <framegen/xefg/XeFGRejectReport.h>
#include <misc/GpuFence.h>
#include "dx9_with_dx12.h"
#include "with_dx12.h"

#include <Config.h>
#include <Logger.h>
#include <State.h>
#include <Util.h>

#include <dlssnr/amd/AmdBridge.h>
#include <dlssnr/amd/PresentExperimental.h>
#include <dlssnr/backend/Selector.h>
#include <menu/menu_overlay_base.h>
#include <menu/menu_overlay_dx.h>
#include <menu/menu_overlay_dx9.h>
#include <menu/menu_common.h>
#include <proxies/XeFG_Proxy.h>
#include <d3dcompiler.h>

#include <dxgi1_6.h>

using Microsoft::WRL::ComPtr;

namespace
{
constexpr UINT MinimumSize = 64;
constexpr DXGI_FORMAT FrameFormat = DXGI_FORMAT_B8G8R8A8_UNORM;

bool NrWanted()
{
    return AmdPresentExperimental::IsTarget() && DlssNr::Backend::PresentWorkRequested() &&
           DlssNr::Backend::PresentRuntimeSupported();
}

// Chosen at startup, as on D3D11: changing FGInput or FGOutput needs a restart. The menu can still turn final-image
// NR off or leave OptiFG without an input; a presenter already on the window stays there (see Bridge::Present).
bool PresenterWanted()
{
    const auto& state = State::Instance();
    // XeFG, or the DLSSG output (OptiScaler's Streamline with an nvngx replacement such as Apex
    // Neural Rendering FG): both take the same motion/depth guides from the final image.
    return AmdPresentExperimental::IsTarget() && state.activeFgInput == FGInput::Upscaler &&
           (state.activeFgOutput == FGOutput::XeFG || state.activeFgOutput == FGOutput::DLSSG);
}

AmdPreSr::Settings NrSettings()
{
    auto settings =
        DlssNr::AmdBridge::SettingsFromConfig(*Config::Instance(), Config::Instance()->AmdNrScale.value_or_default());
    settings.spinDraw = 0;
    return settings;
}

ComPtr<ID3D12Resource> Buffer(ID3D12Device* device, D3D12_HEAP_TYPE heap, UINT64 size, D3D12_RESOURCE_STATES state)
{
    D3D12_HEAP_PROPERTIES properties {};
    properties.Type = heap;
    D3D12_RESOURCE_DESC desc {};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width = size;
    desc.Height = desc.DepthOrArraySize = desc.MipLevels = 1;
    desc.SampleDesc.Count = 1;
    desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    ComPtr<ID3D12Resource> buffer;
    device->CreateCommittedResource(&properties, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr, IID_PPV_ARGS(&buffer));
    return buffer;
}

// Optical flow also runs with NR disabled when XeFG needs motion guides, as on D3D11/12.
void FeedFrameGeneration(ID3D12Device* device, UINT width, UINT height, bool ready,
                         const AmdPresentExperimental::Guides& offeredGuides, double renderMs)
{
    // Lemmylevni 1.1.8 (OpenNR's policy): withheld guides keep frame generation on with this frame's own textures
    // and an interpolation reset; only a frame without guide textures switches it off.
    auto guides = offeredGuides;
    if (!ready && !(guides.lowConfidence && guides.motion && guides.depth) && guides.resetOnlyMotion &&
        guides.resetOnlyDepth && Config::Instance()->FGEnabled.value_or_default())
    {
        guides.motion = guides.resetOnlyMotion;
        guides.depth = guides.resetOnlyDepth;
        guides.reset = guides.bridgeReset = guides.lowConfidence = true;
        Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::GuideGapReset);
    }

    auto fg = State::Instance().currentFG;

    if (fg == nullptr)
        return;

    // The menu resets the FG input when the FG output is set to none: generation stops, the frames go on.
    if (State::Instance().activeFgInput != FGInput::Upscaler)
    {
        if (fg->IsActive())
            fg->Deactivate();

        return;
    }

    const bool enabled = Config::Instance()->FGEnabled.value_or_default();
    // Lemmylevni 1.3: a frame whose guides the safety check did not pass still carries the last valid motion and
    // depth. XeFG keeps running on them instead of being switched off and on, which restarts its pacing.
    const bool usable = ready || (guides.lowConfidence && guides.motion && guides.depth);
    fg->FinalImageHistory().Observe(guides.ResetForNativeFg() || !usable || !enabled ||
                                    fg->IsPaused() || !fg->IsActive());

    // A frame is only counted when it carries guides; counting the others makes XeFG warn about every skipped one.
    if (enabled && usable)
    {
        fg->StartNewFrame();

        // XeFG paces with this. The time between Presents would include its own pacing and grow without end.
        if (renderMs > 0)
            fg->SetFrameTimeDelta(renderMs);
    }

    if (!usable && fg->IsActive())
    {
        const auto& state = State::Instance();
        const bool evaluateOff = state.activeFgOutput == FGOutput::DLSSG &&
                                 state.activeFgNvngx == FGNvngxReplacement::Daniel && !enabled &&
                                 !Config::Instance()->IsFGEnabled() && !state.isShuttingDown && state.currentFGSwapchain;
        if (!evaluateOff)
            fg->Deactivate();
    }

    FG_Constants constants {};
    // Native 1x optical flow is not a pre-dilated display-resolution field.
    if (guides.depthReversed)
        constants.flags |= FG_Flags::InvertedDepth;
    constants.displayWidth = usable ? guides.width : width;
    constants.displayHeight = usable ? guides.height : height;

    if (usable || fg->FrameGenerationContext() == nullptr || !enabled)
        fg->EvaluateState(device, constants);

    if (!usable || !fg->IsActive() || fg->IsPaused())
        return;

    fg->SetCameraValues(0.1f, 1000.0f, 1.5707963f, float(guides.width) / float(guides.height));
    fg->SetMVScale(1.0f, 1.0f);
    fg->SetJitter(0.0f, 0.0f);
    // A reset seeds current history without tearing down the FG provider.
    const bool historyReset = fg->FinalImageHistory().Prepare(fg->FrameCount(), fg->GetIndex());
    fg->SetReset(guides.ResetForNativeFg() || historyReset);
    fg->SetInterpolationRect(guides.width, guides.height);

    Dx12Resource resource {};
    resource.width = guides.width;
    resource.height = guides.height;
    resource.state = D3D12_RESOURCE_STATE_COMMON;
    resource.validity = FG_ResourceValidity::UntilPresent;
    resource.type = FG_ResourceType::Velocity;
    resource.resource = guides.motion.Get();
    const bool motionTagged = fg->SetResource(&resource);
    resource.type = FG_ResourceType::Depth;
    resource.resource = guides.depth.Get();

    const bool depthTagged = fg->SetResource(&resource);
    if (!motionTagged || !depthTagged)
    {
        auto* xefgProvider = dynamic_cast<XeFG_Dx12*>(fg);
        // G2: first rejection at once, then at most one reasoned summary every 10 s.
        if (auto line = Lemmylevni::FgTagReject::Describe(Lemmylevni::FgTagReject::Route::Dx9, fg, xefgProvider,
                xefgProvider ? "XeFG" : "FG", motionTagged, depthTagged))
        {
            LOG_WARN("D3D9 {}", *line);
        }
        if (!xefgProvider || !xefgProvider->RecoverableAdmission())
            fg->Deactivate();
    }
}

struct Bridge
{
    DlssNr::LegacyFrame::SourceStamp nrSource{++DlssNr::LegacyFrame::nextSourceIdentity, 1};
    // The device and window followed. game is usable only during an accepted
    // Present from that live interface. The opaque identity is for old cleanup.
    IDirect3DDevice9* game = nullptr;
    HWND window = nullptr;
    std::uintptr_t cleanupDeviceIdentity = 0;
    // Canonical identity for the last admitted producer. Released before Reset.
    ComPtr<IUnknown> inputChain;
    HWND inputDefaultWindow = nullptr, inputFocusWindow = nullptr;
    ULONGLONG lastPresent = 0;
    UINT otherFrames = 0;

    UINT width = 0, height = 0;
    D3DFORMAT format = D3DFMT_UNKNOWN, copyFormat = D3DFMT_UNKNOWN;
    bool multisampled = false;

    // staging: a render target for MSAA resolve or format conversion, and the target of the copy back. On a
    // D3D9Ex device it is shared with D3D12 as shared12 and the frame does not go through system memory.
    ComPtr<IDirect3DTexture9> stagingTexture;
    ComPtr<IDirect3DSurface9> staging, readSys, writeSys;
    ComPtr<ID3D12Resource> shared12;

    ID3D12Device* device12 = nullptr;
    ID3D12CommandQueue* queue12 = nullptr;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    HANDLE event = nullptr;
    UINT64 serial = 0;
    bool d3d12Failed = false;

    ComPtr<ID3D12Resource> upload, readback, frame;
    BYTE* uploaded = nullptr;
    BYTE* readBack = nullptr;
    UINT pitch = 0;

    // Lemmylevni 1.3.1: the game's scene depth (tools/dx9-x86/d3d9_scene_depth.h), packed in a D3D9 render target
    // shared by handle, decoded here into R32_FLOAT for the guides.
    HANDLE depthHandle = nullptr;
    bool depthFailed = false;
    ComPtr<ID3D12Resource> depthPacked, depth32;
    ComPtr<ID3D12RootSignature> depthRoot;
    ComPtr<ID3D12PipelineState> depthPipeline;
    ComPtr<ID3D12DescriptorHeap> depthHeap;
    ComPtr<ID3D12CommandAllocator> depthAllocator;
    ComPtr<ID3D12GraphicsCommandList> depthList;
    UINT64 depthSerial = 0;

    void ReleaseDepth()
    {
        if (depthSerial && fence != nullptr)
            GpuFence::Wait(fence.Get(), event, depthSerial, 4000);
        depthPacked.Reset();
        depth32.Reset();
        depthHandle = nullptr;
    }

    // This frame's depth on queue12 (R32_FLOAT, COMMON), or null.
    ID3D12Resource* DecodeDepth()
    {
        auto& sceneDepth = Dx9WithDx12::SceneDepth();
        const HANDLE handle = sceneDepth.Handle();
        if (depthFailed || !handle || sceneDepth.Width() != width || sceneDepth.Height() != height)
            return nullptr;
        try
        {
            const auto check = [](HRESULT hr, const char* what)
            {
                if (FAILED(hr))
                    throw std::runtime_error(what);
            };
            if (!depthRoot)
            {
                static constexpr char shader[] =
                    "Texture2D<float4> src:register(t0);RWTexture2D<float> dst:register(u0);"
                    "[numthreads(8,8,1)]void main(uint3 id:SV_DispatchThreadID){"
                    "float3 c=round(src.Load(int3(id.xy,0)).rgb*255.0);"
                    "dst[id.xy]=(c.r*65536.0+c.g*256.0+c.b)/16777215.0;}";
                D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 },
                                                     { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 1 } };
                D3D12_ROOT_PARAMETER param {};
                param.ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
                param.DescriptorTable = { 2, ranges };
                D3D12_ROOT_SIGNATURE_DESC rd {};
                rd.NumParameters = 1;
                rd.pParameters = &param;
                ComPtr<ID3DBlob> blob, error, code;
                check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &error), "root signature");
                check(device12->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(),
                                                    IID_PPV_ARGS(&depthRoot)),
                      "root signature");
                check(D3DCompile(shader, sizeof(shader) - 1, "Lemmylevni D3D9 depth", nullptr, nullptr, "main",
                                 "cs_5_0", 0, 0, &code, &error),
                      "shader");
                D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
                pd.pRootSignature = depthRoot.Get();
                pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
                check(device12->CreateComputePipelineState(&pd, IID_PPV_ARGS(&depthPipeline)), "pipeline");
                D3D12_DESCRIPTOR_HEAP_DESC hd {};
                hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
                hd.NumDescriptors = 2;
                hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
                check(device12->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&depthHeap)), "descriptor heap");
                check(device12->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&depthAllocator)),
                      "allocator");
                check(device12->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, depthAllocator.Get(), nullptr,
                                                  IID_PPV_ARGS(&depthList)),
                      "list");
                depthList->Close();
            }
            if (handle != depthHandle || !depthPacked)
            {
                ReleaseDepth();
                check(device12->OpenSharedHandle(handle, IID_PPV_ARGS(&depthPacked)), "the D3D9 depth on D3D12");
                D3D12_HEAP_PROPERTIES hp {};
                hp.Type = D3D12_HEAP_TYPE_DEFAULT;
                D3D12_RESOURCE_DESC rd {};
                rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
                rd.Width = width;
                rd.Height = height;
                rd.DepthOrArraySize = rd.MipLevels = 1;
                rd.Format = DXGI_FORMAT_R32_FLOAT;
                rd.SampleDesc.Count = 1;
                rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
                check(device12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_COMMON,
                                                        nullptr, IID_PPV_ARGS(&depth32)),
                      "depth texture");
                const UINT stride = device12->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
                auto cpu = depthHeap->GetCPUDescriptorHandleForHeapStart();
                D3D12_SHADER_RESOURCE_VIEW_DESC sv {};
                sv.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
                sv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
                sv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
                sv.Texture2D.MipLevels = 1;
                device12->CreateShaderResourceView(depthPacked.Get(), &sv, cpu);
                cpu.ptr += stride;
                D3D12_UNORDERED_ACCESS_VIEW_DESC uv {};
                uv.Format = DXGI_FORMAT_R32_FLOAT;
                uv.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
                device12->CreateUnorderedAccessView(depth32.Get(), nullptr, &uv, cpu);
                depthHandle = handle;
                LOG_INFO("D3D9 bridge: the game's scene depth crosses to D3D12 ({}x{})", width, height);
            }
            if (depthSerial && !GpuFence::Wait(fence.Get(), event, depthSerial, 4000))
                return nullptr;
            check(depthAllocator->Reset(), "allocator");
            check(depthList->Reset(depthAllocator.Get(), depthPipeline.Get()), "list");
            AmdPresentExperimental::Transition(depthList.Get(), depthPacked.Get(), D3D12_RESOURCE_STATE_COMMON,
                                               D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            AmdPresentExperimental::Transition(depthList.Get(), depth32.Get(), D3D12_RESOURCE_STATE_COMMON,
                                               D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            ID3D12DescriptorHeap* heaps[] { depthHeap.Get() };
            depthList->SetDescriptorHeaps(1, heaps);
            depthList->SetComputeRootSignature(depthRoot.Get());
            depthList->SetComputeRootDescriptorTable(0, depthHeap->GetGPUDescriptorHandleForHeapStart());
            depthList->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
            AmdPresentExperimental::Transition(depthList.Get(), depth32.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                                               D3D12_RESOURCE_STATE_COMMON);
            AmdPresentExperimental::Transition(depthList.Get(), depthPacked.Get(),
                                               D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                                               D3D12_RESOURCE_STATE_COMMON);
            check(depthList->Close(), "list close");
            ID3D12CommandList* lists[] { depthList.Get() };
            queue12->ExecuteCommandLists(1, lists);
            check(queue12->Signal(fence.Get(), ++serial), "signal");
            depthSerial = serial;
            return depth32.Get();
        }
        catch (const std::exception& e)
        {
            LOG_WARN("D3D9 bridge: no scene depth on D3D12 ({}); guides keep the synthetic depth", e.what());
            depthFailed = true;
            return nullptr;
        }
    }

    ComPtr<IDXGISwapChain4> swap;
    // The last window a presenter showed frames in: D3D9 cannot show a windowed frame there any more.
    HWND flipWindow = nullptr;
    UINT swapWidth = 0, swapHeight = 0;
    bool presenterFailed = false;
    bool plainSwap = false;
    bool skipping = false;
    bool fullscreenSaid = false;
    double presentReturned = 0;
    bool tearing = false;

    UINT64 frames = 0;
    bool menuVisible = false;
    bool fgGenerating = false;
    float nrScale = 1.0f;
    double spentCapture = 0, spentNeural = 0, spentBack = 0, spentMenu = 0, spentPresent = 0;
    UINT timed = 0;

    bool Wait(){ return GpuFence::Wait(fence.Get(), event, serial, 4000); }

    bool Begin() { return Wait() && SUCCEEDED(allocator->Reset()) && SUCCEEDED(list->Reset(allocator.Get(), nullptr)); }

    bool Submit()
    {
        if (FAILED(list->Close()))
            return false;

        ID3D12CommandList* lists[] = { list.Get() };
        queue12->ExecuteCommandLists(1, lists);
        return SUCCEEDED(queue12->Signal(fence.Get(), ++serial));
    }

    D3D12_TEXTURE_COPY_LOCATION Footprint(ID3D12Resource* buffer) const
    {
        D3D12_TEXTURE_COPY_LOCATION location {};
        location.pResource = buffer;
        location.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        location.PlacedFootprint.Footprint = { FrameFormat, width, height, 1, pitch };
        return location;
    }

    static D3D12_TEXTURE_COPY_LOCATION Subresource(ID3D12Resource* texture)
    {
        D3D12_TEXTURE_COPY_LOCATION location {};
        location.pResource = texture;
        location.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        return location;
    }

    // The captured frame into a texture in the copy-destination state.
    void RecordIn(ID3D12Resource* target)
    {
        const auto destination = Subresource(target);
        const auto source = shared12 != nullptr ? Subresource(shared12.Get()) : Footprint(upload.Get());

        if (shared12 != nullptr)
            AmdPresentExperimental::Transition(list.Get(), shared12.Get(), D3D12_RESOURCE_STATE_COMMON,
                                               D3D12_RESOURCE_STATE_COPY_SOURCE);

        list->CopyTextureRegion(&destination, 0, 0, 0, &source, nullptr);

        if (shared12 != nullptr)
            AmdPresentExperimental::Transition(list.Get(), shared12.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE,
                                               D3D12_RESOURCE_STATE_COMMON);
    }

    ComPtr<IDXGIAdapter> FindAdapter(IDirect3DDevice9* device)
    {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDirect3D9> api;
        D3DDEVICE_CREATION_PARAMETERS creation {};

        if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) || FAILED(device->GetDirect3D(&api)) ||
            FAILED(device->GetCreationParameters(&creation)))
            return nullptr;

        ComPtr<IDXGIAdapter> adapter;
        ComPtr<IDirect3D9Ex> apiEx;
        LUID luid {};

        if (SUCCEEDED(api.As(&apiEx)) && SUCCEEDED(apiEx->GetAdapterLUID(creation.AdapterOrdinal, &luid)) &&
            SUCCEEDED(factory->EnumAdapterByLuid(luid, IID_PPV_ARGS(&adapter))))
            return adapter;

        const HMONITOR monitor = api->GetAdapterMonitor(creation.AdapterOrdinal);
        for (UINT i = 0;; ++i)
        {
            ComPtr<IDXGIAdapter1> candidate;
            if (factory->EnumAdapters1(i, &candidate) != S_OK || !candidate)
                break;

            for (UINT j = 0;; ++j)
            {
                ComPtr<IDXGIOutput> output;
                if (candidate->EnumOutputs(j, &output) != S_OK || !output)
                    break;

                DXGI_OUTPUT_DESC desc {};

                if (SUCCEEDED(output->GetDesc(&desc)) && desc.Monitor == monitor)
                    return candidate;
            }
        }

        return nullptr;
    }

    bool EnsureD3D12(IDirect3DDevice9* device)
    {
        if (device12 != nullptr && FAILED(device12->GetDeviceRemovedReason()))
        {
            LOG_ERROR("D3D9 bridge: the D3D12 device was removed ({:X}), NR and frame generation are off",
                      (UINT) device12->GetDeviceRemovedReason());
            ReleasePresenter(false);
            ReleaseFrameObjects();
            device12 = nullptr;
            d3d12Failed = true;
        }

        if (device12 != nullptr)
            return true;

        if (d3d12Failed)
            return false;

        d3d12Failed = true;
        auto adapter = FindAdapter(device);

        if (WithDx12::RequestD3D12Device(D3D_FEATURE_LEVEL_11_0, adapter.Get()) == nullptr ||
            WithDx12::GetD3D12CommandQueue() == nullptr)
        {
            LOG_ERROR("D3D9 bridge: no D3D12 device, NR and frame generation are off");
            return false;
        }

        device12 = WithDx12::GetD3D12Device();
        queue12 = WithDx12::GetD3D12CommandQueue();
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);

        if (event == nullptr ||
            FAILED(device12->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator))) ||
            FAILED(device12->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
                                               IID_PPV_ARGS(&list))) ||
            FAILED(list->Close()) || FAILED(device12->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
        {
            LOG_ERROR("D3D9 bridge: D3D12 command objects failed");
            device12 = nullptr;
            return false;
        }

        d3d12Failed = false;
        LOG_INFO("D3D9 bridge: D3D12 device {:X}, queue {:X}", (size_t) device12, (size_t) queue12);
        return true;
    }

    bool ReleaseFrameObjects()
    {
        if (fence != nullptr && !Wait() && GpuFence::Read(fence.Get(),serial)!=GpuFence::State::Removed) return false;

        ++nrSource.generation;
        if (swap) DlssNr::LegacyFrame::ResizeColor(swap.Get());
        ReleaseDepth();
        shared12.Reset();
        staging.Reset();
        stagingTexture.Reset();
        readSys.Reset();
        writeSys.Reset();
        upload.Reset();
        readback.Reset();
        frame.Reset();
        uploaded = readBack = nullptr;
        width = height = 0;
        return true;
    }

    bool Size(const D3DSURFACE_DESC& desc)
    {
        const bool msaa = desc.MultiSampleType != D3DMULTISAMPLE_NONE;

        // The same size keeps its objects, or stays without them when they failed, until a Reset or another device.
        if (desc.Width == width && desc.Height == height && desc.Format == format && msaa == multisampled)
            return staging != nullptr;

        if (!ReleaseFrameObjects()) return false;
        AmdPresentExperimental::BeforeResize();

        ComPtr<IDirect3DDevice9Ex> ex;
        HANDLE handle = nullptr;

        if (SUCCEEDED(game->QueryInterface(IID_PPV_ARGS(&ex))) &&
            SUCCEEDED(game->CreateTexture(desc.Width, desc.Height, 1, D3DUSAGE_RENDERTARGET, D3DFMT_A8R8G8B8,
                                          D3DPOOL_DEFAULT, &stagingTexture, &handle)) &&
            SUCCEEDED(stagingTexture->GetSurfaceLevel(0, &staging)) &&
            SUCCEEDED(device12->OpenSharedHandle(handle, IID_PPV_ARGS(&shared12))))
        {
            width = desc.Width;
            height = desc.Height;
            format = desc.Format;
            multisampled = msaa;
            copyFormat = D3DFMT_A8R8G8B8;
            LOG_INFO("D3D9 bridge: {}x{} format {}, MSAA {}, shared with D3D12", width, height, (UINT) format,
                     (UINT) desc.MultiSampleType);
            return true;
        }

        shared12.Reset();
        staging.Reset();
        stagingTexture.Reset();
        const bool direct = desc.Format == D3DFMT_A8R8G8B8 || desc.Format == D3DFMT_X8R8G8B8;
        copyFormat = direct ? desc.Format : D3DFMT_A8R8G8B8;
        pitch = (desc.Width * 4 + D3D12_TEXTURE_DATA_PITCH_ALIGNMENT - 1) & ~(D3D12_TEXTURE_DATA_PITCH_ALIGNMENT - 1);
        upload =
            Buffer(device12, D3D12_HEAP_TYPE_UPLOAD, UINT64(pitch) * desc.Height, D3D12_RESOURCE_STATE_GENERIC_READ);

        if (FAILED(game->CreateTexture(desc.Width, desc.Height, 1, D3DUSAGE_RENDERTARGET, copyFormat, D3DPOOL_DEFAULT,
                                       &stagingTexture, nullptr)) ||
            FAILED(stagingTexture->GetSurfaceLevel(0, &staging)) ||
            FAILED(game->CreateOffscreenPlainSurface(desc.Width, desc.Height, copyFormat, D3DPOOL_SYSTEMMEM, &readSys,
                                                     nullptr)) ||
            upload == nullptr || FAILED(upload->Map(0, nullptr, reinterpret_cast<void**>(&uploaded))))
        {
            LOG_ERROR("D3D9 bridge: copy objects for {}x{} format {} failed", desc.Width, desc.Height,
                      (UINT) desc.Format);
            ReleaseFrameObjects();
            width = desc.Width;
            height = desc.Height;
            format = desc.Format;
            multisampled = msaa;
            return false;
        }

        width = desc.Width;
        height = desc.Height;
        format = desc.Format;
        multisampled = msaa;
        LOG_INFO("D3D9 bridge: {}x{} format {}, MSAA {}, copies as format {}", width, height, (UINT) format,
                 (UINT) desc.MultiSampleType, (UINT) copyFormat);
        return true;
    }

    bool EnsureWriteBack()
    {
        if (frame != nullptr)
            return true;

        D3D12_HEAP_PROPERTIES properties {};
        properties.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = width;
        desc.Height = height;
        desc.DepthOrArraySize = desc.MipLevels = 1;
        desc.Format = FrameFormat;
        desc.SampleDesc.Count = 1;
        desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;

        if (shared12 == nullptr)
            readback =
                Buffer(device12, D3D12_HEAP_TYPE_READBACK, UINT64(pitch) * height, D3D12_RESOURCE_STATE_COPY_DEST);

        if ((shared12 == nullptr &&
             (readback == nullptr || FAILED(readback->Map(0, nullptr, reinterpret_cast<void**>(&readBack))) ||
              FAILED(game->CreateOffscreenPlainSurface(width, height, copyFormat, D3DPOOL_SYSTEMMEM, &writeSys,
                                                       nullptr)))) ||
            FAILED(device12->CreateCommittedResource(&properties, D3D12_HEAP_FLAG_NONE, &desc,
                                                     D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&frame))))
        {
            LOG_ERROR("D3D9 bridge: write-back objects failed");
            frame.Reset();
            return false;
        }

        return true;
    }

    bool WaitForD3D9()
    {
        ComPtr<IDirect3DQuery9> query;

        if (FAILED(game->CreateQuery(D3DQUERYTYPE_EVENT, &query)) || FAILED(query->Issue(D3DISSUE_END)))
            return false;

        const auto start = GetTickCount64();
        HRESULT result;

        while ((result = query->GetData(nullptr, 0, D3DGETDATA_FLUSH)) == S_FALSE && GetTickCount64() - start < 4000)
            Sleep(0);

        return result == S_OK;
    }

    // The D3D9 frame into the shared texture, or into the upload buffer, where GetRenderTargetData queues the copy
    // and the lock waits for it.
    bool Capture(IDirect3DSurface9* back)
    {
        if (shared12 != nullptr)
            return Wait() && SUCCEEDED(game->StretchRect(back, nullptr, staging.Get(), nullptr, D3DTEXF_NONE)) &&
                   WaitForD3D9();

        IDirect3DSurface9* source = back;

        if (multisampled || copyFormat != format)
        {
            if (FAILED(game->StretchRect(back, nullptr, staging.Get(), nullptr, D3DTEXF_NONE)))
                return false;

            source = staging.Get();
        }

        D3DLOCKED_RECT locked {};

        if (FAILED(game->GetRenderTargetData(source, readSys.Get())) || !Wait() ||
            FAILED(readSys->LockRect(&locked, nullptr, D3DLOCK_READONLY)))
            return false;

        for (UINT y = 0; y < height; ++y)
            memcpy(uploaded + size_t(y) * pitch, static_cast<const BYTE*>(locked.pBits) + size_t(y) * locked.Pitch,
                   size_t(width) * 4);

        readSys->UnlockRect();
        return true;
    }

    // A multisampled backbuffer takes no StretchRect from a plain surface, so the frame is drawn over it.
    bool DrawOver(IDirect3DSurface9* back)
    {
        IDirect3DStateBlock9* saved = nullptr;

        if (FAILED(game->CreateStateBlock(D3DSBT_ALL, &saved)))
            return false;

        IDirect3DSurface9* target = nullptr;
        IDirect3DSurface9* depth = nullptr;
        game->GetRenderTarget(0, &target);
        game->GetDepthStencilSurface(&depth);
        game->SetRenderTarget(0, back);
        game->SetDepthStencilSurface(nullptr);
        game->SetVertexShader(nullptr);
        game->SetPixelShader(nullptr);
        game->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
        game->SetTexture(0, stagingTexture.Get());
        game->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1);
        game->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
        game->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1);
        game->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_TEXTURE);
        game->SetTextureStageState(0, D3DTSS_TEXCOORDINDEX, 0);
        game->SetTextureStageState(0, D3DTSS_TEXTURETRANSFORMFLAGS, D3DTTFF_DISABLE);
        game->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
        game->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT);
        game->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT);
        game->SetSamplerState(0, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
        game->SetSamplerState(0, D3DSAMP_SRGBTEXTURE, FALSE);

        for (const D3DRENDERSTATETYPE off :
             { D3DRS_ZENABLE, D3DRS_ZWRITEENABLE, D3DRS_ALPHABLENDENABLE, D3DRS_ALPHATESTENABLE, D3DRS_LIGHTING,
               D3DRS_FOGENABLE, D3DRS_STENCILENABLE, D3DRS_SCISSORTESTENABLE, D3DRS_SRGBWRITEENABLE,
               D3DRS_CLIPPLANEENABLE })
            game->SetRenderState(off, FALSE);

        game->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        game->SetRenderState(D3DRS_FILLMODE, D3DFILL_SOLID);
        game->SetRenderState(D3DRS_COLORWRITEENABLE, 0xF);

        const D3DVIEWPORT9 viewport { 0, 0, width, height, 0.0f, 1.0f };
        const float right = float(width) - 0.5f, bottom = float(height) - 0.5f;
        const float quad[4][6] = { { -0.5f, -0.5f, 0, 1, 0, 0 },
                                   { right, -0.5f, 0, 1, 1, 0 },
                                   { -0.5f, bottom, 0, 1, 0, 1 },
                                   { right, bottom, 0, 1, 1, 1 } };
        game->SetViewport(&viewport);
        const bool drawn = SUCCEEDED(game->BeginScene()) &&
                           SUCCEEDED(game->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, quad, sizeof(quad[0])));
        game->EndScene();

        game->SetRenderTarget(0, target);
        game->SetDepthStencilSurface(depth);

        if (target != nullptr)
            target->Release();

        if (depth != nullptr)
            depth->Release();

        saved->Apply();
        saved->Release();
        return drawn;
    }

    // Without frame generation the network works on a texture of its own and the result goes back to D3D9.
    bool NeuralInPlace(IDirect3DSurface9* back)
    {
        AmdPresentExperimental::BridgeSourceAttempt attempt{nrSource};
        if (!EnsureWriteBack() || !Begin())
            return false;

        AmdPresentExperimental::Transition(list.Get(), frame.Get(), D3D12_RESOURCE_STATE_COMMON,
                                           D3D12_RESOURCE_STATE_COPY_DEST);
        RecordIn(frame.Get());
        AmdPresentExperimental::Transition(list.Get(), frame.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                                           D3D12_RESOURCE_STATE_COMMON);

        if (!Submit())
            return false;

        auto start = Util::MillisecondsNow();

        if (!AmdPresentExperimental::RenderResource(frame.Get(), device12, queue12, Util::DllPath().parent_path(),
                                                    NrSettings(), nullptr, true, false,
                                                    DlssNr::LegacyFrame::Transport::Dx9, true, nrSource,
                                                    DlssNr::LegacyFrame::FrameUse::WithoutFG) ||
            !AmdPresentExperimental::LastFrameModified())
        {
            spentNeural += Util::MillisecondsNow() - start;
            return false;
        }

        spentNeural += Util::MillisecondsNow() - start;
        start = Util::MillisecondsNow();

        if (!Begin())
            return false;

        const auto destination = shared12 != nullptr ? Subresource(shared12.Get()) : Footprint(readback.Get());
        const auto source = Subresource(frame.Get());
        AmdPresentExperimental::Transition(list.Get(), frame.Get(), D3D12_RESOURCE_STATE_COMMON,
                                           D3D12_RESOURCE_STATE_COPY_SOURCE);

        if (shared12 != nullptr)
            AmdPresentExperimental::Transition(list.Get(), shared12.Get(), D3D12_RESOURCE_STATE_COMMON,
                                               D3D12_RESOURCE_STATE_COPY_DEST);

        list->CopyTextureRegion(&destination, 0, 0, 0, &source, nullptr);
        AmdPresentExperimental::Transition(list.Get(), frame.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE,
                                           D3D12_RESOURCE_STATE_COMMON);

        if (shared12 != nullptr)
            AmdPresentExperimental::Transition(list.Get(), shared12.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                                               D3D12_RESOURCE_STATE_COMMON);

        if (!Submit() || !Wait())
            return false;

        if (shared12 == nullptr)
        {
            D3DLOCKED_RECT locked {};

            if (FAILED(writeSys->LockRect(&locked, nullptr, 0)))
                return false;

            for (UINT y = 0; y < height; ++y)
                memcpy(static_cast<BYTE*>(locked.pBits) + size_t(y) * locked.Pitch, readBack + size_t(y) * pitch,
                       size_t(width) * 4);

            writeSys->UnlockRect();

            if (FAILED(game->UpdateSurface(writeSys.Get(), nullptr, staging.Get(), nullptr)))
                return false;
        }

        const bool written = multisampled
                                 ? DrawOver(back)
                                 : SUCCEEDED(game->StretchRect(staging.Get(), nullptr, back, nullptr, D3DTEXF_NONE));
        spentBack += Util::MillisecondsNow() - start;
        attempt.delivered = written;
        return written;
    }

    // Leaves the window to D3D9, for exclusive fullscreen, another window or a removed D3D12 device. A window that a
    // flip-model swapchain has presented to keeps showing that swapchain's last frame whatever D3D9 presents there
    // in a window, also after the swapchain is released (tests\dx9_flip_window.cpp), so the presenter comes back as
    // soon as the game is windowed again, unless the D3D12 device was removed.
    bool ReleasePresenter(bool again)
    {
        presenterFailed = presenterFailed || !again;

        if (swap == nullptr)
            return true;
        if (!Wait() && GpuFence::Read(fence.Get(),serial)!=GpuFence::State::Removed) return false;

        LOG_INFO("D3D9 bridge: releasing the XeFG presenter{}",
                 again ? "" : "; frame generation stays off for this session");
        if (FAILED(MenuOverlayDx::CleanupRenderTarget(true, window)))
            return false;

        // XeFG keeps its swapchain, and with it the window's flip-model presentation, until its context is
        // destroyed, and it destroys it only once no reference to the swapchain is left. The FG hooks keep the
        // last reference of their current swapchain alive for a game that creates another one, so this one stops
        // being current first.
        auto fg = State::Instance().currentFG;

        if (fg != nullptr)
            fg->Deactivate();

        if (State::Instance().currentFGSwapchain == swap.Get())
            State::Instance().currentFGSwapchain = nullptr;

        swap.Reset();

        if (fg != nullptr && fg->Mutex.getOwner() != 1 && fg->SwapchainContext() != nullptr)
            fg->ReleaseSwapchain(window);

        State::Instance().swapchainInteropApi = SwapchainInteropApi::None;
        return true;
    }

    bool CreatePresenter()
    {
        // Only one ImGui renderer at a time: from here on the DX12 overlay draws the menu on this window.
        MenuOverlayDx9::Shutdown();

        ComPtr<IDXGIFactory5> factory;

        if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))))
        {
            presenterFailed = true;
            return false;
        }

        BOOL allowTearing = FALSE;
        tearing = SUCCEEDED(factory->CheckFeatureSupport(DXGI_FEATURE_PRESENT_ALLOW_TEARING, &allowTearing,
                                                         sizeof(allowTearing))) &&
                  allowTearing;

        DXGI_SWAP_CHAIN_DESC1 desc {};
        desc.Width = width;
        desc.Height = height;
        desc.Format = FrameFormat;
        desc.SampleDesc.Count = 1;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.BufferCount = 3;
        desc.Scaling = DXGI_SCALING_STRETCH;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        desc.Flags = tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0;

        // OptiScaler's factory hooks build the XeFG swapchain for a D3D12 queue, as for a D3D12 game. Without an FG
        // input they build a plain one, which a window that had a presenter still needs to show frames.
        ComPtr<IDXGISwapChain1> created;
        const HRESULT result = factory->CreateSwapChainForHwnd(queue12, window, &desc, nullptr, nullptr, &created);
        const bool xefg =
            created != nullptr && static_cast<IDXGISwapChain*>(created.Get()) == State::Instance().currentFGSwapchain;

        if (FAILED(result) || created == nullptr || (!xefg && window != flipWindow) || FAILED(created.As(&swap)))
        {
            LOG_ERROR("D3D9 bridge: no XeFG swapchain ({:X}); NR continues on the D3D9 device", (UINT) result);
            created.Reset();
            swap.Reset();
            presenterFailed = true;
            return false;
        }

        // The game never sees this swapchain: Alt+Enter and mode changes stay with the D3D9 device.
        factory->MakeWindowAssociation(window, DXGI_MWA_NO_WINDOW_CHANGES);
        flipWindow = window;
        plainSwap = !xefg;
        swapWidth = width;
        swapHeight = height;
        DlssNr::LegacyFrame::CreatedColor(swap.Get());
        State::Instance().swapchainInteropApi = SwapchainInteropApi::Dx9wDx12;
        LOG_INFO("D3D9 bridge: {} presenter {:X} on window {:X}, {}x{}, tearing {}", xefg ? "XeFG" : "DXGI",
                 (size_t) swap.Get(), (size_t) window, width, height, tearing);
        return true;
    }

    // A frame that cannot reach the presenter is skipped and the presenter stays: D3D9 could not show that frame in
    // this window either. Only a removed D3D12 device ends the presenter (EnsureD3D12).
    void Skip(const char* what, HRESULT result)
    {
        AmdPresentExperimental::Bypass(swap.Get());
        if (!skipping)
            LOG_ERROR("D3D9 bridge: {} failed ({:X}); frames are skipped until it works", what, (UINT) result);

        skipping = true;
    }

    // The captured frame into the swapchain's current buffer.
    bool CopyToSwap()
    {
        ComPtr<ID3D12Resource> buffer;

        if (FAILED(swap->GetBuffer(swap->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&buffer))) || !Begin())
            return false;

        AmdPresentExperimental::Transition(list.Get(), buffer.Get(), D3D12_RESOURCE_STATE_PRESENT,
                                           D3D12_RESOURCE_STATE_COPY_DEST);
        RecordIn(buffer.Get());
        AmdPresentExperimental::Transition(list.Get(), buffer.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                                           D3D12_RESOURCE_STATE_PRESENT);
        return Submit();
    }

    void PresentThroughSwap(IDirect3DSurface9* back, UINT interval)
    {
        if (swapWidth != width || swapHeight != height)
        {
            if (!Wait()) return Skip("presenter wait", DXGI_ERROR_WAS_STILL_DRAWING);
            const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(true, window);
            if (FAILED(menuCleanup))
                return Skip("presenter menu cleanup", menuCleanup);
            // XeFG adds flags of its own to the swapchain; keep them.
            DXGI_SWAP_CHAIN_DESC1 current {};
            swap->GetDesc1(&current);
            const HRESULT resized = swap->ResizeBuffers(0, width, height, DXGI_FORMAT_UNKNOWN, current.Flags);

            if (FAILED(resized))
                return Skip("presenter resize", resized);

            LOG_INFO("D3D9 bridge: XeFG presenter {}x{} -> {}x{}: {:X}", swapWidth, swapHeight, width, height,
                     (UINT) resized);

            swapWidth = width;
            swapHeight = height;
            DlssNr::LegacyFrame::ResizeColor(swap.Get());
            State::Instance().scChanged = true;

            if (Config::Instance()->FGEnabled.value_or_default())
            {
                State::Instance().fgResetCapturedResources = true;
                State::Instance().fgOnlyUseCapturedResources = false;
                State::Instance().fgChanged = true;
            }
        }

        auto start = Util::MillisecondsNow();

        // Lemmylevni 1.3.1: one of the game's frames (FPS overlay "Oyun FPS"), and its scene depth drawn before the
        // frame's copy, whose wait for D3D9 covers it.
        MenuCommon::BridgeGamePresent();
        auto& sceneDepth = Dx9WithDx12::SceneDepth();
        sceneDepth.wantNearestOne = Config::Instance()->FGXeFGDepthInverted.value_or_default();
        const bool depthFrame = sceneDepth.Present(game) && Dx9WithDx12::DepthWanted();

        // Without the frame the swapchain would present a stale buffer.
        if (!Capture(back) || !CopyToSwap())
            return Skip("copying the frame to the presenter", E_FAIL);
        ID3D12Resource* realDepth = depthFrame ? DecodeDepth() : nullptr;

        spentCapture += Util::MillisecondsNow() - start;
        start = Util::MillisecondsNow();

        AmdPresentExperimental::Guides guides;
        const bool neural = NrWanted();
        const bool wantGuides = AmdPresentExperimental::IsTarget() &&
                                Config::Instance()->FGEnabled.value_or_default() &&
                                State::Instance().activeFgInput == FGInput::Upscaler;
        const bool ready = (neural || wantGuides) && AmdPresentExperimental::Render(
                            swap.Get(), queue12, Util::DllPath().parent_path(), NrSettings(), &guides, neural, false,
                            DlssNr::LegacyFrame::FrameUse::Automatic, realDepth);
        if (!neural && !wantGuides) AmdPresentExperimental::Bypass(swap.Get());
        const double renderMs =
            presentReturned > 0 ? std::clamp(Util::MillisecondsNow() - presentReturned, 1.0, 100.0) : 0.0;
        FeedFrameGeneration(device12, width, height, ready, guides, renderMs);
        spentNeural += Util::MillisecondsNow() - start;

        start = Util::MillisecondsNow();
        const UINT sync = interval == D3DPRESENT_INTERVAL_IMMEDIATE ? 0 : 1;
        const HRESULT presented = swap->Present(sync, sync == 0 && tearing ? DXGI_PRESENT_ALLOW_TEARING : 0);
        presentReturned = Util::MillisecondsNow();
        spentPresent += Util::MillisecondsNow() - start;

        if (FAILED(presented))
            return Skip("presenter Present", presented);

        if (skipping)
            LOG_INFO("D3D9 bridge: the presenter shows frames again");

        skipping = false;
    }

    void ForgetInput()
    {
        inputChain.Reset();
        inputDefaultWindow = inputFocusWindow = nullptr;
    }

    static std::uintptr_t DeviceIdentity(IDirect3DDevice9* device)
    {
        ComPtr<IUnknown> identity;
        if (FAILED(device->QueryInterface(IID_PPV_ARGS(&identity)))) return 0;
        return reinterpret_cast<std::uintptr_t>(identity.Get());
    }

    bool IsFollowedDevice(IDirect3DDevice9* device) const
    {
        return cleanupDeviceIdentity ? DeviceIdentity(device) == cleanupDeviceIdentity : device == game;
    }

    void InvalidateInputHistory()
    {
        AmdPresentExperimental::BypassSource(nrSource);
        if (swap) AmdPresentExperimental::Bypass(swap.Get());
    }

    bool Follow(IDirect3DDevice9* device, HWND target)
    {
        if(target!=window&&swap!=nullptr&&!ReleasePresenter(true))return false;
        if(!ReleaseFrameObjects())return false;
        ForgetInput();
        cleanupDeviceIdentity = 0;
        if(device!=game)MenuOverlayDx9::Shutdown();
        game=device;window=target;return true;
    }

    void Report()
    {
        const auto fg = State::Instance().currentFG;
        const bool generating = fg != nullptr && fg->IsActive() && !fg->IsPaused();
        const float scale = Config::Instance()->AmdNrScale.value_or_default();

        if (MenuOverlayBase::IsVisible() != menuVisible)
        {
            menuVisible = !menuVisible;
            LOG_INFO("D3D9 bridge frame {}: menu {}", frames, menuVisible ? "open" : "closed");
        }

        if (generating != fgGenerating)
        {
            fgGenerating = generating;
            LOG_INFO("D3D9 bridge frame {}: frame generation {}", frames, generating ? "on" : "off");
        }

        if (scale != nrScale)
        {
            LOG_INFO("D3D9 bridge frame {}: NR scale {:.2f} -> {:.2f}", frames, nrScale, scale);
            nrScale = scale;
        }

        if (++timed < 300 && frames != 1)
            return;

        xefg_swapchain_present_status_t status {};
        // Only XeFG's swapchain context is an xefg handle (the DLSSG output's is Streamline's)
        const bool queried = swap != nullptr && fg != nullptr && fg->SwapchainContext() != nullptr &&
                             State::Instance().activeFgOutput == FGOutput::XeFG &&
                             XeFGProxy::GetLastPresentStatus() != nullptr &&
                             XeFGProxy::GetLastPresentStatus()((xefg_swapchain_handle_t) fg->SwapchainContext(),
                                                               &status) == XEFG_SWAPCHAIN_RESULT_SUCCESS;
        LOG_INFO("D3D9 bridge frame {}: {}, NR {} at scale {:.2f}, FG {}, XeFG last present {} frames; average ms "
                 "capture {:.2f}, NR {:.2f}, copy back {:.2f}, menu {:.2f}, present {:.2f}; {}",
                 frames,
                 swap == nullptr ? "D3D9 present"
                 : plainSwap     ? "DXGI presenter"
                                 : "XeFG presenter",
                 NrWanted(), scale, generating, queried ? status.framesPresented : 0, spentCapture / timed,
                 spentNeural / timed, spentBack / timed, spentMenu / timed, spentPresent / timed,
                 AmdPresentExperimental::Status());
        spentCapture = spentNeural = spentBack = spentMenu = spentPresent = 0;
        timed = 0;
    }

    bool Present(IDirect3DDevice9* device, IDirect3DSwapChain9* chain, HWND overrideWindow)
    {
        const auto identifyInput = [&]
        {
            ComPtr<IUnknown> identity;
            if (FAILED(chain->QueryInterface(IID_PPV_ARGS(&identity)))) identity.Reset();
            return identity;
        };
        HWND target = overrideWindow ? overrideWindow : inputDefaultWindow;
        const auto rejectInput = [&](bool refreshTarget = false)
        {
            if (!inputChain || !IsFollowedDevice(device) || identifyInput().Get() != inputChain.Get())
                return false;
            if (refreshTarget && !overrideWindow)
            {
                // The verified chain may still report its current target. The
                // device's creation-time focus window is already in the cache.
                D3DPRESENT_PARAMETERS current {};
                if (SUCCEEDED(chain->GetPresentParameters(&current)))
                    target = current.hDeviceWindow ? current.hDeviceWindow : inputFocusWindow;
            }
            if (target == window) InvalidateInputHistory();
            return false;
        };
        if (device->TestCooperativeLevel() != D3D_OK)
            return rejectInput(true);

        D3DPRESENT_PARAMETERS params {};
        if (FAILED(chain->GetPresentParameters(&params)))
            return rejectInput();

        D3DDEVICE_CREATION_PARAMETERS creation {};
        const auto creationResult = device->GetCreationParameters(&creation);
        const HWND defaultWindow = params.hDeviceWindow ? params.hDeviceWindow
            : SUCCEEDED(creationResult) ? creation.hFocusWindow : inputFocusWindow;
        target = overrideWindow ? overrideWindow : defaultWindow;
        if (FAILED(creationResult))
            return rejectInput();

        ComPtr<IDirect3DSurface9> back;
        D3DSURFACE_DESC desc {};
        if (FAILED(chain->GetBackBuffer(0, D3DBACKBUFFER_TYPE_MONO, &back)) || FAILED(back->GetDesc(&desc)))
            return rejectInput();

        if (desc.Width < MinimumSize || desc.Height < MinimumSize)
        {
            static bool said = false;

            if (!said)
                LOG_INFO("D3D9 bridge: skipping a {}x{} backbuffer", desc.Width, desc.Height);

            said = true;
            return rejectInput();
        }

        const auto now = GetTickCount64();

        // One device and window at a time; another one takes over after two quiet seconds. On the window the
        // presenter owns, where its own Present would not reach the screen, a new device takes over once it has
        // presented twice with no Present from the device followed in between: a recreated device follows at once,
        // two live devices do not trade places every frame.
        if (device != game || target != window)
        {
            if (game != nullptr && now - lastPresent < 2000 &&
                (target != window || swap == nullptr || ++otherFrames < 2))
                return false;

            if (!Follow(device, target)) return false;
        }

        // Cleanup can become pending before producer admission: Size may leave
        // staging after presenter creation fails, and native Present can draw
        // the menu. Capture only from this accepted live caller, including the
        // first Present after Reset cleared the previous cleanup identity.
        if (!cleanupDeviceIdentity) cleanupDeviceIdentity = DeviceIdentity(device);

        const auto followInput = [&]
        {
            auto identity = identifyInput();
            if (inputChain && inputChain.Get() != identity.Get())
                InvalidateInputHistory();
            if (!identity)
            {
                ForgetInput();
                return;
            }
            inputChain = std::move(identity);
            inputDefaultWindow = defaultWindow;
            inputFocusWindow = creation.hFocusWindow;
        };

        otherFrames = 0;
        lastPresent = now;
        ++frames;

        if (State::Instance().currentFeature == nullptr)
        {
            State::Instance().screenWidth = static_cast<float>(desc.Width);
            State::Instance().screenHeight = static_cast<float>(desc.Height);
        }

        // Exclusive fullscreen belongs to the D3D9 device, and a window takes one flip-model swapchain only, which
        // a D3D9Ex FLIPEX device already holds (CreateSwapChainForHwnd returns E_ACCESSDENIED).
        const bool presentable = params.Windowed && params.SwapEffect != D3DSWAPEFFECT_FLIPEX;

        if (swap != nullptr && !presentable)
            ReleasePresenter(true);

        if (PresenterWanted() && !presentable && !fullscreenSaid)
        {
            LOG_WARN("D3D9 bridge: XeFG needs a windowed or borderless D3D9 device without D3DSWAPEFFECT_FLIPEX");
            fullscreenSaid = true;
        }

        // A window the presenter has shown frames in keeps it, or gets it back, whatever the menu then does to
        // final-image NR or the FG output. A frame that cannot reach it is skipped.
        if ((PresenterWanted() || window == flipWindow) && presentable && !presenterFailed && EnsureD3D12(device))
        {
            // The in-place source is not presented on this path. The owned
            // swapchain has its own source identity and continuity.
            AmdPresentExperimental::BypassSource(nrSource);
            if (Size(desc) && (swap != nullptr || CreatePresenter()))
            {
                followInput();
                PresentThroughSwap(back.Get(), params.PresentationInterval);
            }
            else if (swap != nullptr)
            {
                followInput();
                AmdPresentExperimental::Bypass(swap.Get());
            }

            if (swap != nullptr)
            {
                Report();
                return true;
            }
        }

        State::Instance().swapchainApi = API::DX9;

        if (NrWanted() && EnsureD3D12(device) && Size(desc))
        {
            followInput();
            const auto start = Util::MillisecondsNow();
            const bool captured = Capture(back.Get());
            spentCapture += Util::MillisecondsNow() - start;

            if (captured)
                NeuralInPlace(back.Get());
            else
                AmdPresentExperimental::BypassSource(nrSource);
        }
        else
        {
            AmdPresentExperimental::BypassSource(nrSource);
            ForgetInput();
        }

        const auto start = Util::MillisecondsNow();
        MenuOverlayDx9::Present(device, back.Get(), target);
        spentMenu += Util::MillisecondsNow() - start;
        Report();
        return false;
    }

    void BeforeReset(IDirect3DDevice9* device, const D3DPRESENT_PARAMETERS* params)
    {
        if (!IsFollowedDevice(device))
            return;

        if (inputChain)
        {
            InvalidateInputHistory();
            ForgetInput();
        }

        // The XeFG swapchain leaves the window before D3D9 takes it for exclusive fullscreen.
        if (swap != nullptr && params != nullptr && !params->Windowed && !ReleasePresenter(true)) return;

        if (!ReleaseFrameObjects()) return;
        if (!swap) cleanupDeviceIdentity = 0;
        MenuOverlayDx9::BeforeReset();
    }
};

std::mutex mutex;
// Process lifetime: no COM release under the loader lock.
Bridge* bridge = nullptr;
} // namespace

bool Dx9WithDx12::Present(IDirect3DDevice9* device, IDirect3DSwapChain9* chain, HWND overrideWindow)
{
    std::lock_guard lock(mutex);

    if (bridge == nullptr)
        bridge = new Bridge;

    return bridge->Present(device, chain, overrideWindow);
}

d3d9depth::SceneDepth& Dx9WithDx12::SceneDepth()
{
    // Process lifetime, as the bridge: the hooks may run at exit.
    static auto* depth = []
    {
        auto* d = new d3d9depth::SceneDepth;
        d->log = [](const char* text) { LOG_INFO("{}", text); };
        return d;
    }();
    return *depth;
}

bool Dx9WithDx12::DepthWanted()
{
    const auto& state = State::Instance();
    return AmdPresentExperimental::IsTarget() && Config::Instance()->SceneDepth.value_or_default() &&
           state.activeFgInput == FGInput::Upscaler &&
           (state.activeFgOutput == FGOutput::XeFG || state.activeFgOutput == FGOutput::DLSSG);
}

void Dx9WithDx12::BeforeReset(IDirect3DDevice9* device, const D3DPRESENT_PARAMETERS* params)
{
    std::lock_guard lock(mutex);

    if (bridge != nullptr)
        bridge->BeforeReset(device, params);
}
