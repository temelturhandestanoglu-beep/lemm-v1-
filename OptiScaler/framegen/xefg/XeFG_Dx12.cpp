#include "pch.h"
#include "XeFG_Dx12.h"
#include <dlssnr/FrameEvents213.h>
#include <dlssnr/HudProbe22_Dx12.h>

#include <hudfix/Hudfix_Dx11.h>
#include <hudfix/Hudfix_Dx12.h>

#include <menu/menu_overlay_dx.h>
#include <resource_tracking/ResTrack_dx12.h>

#include <hooks/Streamline_Hooks.h>
#include <magic_enum.hpp>

#include <DirectXMath.h>
#include <bit>

using namespace DirectX;
// LEMMY_HUD213_BEGIN
#include <dlssnr/amd/GameTrial.h>
#include <atomic>
#include <d3dcompiler.h>
#include <wrl/client.h>

namespace LemmyHud213
{
using Microsoft::WRL::ComPtr;
std::atomic<uint64_t> session { 0 };

// Opaque UI only. The three dispatches use no CPU readback, frame copy to the
// host, waits or other queues. Clear and Update precede Resolve on the same list.
static constexpr char program[] = R"hud(
Texture2D<float4> source : register(t0);
RWTexture2D<uint> history : register(u0);
RWTexture2D<uint> mask : register(u1);
RWTexture2D<float4> ui : register(u2);
RWByteAddressBuffer count : register(u3);
cbuffer Params : register(b0) { uint w,h,reset,required,measuring; }
groupshared uint moving;
[numthreads(1,1,1)]
void Clear() { count.Store(0,0); count.Store(4,0); count.Store(8,0); }

[numthreads(16,16,1)]
void Update(uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex)
{
    if (!lane) moving=0;
    GroupMemoryBarrierWithGroupSync();
    if (id.x<w && id.y<h)
    {
        uint3 c=(uint3)round(255.*source.Load(int3(id.xy,0)).rgb);
        uint rgb=c.r|(c.g<<8)|(c.b<<16);
        uint prev=reset ? 0 : history[id.xy];
        uint age=(!reset && (prev&0xffffff)==rgb) ? min(4u,(prev>>24)+1) : 0;
        int3 old=int3(prev&255,(prev>>8)&255,(prev>>16)&255);
        if (any(abs(int3(c)-old)>=8)) InterlockedAdd(moving,1);
        history[id.xy]=rgb|(age<<24);
    }
    GroupMemoryBarrierWithGroupSync();
    if (!lane) count.InterlockedAdd(0,moving);
}

// The 5 pixel apron covers both the stable 3x3 seed test and four
// single-pixel dilations. Never expand through a changing sample.
groupshared uint tile[676];
groupshared uint seeds[676];
groupshared uint temp[676];
[numthreads(16,16,1)]
void Resolve(uint3 group:SV_GroupID, uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex)
{
    int2 p=id.xy;
    int2 size=int2(w,h);
    bool valid=all(p<size);
    bool scan=count.Load(0)*100>=w*h*6;
    [loop] for (uint k=lane;k<676;k+=256)
    {
        int2 s=clamp(int2(group.xy)*16+int2(k%26,k/26)-5,0,size-1);
        tile[k]=history[s];
    }
    GroupMemoryBarrierWithGroupSync();
    [loop] for (uint i=lane;i<676;i+=256)
    {
        uint value=0;
        if (scan && i>=26 && i<650 && i%26!=0 && i%26!=25)
        {
            uint low=255,high=0,age=4;
            [unroll] for(int a=-1;a<=1;a++)
                [unroll] for(int b=-1;b<=1;b++)
                {
                    uint v=tile[int(i)+a*26+b];
                    uint y=(54*(v&255)+183*((v>>8)&255)+19*((v>>16)&255))>>8;
                    low=min(low,y); high=max(high,y); age=min(age,v>>24);
                }
            value=(age>=required && high-low>=40) ? 1 : 0;
        }
        seeds[i]=value; temp[i]=0;
    }
    GroupMemoryBarrierWithGroupSync();
    [unroll] for (uint iter=0;iter<4;iter++)
    {
        [loop] for (uint j=lane;j<676;j+=256)
        {
            uint on=0;
            if (scan && j>=26 && j<650 && j%26!=0 && j%26!=25 && (tile[j]>>24)>=required)
            {
                [unroll] for(int a=-1;a<=1;a++)
                    [unroll] for(int b=-1;b<=1;b++)
                    {
                        int q=int(j)+a*26+b;
                        on|=(iter&1)?temp[q]:seeds[q];
                    }
            }
            if (iter&1) seeds[j]=on; else temp[j]=on;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if (!valid) return;
    uint center=(lane/16+5)*26+lane%16+5;
    bool keep=scan ? seeds[center]!=0 : (!reset && mask[p]!=0 && (tile[center]>>24)>=required);
    if (measuring)
    {
        if (keep) count.InterlockedAdd(4,1);
        if (!reset && keep!=(mask[p]!=0)) count.InterlockedAdd(8,1);
    }
    mask[p]=keep ? 1 : 0;
    ui[p]=keep ? float4(source.Load(int3(p,0)).rgb,1) : float4(0,0,0,0);
}
)hud";

struct Layer
{
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> kernels[3];
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> source, history, mask, ui, counter;
    UINT w = 0, h = 0, age = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    UINT64 frame = 0, epoch = 0;
    UINT64 tagged = 0;
    bool started = false, enabled = false;

    UINT64 retire = 0, bytes = 0, frequency = 0;
    ComPtr<ID3D12QueryHeap> queries;
    struct Ticket
    {
        ComPtr<ID3D12Resource> data;
        UINT64 fence = 0;
        unsigned part = 0;
        bool moving = false;
    };
    Ticket tickets[4];
    int active = -1;

    bool EnableStats(ID3D12Device* d, ID3D12CommandQueue* q)
    {
        if (!q || FAILED(q->GetTimestampFrequency(&frequency)) || !frequency)
            return false;
        D3D12_QUERY_HEAP_DESC desc { D3D12_QUERY_HEAP_TYPE_TIMESTAMP, 8, 0 };
        if (FAILED(d->CreateQueryHeap(&desc, IID_PPV_ARGS(&queries))))
            return false;
        D3D12_HEAP_PROPERTIES props { D3D12_HEAP_TYPE_READBACK };
        D3D12_RESOURCE_DESC buffer {};
        buffer.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        buffer.Width = 24;
        buffer.MipLevels = buffer.DepthOrArraySize = buffer.Height = buffer.SampleDesc.Count = 1;
        buffer.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        for (auto& t : tickets)
        {
            if (FAILED(d->CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &buffer, D3D12_RESOURCE_STATE_COPY_DEST,
                                                  nullptr, IID_PPV_ARGS(&t.data))))
                return false;
            bytes += d->GetResourceAllocationInfo(0, 1, &buffer).SizeInBytes;
        }
        return true;
    }

    // A fence ticket is owned by the existing UI list. No waiting or extra submission.
    void Arm(UINT64 value)
    {
        retire = value;
        active = -1;
        if (!Game213::trial.On() || !Game213::trial.sampling || !queries)
            return;
        for (int i = 0; i < 4; i++)
        {
            auto& t = tickets[i];
            if (t.fence || !t.data)
                continue;
            t.part = Game213::trial.part;
            t.moving = Game213::trial.turning;
            t.fence = value;
            active = i;
            return;
        }
        ++Game213::trial.stats.late;
    }

    void Poll(UINT64 complete)
    {
        if (complete == UINT64_MAX)
            return;
        for (auto& t : tickets)
        {
            if (!t.fence || t.fence > complete)
                continue;
            t.fence = 0;
            if (!Game213::trial.On() || t.part != Game213::trial.part)
                continue;
            void* data = nullptr;
            D3D12_RANGE readRange { 0, 24 }, none {};
            if (FAILED(t.data->Map(0, &readRange, &data)))
            {
                ++Game213::trial.stats.late;
                continue;
            }
            const auto times = static_cast<const UINT64*>(data);
            const auto counts = static_cast<const UINT*>(data);
            double elapsed = times[1] > times[0] ? 1000. * double(times[1] - times[0]) / double(frequency) : 0;
            Game213::trial.stats.Hud(t.moving, counts[4], w * h, counts[5], elapsed, bytes);
            t.data->Unmap(0, &none);
        }
    }

    bool Retired(UINT64 complete) const { return !enabled && complete != UINT64_MAX && complete >= retire; }

    bool Init(ID3D12Device* device, const D3D12_RESOURCE_DESC& back)
    {
        w = UINT(back.Width);
        h = back.Height;
        format = back.Format;
        D3D12_DESCRIPTOR_RANGE ranges[] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 },
                                            { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 3, 0, 0, 1 } };
        D3D12_ROOT_PARAMETER params[3] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        params[1].Descriptor = { 3, 0 };
        params[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[2].Constants = { 0, 0, 5 };
        D3D12_ROOT_SIGNATURE_DESC sig { 3, params, 0, nullptr, D3D12_ROOT_SIGNATURE_FLAG_NONE };
        ComPtr<ID3DBlob> blob;
        if (FAILED(D3D12SerializeRootSignature(&sig, D3D_ROOT_SIGNATURE_VERSION_1, &blob, nullptr)) ||
            FAILED(
                device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root))))
            return false;
        const char* names[] = { "Clear", "Update", "Resolve" };
        for (UINT i = 0; i < 3; ++i)
        {
            blob.Reset();
            ComPtr<ID3DBlob> errors;
            if (FAILED(D3DCompile(program, sizeof(program) - 1, "LemmyHud213", nullptr, nullptr, names[i], "cs_5_0",
                                  D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &blob, &errors)))
            {
                if (errors)
                    LOG_ERROR("LemmyHUD compilation: {}", static_cast<const char*>(errors->GetBufferPointer()));
                return false;
            }
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature = root.Get();
            pd.CS = { blob->GetBufferPointer(), blob->GetBufferSize() };
            if (FAILED(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&kernels[i]))))
                return false;
        }
        D3D12_DESCRIPTOR_HEAP_DESC hd { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, 4,
                                        D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE, 0 };
        if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap))))
            return false;
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = w;
        desc.Height = h;
        desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        desc.Format = format;
        auto allocate = [&](auto& r, D3D12_RESOURCE_STATES state)
        {
            return SUCCEEDED(
                device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc, state, nullptr, IID_PPV_ARGS(&r)));
        };
        if (!allocate(source, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE))
            return false;
        desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        desc.Format = DXGI_FORMAT_R32_UINT;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        if (!allocate(history, write) || !allocate(mask, write))
            return false;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        if (!allocate(ui, write))
            return false;
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Format = DXGI_FORMAT_UNKNOWN;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        desc.Width = 256;
        desc.Height = 1;
        if (!allocate(counter, write))
            return false;
        for (auto* allocation : { source.Get(), history.Get(), mask.Get(), ui.Get(), counter.Get() })
        {
            auto description = allocation->GetDesc();
            bytes += device->GetResourceAllocationInfo(0, 1, &description).SizeInBytes;
        }
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        device->CreateShaderResourceView(source.Get(), nullptr, cpu);
        for (auto* r : { history.Get(), mask.Get(), ui.Get() })
        {
            cpu.ptr += device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
            device->CreateUnorderedAccessView(r, nullptr, nullptr, cpu);
        }
        return true;
    }

    template <class Tag>
    bool Record(ID3D12GraphicsCommandList* list, ID3D12Resource* back, UINT64 id, UINT64 version, bool reset, Tag tag)
    {
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        auto move = [&](ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
        {
            D3D12_RESOURCE_BARRIER barrier {};
            barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            barrier.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
            list->ResourceBarrier(1, &barrier);
        };
        if (active >= 0)
            list->EndQuery(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 2 * active);
        move(source.Get(), read, D3D12_RESOURCE_STATE_COPY_DEST);
        move(back, D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_COPY_SOURCE);
        list->CopyResource(source.Get(), back);
        move(back, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_PRESENT);
        move(source.Get(), D3D12_RESOURCE_STATE_COPY_DEST, read);
        const bool clear = reset || !started || frame + 1 != id || epoch != version;
        frame = id;
        epoch = version;
        started = true;
        age = clear ? 0 : (std::min) (age + 1, 4u);
        const UINT data[] = { w, h, UINT(clear), (std::max) (age, 2u), UINT(active >= 0) };
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root.Get());
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRootUnorderedAccessView(1, counter->GetGPUVirtualAddress());
        list->SetComputeRoot32BitConstants(2, 5, data, 0);
        D3D12_RESOURCE_BARRIER sync {};
        sync.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV;
        list->ResourceBarrier(1, &sync);
        for (UINT i = 0; i < 3; ++i)
        {
            list->SetPipelineState(kernels[i].Get());
            list->Dispatch(i ? (w + 15) / 16 : 1, i ? (h + 15) / 16 : 1, 1);
            list->ResourceBarrier(1, &sync);
        }
        move(ui.Get(), write, read);
        xefg_swapchain_d3d12_resource_data_t layer {};
        layer.type = XEFG_SWAPCHAIN_RES_UI;
        layer.validity = XEFG_SWAPCHAIN_RV_ONLY_NOW;
        layer.resourceSize = { w, h };
        layer.pResource = ui.Get();
        layer.incomingState = read;
        const bool ok = tag(list, UINT(id), &layer) == XEFG_SWAPCHAIN_RESULT_SUCCESS;
        move(ui.Get(), read, write);
        if (active >= 0)
        {
            auto* dest = tickets[active].data.Get();
            list->EndQuery(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 2 * active + 1);
            list->ResolveQueryData(queries.Get(), D3D12_QUERY_TYPE_TIMESTAMP, 2 * active, 2, dest, 0);
            move(counter.Get(), write, D3D12_RESOURCE_STATE_COPY_SOURCE);
            list->CopyBufferRegion(dest, 16, counter.Get(), 4, 8);
            move(counter.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, write);
            active = -1;
        }
        return ok;
    }
};
} // namespace LemmyHud213
// LEMMY_HUD213_END

