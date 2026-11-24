// See LegacyFsrStage.h. Own translation unit, no precompiled header: the FSR SDK 2.4 headers must not meet the
// older SDK headers the rest of OptiScaler is built against.
#include "LegacyFsrStage.h"
#include "../../upscalers/legacy_fsr/runtime_dx12_141.hpp"
#include "../../upscalers/legacy_fsr/native_guard.hpp"
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <cstring>
#include <iterator>
#include <optional>
#include <vector>

namespace AmdPresentExperimental::LegacyFsr
{
using Microsoft::WRL::ComPtr;
namespace L = lemmylevni::legacy;
namespace
{
std::uint64_t Id(const void* p) { return static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(p)); }
}

struct Stage::Impl
{
    ~Impl()
    {
        Finish(false);
        // RuntimeDx12_141's own destructor retires a context still in flight into a process-lifetime quarantine.
        runtime.reset();
        retired.clear();
    }

    // True when `colour` now holds FSR's output (same format and state as before). Records nothing and loads nothing
    // while the option is off.
    bool Record(const Inputs& in)
    {
        Finish(false); // a recording that was never submitted is discarded first
        if (!in.requested || resetOnNextRecord)
        {
            resetOnNextRecord = false;
            failedLatched = false;
            openFailed = false;
            guideFailed = false;
            if (runtime) Retire();
        }
        TryCloseRetired();
        if (!in.requested) return Publish(Phase::Off);
        // Every evaluated frame advances: a skipped frame breaks the history (frameId must be the last one + 1).
        ++frameId;
        if (failedLatched) return Publish(Phase::Failed);
        if (!in.legacyOrigin) return Publish(Phase::NotLegacy);
        if (in.layers) return Publish(Phase::Layers);
        if (!in.realDepth || !in.depth) return Publish(Phase::NoRealDepth);
        if (!in.flowValid || !in.motion) return Publish(Phase::NoMotion);
        if (in.format != DXGI_FORMAT_R8G8B8A8_UNORM && in.format != DXGI_FORMAT_B8G8R8A8_UNORM &&
            in.format != DXGI_FORMAT_R10G10B10A2_UNORM)
            return Publish(Phase::Format);

        const std::uint32_t flags = FFX_UPSCALE_ENABLE_AUTO_EXPOSURE | FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE |
                                    (in.depthReversed ? FFX_UPSCALE_ENABLE_DEPTH_INVERTED : 0u);
        const bool wantsUpscale = in.renderWidth && in.renderHeight &&
                                  (in.renderWidth < in.width || in.renderHeight < in.height);
        if (wantsUpscale && !(in.target && in.keepNativeGuides) && !GuideResources(in)) return Publish(Phase::ContextFailed);
        if (!runtime || in.width != width || in.height != height || in.format != format || flags != contextFlags ||
            in.device != device.Get() || in.queue != queue.Get())
        {
            if (openFailed && in.width == width && in.height == height && in.format == format && flags == contextFlags &&
                in.device == device.Get() && in.queue == queue.Get())
                return Publish(openPhase);
            if (!Open(in, flags)) return Publish(openPhase);
        }
        // A fallback stretch can replace the draw pipeline/heaps without changing the SDK context.
        // Restore its format and both slot-zero views before the SDK can record any work.
        if (!outputViewsReady && !EnsureOutputViews(in)) return Publish(Phase::ContextFailed);
        if (in.stream != stream || in.generation != generation)
        {
            stream = in.stream;
            generation = in.generation;
            ++epoch;
        }

        // Ownership: this frame came through the D3D11-with-D3D12 interop of a legacy API, where no FSR 4 context of
        // the game can exist (FSR 4 is D3D12/Vulkan only). Renewed per renderer epoch, as the guard requires.
        if (guard.ownership() != L::UpscalerOwnership::LegacyConfirmed)
        {
            L::OwnershipObservation o {};
            o.processSession = session;
            o.rendererEpoch = rendererEpoch;
            o.sequence = ++contractSequence;
            o.kind = L::OwnershipEvent::VerifiedLegacyContract;
            o.origin = L::ObservationOrigin::VerifiedAdapter;
            guard.observe(o);
        }
        const auto permit = guard.permit();

        const double now = in.nowMs;
        const double frameMs = lastMs > 0 ? std::clamp(now - lastMs, 1.0, 100.0) : 16.7;
        lastMs = now;

        L::Frame f {};
        f.frameId = frameId;
        f.epoch = epoch;
        f.streamId = streamId;
        f.viewId = 0;
        f.deviceId = Id(in.device);
        f.consumerQueueId = Id(in.queue);
        f.backend = L::Backend::DX12; // the consumer is this D3D12 queue, not the game's API
        f.ownership = guard.ownership();
        const bool upscale = in.renderWidth && in.renderHeight &&
                             (in.renderWidth < in.width || in.renderHeight < in.height);
        f.display = { in.width, in.height };
        f.render = upscale ? L::Size { in.renderWidth, in.renderHeight } : f.display;
        f.frameTimeMs = frameMs;
        // Every input was produced earlier in this same command list (the colour copy, the depth copy, F5's motion),
        // ordered by its barriers: no producer on another queue, so no fence value to wait for (0 <= 0).
        const auto resource = [&](ID3D12Resource* r, L::Provenance p)
        {
            L::Resource x {};
            x.id = Id(r);
            x.frameId = f.frameId;
            x.epoch = f.epoch;
            x.streamId = f.streamId;
            x.viewId = f.viewId;
            x.consumerDeviceId = f.deviceId;
            x.size = f.render;
            x.provenance = p;
            x.importOrCopyVerified = true;
            x.state = L::ReadState::DX12ShaderRead;
            x.fenceId = Id(in.fence);
            x.producerFenceValue = 0;
            x.cpuCompletedValue = 0;
            return x;
        };
        f.color = resource(in.colour, L::Provenance::Captured);
        f.depth = resource(in.depth, L::Provenance::Captured);
        f.motion = resource(in.motion, L::Provenance::ImageEstimated);
        f.motionConvention = L::MotionConvention::CurrentToPreviousRenderPixelsTopLeftUnjittered;
        f.fullSceneMotion = false;
        f.cameraCut = in.cut;
        // The same configured camera values XeFG is given on this path; not the game's real projection.
        f.projection.provenance = L::Provenance::Configured;
        f.projection.nearPlane = 0.1;
        f.projection.farPlane = 1000.0;
        f.projection.verticalFovRadians = 1.5707963;
        f.projection.viewSpaceToMeters = 1.0;
        f.projection.depthConvention = in.depthReversed ? L::DepthConvention::Reversed : L::DepthConvention::Conventional;
        f.jitter.mode = L::JitterMode::KnownNone;
        f.jitter.provenance = L::Provenance::Configured;
        f.jitter.frameId = f.frameId;
        f.jitter.epoch = f.epoch;
        f.transfer = L::ColorTransfer::Srgb; // the owner admits SDR sources only
        f.preExposure = 1.0;
        f.hud = L::HudProtection::MixedFinalImage;

        L::Dx12Resources141 r {};
        r.commandList = in.cmd;
        r.queue = in.queue;
        r.color = { in.colour, in.colourState };
        r.depth = { in.depth, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE };
        r.motion = { in.motion, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE };
        r.output = { output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS };

        Barrier(in.cmd, output.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        auto result = runtime->Record(controller, guard, permit, f, r, true, L::SrInputContract::ExperimentalFinalImage);
        if (result.status == L::RecordStatus141::SdkFailure)
        {
            // Possibly partially recorded: the owner must close and discard this command list before recording another frame.
            failedLatched = true;
            pending = true;
            decision.reset();
            discard = true;
            Publish(Phase::Failed);
            log = std::string("FSR-141 dispatch failed: ") + L::RecordDiagnostic141(result.status) + " code " +
                  std::to_string((unsigned) result.sdkCode);
            return false;
        }
        if (result.status != L::RecordStatus141::Recorded || !result.decision)
        {
            Barrier(in.cmd, output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
            PublishedRecord.store(static_cast<unsigned>(result.status));
            if (rejectLogs++ % 600 == 0)
                log = "FSR-141 frame " + std::to_string(f.frameId) + " refused: " + L::RecordDiagnostic141(result.status);
            return Publish(Phase::Rejected);
        }
        pending = true;
        decision = std::move(result.decision);
        // FSR's output (RGBA16F) back into the frame's own format, through a render target, then into `colour`, so
        // NR, the colour guard, the stabilizer and the compose all take FSR's image unchanged in their own format.
        drawWidth = in.width;
        drawHeight = in.height;
        Barrier(in.cmd, output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
        if (in.target)
        {
            // Separate layout (NR ran first, at the game's size): FSR's image goes straight to the output target and
            // the guides to this stage's own full-size textures; the inputs stay as they are.
            Barrier(in.cmd, in.target, in.targetState, D3D12_RESOURCE_STATE_RENDER_TARGET);
            Draw(in.cmd, in.device, in.target);
            Barrier(in.cmd, in.target, D3D12_RESOURCE_STATE_RENDER_TARGET, in.targetState);
            Barrier(in.cmd, output.Get(), D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
            if (!in.keepNativeGuides) Guides(in);
            PublishedRenderWidth.store(f.render.width);
            PublishedRenderHeight.store(f.render.height);
            PublishedDisplayWidth.store(in.width);
            PublishedDisplayHeight.store(in.height);
            Publish(Phase::Active);
            return true;
        }
        Barrier(in.cmd, converted.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_RENDER_TARGET);
        Draw(in.cmd);
        Barrier(in.cmd, converted.Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_SOURCE);
        Barrier(in.cmd, in.colour, in.colourState, D3D12_RESOURCE_STATE_COPY_DEST);
        in.cmd->CopyResource(in.colour, converted.Get());
        Barrier(in.cmd, in.colour, D3D12_RESOURCE_STATE_COPY_DEST, in.colourState);
        Barrier(in.cmd, converted.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        Barrier(in.cmd, output.Get(), D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        if (upscale) Guides(in);
        PublishedRenderWidth.store(f.render.width);
        PublishedRenderHeight.store(f.render.height);
        PublishedDisplayWidth.store(in.width);
        PublishedDisplayHeight.store(in.height);
        Publish(Phase::Active);
        return true;
    }

    void ObserveDisabled() { resetOnNextRecord = true; }

    // After the owner's ExecuteCommandLists (submitted) or after it dropped the list (not submitted). "presented"
    // here is the submission to the queue the swapchain presents from; the Present result itself is not observed.
    void Finish(bool submitted)
    {
        discard = false;
        if (!pending) return;
        pending = false;
        if (runtime) runtime->FinishRecording(submitted, submitted);
        if (decision)
        {
            controller.commit(*decision, submitted, submitted);
            decision.reset();
        }
    }

    static void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                        D3D12_RESOURCE_STATES b)
    {
        D3D12_RESOURCE_BARRIER v {};
        v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        c->ResourceBarrier(1, &v);
    }

    bool Publish(Phase p)
    {
        PublishedPhase.store(static_cast<unsigned>(p));
        PublishedAt.store(GetTickCount64());
        if (p != lastLogged)
        {
            lastLogged = p;
            log = std::string("FSR-141 durum: ") + PhaseText(p);
        }
        return false;
    }

    void Retire()
    {
        if (runtime) retired.push_back(std::move(runtime));
        runtime.reset();
    }
    void TryCloseRetired()
    {
        // Close is nonblocking: it signals once, then succeeds after the GPU passed that signal.
        for (auto it = retired.begin(); it != retired.end();)
            it = (*it)->Close() ? retired.erase(it) : std::next(it);
    }

    bool Open(const Inputs& in, std::uint32_t flags)
    {
        Retire();
        openFailed = false;
        device = in.device;
        queue = in.queue;
        width = in.width;
        height = in.height;
        format = in.format;
        contextFlags = flags;
        if (!session)
        {
            LARGE_INTEGER counter {};
            QueryPerformanceCounter(&counter);
            session = ((std::uint64_t(GetCurrentProcessId()) << 32) ^ std::uint64_t(counter.QuadPart)) | 1u;
            guard.begin_session(session);
            streamId = Id(this) | 1u;
        }
        guard.begin_renderer(++rendererEpoch);
        contractSequence = 0;
        ++epoch;
        L::SdkContextSpec141 spec {};
        spec.device = in.device;
        spec.queue = in.queue;
        spec.maxRender = spec.display = { in.width, in.height };
        spec.flags = flags;
        L::ContextResult141 opened {};
        runtime = L::RuntimeDx12_141::Open(in.device, in.queue, spec, opened);
        if (!runtime)
        {
            openFailed = true;
            openPhase = opened.status == L::ContextStatus141::Unsupported ||
                                (opened.status == L::ContextStatus141::SdkFailure &&
                                 opened.code == FFX_API_RETURN_NO_PROVIDER)
                            ? Phase::RuntimeMissing
                            : Phase::ContextFailed;
            openLog = "FSR-141 context " + std::to_string(in.width) + "x" + std::to_string(in.height) +
                      " not created: status " + std::to_string((unsigned) opened.status) + " code " +
                      std::to_string((unsigned) opened.code);
            return false;
        }
        if (!Resources(in))
        {
            Retire();
            openFailed = true;
            openPhase = Phase::ContextFailed;
            return false;
        }
        openLog = "FSR-141 FSR 4.1.2 context " + std::to_string(in.width) + "x" + std::to_string(in.height) +
                  " flags " + std::to_string(flags) + " ready";
        return true;
    }

    bool Resources(const Inputs& in)
    {
        outputViewsReady = false;
        output.Reset();
        converted.Reset();
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = in.width;
        d.Height = in.height;
        d.DepthOrArraySize = 1;
        d.MipLevels = 1;
        d.SampleDesc.Count = 1;
        d.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
        d.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        if (FAILED(in.device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, D3D12_RESOURCE_STATE_COMMON,
                                                      nullptr, IID_PPV_ARGS(&output))))
            return false;
        d.Format = in.format;
        d.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        if (FAILED(in.device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, D3D12_RESOURCE_STATE_COMMON,
                                                      nullptr, IID_PPV_ARGS(&converted))))
            return false;
        return EnsureOutputViews(in);
    }

    bool EnsureOutputViews(const Inputs& in)
    {
        if (!EnsureDraw(in.device, in.format)) return false;
        // The owner waited for its previous frame before this one records: the descriptors are not in use.
        D3D12_SHADER_RESOURCE_VIEW_DESC srv {};
        srv.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
        srv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        srv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        srv.Texture2D.MipLevels = 1;
        in.device->CreateShaderResourceView(output.Get(), &srv, srvHeap->GetCPUDescriptorHandleForHeapStart());
        in.device->CreateRenderTargetView(converted.Get(), nullptr, rtvHeap->GetCPUDescriptorHandleForHeapStart());
        outputViewsReady = true;
        return true;
    }

    // The two draws: FSR's output 1:1 into the frame's format, and a plain stretch. Independent of the FSR context.
    bool EnsureDraw(ID3D12Device* d, DXGI_FORMAT f)
    {
        if (pipeline && stretchPipeline && srvHeap && rtvHeap && pipelineFormat == f && pipelineDevice == d) return true;
        {
            outputViewsReady = false;
            pipeline.Reset();
            stretchPipeline.Reset();
            root.Reset();
            srvHeap.Reset();
            rtvHeap.Reset();
            D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
            D3D12_ROOT_PARAMETER params[2] {};
            params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            params[0].DescriptorTable = { 1, &range };
            params[0].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
            params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
            params[1].Constants = { 0, 0, 4 };
            params[1].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
            D3D12_STATIC_SAMPLER_DESC sampler {};
            sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
            sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
            sampler.MaxLOD = D3D12_FLOAT32_MAX;
            sampler.ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
            D3D12_ROOT_SIGNATURE_DESC rd {};
            rd.NumParameters = 2;
            rd.pParameters = params;
            rd.NumStaticSamplers = 1;
            rd.pStaticSamplers = &sampler;
            ComPtr<ID3DBlob> blob, errors, vertex, pixel, stretched;
            if (FAILED(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors)) ||
                FAILED(d->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(),
                                                      IID_PPV_ARGS(&root))))
                return false;
            const char* vs = "float4 main(uint id:SV_VertexID):SV_Position {"
                             "float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}";
            const char* ps = "Texture2D<float4> src:register(t0);"
                             "float4 main(float4 p:SV_Position):SV_Target {return src.Load(int3(p.xy,0));}";
            if (FAILED(D3DCompile(vs, std::strlen(vs), "FSR-141 VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vertex,
                                  &errors)) ||
                FAILED(D3DCompile(ps, std::strlen(ps), "FSR-141 PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &pixel,
                                  &errors)))
                return false;
            // Plain bilinear stretch of the whole source ("uzamsal ölçekleme"); inv = 1 / target size.
            const char* ps2 = "Texture2D<float4> src:register(t0);SamplerState smp:register(s0);"
                              "cbuffer C:register(b0){float2 inv;float2 pad;};"
                              "float4 main(float4 p:SV_Position):SV_Target {return src.SampleLevel(smp,p.xy*inv,0);}";
            if (FAILED(D3DCompile(ps2, std::strlen(ps2), "FSR-141 stretch", nullptr, nullptr, "main", "ps_5_0", 0, 0,
                                  &stretched, &errors)))
                return false;
            D3D12_GRAPHICS_PIPELINE_STATE_DESC pso {};
            pso.pRootSignature = root.Get();
            pso.VS = { vertex->GetBufferPointer(), vertex->GetBufferSize() };
            pso.PS = { pixel->GetBufferPointer(), pixel->GetBufferSize() };
            pso.BlendState.RenderTarget[0].RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
            pso.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
            pso.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
            pso.RasterizerState.DepthClipEnable = TRUE;
            pso.SampleMask = UINT_MAX;
            pso.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
            pso.NumRenderTargets = 1;
            pso.RTVFormats[0] = f;
            pso.SampleDesc.Count = 1;
            if (FAILED(d->CreateGraphicsPipelineState(&pso, IID_PPV_ARGS(&pipeline))))
                return false;
            pso.PS = { stretched->GetBufferPointer(), stretched->GetBufferSize() };
            if (FAILED(d->CreateGraphicsPipelineState(&pso, IID_PPV_ARGS(&stretchPipeline))))
                return false;
            D3D12_DESCRIPTOR_HEAP_DESC hd {};
            hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            hd.NumDescriptors = 2; // 0: FSR's output, 1: the separate colour for the stretch
            hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
            if (FAILED(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&srvHeap))))
                return false;
            hd.NumDescriptors = 2; // 0: the converted copy, 1: a separate target
            hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
            hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
            if (FAILED(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&rtvHeap))))
                return false;
            pipelineFormat = f;
            pipelineDevice = d;
        }
        return true;
    }

    // Full-size copies of the motion and depth that sit in the top-left render region.
    bool GuideResources(const Inputs& in)
    {
        if (guidePipeline && guideHeap && guideRoot && motionFull && depthFull &&
            guideDevice == in.device && guideWidth == in.width && guideHeight == in.height)
            return true;
        if (guideFailed && guideDevice == in.device && guideWidth == in.width && guideHeight == in.height)
            return false;
        guideFailed = true; // cleared at the end; a failure is not retried every frame
        guideDevice = in.device;
        guideWidth = in.width;
        guideHeight = in.height;
        guidePipeline.Reset();
        motionFull.Reset();
        depthFull.Reset();
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = in.width;
        d.Height = in.height;
        d.DepthOrArraySize = 1;
        d.MipLevels = 1;
        d.SampleDesc.Count = 1;
        d.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        d.Format = DXGI_FORMAT_R16G16_FLOAT;
        if (FAILED(in.device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, D3D12_RESOURCE_STATE_COMMON,
                                                      nullptr, IID_PPV_ARGS(&motionFull))))
            return false;
        d.Format = DXGI_FORMAT_R32_FLOAT;
        if (FAILED(in.device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, D3D12_RESOURCE_STATE_COMMON,
                                                      nullptr, IID_PPV_ARGS(&depthFull))))
            return false;
        guideRoot.Reset();
        guideHeap.Reset();
        D3D12_DESCRIPTOR_RANGE ranges[2] = { { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 },
                                             { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 2 } };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 12 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        rd.NumStaticSamplers = 1;
        rd.pStaticSamplers = &sampler;
        ComPtr<ID3DBlob> blob, errors, code;
        if (FAILED(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors)) ||
            FAILED(in.device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(),
                                                  IID_PPV_ARGS(&guideRoot))))
            return false;
        // scale = render/display, limit = last render texel centre in uv, gain = display/render, inv = 1/display.
        const char* cs = R"shader(