// Interpolation count requested by the game's own frame generation setting, in XeFG's unit
// (interpolation count == multiplier - 1, the same convention as DLSSG.MultiFrameCount and
// sl::DLSSGOptions::numFramesToGenerate). Returns 0 when the game has not requested FG at all.
static int GameRequestedInterpolationCount()
{
    // Games that create DLSS-G through raw NGX report the count directly
    if (const int ngxCount = State::Instance().dlssgDetectedInterpolationCount; ngxCount > 0)
        return ngxCount;

    // Games that go through Streamline report it via slDLSSGSetOptions instead
    return StreamlineHooks::GameRequestedInterpolationCount();
}

void XeFG_Dx12::xefgLogCallback(const char* message, xefg_swapchain_logging_level_t level, void* userData)
{
    switch (level)
    {
    case XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG:
        spdlog::debug("XeFG Log: {}", message);
        return;

    case XEFG_SWAPCHAIN_LOGGING_LEVEL_INFO:
        spdlog::info("XeFG Log: {}", message);
        return;

    case XEFG_SWAPCHAIN_LOGGING_LEVEL_WARNING:
        spdlog::warn("XeFG Log: {}", message);
        return;

    default:
        spdlog::error("XeFG Log: {}", message);
        return;
    }
}

int XeFG_Dx12::QueryMaxInterpolationCount(ID3D12Device* device)
{
    if (device == nullptr || (XeFGProxy::Module() == nullptr && !XeFGProxy::InitXeFG()) ||
        XeFGProxy::D3D12CreateContext() == nullptr || XeFGProxy::GetProperties() == nullptr ||
        XeFGProxy::Destroy() == nullptr)
    {
        return 0;
    }

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    xefg_swapchain_handle_t context = nullptr;
    auto result = XeFGProxy::D3D12CreateContext()(device, &context);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12CreateContext error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return 0;
    }

    // Only maxSupportedInterpolations is reported before swapchain init
    xefg_swapchain_properties_t props {};
    result = XeFGProxy::GetProperties()(context, &props);
    XeFGProxy::Destroy()(context);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("GetProperties error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return 0;
    }

    LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
    return static_cast<int>(props.maxSupportedInterpolations);
}

bool XeFG_Dx12::CreateSwapchainContext(ID3D12Device* device)
{
    if (XeFGProxy::Module() == nullptr && !XeFGProxy::InitXeFG())
    {
        LOG_ERROR("XeFG proxy can't find libxess_fg.dll!");
        return false;
    }

    auto createResult = false;
    auto xellAcquired = false;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    do
    {
        auto result = XeFGProxy::D3D12CreateContext()(device, &_swapChainContext);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("D3D12CreateContext error: {} ({})", magic_enum::enum_name(result), (UINT) result);
            _swapChainContext = nullptr;
            return false;
        }

        _hudComposition22 = false;
        LOG_INFO("XeFG context created");
        DlssNr::Events213::NewContext();
        _hudlessFormats.Clear();
        _guideMisses = 0;
        result = XeFGProxy::SetLoggingCallback()(_swapChainContext, XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG, xefgLogCallback,
                                                 nullptr);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("SetLoggingCallback error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }

        // XeFG reads the frames of the XeLL context it gets: the XeLL output's, or its own next to a Reflex or
        // AntiLag 2 output. Either stays valid until this context is destroyed.
        if (auto xellContext = InputCommon::acquire_xefg_xell(device); xellContext != nullptr)
        {
            xellAcquired = true;
            result = XeFGProxy::SetLatencyReduction()(_swapChainContext, xellContext);

            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                LOG_ERROR("SetLatencyReduction error: {} ({})", magic_enum::enum_name(result), (UINT) result);
                break;
            }
        }
        else
        {
            LOG_ERROR("Couldn't create XeLL");
            break;
        }

        createResult = true;

    } while (false);

    // Callers take a context as created, a half initialized one is destroyed so the next try starts over
    if (!createResult && _swapChainContext != nullptr)
    {
        auto result = XeFGProxy::Destroy()(_swapChainContext);
        LOG_DEBUG("Destroyed the half initialized context: {} ({})", magic_enum::enum_name(result), (UINT) result);
        _swapChainContext = nullptr;

        // After the context, like DestroySwapchainContext
        if (xellAcquired)
            InputCommon::release_xefg_xell();
    }

    return createResult;
}

const char* XeFG_Dx12::Name()
{
    static std::string nameBuffer;

    if (_maxInterpolationCount == 1 || _framesToInterpolate < 0)
    {
        nameBuffer = "XeFG";
    }
    else
    {
        auto count = _framesToInterpolate + 1;
        nameBuffer = "XeFG " + std::to_string(count) + "x";
    }

    return nameBuffer.c_str();
}

feature_version XeFG_Dx12::Version()
{
    if (XeFGProxy::InitXeFG())
    {
        auto ver = XeFGProxy::Version();
        return feature_version(ver.major, ver.minor, ver.patch);
    }

    return { 0, 0, 0 };
}

HWND XeFG_Dx12::Hwnd() { return _hwnd; }

bool XeFG_Dx12::DestroySwapchainContext()
{
    LOG_DEBUG("");

    if (_swapChainContext != nullptr && !State::Instance().isShuttingDown)
    {
        auto context = _swapChainContext;
        _swapChainContext = nullptr;

        auto result = XeFGProxy::Destroy()(context);

        LOG_INFO("Destroy result: {} ({})", magic_enum::enum_name(result), (UINT) result);

        // Set it back because context is not destroyed
        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _swapChainContext = context;
        }
        else
        {
            State::Instance().currentFGSwapchain = nullptr;

            // A new context starts at XeFG's maximum count, so Dispatch sets the configured one again. The D3D9
            // presenter makes its swapchain again after exclusive fullscreen or a window change.
            if (Config::Instance()->DlssNrPresent.value_or_default() ||
                State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx9wDx12)
                _framesToInterpolate = -1;
            // Its XeLL context isn't read anymore
            InputCommon::release_xefg_xell();
        }
    }

    return true;
}

xefg_swapchain_d3d12_resource_data_t XeFG_Dx12::GetResourceData(FG_ResourceType type, int index)
{
    if (index < 0)
    {
        index = GetIndex();
        LOG_WARN("GetResourceData called with -1 index, using current index: {}", index);
    }

    xefg_swapchain_d3d12_resource_data_t resourceParam = {};

    if (!_frameResources[index].contains(type))
    {
        LOG_WARN("Resource type not found: {} for index: {}", magic_enum::enum_name(type), index);
        return resourceParam;
    }

    auto fResource = &_frameResources[index].at(type);

    resourceParam.validity = (fResource->validity == FG_ResourceValidity::ValidNow)
                                 ? XEFG_SWAPCHAIN_RV_ONLY_NOW
                                 : XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;

    resourceParam.resourceBase = { fResource->left, fResource->top };
    resourceParam.resourceSize = { static_cast<uint32_t>(fResource->width), fResource->height };
    resourceParam.pResource = fResource->GetResource();
    resourceParam.incomingState = fResource->state;

    switch (type)
    {
    case FG_ResourceType::Depth:
        resourceParam.type = XEFG_SWAPCHAIN_RES_DEPTH;
        break;

    case FG_ResourceType::HudlessColor:
        resourceParam.type = XEFG_SWAPCHAIN_RES_HUDLESS_COLOR;
        break;

    case FG_ResourceType::UIColor:
        resourceParam.type = XEFG_SWAPCHAIN_RES_UI;
        break;

    case FG_ResourceType::Velocity:
        resourceParam.type = XEFG_SWAPCHAIN_RES_MOTION_VECTOR;
        break;
    default:
        LOG_WARN("Unsupported resource type: {}", magic_enum::enum_name(type));
        return xefg_swapchain_d3d12_resource_data_t {};
    }

    return resourceParam;
}

bool XeFG_Dx12::CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                        IDXGISwapChain** swapChain)
{
    if (_swapChainContext == nullptr)
    {
        LOG_DEBUG("Creating swapchain context for the first time");

        // Final-image NR on D3D11 presents through a D3D12 device of its own, which is not currentD3D12Device.
        Microsoft::WRL::ComPtr<ID3D12Device> queueDevice;
        if (!Config::Instance()->DlssNrPresent.value_or_default())
            queueDevice = State::Instance().currentD3D12Device;
        else if (FAILED(cmdQueue->GetDevice(IID_PPV_ARGS(&queueDevice))))
            return false;
        if (queueDevice == nullptr)
            return false;

        CreateSwapchainContext(queueDevice.Get());

        if (_swapChainContext == nullptr)
            return false;

        _width = desc->BufferDesc.Width;
        _height = desc->BufferDesc.Height;

        xefg_swapchain_properties_t props {};
        auto result = XeFGProxy::GetProperties()(_swapChainContext, &props);
        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _maxInterpolationCount = props.maxSupportedInterpolations;
            LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
        }
        else
        {
            LOG_ERROR("Can't get swapchain properties: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }
    }

    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    IDXGIFactory2* factory12 = nullptr;
    if (realFactory->QueryInterface(IID_PPV_ARGS(&factory12)) != S_OK)
        return false;

    factory12->Release();

    HWND hwnd = desc->OutputWindow;
    DXGI_SWAP_CHAIN_DESC1 scDesc {};

    scDesc.AlphaMode = DXGI_ALPHA_MODE_IGNORE; // No info
    scDesc.BufferCount = desc->BufferCount;
    scDesc.BufferUsage = desc->BufferUsage;
    scDesc.Flags = desc->Flags;
    scDesc.Format = desc->BufferDesc.Format;
    scDesc.Height = desc->BufferDesc.Height;
    scDesc.SampleDesc = desc->SampleDesc;

    switch (desc->BufferDesc.Scaling)
    {
    case DXGI_MODE_SCALING_CENTERED:
        scDesc.Scaling = DXGI_SCALING_ASPECT_RATIO_STRETCH;
        break;

    case DXGI_MODE_SCALING_STRETCHED:
        scDesc.Scaling = DXGI_SCALING_STRETCH;
        break;

    case DXGI_MODE_SCALING_UNSPECIFIED:
        scDesc.Scaling = DXGI_SCALING_NONE;
        break;
    }

    scDesc.Stereo = false; // No info
    scDesc.SwapEffect = desc->SwapEffect;
    scDesc.Width = desc->BufferDesc.Width;

    DXGI_SWAP_CHAIN_FULLSCREEN_DESC fsDesc {};
    fsDesc.RefreshRate = desc->BufferDesc.RefreshRate;
    fsDesc.Scaling = desc->BufferDesc.Scaling;
    fsDesc.ScanlineOrdering = desc->BufferDesc.ScanlineOrdering;
    fsDesc.Windowed = desc->Windowed;

    xefg_swapchain_d3d12_init_params_t params {};

    int intTarget = _maxInterpolationCount;

    // For old libxess_fg versions we use max to control interpolation count
    if (XeFGProxy::SetNumInterpolatedFrames() == nullptr)
        intTarget =
            Config::Instance()->FGInterpolationCount(Config::Instance()->FGXeFGInterpolationCount.value_or_default());

    if (intTarget < 1 || intTarget > _maxInterpolationCount)
    {
        LOG_WARN("Invalid XeFG interpolation count: {}, max count: {}", intTarget, _maxInterpolationCount);

        intTarget = 1;
    }

    if (_framesToInterpolate > intTarget)
        Config::Instance()->FGXeFGInterpolationCount.set_volatile_value(intTarget);

    if (Config::Instance()->ForceXeLL.value_or_default())
        params.maxInterpolatedFrames = 1;

    params.maxInterpolatedFrames = intTarget;

    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_NONE;

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;

    if (!Config::Instance()->FGUIPremultipliedAlpha.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;
    _hudPremul22 = !(params.initFlags & XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA);

    LOG_DEBUG("Inverted Depth: {}", Config::Instance()->FGXeFGDepthInverted.value_or_default());
    LOG_DEBUG("Jittered Velocity: {}", Config::Instance()->FGXeFGJitteredMV.value_or_default());
    LOG_DEBUG("High Res MV: {}", Config::Instance()->FGXeFGHighResMV.value_or_default());

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        _constants.flags |= FG_Flags::InvertedDepth;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        _constants.flags |= FG_Flags::JitteredMVs;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        _constants.flags |= FG_Flags::DisplayResolutionMVs;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    xefg_swapchain_result_t result;
    result = XeFGProxy::D3D12InitFromSwapChainDesc()(_swapChainContext, hwnd, &scDesc, &fsDesc, realQueue, factory12,
                                                     &params);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12InitFromSwapChainDesc error: {} ({:X})", magic_enum::enum_name(result), (UINT) result);
        return false;
    }

    LOG_INFO("XeFG swapchain created");
    result = XeFGProxy::D3D12GetSwapChainPtr()(_swapChainContext, IID_PPV_ARGS(swapChain));
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12GetSwapChainPtr error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return false;
    }

    BeginCountSession(intTarget, Config::Instance()->DlssNrPresent.value_or_default());

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        XeFGProxy::SetEnabled()(_swapChainContext, true);
    }

    _gameCommandQueue = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;

    return true;
}

bool XeFG_Dx12::CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                         DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                         IDXGISwapChain1** swapChain)
{
    if (_swapChainContext == nullptr)
    {
        // Final-image NR on D3D11 presents through a D3D12 device of its own, which is not currentD3D12Device.
        Microsoft::WRL::ComPtr<ID3D12Device> queueDevice;
        if (!Config::Instance()->DlssNrPresent.value_or_default())
            queueDevice = State::Instance().currentD3D12Device;
        else if (FAILED(cmdQueue->GetDevice(IID_PPV_ARGS(&queueDevice))))
            return false;
        if (queueDevice == nullptr)
            return false;

        CreateSwapchainContext(queueDevice.Get());

        if (_swapChainContext == nullptr)
            return false;

        _width = desc->Width;
        _height = desc->Height;

        xefg_swapchain_properties_t props {};
        auto result = XeFGProxy::GetProperties()(_swapChainContext, &props);
        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _maxInterpolationCount = props.maxSupportedInterpolations;
            LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
        }
        else
        {
            LOG_ERROR("Can't get swapchain properties: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }
    }

    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    IDXGIFactory2* factory12 = nullptr;
    if (realFactory->QueryInterface(IID_PPV_ARGS(&factory12)) != S_OK)
        return false;

    factory12->Release();

    xefg_swapchain_d3d12_init_params_t params {};

    int intTarget = _maxInterpolationCount;

    // For old libxess_fg versions we use max to control interpolation count
    if (XeFGProxy::SetNumInterpolatedFrames() == nullptr)
        intTarget =
            Config::Instance()->FGInterpolationCount(Config::Instance()->FGXeFGInterpolationCount.value_or_default());

    if (intTarget < 1 || intTarget > _maxInterpolationCount)
    {
        LOG_WARN("Invalid XeFG interpolation count: {}, max count: {}", intTarget, _maxInterpolationCount);

        intTarget = 1;
    }

    if (_framesToInterpolate > intTarget)
        Config::Instance()->FGXeFGInterpolationCount.set_volatile_value(intTarget);

    if (Config::Instance()->ForceXeLL.value_or_default())
        params.maxInterpolatedFrames = 1;

    params.maxInterpolatedFrames = intTarget;

    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_NONE;

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;

    if (!Config::Instance()->FGUIPremultipliedAlpha.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;
    _hudPremul22 = !(params.initFlags & XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA);

    LOG_DEBUG("Inverted Depth: {}", Config::Instance()->FGXeFGDepthInverted.value_or_default());
    LOG_DEBUG("Jittered Velocity: {}", Config::Instance()->FGXeFGJitteredMV.value_or_default());
    LOG_DEBUG("High Res MV: {}", Config::Instance()->FGXeFGHighResMV.value_or_default());

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        _constants.flags |= FG_Flags::InvertedDepth;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        _constants.flags |= FG_Flags::JitteredMVs;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        _constants.flags |= FG_Flags::DisplayResolutionMVs;

    xefg_swapchain_result_t result;

    {
#ifndef DONT_USE_XMX
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX
        result = XeFGProxy::D3D12InitFromSwapChainDesc()(_swapChainContext, hwnd, desc, pFullscreenDesc, realQueue,
                                                         factory12, &params);
    }

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12InitFromSwapChainDesc error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return false;
    }

    LOG_INFO("XeFG swapchain created");
    result = XeFGProxy::D3D12GetSwapChainPtr()(_swapChainContext, IID_PPV_ARGS(swapChain));
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12GetSwapChainPtr error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return false;
    }

    BeginCountSession(intTarget, Config::Instance()->DlssNrPresent.value_or_default());

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        XeFGProxy::SetEnabled()(_swapChainContext, true);
    }

    _gameCommandQueue = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;

    return true;
}

void XeFG_Dx12::CreateContext(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_DEBUG("");

    _device = device;
    CreateObjects(device);

    if (_fgContext == nullptr && _swapChainContext != nullptr)
    {
        _fgContext = _swapChainContext;
        _lastDispatchedFrame = 0;
    }

    if (_isActive)
    {
        LOG_INFO("FG context recreated while active, pausing");
        State::Instance().fgChanged = true;
        UpdateTarget();
        Deactivate();
    }
}

void XeFG_Dx12::Activate()
{
    LOG_DEBUG("");

    if (_countNeedsReinit)
        return;

    auto currentFeature = State::Instance().currentFeature;
    bool nativeAA = false;
    if (State::Instance().activeFgInput == FGInput::Upscaler && currentFeature != nullptr)
        nativeAA = currentFeature->RenderWidth() == currentFeature->DisplayWidth();

    const bool finalImageFlow = Config::Instance()->DlssNrPresent.value_or_default() &&
                                State::Instance().activeFgInput == FGInput::Upscaler && currentFeature == nullptr;

    if (_swapChainContext != nullptr && _fgContext != nullptr && !_isActive &&
        (IsLowResMV() || nativeAA || finalImageFlow ||
         (State::Instance().gameQuirks & GameQuirk::ForceFGRenderSizeMVs) ||
         Config::Instance()->FGXeFGIgnoreInitChecks.value_or_default()))
    {
        auto result = XeFGProxy::SetEnabled()(_swapChainContext, true);

        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _isActive = true;
            _lastDispatchedFrame = 0;
            _generationOff = false;

            // FG back on: Dynamic MFG starts its averages over but keeps what it learned
            _dynamicCount.Restart();
            _dynamicCap.Reset();
        }

        LOG_INFO("SetEnabled: true, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
    }
}