Texture2D<float2> M:register(t0);Texture2D<float> D:register(t1);
RWTexture2D<float2> OM:register(u0);RWTexture2D<float> OD:register(u1);SamplerState smp:register(s0);
cbuffer C:register(b0){float2 scale;float2 limit;float2 gain;float2 inv;float2 source;float2 pad;};
[numthreads(8,8,1)]void main(uint3 id:SV_DispatchThreadID)
{
    uint ow,oh;OM.GetDimensions(ow,oh);
    if(id.x>=ow || id.y>=oh) return;
    float2 uv=min((id.xy+0.5)*inv*scale,limit);
    float depth=D.Load(int3(int2(uv*source),0));
    // Depth-only surface weighting was rejected by the affine/curved-surface
    // regression scenes. Preserve the original physical-motion interpolation.
    OM[id.xy]=M.SampleLevel(smp,uv,0)*gain;
    OD[id.xy]=depth;
}
)shader";
        if (FAILED(D3DCompile(cs, std::strlen(cs), "FSR-141 guides", nullptr, nullptr, "main", "cs_5_0", 0, 0, &code,
                              &errors)))
        {
            openLog = "FSR-141 guide shader: " +
                      (errors ? std::string(static_cast<const char*>(errors->GetBufferPointer()), errors->GetBufferSize())
                              : std::string("compile failed"));
            return false;
        }
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = guideRoot.Get();
        pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
        if (FAILED(in.device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&guidePipeline))))
            return false;
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 4;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        if (FAILED(in.device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&guideHeap))))
            return false;
        guideFailed = false;
        return true;
    }

    // Separate layout, frame not taken by FSR: `colour` (PIXEL_SHADER_RESOURCE readable) is stretched plainly into the
    // target. Works without an FSR context.
    bool Stretch(const Inputs& in)
    {
        if (!in.target || !in.colour || !EnsureDraw(in.device, in.format)) return false;
        drawWidth = in.width;
        drawHeight = in.height;
        Barrier(in.cmd, in.target, in.targetState, D3D12_RESOURCE_STATE_RENDER_TARGET);
        Draw(in.cmd, in.device, in.target, in.colour);
        Barrier(in.cmd, in.target, D3D12_RESOURCE_STATE_RENDER_TARGET, in.targetState);
        return true;
    }

    // For a frame FSR did not take in the upscaling layout: its guides still go to the full size.
    bool RescaleGuides(const Inputs& in)
    {
        if (!in.renderWidth || !in.renderHeight || !in.motion || !in.depth || !GuideResources(in)) return false;
        Guides(in);
        return true;
    }

    // motion and depth: NON_PIXEL_SHADER_RESOURCE on entry and on return, now full-size.
    void Guides(const Inputs& in)
    {
        const UINT step = in.device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = guideHeap->GetCPUDescriptorHandleForHeapStart();
        // The owner waited for its previous frame before this one records: the descriptors are not in use.
        ID3D12Resource* sources[] = { in.motion, in.depth };
        const DXGI_FORMAT formats[] = { DXGI_FORMAT_R16G16_FLOAT, DXGI_FORMAT_R32_FLOAT };
        for (int i = 0; i < 2; ++i, cpu.ptr += step)
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC srv {};
            srv.Format = formats[i];
            srv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            srv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            srv.Texture2D.MipLevels = 1;
            in.device->CreateShaderResourceView(sources[i], &srv, cpu);
        }
        ID3D12Resource* targets[] = { motionFull.Get(), depthFull.Get() };
        for (int i = 0; i < 2; ++i, cpu.ptr += step)
        {
            D3D12_UNORDERED_ACCESS_VIEW_DESC uav {};
            uav.Format = formats[i];
            uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
            in.device->CreateUnorderedAccessView(targets[i], nullptr, &uav, cpu);
            Barrier(in.cmd, targets[i], D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        }
        const float w = float(in.width), h = float(in.height), rw = float(in.renderWidth), rh = float(in.renderHeight);
        // The source textures: full-size with the frame in their top-left, or (separate layout) the frame's own size.
        const float sw = in.target ? rw : w, sh = in.target ? rh : h;
        const float constants[12] = { rw / sw, rh / sh, (rw - 0.5f) / sw, (rh - 0.5f) / sh, w / rw, h / rh,
                                      1.f / w,  1.f / h, sw, sh, 0.f, 0.f };
        ID3D12DescriptorHeap* heaps[] = { guideHeap.Get() };
        in.cmd->SetDescriptorHeaps(1, heaps);
        in.cmd->SetComputeRootSignature(guideRoot.Get());
        in.cmd->SetPipelineState(guidePipeline.Get());
        in.cmd->SetComputeRootDescriptorTable(0, guideHeap->GetGPUDescriptorHandleForHeapStart());
        in.cmd->SetComputeRoot32BitConstants(1, 12, constants, 0);
        in.cmd->Dispatch((in.width + 7) / 8, (in.height + 7) / 8, 1);
        for (int i = 0; i < 2 && in.target; ++i)
            Barrier(in.cmd, targets[i], D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
        for (int i = 0; i < 2 && !in.target; ++i)
        {
            Barrier(in.cmd, targets[i], D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
            Barrier(in.cmd, sources[i], D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COPY_DEST);
            in.cmd->CopyResource(sources[i], targets[i]);
            Barrier(in.cmd, sources[i], D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            Barrier(in.cmd, targets[i], D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
        }
    }

    void Draw(ID3D12GraphicsCommandList* c, ID3D12Device* d = nullptr, ID3D12Resource* target = nullptr,
              ID3D12Resource* stretchFrom = nullptr)
    {
        auto rtv = rtvHeap->GetCPUDescriptorHandleForHeapStart();
        auto srv = srvHeap->GetGPUDescriptorHandleForHeapStart();
        if (target)
        {
            rtv.ptr += d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
            d->CreateRenderTargetView(target, nullptr, rtv);
        }
        if (stretchFrom)
        {
            const UINT step = d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
            auto cpu = srvHeap->GetCPUDescriptorHandleForHeapStart();
            cpu.ptr += step;
            srv.ptr += step;
            d->CreateShaderResourceView(stretchFrom, nullptr, cpu);
        }
        ID3D12DescriptorHeap* heaps[] = { srvHeap.Get() };
        c->SetDescriptorHeaps(1, heaps);
        c->SetGraphicsRootSignature(root.Get());
        c->SetPipelineState(stretchFrom ? stretchPipeline.Get() : pipeline.Get());
        c->SetGraphicsRootDescriptorTable(0, srv);
        const float constants[4] = { 1.f / drawWidth, 1.f / drawHeight, 0.f, 0.f };
        c->SetGraphicsRoot32BitConstants(1, 4, constants, 0);
        D3D12_VIEWPORT vp { 0.f, 0.f, static_cast<float>(drawWidth), static_cast<float>(drawHeight), 0.f, 1.f };
        D3D12_RECT rect { 0, 0, static_cast<LONG>(drawWidth), static_cast<LONG>(drawHeight) };
        c->RSSetViewports(1, &vp);
        c->RSSetScissorRects(1, &rect);
        c->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        c->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        c->DrawInstanced(3, 1, 0, 0);
    }

    std::shared_ptr<L::RuntimeDx12_141> runtime;
    std::vector<std::shared_ptr<L::RuntimeDx12_141>> retired;
    L::Controller controller;
    L::NativeUpscalerGuard guard;
    std::optional<L::Decision> decision;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Resource> output, converted, motionFull, depthFull;
    ComPtr<ID3D12RootSignature> guideRoot;
    ComPtr<ID3D12PipelineState> guidePipeline;
    ComPtr<ID3D12DescriptorHeap> guideHeap;
    ID3D12Device* guideDevice = nullptr;
    UINT guideWidth = 0, guideHeight = 0;
    bool guideFailed = false;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline, stretchPipeline;
    UINT drawWidth = 1, drawHeight = 1;
    ComPtr<ID3D12DescriptorHeap> srvHeap, rtvHeap;
    bool outputViewsReady = false;
    ID3D12Device* pipelineDevice = nullptr;
    DXGI_FORMAT pipelineFormat = DXGI_FORMAT_UNKNOWN, format = DXGI_FORMAT_UNKNOWN;
    UINT width = 0, height = 0;
    std::uint32_t contextFlags = 0;
    std::uint64_t session = 0, rendererEpoch = 0, contractSequence = 0, epoch = 0, frameId = 0, streamId = 0;
    std::uint64_t stream = 0, generation = 0;
    std::uint64_t rejectLogs = 0;
    double lastMs = 0;
    bool resetOnNextRecord = false;
    bool pending = false, failedLatched = false, openFailed = false, discard = false;
    std::string log, openLog;
    Phase openPhase = Phase::ContextFailed, lastLogged = Phase::Off;
};
Stage::Stage() : impl(std::make_unique<Impl>()) {}
Stage::~Stage() = default;
bool Stage::Record(const Inputs& in) { return impl->Record(in); }
void Stage::ObserveDisabled() { impl->ObserveDisabled(); }
void Stage::Finish(bool submitted) { impl->Finish(submitted); }
bool Stage::Pending() const { return impl->pending; }
bool Stage::RescaleGuides(const Inputs& in) { return impl->RescaleGuides(in); }
bool Stage::Stretch(const Inputs& in) { return impl->Stretch(in); }
ID3D12Resource* Stage::FullMotion() const { return impl->motionFull.Get(); }
ID3D12Resource* Stage::FullDepth() const { return impl->depthFull.Get(); }
bool Stage::DiscardList() const { return impl->discard; }
std::string Stage::TakeLog()
{
    std::string out = std::move(impl->openLog);
    impl->openLog.clear();
    if (!impl->log.empty())
    {
        if (!out.empty()) out += " | ";
        out += impl->log;
        impl->log.clear();
    }
    return out;
}
} // namespace AmdPresentExperimental::LegacyFsr