void XeFG_Dx12::Deactivate()
{
    LOG_DEBUG("");

    if (_isActive)
    {
        auto fIndex = GetIndex();
        if (_uiCommandListResetted[fIndex])
        {
            LOG_DEBUG("Executing _uiCommandList[fIndex][{}]: {:X}", fIndex, (size_t) _uiCommandList[fIndex]);
            auto closeResult = _uiCommandList[fIndex]->Close();

            if (closeResult == S_OK)
                _gameCommandQueue->ExecuteCommandLists(1, (ID3D12CommandList**) &_uiCommandList[fIndex]);
            else
                LOG_ERROR("_uiCommandList[{}]->Close() error: {:X}", fIndex, (UINT) closeResult);

            _gameCommandQueue->Signal(_uiFence, _uiAllocatorFenceValues[fIndex]);

            _uiCommandListResetted[fIndex] = false;
        }

        xefg_swapchain_result_t result = XEFG_SWAPCHAIN_RESULT_SUCCESS;

        if (_swapChainContext != nullptr && !_countNeedsReinit)
        {
            result = XeFGProxy::SetEnabled()(_swapChainContext, false);
            if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                _isActive = false;
        }
        else
        {
            _isActive = false;
        }

        // Activate switches frame generation back on
        _generationOff = false;

        //_lastDispatchedFrame = 0;
        _waitingNewFrameData = false;

        LOG_INFO("SetEnabled: false, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
    }
}

void XeFG_Dx12::DestroyFGContext()
{
    Deactivate();

    if (_fgContext != nullptr)
        _fgContext = nullptr;

    ReleaseObjects();
}

bool XeFG_Dx12::Shutdown()
{
    MenuOverlayDx::CleanupRenderTarget(true, NULL);

    if (_fgContext != nullptr)
        DestroyFGContext();

    ReleaseObjects();

    if (_swapChainContext != nullptr)
        DestroySwapchainContext();

    return true;
}

bool XeFG_Dx12::Dispatch()
{
    LOG_FUNC();

    UINT64 willDispatchFrame = 0;
    auto fIndex = GetDispatchIndex(willDispatchFrame);
    if (fIndex < 0)
        return false;

    if (!IsActive() || IsPaused())
        return false;

    LOG_DEBUG("_frameCount: {}, willDispatchFrame: {}, fIndex: {}", _frameCount, willDispatchFrame, fIndex);

    const auto ready = [this, fIndex](FG_ResourceType type)
    {
        const auto& resources = _resourceReady[fIndex];
        const auto it = resources.find(type);
        return it != resources.end() && it->second;
    };
    const bool depthReady = ready(FG_ResourceType::Depth);
    const bool motionReady = ready(FG_ResourceType::Velocity);
    if (!depthReady || !motionReady)
    {
        // Never fill a missing guide with data from another frame. Restart temporal history
        // once on the next complete submission, without disabling XeFG or reallocating.
        if (++_guideMisses == 1)
            LOG_WARN("XeFG guide gap at frame {}: depth={}, motion={}", willDispatchFrame, depthReady, motionReady);
        return false;
    }
    if (_hudlessFormats.blocked.load(std::memory_order_acquire))
        return false;

    auto& state = State::Instance();

    if (XeFGProxy::SetUiCompositionState() != nullptr &&
        Config::Instance()->FGXeFGUIComposition.value_or_default() != _uiComposition && IsUsingHudless(fIndex))
    {
        // To prevent XeLL issues
        LOG_DEBUG("UI Composition state changed {}, skipping rendering for 10 frames", _uiComposition);
        state.WAR_xefgRequestFGToggle = true;

        _uiComposition = Config::Instance()->FGXeFGUIComposition.value_or_default();

        auto uiState =
            _uiComposition ? XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED : XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED;

#ifndef DONT_USE_XMX
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

        auto uiResult = XeFGProxy::SetUiCompositionState()(_swapChainContext, uiState);
        _hudComposition22 = _uiComposition && uiResult == XEFG_SWAPCHAIN_RESULT_SUCCESS;

        if (uiResult != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            LOG_ERROR("SetUiCompositionState error: {} ({})", magic_enum::enum_name(uiResult), (UINT) uiResult);
    }

    if (XeFGProxy::SetNumInterpolatedFrames() != nullptr)
    {
        if (Config::Instance()->FGXeFGInterpolationCount.value_or_default() > _maxInterpolationCount)
        {
            Config::Instance()->FGXeFGInterpolationCount = _maxInterpolationCount;
            LOG_WARN("Requested interpolation count is higher than max supported, setting to max: {}",
                     _maxInterpolationCount);
        }

        int targetCount = Config::Instance()->FGInterpolationCount(
            Config::Instance()->FGXeFGInterpolationCount.value_or_default());

        // No value set and not following the game through Streamline: games that create DLSS-G through raw NGX
        // report their multiplier directly. A game without an upscaler (NR without upscaling) has no multiplier to
        // follow, so auto is MFG with two generated frames, or 2X when the provider allows only one. XeFG also paces
        // one generated frame per frame badly on the D3D9 presenter (about 50 ms per rendered frame at 1920x1080,
        // against 18 ms with two)
        if (!Config::Instance()->FGFollowsGame() && !Config::Instance()->FGXeFGInterpolationCount.has_value())
        {
            if (const int gameCount = GameRequestedInterpolationCount(); gameCount > 0)
            {
                targetCount = gameCount;

                if (gameCount > _maxInterpolationCount)
                    LOG_WARN("Game requested interpolation count {} but max supported is {}, capping to max", gameCount,
                             _maxInterpolationCount);
            }
            else if (state.swapchainInteropApi == SwapchainInteropApi::Dx9wDx12 ||
                     (Config::Instance()->DlssNrPresent.value_or_default() && state.currentFeature == nullptr))
            {
                targetCount = 2;
            }
        }

        targetCount = std::clamp(targetCount, 1, std::max(_maxInterpolationCount, 1));

        // Dynamic MFG: the Frame Gen setting is the most interpolated frames, the count follows the real frame rate.
        // At 2X it switches between off and 2X.
        const bool dynamic =
            Config::Instance()->FGXeFGDynamicMFG.value_or_default() && !Config::Instance()->FGFollowsGame();
        const bool dynamicChange = dynamic && _dynamicActive;

        if (dynamic)
        {
            const auto now = Util::MillisecondsNow();
            const auto target = DynamicTargetFps(now);
            const int count1 = _framesToInterpolate >= 1 ? std::min(_framesToInterpolate, targetCount) : targetCount;
            const int current = _generationOff ? 0 : count1;
            const auto refresh = DisplayRefreshFps(now);

            // What the game waited in OptiScaler: the low latency / FPS limiter sleep and its last present (V-Sync,
            // a full queue)
            const double sleepMs = InputCommon::take_sleep_ms();
            const double waitMs = sleepMs + state.lastFGPresentMs;
            const int rounding = std::clamp(Config::Instance()->FGXeFGRoundingDMFG.value_or_default(), 0, 2);
            const int minCount =
                Config::Instance()->FGXeFGDynamicAllow1X.value_or_default() || targetCount == 1 ? 0 : 1;

            // Use target as cap: every OptiScaler limiter holds the presented frame rate at the target
            // (FrameLimit::targetFps), the target is at most the FPS limit. Without 1X the cap needs 3X to choose from.
            const bool cap =
                Config::Instance()->FGXeFGTargetAsCapDMFG.value_or_default() && target > 0.0f && targetCount > 1;
            state.xefgDynamicCapFps = cap ? target : 0.0f;

            int count = current;

            if (cap)
            {
                // The lowest count that holds the cap: any shortfall steps up, no rounding band and no 1X
                if (!_dynamicCapActive)
                    _dynamicCap.Reset();

                count = _dynamicCap.Update({ now, state.lastFGFrameTime, sleepMs, target, targetCount, count1 });

                if (count != current || now - _dynamicLogMs >= 5000.0)
                {
                    static constexpr const char* reasons[] = { "", "up", "down", "try down", "undo" };
                    const auto reason = _dynamicCap.LastReason();
                    const auto change = count != current ? std::format(" -> {}X", count + 1) : std::string();
                    const auto why = reason != XeFG_DynamicCap::Reason::None
                                         ? std::format(" ({})", reasons[(int) reason])
                                         : std::string();

                    // Changes at info level, the state every 5 s at debug level
                    spdlog::log(count != current ? spdlog::level::info : spdlog::level::debug,
                                __FUNCTION__ " Dynamic MFG {}X{}{}: presented {:.1f} fps, target {:.1f} as cap, "
                                             "reachable {:.1f} fps, back-off {:.0f} s",
                                current + 1, change, why, _dynamicCap.PresentedFps(), target,
                                _dynamicCap.ReachableFps(), _dynamicCap.BackoffMs() / 1000.0);

                    _dynamicLogMs = now;
                }
            }
            else
            {
                // Coming back from the cap: start the averages over, keep what was learned
                if (_dynamicCapActive)
                    _dynamicCount.Restart();

                count = _dynamicCount.Update({ now, state.lastFGFrameTime, waitMs, target, refresh,
                                               Config::Instance()->FramerateLimit.value_or_default(), targetCount,
                                               current, rounding, minCount });
            }

            _dynamicCapActive = cap;

            if (!cap && (count != current || now - _dynamicLogMs >= 5000.0))
            {
                static constexpr const char* reasons[] = { "", "up", "down", "try down", "undo", "no gain, back" };
                static constexpr const char* roundings[] = { "at most", "around", "at least" };
                const auto reason = _dynamicCount.LastReason();
                const auto change = count != current ? std::format(" -> {}X", count + 1) : std::string();
                const auto why = reason != XeFG_DynamicCount::Reason::None ? std::format(" ({})", reasons[(int) reason])
                                                                           : std::string();

                // Changes at info level, the state every 5 s at debug level
                spdlog::log(count != current ? spdlog::level::info : spdlog::level::debug,
                            __FUNCTION__ " Dynamic MFG {}X{}{}: presented {:.1f} fps, target {:.1f} (set {:.1f}, "
                                         "rounding {}, {}, refresh {:.0f}), one step less {:.1f}, waits {:.0f}%, "
                                         "frame cost {:.2f} ms, back-off {:.0f} s",
                            current + 1, change, why, _dynamicCount.PresentedFps(), _dynamicCount.TargetFps(), target,
                            roundings[rounding], _dynamicCount.Uncapped() ? "no cap" : "capped", refresh,
                            _dynamicCount.LowerFps(), _dynamicCount.WaitShare() * 100.0, _dynamicCount.FrameCostMs(),
                            _dynamicCount.BackoffMs() / 1000.0);

                _dynamicLogMs = now;
            }

            // 1X: frame generation off. XeFG keeps its count, so nothing is rebuilt, and turns back on in microseconds;
            // its first frame after that has no history and shows the real frame alone.
            if ((count == 0) != _generationOff)
                SetGenerationOff(count == 0);

            targetCount = count >= 1 ? count : count1;
        }
        else if (_dynamicActive)
        {
            _dynamicCount.Reset();
            _dynamicCap.Reset();
            _dynamicCapActive = false;

            if (_generationOff)
                SetGenerationOff(false);
        }

        // The cap is set every frame Dynamic runs, also a new FG context mustn't inherit it
        if (!dynamic)
            state.xefgDynamicCapFps = 0.0f;

        _dynamicActive = dynamic;

        if (_framesToInterpolate != targetCount)
        {
            // A refused count must not affect the limiter, XeLL markers or an independent UI/VSync toggle.
            auto& retryAt = _countChange.retryAtMs[std::clamp(targetCount - 1, 0, 7)];
            if (retryAt == 0.0 || Util::MillisecondsNow() >= retryAt)
            {
                xefg_swapchain_result_t intResult;
                {
#ifndef DONT_USE_XMX
                    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX
                    intResult = XeFGProxy::SetNumInterpolatedFrames()(_swapChainContext, targetCount);
                }
                if (intResult == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                {
                    LOG_INFO("Interpolation count changed {} -> {}", _framesToInterpolate, targetCount);
                    _framesToInterpolate = _countChange.confirmed = targetCount;
                    retryAt = 0.0;
                    if (!dynamicChange)
                        state.WAR_xefgRequestFGToggle = true;
                }
                else if (intResult < 0 && intResult != XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT)
                {
                    // XeFG disables generation on a non-argument error. Only a new swapchain can recover.
                    LOG_ERROR("XeFG count error {}, waiting for swapchain reinitialization", (int) intResult);
                    _countNeedsReinit = true;
                    Deactivate();
                    _waitingNewFrameData = false;
                    _generationOff = true;
                    _framesToInterpolate = -1;
                    state.xefgDynamicCapFps = 0.0f;
                    if (!state.WAR_xefgRequestFGToggle)
                        return false;
                }
                else
                {
                    if (retryAt == 0.0)
                        LOG_ERROR("XeFG refused count {} ({}), keeping {}", targetCount, (int) intResult,
                                  _countChange.confirmed);
                    _framesToInterpolate = _countChange.confirmed;
                    retryAt = Util::MillisecondsNow() + 1000.0;
                }
            }
            if (dynamic && _framesToInterpolate != targetCount)
            {
                // Do not evaluate a Dynamic MFG probe which the provider never applied.
                _dynamicCount.Restart();
                _dynamicCap.Reset();
            }
        }
    }

    // Workaround for wrong frame limit
    if (state.WAR_xefgRequestFGToggle)
    {
        state.WAR_xefgRequestFGToggle = false;

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();
        if (_countNeedsReinit)
            return false;
    }

    if (!_haveHudless.has_value())
    {
        _haveHudless = IsUsingHudless(fIndex);
    }
    else
    {
        auto usingHudless = IsUsingHudless(fIndex);
        static auto version = Version();

        // SDK version 2.1.1 fixed this
        // https://github.com/intel/xess/issues/48
        if (version < feature_version { 1, 2, 2 } && _haveHudless.value() != usingHudless)
        {
            LOG_INFO("Hudless state changed {} -> {}, skipping rendering for 10 frames", _haveHudless.value(),
                     usingHudless);

            _haveHudless = usingHudless;
            state.fgChanged = true;
            UpdateTarget();
            Deactivate();

            return false;
        }
    }

    if (!_noHudless[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::HudlessColor];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            if (!SetResource(res) &&
                (_hudlessFormats.blocked.load(std::memory_order_acquire) || !IsActive() || IsPaused()))
                return false;
        }
    }

    if (!_noDistortionField[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::Distortion];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            SetResource(res);
        }
    }

    if (_hud22)
        TagUi22(fIndex, willDispatchFrame);

    XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES,
                                    Config::Instance()->FGXeFGDebugView.value_or_default(), nullptr);
    static bool lastOnlyFG = false;
    if (lastOnlyFG != state.fgOnlyGenerated)
    {
        lastOnlyFG = state.fgOnlyGenerated;
        XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION,
                                        lastOnlyFG, nullptr);
    }

    xefg_swapchain_frame_constant_data_t constData = {};

    if (_cameraPosition[fIndex][0] != 0.0f || _cameraPosition[fIndex][1] != 0.0f || _cameraPosition[fIndex][2] != 0.0f)
    {
        XMVECTOR right = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraRight[fIndex]));
        XMVECTOR up = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraUp[fIndex]));
        XMVECTOR forward = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraForward[fIndex]));
        XMVECTOR pos = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraPosition[fIndex]));

        float x = -XMVectorGetX(XMVector3Dot(pos, right));
        float y = -XMVectorGetX(XMVector3Dot(pos, up));
        float z = -XMVectorGetX(XMVector3Dot(pos, forward));

        XMMATRIX view = { XMVectorSet(XMVectorGetX(right), XMVectorGetX(up), XMVectorGetX(forward), 0.0f),
                          XMVectorSet(XMVectorGetY(right), XMVectorGetY(up), XMVectorGetY(forward), 0.0f),
                          XMVectorSet(XMVectorGetZ(right), XMVectorGetZ(up), XMVectorGetZ(forward), 0.0f),
                          XMVectorSet(x, y, z, 1.0f) };

        memcpy(constData.viewMatrix, view.r, sizeof(view));
    }
    else if (Config::Instance()->DlssNrPresent.value_or_default() && state.activeFgInput == FGInput::Upscaler &&
             state.currentFeature == nullptr)
    {
        // Final-image optical flow has no game camera transform.
        const auto view = XMMatrixIdentity();
        memcpy(constData.viewMatrix, view.r, sizeof(view));
    }

    // Keep the frame slot intact if Dispatch retries this camera.
    float nearZ = _cameraNear[fIndex];
    float farZ = _cameraFar[fIndex];
    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        std::swap(nearZ, farZ);

    // Inspect positive IEEE-754 values as bits even under /fp:fast. At most one plane may be infinite.
    constexpr uint32_t infinityBits = 0x7f800000u;
    const auto n = std::bit_cast<uint32_t>(nearZ);
    const auto f = std::bit_cast<uint32_t>(farZ);
    if (n > 0 && n <= infinityBits && f > 0 && f <= infinityBits && (n < infinityBits || f < infinityBits) &&
        !XMScalarNearEqual(_cameraVFov[fIndex], 0.0f, 0.00001f) &&
        !XMScalarNearEqual(_cameraAspectRatio[fIndex], 0.0f, 0.00001f))
    {
        XMMATRIX projectionMatrix;
        if (n == infinityBits || f == infinityBits || (_infiniteDepth && n != f))
        {
            // DirectXMath supplies the same XY scale for any finite depth range. Substitute the exact
            // LH limits of f/(f-n) and -n*f/(f-n) without evaluating infinity/infinity or infinity*0.
            projectionMatrix = XMMatrixPerspectiveFovLH(_cameraVFov[fIndex], _cameraAspectRatio[fIndex], 1.f, 2.f);
            const bool reversed = n > f;
            projectionMatrix.r[2] = XMVectorSetZ(projectionMatrix.r[2], reversed ? 0.f : 1.f);
            projectionMatrix.r[3] = XMVectorSetZ(projectionMatrix.r[3], reversed ? farZ : -nearZ);
        }
        else
        {
            if (XMScalarNearEqual(nearZ, farZ, 0.00001f))
                farZ++;

            projectionMatrix = XMMatrixPerspectiveFovLH(_cameraVFov[fIndex], _cameraAspectRatio[fIndex], nearZ, farZ);
        }
        memcpy(constData.projectionMatrix, projectionMatrix.r, sizeof(projectionMatrix));
    }
    else
    {
        LOG_WARN("Can't calculate projectionMatrix");
    }

    constData.jitterOffsetX = _jitterX[fIndex];
    constData.jitterOffsetY = _jitterY[fIndex];
    constData.motionVectorScaleX = _mvScaleX[fIndex];
    constData.motionVectorScaleY = _mvScaleY[fIndex];

    if (!Config::Instance()->FGSkipReset.value_or_default())
        constData.resetHistory = _reset[fIndex] || _guideMisses != 0;
    else
        constData.resetHistory = false;

    // xefg_swapchain.h documents frameRenderTime as "time that was required to
    // render current frame in milliseconds", and the provider drives its generated
    // frame pacing with it.
    //
    // The value that should never be used for it is state.lastFGFrameTime, the
    // present to present delta (see FG_Hooks.cpp). It brackets the whole of the
    // previous present, the pacing included, so above 2X - where the provider
    // really does space the generated frames - it is self-referential: the frames
    // are asked to fill a period that only exists because they were asked to fill
    // it, and the real frame period settles at renderTime * (count + 1) rather
    // than coming down towards the time the game actually spends rendering. That
    // is where the input latency came from. XeFGPacing measures its own blocking,
    // so it can hand over the period with that taken back out.
    //
    // _ftDelta used to be tried first, on the understanding that nothing fills it
    // on this backend. Something does: Upscaler_Inputs_Dx12.cpp sets it to
    // State::Instance().lastFGFrameTime, so it is not a second source at all -
    // it is the same self-referential number under another name. Tried first, it
    // always won, RenderTimeMs() was never reached, and the report showed it:
    // `fed` came out equal to `real frame` on every line while `render-est` sat
    // far below both. Asking the pacing first is the whole fix; _ftDelta stays as
    // the fallback for any path that fills it with something else.
    auto frameRenderTime = XeFGPacing::RenderTimeMs();

    if (!(frameRenderTime > 0.0))
        frameRenderTime = _ftDelta[fIndex];

    if (!(frameRenderTime > 0.0))
        frameRenderTime = state.lastFGFrameTime;

    switch (Config::Instance()->FTInput.value_or_default())
    {
    case FrameTimeSource::Input:
        constData.frameRenderTime = static_cast<float>(frameRenderTime);
        break;

    case FrameTimeSource::Opti:
        constData.frameRenderTime = static_cast<float>(state.lastFGFrameTime);
        break;

    case FrameTimeSource::Zero:
        constData.frameRenderTime = 0.0f;
        break;
    }

    // Report what the provider actually got, next to the period it came out of.
    // The two numbers together are what says whether the loop above is real.
    XeFGPacing::NoteFedFrameTime(constData.frameRenderTime);

    LOG_DEBUG("Reset: {}, Input FT: {}, Opti FT: {}, Set FT: {} ms, Opti Id: {}, Reflex Id: {}", _reset[fIndex],
              _ftDelta[fIndex], state.lastFGFrameTime, constData.frameRenderTime, _frameCount,
              State::Instance().reflexFrameId);

    auto frameId = static_cast<uint32_t>(willDispatchFrame);

    auto result = XeFGProxy::TagFrameConstants()(_swapChainContext, frameId, &constData);
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("TagFrameConstants error: {} ({})", magic_enum::enum_name(result), (UINT) result);

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();

        return false;
    }

    result = XeFGProxy::SetPresentId()(_swapChainContext, frameId);
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("SetPresentId error: {} ({})", magic_enum::enum_name(result), (UINT) result);

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();

        return false;
    }

    // When using Hudfix, we always copy hudless as swapchain size
    if (state.activeFgInput != FGInput::Upscaler)
    {
        uint32_t left = 0;
        uint32_t top = 0;

        if (_interpolationWidth[fIndex] == 0 && _interpolationHeight[fIndex] == 0)
        {
            LOG_WARN("Interpolation size is 0, using swapchain size");
            _interpolationWidth[fIndex] = state.currentSwapchainDesc.BufferDesc.Width;
            _interpolationHeight[fIndex] = state.currentSwapchainDesc.BufferDesc.Height;
        }
        else
        {
            auto calculatedLeft =
                ((int) state.currentSwapchainDesc.BufferDesc.Width - (int) _interpolationWidth[fIndex]) / 2;
            if (calculatedLeft > 0)
                left = Config::Instance()->FGRectLeft.value_or(_interpolationLeft[fIndex].value_or(calculatedLeft));

            auto calculatedTop =
                ((int) state.currentSwapchainDesc.BufferDesc.Height - (int) _interpolationHeight[fIndex]) / 2;
            if (calculatedTop > 0)
                top = Config::Instance()->FGRectTop.value_or(_interpolationTop[fIndex].value_or(calculatedTop));
        }

        LOG_DEBUG("SwapChain Res: {}x{}, Interpolation Res: {}x{}", state.currentSwapchainDesc.BufferDesc.Width,
                  state.currentSwapchainDesc.BufferDesc.Height, _interpolationWidth[fIndex],
                  _interpolationHeight[fIndex]);

        xefg_swapchain_d3d12_resource_data_t backbuffer = {};
        backbuffer.type = XEFG_SWAPCHAIN_RES_BACKBUFFER;
        backbuffer.validity = XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;
        backbuffer.resourceBase = { (UINT) Config::Instance()->FGRectLeft.value_or(left),
                                    (UINT) Config::Instance()->FGRectTop.value_or(top) };
        backbuffer.resourceSize = { static_cast<uint32_t>(
                                        Config::Instance()->FGRectWidth.value_or(_interpolationWidth[fIndex])),
                                    (UINT) Config::Instance()->FGRectHeight.value_or(_interpolationHeight[fIndex]) };

        result = XeFGProxy::D3D12TagFrameResource()(_swapChainContext, (ID3D12CommandList*) 1, frameId, &backbuffer);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("D3D12TagFrameResource Backbuffer error: {} ({})", magic_enum::enum_name(result), (UINT) result);

            state.fgChanged = true;
            UpdateTarget();
            Deactivate();
        }
    }

    LOG_DEBUG("Result: Ok");
    if (_isActive && !_generationOff && !IsPaused())
    {
        if (_guideMisses)
        {
            LOG_INFO("XeFG guides restored at frame {} after {} incomplete dispatches, history reset={}", frameId,
                     _guideMisses, (UINT) constData.resetHistory);
            _guideMisses = 0;
        }
        DlssNr::Events213::Submitted(frameId, static_cast<IFGFeature_Dx12*>(this));
    }
    return true;
}

void* XeFG_Dx12::FrameGenerationContext() { return _fgContext; }

void* XeFG_Dx12::SwapchainContext() { return _swapChainContext; }

XeFG_Dx12::~XeFG_Dx12() { Shutdown(); }

bool XeFG_Dx12::SetInterpolatedFrameCount(UINT interpolatedFrameCount) { return true; }

void XeFG_Dx12::SetGenerationOff(bool off)
{
    if (_swapChainContext == nullptr || XeFGProxy::SetEnabled() == nullptr)
        return;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    // Only frame generation: OptiScaler's FG stays active and keeps dispatching, XeFG keeps its count
    const auto result = XeFGProxy::SetEnabled()(_swapChainContext, !off);

    if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        _generationOff = off;

    LOG_INFO("Dynamic MFG 1X: frame generation {}, result: {} ({})", off ? "off" : "on", magic_enum::enum_name(result),
             (UINT) result);
}

float XeFG_Dx12::DisplayRefreshFps(double nowMs)
{
    // The window can move to another display, look again every 2 seconds
    const HWND hwnd = _hwnd != nullptr ? _hwnd : State::Instance().currentSwapchainDesc.OutputWindow;

    if (hwnd != nullptr && (_refreshRate <= 0 || nowMs - _refreshCheckedMs >= 2000.0))
    {
        _refreshCheckedMs = nowMs;
        _refreshRate = Util::GetActiveRefreshRate(hwnd);
    }

    return (float) std::max(_refreshRate, 0);
}

float XeFG_Dx12::DynamicTargetFps(double nowMs)
{
    // OptiScaler's FPS limit counts the presented frames, a target above it can't be reached
    const auto limit = Config::Instance()->FramerateLimit.value_or_default();

    if (auto target = Config::Instance()->FGXeFGFramerateTargetDMFG.value_or_default(); target > 0.0f)
        return limit > 0.0f ? std::min(target, limit) : target;

    if (limit > 0.0f)
        return limit;

    // Just under the refresh rate (116 at 120 Hz), where a VRR display's frame cap sits
    const auto refresh = DisplayRefreshFps(nowMs);
    return refresh > 0.0f ? std::floor(refresh - refresh * refresh / 3600.0f) : 0.0f;
}

void XeFG_Dx12::EvaluateState(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_FUNC();

    OwnedLockGuard lock(Mutex, 555);

    auto& state = State::Instance();

    // If needed hooks are missing or XeFG proxy is not inited or FG swapchain is not created
    if (!XeFGProxy::InitXeFG() || state.currentFGSwapchain == nullptr)
        return;

    if (state.isShuttingDown)
    {
        DestroyFGContext();
        return;
    }

    _infiniteDepth = static_cast<bool>(fgConstants.flags & FG_Flags::InfiniteDepth);

    // If FG Enabled from menu
    bool armedHere = false;
    // On a failed disable, wait out the guard before retrying. Deferred hudless tags
    // cannot signal another change while Dispatch is blocked.
    if (_hudlessFormats.blocked.load(std::memory_order_acquire) && !IsPaused())
        state.fgChanged = true;
    if (Config::Instance()->IsFGEnabled())
    {
        // If FG context is nullptr
        if (_fgContext == nullptr)
        {
            // Create it again
            CreateContext(device, fgConstants);

            // Pause for 10 frames
            UpdateTarget();
            armedHere = true;
        }
        // If there is a change deactivate it
        else if (state.fgChanged)
        {
            LOG_DEBUG("FGChanged");
            Deactivate();

            // Pause for 10 frames
            UpdateTarget();
            armedHere = true;

            // Destroy if Swapchain has a change destroy FG Context too
            if (state.scChanged)
                DestroyFGContext();
        }

        if (_fgContext != nullptr && State::Instance().activeFgInput == FGInput::Upscaler && !IsPaused() && !IsActive())
            Activate();
    }
    else
    {
        LOG_DEBUG("!FGEnabled");
        Deactivate();
        ReleaseResourceCopies();
        _depthInvert.reset();

        state.clearCapturedHudlesses = true;
        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();
    }

    if (state.fgChanged)
    {
        LOG_DEBUG("FGchanged");

        state.fgChanged = false;

        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();

        // Only coalesce the duplicate request within this evaluation. A later change
        // still receives the entire safety window, even while a previous pause is active.
        if (!armedHere)
            UpdateTarget();
        if (!_isActive && _hudlessFormats.blocked.load(std::memory_order_acquire))
        {
            _hudlessFormats.Clear();
            LOG_INFO("XeFG hudless format change acknowledged, guard through frame {}", _targetFrame);
        }

        // Release FG mutex
        if (Mutex.getOwner() == 2)
            Mutex.unlockThis(2);
    }

    state.scChanged = false;
}

void XeFG_Dx12::ReleaseObjects()
{
    _hud22.reset();
    // LEMMY_HUD213_BEGIN
    if (_hud213 && _hud213->enabled && _swapChainContext && XeFGProxy::SetUiCompositionState())
        XeFGProxy::SetUiCompositionState()(_swapChainContext, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED);
    _hud213.reset();
    // LEMMY_HUD213_END
    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        SAFE_RELEASE(_uiCommandAllocator[i]);
        SAFE_RELEASE(_uiCommandList[i]);
        SAFE_RELEASE(_scCommandAllocator[i]);
        SAFE_RELEASE(_scCommandList[i]);

        // Reset command list state
        _scCommandListResetted[i] = false;
        _scAllocatorFenceValues[i] = 0;

        _uiCommandListResetted[i] = false;
        _uiAllocatorFenceValues[i] = 0;
    }

    _renderUI.reset();
    _hudlessCompare.reset();
    _mvFlip.reset();
    _depthFlip.reset();
    _depthInvert.reset();

    ReleaseResourceCopies();
}

void XeFG_Dx12::CreateObjects(ID3D12Device* InDevice)
{
    _device = InDevice;

    if (_uiCommandAllocator[0] != nullptr)
        return;

    LOG_DEBUG("");

    do
    {
        HRESULT result;
        ID3D12CommandQueue* cmdQueue = nullptr;

        // FG
        for (size_t i = 0; i < BUFFER_COUNT; i++)
        {
            // Reset command list state
            _scCommandListResetted[i] = false;
            _scAllocatorFenceValues[i] = 0;

            _uiCommandListResetted[i] = false;
            _uiAllocatorFenceValues[i] = 0;

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_uiCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _uiCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _uiCommandAllocator[i]->SetName(std::format(L"_uiCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _uiCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_uiCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _uiCommandList[i]->SetName(std::format(L"_uiCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandList[i]);

            result = _uiCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_uiCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
            }

            if (_uiFence == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_uiFence));
                if (FAILED(result))
                {
                    LOG_ERROR("Create UI fence failed: {:X}", (UINT) result);
                    break;
                }
            }

            if (_uiFenceEvent == nullptr)
            {
                _uiFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
                if (_uiFenceEvent == nullptr)
                {
                    LOG_ERROR("CreateEvent for UI fence failed");
                    break;
                }
            }

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_scCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _scCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _scCommandAllocator[i]->SetName(std::format(L"_scCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _scCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_scCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _scCommandList[i]->SetName(std::format(L"_scCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandList[i]);

            result = _scCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_scCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
            }

            if (_scFence == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_scFence));
                if (FAILED(result))
                {
                    LOG_ERROR("Create SC fence failed: {:X}", (UINT) result);
                    break;
                }
            }

            if (_scFenceEvent == nullptr)
            {
                _scFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
                if (_scFenceEvent == nullptr)
                {
                    LOG_ERROR("CreateEvent for SC fence failed");
                    break;
                }
            }
        }

    } while (false);
}

// LEMMY_HUD213_BEGIN
bool XeFG_Dx12::RecordOpaqueHud(int index, UINT64 version)
{
    // Only the final-colour bridge owns this source. Do not steal a native UI
    // tag, change a game setting, infer a delayed frame ID, or wait for a slot.
    if (!IsActive() || IsPaused() || !_swapChain || !_swapChainContext || !_gameCommandQueue || !_device ||
        State::Instance().activeFgInput != FGInput::Upscaler || State::Instance().currentFeature != nullptr ||
        GetModuleHandleW(L"OptiScalerDx9Host.exe") != GetModuleHandleW(nullptr) || _uiComposition ||
        !XeFGProxy::SetUiCompositionState() || !XeFGProxy::D3D12TagFrameResource() || index != GetIndex() ||
        _frameCount == _lastDispatchedFrame || (_lastDispatchedFrame && _frameCount != _lastDispatchedFrame + 1) ||
        !HasResource(FG_ResourceType::Velocity, index) || !HasResource(FG_ResourceType::Depth, index) ||
        IsUsingUIAny() || IsUsingHudlessAny() || !_uiFence || !_uiCommandAllocator[0] || !_uiCommandAllocator[index] ||
        !_uiCommandList[index] || _uiCommandListResetted[index] || _uiCommandListResetted[(index + 1) % BUFFER_COUNT] ||
        _uiFence->GetCompletedValue() < _uiAllocatorFenceValues[index])
        return false;
    Microsoft::WRL::ComPtr<IDXGISwapChain3> chain;
    Microsoft::WRL::ComPtr<ID3D12Resource> back;
    if (FAILED(_swapChain->QueryInterface(IID_PPV_ARGS(&chain))) ||
        FAILED(chain->GetBuffer(chain->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&back))))
        return false;
    auto desc = back->GetDesc();
    if (desc.SampleDesc.Count != 1 || desc.Width != _width || desc.Height != _height ||
        (desc.Format != DXGI_FORMAT_R8G8B8A8_UNORM && desc.Format != DXGI_FORMAT_B8G8R8A8_UNORM))
        return false;
    auto stop = [&]()
    {
        LOG_WARN("LemmyHUD disabled after initialization or SDK failure");
        LemmyHud213::session.compare_exchange_strong(version, version + 1);
        return false;
    };
    if (!_hud213)
    {
        auto layer = std::make_shared<LemmyHud213::Layer>();
        if (!layer->Init(_device, desc))
            return stop();
        if (Game213::trial.On() && !layer->EnableStats(_device, _gameCommandQueue))
            LOG_WARN("LemmyHUD timestamp queries unavailable");
        _hud213 = std::move(layer);
    }
    if (_hud213->format != desc.Format || _hud213->w != desc.Width || _hud213->h != desc.Height)
        return false;
    auto list = GetUICommandList(index);
    if (!list)
        return false;
    if (!_hud213->enabled)
    {
        if (XeFGProxy::SetUiCompositionState()(_swapChainContext, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED) !=
            XEFG_SWAPCHAIN_RESULT_SUCCESS)
            return stop();
        _hud213->enabled = true;
    }
    _hud213->Arm(_uiAllocatorFenceValues[index]);
    if (!_hud213->Record(list, back.Get(), _frameCount, version, _reset[index], [&](auto* cmd, UINT id, auto* data)
                         { return XeFGProxy::D3D12TagFrameResource()(_swapChainContext, cmd, id, data); }))
        return stop();
    if (Game213::trial.On())
        Game213::tagged = true;
    if (++_hud213->tagged == 1 || _hud213->tagged % 60 == 0)
        LOG_INFO("LemmyHUD active=1 tagged={} size={}x{}", _hud213->tagged, _hud213->w, _hud213->h);
    return true;
}

// LEMMY_HUD213_END
// Sample before optional overlays. Never coerce a ValidNow resource to a longer
// lifetime, fill a missing guide, or wait for a busy resource slot or allocator.
void XeFG_Dx12::ObserveHud22(int index)
{
    auto* config = Config::Instance();
    const bool protect = config->FGXeFGTranslucentHud.value_or_default();
    const auto input = State::Instance().activeFgInput;
    auto skip = [this]()
    {
        if (_hud22)
            _hud22->Reset();
    };
    if ((!protect && !config->FGXeFGHudlessProbe.value_or_default()) || (_hud22 && _hud22->stopped) || !_isActive ||
        _waitingNewFrameData || IsPaused() || IsHdr() || _generationOff || !_swapChain || !_swapChainContext ||
        !_device || !_gameCommandQueue || !_uiFence || _countNeedsReinit || _guideMisses ||
        _hudlessFormats.blocked.load(std::memory_order_acquire) || index != GetIndex() || !_lastDispatchedFrame ||
        _frameCount != _lastDispatchedFrame + 1 || _reset[index] || WaitingExecution(index) ||
        (input != FGInput::DLSSG && input != FGInput::FSRFG && input != FGInput::FSRFG30 && input != FGInput::XeFG &&
         input != FGInput::NvngxFG) ||
        config->FGDrawUIOverFG.value_or_default() || State::Instance().fgHudlessCompare ||
        config->FGDisableHudless.value_or_default() || config->FGRectLeft.has_value() ||
        config->FGRectTop.has_value() || config->FGRectWidth.has_value() || config->FGRectHeight.has_value() ||
        _interpolationLeft[index].value_or(0) || _interpolationTop[index].value_or(0) ||
        (_interpolationWidth[index] && _interpolationWidth[index] != _width) ||
        (_interpolationHeight[index] && _interpolationHeight[index] != _height))
        return skip();

    std::shared_lock lock(_resourceMutex[index], std::try_to_lock);
    if (!lock || _noHudless[index] || !IsResourceReady(FG_ResourceType::Depth, index) ||
        !IsResourceReady(FG_ResourceType::Velocity, index))
        return skip();
    auto& resources = _frameResources[index];
    auto plane = [&](FG_ResourceType type) -> Dx12Resource*
    {
        auto it = resources.find(type);
        if (it == resources.end())
            return nullptr;
        auto& r = it->second;
        if (!r.GetResource() || r.validity != FG_ResourceValidity::UntilPresent || r.waitingExecution || r.left ||
            r.top || r.width != _width || r.height != _height || IsResourceReady(type, index))
            return nullptr;
        return &r;
    };
    auto* clean = plane(FG_ResourceType::HudlessColor);
    if (!clean || _width < Hud22::Columns * Hud22::Pixels || _height < Hud22::Rows)
        return skip();

    Microsoft::WRL::ComPtr<IDXGISwapChain3> chain;
    Microsoft::WRL::ComPtr<ID3D12Resource> back;
    if (FAILED(_swapChain->QueryInterface(IID_PPV_ARGS(&chain))) ||
        FAILED(chain->GetBuffer(chain->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&back))))
        return skip();
    const auto format = back->GetDesc().Format;
    const auto compatible = [&](ID3D12Resource* texture)
    {
        Microsoft::WRL::ComPtr<ID3D12Device> owner;
        if (FAILED(texture->GetDevice(IID_PPV_ARGS(&owner))) || owner.Get() != _device)
            return false;
        const auto desc = texture->GetDesc();
        return desc.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && desc.SampleDesc.Count == 1 &&
               desc.DepthOrArraySize == 1 && desc.MipLevels == 1 && desc.Width == _width && desc.Height == _height &&
               desc.Format == format;
    };
    if ((format != DXGI_FORMAT_R8G8B8A8_UNORM && format != DXGI_FORMAT_B8G8R8A8_UNORM) || !compatible(back.Get()) ||
        !compatible(clean->GetResource()) || clean->GetResource() == back.Get())
        return skip();

    auto* ui = _noUi[index] || config->FGDisableUI.value_or_default() ? nullptr : plane(FG_ResourceType::UIColor);
    if (ui && (ui->copy || ui->GetResource() == clean->GetResource() || ui->GetResource() == back.Get() ||
               !compatible(ui->GetResource())))
        ui = nullptr;
    if (!_hud22)
    {
        _hud22 = std::make_shared<Hud22::Probe>();
        if (!_hud22->Init(_device))
            return _hud22->Fail();
    }
    auto& probe = *_hud22;
    const auto completed = _uiFence->GetCompletedValue();
    probe.Begin(_frameCount, { _width, _height, UINT(input), format, _hudPremul22 },
                { uintptr_t(clean->GetResource()), ui ? uintptr_t(ui->GetResource()) : 0 }, completed);
    if (!probe.Due() || !_uiCommandAllocator[0] || !_uiCommandAllocator[index] || !_uiCommandList[index] ||
        completed < _uiAllocatorFenceValues[index])
        return;
    // Do not flush another pending list or let a newer out-of-order signal retire this sample early.
    for (bool pending : _uiCommandListResetted)
        if (pending)
            return;
    auto* list = GetUICommandList(index);
    if (!list)
        return;
    probe.fence = _uiAllocatorFenceValues[index];
    probe.frame = _frameCount;
    probe.captured = probe.current;
    probe.relevant = true;
    probe.Copy(list, 0, back.Get(), D3D12_RESOURCE_STATE_PRESENT);
    probe.Copy(list, 1, clean->GetResource(), clean->state);
    if (ui)
        probe.Copy(list, 2, ui->GetResource(), ui->state);
}

// The normal SDK path already receives ValidNow UI. Only supply a genuine,
// deferred UI layer if the user enabled native composition and the SDK agreed.
// Never switch the mode or draw onto the backbuffer here.
void XeFG_Dx12::TagUi22(int index, UINT64 frame)
{
    auto& probe = *_hud22;
    if (!_hudComposition22 || !Config::Instance()->FGXeFGTranslucentHud.value_or_default() || !_isActive ||
        IsPaused() || _generationOff || probe.rejected || !probe.current.ui || frame != probe.previous ||
        frame != _frameCount || !probe.history.Supports(frame, probe.current) ||
        Config::Instance()->FGDrawUIOverFG.value_or_default() || Config::Instance()->FGDisableUI.value_or_default() ||
        !Config::Instance()->FGXeFGUIComposition.value_or_default() || !XeFGProxy::D3D12TagFrameResource() ||
        Version() < feature_version { 1, 2, 2 })
        return;
    std::shared_lock lock(_resourceMutex[index], std::try_to_lock);
    if (!lock || !IsResourceReady(FG_ResourceType::HudlessColor, index) ||
        IsResourceReady(FG_ResourceType::UIColor, index))
        return;
    auto ui = GetResourceData(FG_ResourceType::UIColor, index);
    const auto clean = GetResourceData(FG_ResourceType::HudlessColor, index);
    if (ui.validity != XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT || uintptr_t(ui.pResource) != probe.current.ui ||
        uintptr_t(clean.pResource) != probe.current.clean || ui.resourceBase.x || ui.resourceBase.y ||
        ui.resourceSize.x != _width || ui.resourceSize.y != _height)
        return;
    const auto result = XeFGProxy::D3D12TagFrameResource()(_swapChainContext, nullptr, uint32_t(frame), &ui);
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        probe.rejected = true;
        LOG_WARN("XeFG rejected deferred HUD at frame {} ({}), no further extra UI tags", frame, int(result));
    }
    else if (++probe.tagged == 1)
        LOG_INFO("XeFG verified translucent HUD, first deferred UI tag at frame {}", frame);
}

bool XeFG_Dx12::Present()
{
    auto fIndex = GetIndexWillBeDispatched();
    LOG_DEBUG("fIndex: {}", fIndex);

    if (_hud22 || Config::Instance()->FGXeFGHudlessProbe.value_or_default() ||
        Config::Instance()->FGXeFGTranslucentHud.value_or_default())
        ObserveHud22(fIndex);

    if (Config::Instance()->FGDrawUIOverFG.value_or_default())
    {
        auto ui = GetResource(FG_ResourceType::UIColor, fIndex);
        if (ui && (ui->validity == FG_ResourceValidity::UntilPresent ||
                   ui->validity == FG_ResourceValidity::UntilPresentFromDispatch))
        {
            LOG_DEBUG("UI[{}] resource: {:X}, copy: {}", fIndex, (size_t) ui->resource, (size_t) ui->copy);
            if (_renderUI.get() == nullptr)
            {
                _renderUI = std::make_unique<RUI_Dx12>("RenderUI", _device,
                                                       Config::Instance()->FGUIPremultipliedAlpha.value_or_default());
            }
            else
            {
                if (Config::Instance()->FGUIPremultipliedAlpha.value_or_default() != _renderUI->IsPreMultipliedAlpha())
                {
                    LOG_INFO("UI premultiplied alpha changed, recreating RenderUI");
                    _renderUI = std::make_unique<RUI_Dx12>(
                        "RenderUI", _device, Config::Instance()->FGUIPremultipliedAlpha.value_or_default());
                }
                else if (_renderUI->IsInit())
                {
                    auto commandList = GetSCCommandList(fIndex);
                    _renderUI->Dispatch((IDXGISwapChain3*) _swapChain, commandList, ui->GetResource(), ui->state);
                }
            }
        }
        else if (!ui)
        {
            LOG_WARN("UI resource is nullptr");
        }
    }

    if (IsActive() && !IsPaused())
    {
        if (State::Instance().fgHudlessCompare)
        {
            auto hudless = GetResource(FG_ResourceType::HudlessColor, fIndex);
            if (hudless && (hudless->validity == FG_ResourceValidity::UntilPresent ||
                            hudless->validity == FG_ResourceValidity::UntilPresentFromDispatch))
            {
                LOG_DEBUG("Hudless[{}] resource: {:X}, copy: {}", fIndex, (size_t) hudless->resource,
                          (size_t) hudless->copy);
                if (_hudlessCompare.get() == nullptr)
                {
                    _hudlessCompare = std::make_unique<HC_Dx12>("HudlessCompare", _device);
                }
                else
                {
                    if (_hudlessCompare->IsInit())
                    {
                        auto commandList = GetSCCommandList(fIndex);
                        _hudlessCompare->Dispatch((IDXGISwapChain3*) _swapChain, commandList, hudless->GetResource(),
                                                  hudless->state);
                    }
                }
            }
            else if (!hudless)
            {
                LOG_WARN("Hudless resource is nullptr");
            }
        }
    }

    // LEMMY_HUD213_BEGIN
    if (_hud213 && _uiFence)
        _hud213->Poll(_uiFence->GetCompletedValue());
    const auto hudVersion = LemmyHud213::session.load(std::memory_order_relaxed);
    if (!((hudVersion & 1) && RecordOpaqueHud(fIndex, hudVersion)) && _hud213 && _hud213->enabled)
    {
        _hud213->started = false;
        if (_swapChainContext && XeFGProxy::SetUiCompositionState() &&
            XeFGProxy::SetUiCompositionState()(_swapChainContext, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED) ==
                XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _hud213->enabled = false;
            LOG_INFO("LemmyHUD active=0 tagged={}", _hud213->tagged);
        }
        else
            LOG_WARN("LemmyHUD could not restore default UI composition");
    }
    if (!(hudVersion & 1) && _hud213 && _uiFence && _hud213->Retired(_uiFence->GetCompletedValue()))
    {
        LOG_INFO("LemmyHUD released_bytes={}", _hud213->bytes);
        _hud213.reset();
    }
    // LEMMY_HUD213_END
    bool result = false;

    // if (IsActive() && !IsPaused())
    {
        if (_uiCommandListResetted[fIndex])
        {
            LOG_DEBUG("Executing _uiCommandList[{}]: {:X}", fIndex, (size_t) _uiCommandList[fIndex]);
            auto closeResult = _uiCommandList[fIndex]->Close();

            if (closeResult == S_OK)
                _gameCommandQueue->ExecuteCommandLists(1, (ID3D12CommandList**) &_uiCommandList[fIndex]);
            else
                LOG_ERROR("_uiCommandList[{}]->Close() error: {:X}", fIndex, (UINT) closeResult);

            const auto signal = _gameCommandQueue->Signal(_uiFence, _uiAllocatorFenceValues[fIndex]);
            if (_hud22 && _hud22->fence == _uiAllocatorFenceValues[fIndex] && (closeResult != S_OK || FAILED(signal)))
                _hud22->Fail();

            _uiCommandListResetted[fIndex] = false;
        }

        if (_scCommandListResetted[fIndex])
        {
            LOG_DEBUG("Executing _scCommandList[{}]: {:X}", fIndex, (size_t) _scCommandList[fIndex]);
            auto closeResult = _scCommandList[fIndex]->Close();

            if (closeResult == S_OK)
                _gameCommandQueue->ExecuteCommandLists(1, (ID3D12CommandList**) &_scCommandList[fIndex]);
            else
                LOG_ERROR("_scCommandList[{}]->Close() error: {:X}", fIndex, (UINT) closeResult);

            _scCommandListResetted[fIndex] = false;
        }
    }

    if ((_fgFramePresentId - _lastFGFramePresentId) > 3 && IsActive() && !_waitingNewFrameData)
    {
        LOG_DEBUG("Pausing FG");
        Deactivate();
        _waitingNewFrameData = true;
        return false;
    }

    _fgFramePresentId++;

    return Dispatch();
}

bool XeFG_Dx12::SetResource(Dx12Resource* inputResource)
{
    if (inputResource == nullptr || inputResource->resource == nullptr ||
        (inputResource->type != FG_ResourceType::UIColor && (!IsActive() || IsPaused())))
    {
        return false;
    }

    // UI is allowed through while inactive, except on a disabled XeFG swapchain.
    if (inputResource->type == FG_ResourceType::UIColor && _countNeedsReinit)
        return false;

    // For late sent SL resources
    // we use provided frame index
    auto fIndex = inputResource->frameIndex;
    if (fIndex < 0)
        fIndex = GetIndex();

    auto& type = inputResource->type;

    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);

    // This is mostly useful for cases where the user has manually set validity as ValidNow
    if (!inputResource->cmdList && inputResource->validity != FG_ResourceValidity::UntilPresent &&
        inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
    {
        LOG_WARN("XeFG needs cmdList for ValidNow resources, YOLOing");
        inputResource->validity = FG_ResourceValidity::UntilPresent;
    }

    if (type == FG_ResourceType::HudlessColor)
    {
        if (Config::Instance()->FGDisableHudless.value_or_default())
            return false;

        // Making a copy if it's just valid now to be able to use it later
        if (State::Instance().fgHudlessCompare && inputResource->validity == FG_ResourceValidity::ValidNow)
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;

        if (!_noHudless[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }

        if (!_noHudless[fIndex] && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
        {
            return false;
        }
    }

    if (type == FG_ResourceType::UIColor)
    {
        if (Config::Instance()->FGDisableUI.value_or_default())
            return false;

        // Making a copy if it's just valid now
        if (Config::Instance()->FGDrawUIOverFG.value_or_default() &&
            inputResource->validity == FG_ResourceValidity::ValidNow)
        {
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;
        }

        if (!_noUi[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if (type == FG_ResourceType::Distortion)
    {
        if (!_noDistortionField[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) && _frameResources[fIndex].contains(type))
    {
        return false;
    }

    if (inputResource->cmdList == nullptr && inputResource->validity == FG_ResourceValidity::ValidNow)
    {
        LOG_ERROR("{}, validity == ValidNow but cmdList is nullptr!", magic_enum::enum_name(type));
        return false;
    }

    if (type == FG_ResourceType::Distortion)
    {
        LOG_TRACE("Distortion field is not supported by XeFG");
        return false;
    }

    auto fResource = &_frameResources[fIndex][type];
    fResource->type = type;
    fResource->state = inputResource->state;
    fResource->validity = inputResource->validity;
    fResource->resource = inputResource->resource;
    fResource->top = inputResource->top;
    fResource->left = inputResource->left;
    fResource->width = inputResource->width;
    fResource->height = inputResource->height;
    fResource->cmdList = inputResource->cmdList;

    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&
                    Config::Instance()->FGResourceFlip.value_or_default() &&
                    (type == FG_ResourceType::Velocity || type == FG_ResourceType::Depth);

    // Resource flipping
    if (willFlip && _device != nullptr)
        FlipResource(fResource);

    // Depth Invert
    // https://github.com/intel/xess/issues/50
    static auto version = Version();

    // SDK version 2.1.1 fixed this
    if (version < feature_version { 1, 2, 2 } && _device != nullptr && type == FG_ResourceType::Depth &&
        !Config::Instance()->FGXeFGDepthInverted.value_or_default())
    {
        if (_depthInvert.get() == nullptr)
        {
            _depthInvert = std::make_unique<DI_Dx12>("DepthInvert", _device);
        }
        else if (_depthInvert->IsInit())
        {
            if (_depthInvert->CreateBufferResource(_device, fResource->GetResource(), fResource->width,
                                                   fResource->height, fResource->state) &&
                _depthInvert->Buffer() != nullptr)
            {
                auto cmdList = (fResource->cmdList != nullptr) ? fResource->cmdList : GetUICommandList(fIndex);

                _depthInvert->SetBufferState(cmdList, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);

                if (_depthInvert->Dispatch(cmdList, fResource->GetResource(), _depthInvert->Buffer()))
                {
                    fResource->copy = _depthInvert->Buffer();
                }

                _depthInvert->SetBufferState(cmdList, fResource->state);
            }
        }
    }

    // We usually don't copy any resources for XeFG, the ones with this tag are the exception
    if (inputResource->cmdList != nullptr && fResource->validity == FG_ResourceValidity::ValidButMakeCopy)
    {
        LOG_DEBUG("Making a resource copy of: {}", magic_enum::enum_name(type));

        ID3D12Resource* copyOutput = nullptr;

        if (_resourceCopy[fIndex].contains(type))
            copyOutput = _resourceCopy[fIndex][type];

        if (!CopyResource(inputResource->cmdList, inputResource->resource, &copyOutput, inputResource->state))
        {
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            return false;
        }

        _resourceCopy[fIndex][type] = copyOutput;
        _resourceCopy[fIndex][type]->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());
        fResource->copy = copyOutput;
        fResource->state = D3D12_RESOURCE_STATE_COPY_DEST;

        fResource->validity = FG_ResourceValidity::UntilPresent;
    }

    if (type == FG_ResourceType::UIColor)
        _noUi[fIndex] = false;
    else if (type == FG_ResourceType::Distortion)
        _noDistortionField[fIndex] = false;
    else if (type == FG_ResourceType::HudlessColor)
        _noHudless[fIndex] = false;

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) ||
        fResource->validity != FG_ResourceValidity::UntilPresent)
    {
        fResource->validity = (fResource->validity != FG_ResourceValidity::ValidNow || willFlip)
                                  ? FG_ResourceValidity::UntilPresent
                                  : FG_ResourceValidity::ValidNow;

        if (type == FG_ResourceType::HudlessColor)
        {
            // Keep the current tag out of the SDK on a format change. A function-static
            // format would reject the new stream forever, even after the guard expired.
            const auto format = fResource->GetResource()->GetDesc().Format;
            auto& slot = _hudlessFormats.slots[fIndex];
            if (_hudlessFormats.blocked.load(std::memory_order_acquire))
                return false;
            const auto prior = slot.load(std::memory_order_relaxed);
            if (prior != DXGI_FORMAT_UNKNOWN && prior != format)
            {
                if (!_hudlessFormats.blocked.exchange(true, std::memory_order_acq_rel))
                    LOG_INFO("XeFG hudless format changed at frame {}, slot {}: {} -> {}", _frameCount, fIndex,
                             (UINT) prior, (UINT) format);
                State::Instance().fgChanged = true;
                return false;
            }
            if (prior == DXGI_FORMAT_UNKNOWN)
                slot.store(format, std::memory_order_relaxed);
        }

        xefg_swapchain_d3d12_resource_data_t resourceParam = GetResourceData(type, fIndex);

        // SDK version 2.1.1 fixes those issues
        if (version < feature_version { 1, 2, 2 })
        {
            // HACK: XeFG docs lie and cmd list is technically required as it checks for it
            // But it doesn't seem to use it when the validity is UNTIL_NEXT_PRESENT
            // https://github.com/intel/xess/issues/45
            if (fResource->cmdList == nullptr && resourceParam.validity == XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT)
                fResource->cmdList = (ID3D12GraphicsCommandList*) 1;

            // HACK: XeFG seems to crash if the resource is in COPY_SOURCE state
            // even though the docs say it's the preferred state
            // https://github.com/intel/xess/issues/47
            if (inputResource->state == D3D12_RESOURCE_STATE_COPY_SOURCE)
            {
                ResourceBarrier(inputResource->cmdList, inputResource->resource, inputResource->state,
                                D3D12_RESOURCE_STATE_COPY_DEST);

                resourceParam.incomingState = D3D12_RESOURCE_STATE_COPY_DEST;
            }
        }

        int indexDiff = GetIndex() - fIndex;
        if (indexDiff < 0)
            indexDiff += BUFFER_COUNT;

        // We will us UI color later with Render UI
        if (type != FG_ResourceType::UIColor ||
            (XeFGProxy::SetUiCompositionState() != nullptr || Config::Instance()->FGDrawUIOverFG.value_or_default()))
        {
            auto frameId = static_cast<uint32_t>(_frameCount - indexDiff);
            auto result =
                XeFGProxy::D3D12TagFrameResource()(_swapChainContext, fResource->cmdList, frameId, &resourceParam);
            LOG_DEBUG("D3D12TagFrameResource, frameId: {}, type: {} result: {} ({})", frameId,
                      magic_enum::enum_name(type), magic_enum::enum_name(result), (int32_t) result);

            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                State::Instance().fgChanged = true;
                UpdateTarget();
                Deactivate();

                return false;
            }
        }

        // Potentially we don't need to restore but do it just to be safe
        if (inputResource->state == D3D12_RESOURCE_STATE_COPY_SOURCE)
        {
            ResourceBarrier(inputResource->cmdList, inputResource->resource, D3D12_RESOURCE_STATE_COPY_DEST,
                            inputResource->state);
        }

        SetResourceReady(type, fIndex);
    }

    LOG_TRACE("_frameResources[{}][{}]: {:X}", fIndex, magic_enum::enum_name(type), (size_t) fResource->GetResource());

    return true;
}

void XeFG_Dx12::SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) { _gameCommandQueue = queue; }

bool XeFG_Dx12::ReleaseSwapchain(HWND hwnd)
{
    if (hwnd != _hwnd || _hwnd == NULL)
        return false;

    LOG_DEBUG("");

    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        if (Mutex.getOwner() == 1)
        {
            LOG_WARN("Skipping Mutex we are already in ReleaseSwapchain");
            return true;
        }

        LOG_TRACE("Waiting Mutex 1, current: {}", Mutex.getOwner());
        Mutex.lock(1);
        LOG_TRACE("Accuired Mutex: {}", Mutex.getOwner());
    }

    MenuOverlayDx::CleanupRenderTarget(true, NULL);

    if (_fgContext != nullptr)
        DestroyFGContext();

    if (!State::Instance().isShuttingDown)
    {
        State::Instance().currentFGSwapchain = nullptr;

        if (_swapChainContext != nullptr)
            DestroySwapchainContext();

        _swapChainContext = nullptr;
    }

    ReleaseObjects();

    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        LOG_TRACE("Releasing Mutex: {}", Mutex.getOwner());
        Mutex.unlockThis(1);
    }

    return true;
}
