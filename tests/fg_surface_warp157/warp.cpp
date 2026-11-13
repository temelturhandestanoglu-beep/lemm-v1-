#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")
using Microsoft::WRL::ComPtr;

static std::string Json(const std::string& s) {
    std::ostringstream o; o << '"';
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') o << '\\' << c;
        else if (c == '\n') o << "\\n";
        else if (c == '\r') o << "\\r";
        else if (c == '\t') o << "\\t";
        else if (c < 32) o << "\\u" << std::hex << std::setw(4) << std::setfill('0') << unsigned(c) << std::dec;
        else o << c;
    }
    return o.str() + '"';
}
static std::string Read(const char* p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) throw std::runtime_error(std::string("Cannot read ") + p);
    return {std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
}
static void Check(HRESULT hr, const char* what) {
    if (FAILED(hr)) { std::ostringstream o; o << what << ": 0x" << std::hex << unsigned(hr); throw std::runtime_error(o.str()); }
}
// The fixtures only upload exact representable finite half values. Generic decode
// is needed because the hardware sampler's bilinear result is stored as RG16F.
static uint16_t Half(float f) {
    uint32_t u; std::memcpy(&u, &f, 4);
    const uint32_t sign = (u >> 16) & 0x8000;
    int e = int((u >> 23) & 255) - 127 + 15;
    uint32_t m = u & 0x7fffff;
    if (e <= 0) return uint16_t(sign); // No subnormal fixture inputs.
    if (e >= 31) return uint16_t(sign | 0x7c00);
    m += 0x1000;
    if (m & 0x800000) { m = 0; ++e; }
    return uint16_t(sign | (uint32_t(e) << 10) | (m >> 13));
}
static float Float(uint16_t h) {
    const float s = (h & 0x8000) ? -1.f : 1.f;
    const unsigned e = (h >> 10) & 31, m = h & 1023;
    if (e == 31) return m ? std::numeric_limits<float>::quiet_NaN() : s * std::numeric_limits<float>::infinity();
    return e ? s * std::ldexp(1.f + float(m) / 1024.f, int(e) - 15) : s * std::ldexp(float(m), -24);
}
struct Case {
    const char* name; UINT rw, rh, w, h; bool target, realDepth, reversed, flat, nan; int pattern = 0;
};
struct Result {
    std::string name; bool pass = false; unsigned checked = 0, failures = 0;
    float worst = 0; std::string first;
};
struct Output { std::vector<std::array<float, 2>> motion; std::vector<float> depth; };

struct Warp {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12InfoQueue> info;
    ComPtr<ID3D12RootSignature> root;
    HANDLE event = nullptr;
    UINT64 serial = 0;
    bool debug = false, software = false; unsigned shadersCompiled = 0, dispatchesCompleted = 0;
    std::string description, compileMessages;
    ~Warp() { if (event) CloseHandle(event); }
    void Init() {
        ComPtr<ID3D12Debug> layer;
        if (SUCCEEDED(D3D12GetDebugInterface(IID_PPV_ARGS(&layer)))) { layer->EnableDebugLayer(); debug = true; }
        Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "CreateDXGIFactory1");
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        DXGI_ADAPTER_DESC1 ad{}; Check(adapter->GetDesc1(&ad), "GetDesc1");
        software = (ad.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0;
        for (wchar_t c : ad.Description) { if (!c) break; description += c < 128 ? char(c) : '?'; }
        if (!software) throw std::runtime_error("EnumWarpAdapter did not return a software adapter");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice(WARP)");
        if (debug) device.As(&info);
        D3D12_COMMAND_QUEUE_DESC q{}; q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "CreateCommandQueue");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "CreateFence");
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (!event) throw std::runtime_error("CreateEventW");
        // Exactly the production GuideResources root-signature layout.
        D3D12_DESCRIPTOR_RANGE ranges[2] = {{D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0}, {D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 2}};
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = {2, ranges};
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = {0, 0, 12};
        D3D12_STATIC_SAMPLER_DESC sampler{};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        D3D12_ROOT_SIGNATURE_DESC rd{}; rd.NumParameters = 2; rd.pParameters = params; rd.NumStaticSamplers = 1; rd.pStaticSamplers = &sampler;
        ComPtr<ID3DBlob> blob, errors;
        const HRESULT hr = D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors);
        if (FAILED(hr) && errors) throw std::runtime_error(std::string("Root signature: ") + static_cast<const char*>(errors->GetBufferPointer()));
        Check(hr, "D3D12SerializeRootSignature");
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root)), "CreateRootSignature");
    }
    ComPtr<ID3D12PipelineState> Compile(const std::string& shader, const char* label) {
        ComPtr<ID3DBlob> code, errors;
        // Exact production shader-model and flags; not DXC and not a model.
        const HRESULT hr = D3DCompile(shader.data(), shader.size(), label, nullptr, nullptr, "main", "cs_5_0", 0, 0, &code, &errors);
        if (errors) compileMessages += std::string(label) + ": " + std::string(static_cast<const char*>(errors->GetBufferPointer()), errors->GetBufferSize());
        Check(hr, "D3DCompile(cs_5_0)");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd{}; pd.pRootSignature = root.Get(); pd.CS = {code->GetBufferPointer(), code->GetBufferSize()};
        ComPtr<ID3D12PipelineState> pso;
        Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pso)), "CreateComputePipelineState");
        ++shadersCompiled; return pso;
    }
    ComPtr<ID3D12Resource> Texture(UINT w, UINT h, DXGI_FORMAT format, bool out) {
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; d.Width = w; d.Height = h; d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Format = format;
        d.Flags = out ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d, out ? D3D12_RESOURCE_STATE_UNORDERED_ACCESS : D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&r)), "Create texture");
        return r;
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, bool upload) {
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = upload ? D3D12_HEAP_TYPE_UPLOAD : D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; d.Width = bytes; d.Height = 1; d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d, upload ? D3D12_RESOURCE_STATE_GENERIC_READ : D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&r)), "Create buffer");
        return r;
    }
    static void Barrier(ID3D12GraphicsCommandList* l, ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b) {
        D3D12_RESOURCE_BARRIER v{}; v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; v.Transition = {r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b}; l->ResourceBarrier(1, &v);
    }
    struct Transfer { ComPtr<ID3D12Resource> resource; D3D12_PLACED_SUBRESOURCE_FOOTPRINT foot{}; UINT64 bytes = 0; };
    Transfer Staging(ID3D12Resource* texture, bool upload) {
        Transfer t; auto d = texture->GetDesc();
        device->GetCopyableFootprints(&d, 0, 1, 0, &t.foot, nullptr, nullptr, &t.bytes);
        t.resource = Buffer(t.bytes, upload); return t;
    }
    void Upload(ID3D12GraphicsCommandList* l, ID3D12Resource* dst, Transfer& t, const void* pixels, UINT width, UINT height) {
        void* p = nullptr; D3D12_RANGE empty{0, 0}; Check(t.resource->Map(0, &empty, &p), "Map upload");
        std::memset(p, 0, size_t(t.bytes));
        for (UINT y = 0; y < height; ++y) std::memcpy(static_cast<char*>(p) + t.foot.Offset + size_t(y) * t.foot.Footprint.RowPitch, static_cast<const char*>(pixels) + size_t(y) * width * 4, size_t(width) * 4);
        t.resource->Unmap(0, nullptr);
        D3D12_TEXTURE_COPY_LOCATION a{}, b{}; a.pResource = t.resource.Get(); a.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; a.PlacedFootprint = t.foot; b.pResource = dst; b.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        l->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
        Barrier(l, dst, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    void CopyBack(ID3D12GraphicsCommandList* l, ID3D12Resource* src, Transfer& t) {
        Barrier(l, src, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION a{}, b{}; a.pResource = src; a.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX; b.pResource = t.resource.Get(); b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; b.PlacedFootprint = t.foot;
        l->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
    }
    Output Run(ID3D12PipelineState* pso, const Case& c, const std::vector<std::array<uint16_t, 2>>& m, const std::vector<float>& d, bool researchCandidate = false) {
        const UINT sw = c.target ? c.rw : c.w, sh = c.target ? c.rh : c.h;
        auto motion = Texture(sw, sh, DXGI_FORMAT_R16G16_FLOAT, false), depth = Texture(sw, sh, DXGI_FORMAT_R32_FLOAT, false);
        auto om = Texture(c.w, c.h, DXGI_FORMAT_R16G16_FLOAT, true), od = Texture(c.w, c.h, DXGI_FORMAT_R32_FLOAT, true);
        auto mu = Staging(motion.Get(), true), du = Staging(depth.Get(), true), mr = Staging(om.Get(), false), dr = Staging(od.Get(), false);
        ComPtr<ID3D12CommandAllocator> allocator; ComPtr<ID3D12GraphicsCommandList> list;
        Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "CreateCommandAllocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&list)), "CreateCommandList");
        Upload(list.Get(), motion.Get(), mu, m.data(), sw, sh); Upload(list.Get(), depth.Get(), du, d.data(), sw, sh);
        D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors = 4; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        ComPtr<ID3D12DescriptorHeap> heap; Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "CreateDescriptorHeap");
        const UINT step = device->GetDescriptorHandleIncrementSize(hd.Type); auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        ID3D12Resource* src[] = {motion.Get(), depth.Get()}; ID3D12Resource* dst[] = {om.Get(), od.Get()}; DXGI_FORMAT fmt[] = {DXGI_FORMAT_R16G16_FLOAT, DXGI_FORMAT_R32_FLOAT};
        for (int i = 0; i < 2; ++i, cpu.ptr += step) { D3D12_SHADER_RESOURCE_VIEW_DESC s{}; s.Format = fmt[i]; s.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D; s.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; s.Texture2D.MipLevels = 1; device->CreateShaderResourceView(src[i], &s, cpu); }
        for (int i = 0; i < 2; ++i, cpu.ptr += step) { D3D12_UNORDERED_ACCESS_VIEW_DESC u{}; u.Format = fmt[i]; u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D; device->CreateUnorderedAccessView(dst[i], nullptr, &u, cpu); }
        const float rw = float(c.rw), rh = float(c.rh), w = float(c.w), h = float(c.h);
        const bool surface = researchCandidate && c.target && c.realDepth && (c.rw != c.w || c.rh != c.h);
        const float constants[12] = {rw / sw, rh / sh, (rw - .5f) / sw, (rh - .5f) / sh, w / rw, h / rh, 1.f / w, 1.f / h, float(sw), float(sh), surface ? 1.f : 0.f, researchCandidate && c.reversed ? 1.f : 0.f};
        ID3D12DescriptorHeap* heaps[] = {heap.Get()}; list->SetDescriptorHeaps(1, heaps); list->SetComputeRootSignature(root.Get()); list->SetPipelineState(pso);
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart()); list->SetComputeRoot32BitConstants(1, 12, constants, 0); list->Dispatch((c.w + 7) / 8, (c.h + 7) / 8, 1);
        CopyBack(list.Get(), om.Get(), mr); CopyBack(list.Get(), od.Get(), dr); Check(list->Close(), "Close command list");
        ID3D12CommandList* lists[] = {list.Get()}; queue->ExecuteCommandLists(1, lists); Check(queue->Signal(fence.Get(), ++serial), "Queue signal");
        if (fence->GetCompletedValue() < serial) { Check(fence->SetEventOnCompletion(serial, event), "SetEventOnCompletion"); if (WaitForSingleObject(event, 60000) != WAIT_OBJECT_0) throw std::runtime_error("WARP fence timeout (60s)"); }
        Check(device->GetDeviceRemovedReason(), "Device removed reason");
        Output out; out.motion.resize(size_t(c.w) * c.h); out.depth.resize(out.motion.size());
        void* p = nullptr; D3D12_RANGE read{0, SIZE_T(mr.bytes)}; Check(mr.resource->Map(0, &read, &p), "Map motion readback");
        for (UINT y = 0; y < c.h; ++y) for (UINT x = 0; x < c.w; ++x) { uint16_t v[2]; std::memcpy(v, static_cast<char*>(p) + mr.foot.Offset + size_t(y) * mr.foot.Footprint.RowPitch + x * 4, 4); out.motion[size_t(y) * c.w + x] = {Float(v[0]), Float(v[1])}; }
        D3D12_RANGE empty{0, 0}; mr.resource->Unmap(0, &empty); read.End = SIZE_T(dr.bytes); Check(dr.resource->Map(0, &read, &p), "Map depth readback");
        for (UINT y = 0; y < c.h; ++y) std::memcpy(out.depth.data() + size_t(y) * c.w, static_cast<char*>(p) + dr.foot.Offset + size_t(y) * dr.foot.Footprint.RowPitch, size_t(c.w) * 4);
        dr.resource->Unmap(0, &empty); ++dispatchesCompleted; return out;
    }
    std::vector<std::string> Errors() {
        std::vector<std::string> out; if (!info) return out;
        for (UINT64 i = 0; i < info->GetNumStoredMessagesAllowedByRetrievalFilter(); ++i) {
            SIZE_T size = 0; if (FAILED(info->GetMessage(i, nullptr, &size))) continue;
            std::vector<char> bytes(size); auto* m = reinterpret_cast<D3D12_MESSAGE*>(bytes.data());
            if (SUCCEEDED(info->GetMessage(i, m, &size)) && (m->Severity == D3D12_MESSAGE_SEVERITY_ERROR || m->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION)) out.emplace_back(m->pDescription, m->DescriptionByteLength);
        }
        return out;
    }
};

static void Inputs(const Case& c, std::vector<std::array<uint16_t, 2>>& m, std::vector<float>& d) {
    const UINT sw = c.target ? c.rw : c.w, sh = c.target ? c.rh : c.h;
    m.resize(size_t(sw) * sh); d.resize(m.size());
    for (UINT y = 0; y < sh; ++y) for (UINT x = 0; x < sw; ++x) {
        const bool left = x < (c.rw + 1) / 2, padding = x >= c.rw || y >= c.rh;
        const float v = padding ? 64.f : c.pattern ? 80.f - 5.f * x : left ? 8.f : -8.f;
        m[size_t(y) * sw + x] = {Half(v), Half(-v)};
        d[size_t(y) * sw + x] = c.flat ? .5f : (left == c.reversed ? .8f : .2f);
        if (c.pattern == 1) { const float z = .8f - .05f * x; d[size_t(y) * sw + x] = c.reversed ? z : 1.f-z; }
        if (c.pattern == 2) d[size_t(y) * sw + x] = x < 2 ? .4f : .6f;
        if (padding) d[size_t(y) * sw + x] = .05f;
    }
    if (c.nan) d[0] = std::numeric_limits<float>::quiet_NaN();
}
// The oracle is the separable bilinear sampler definition. In particular, depth
// values do not justify changing motion on sloped/curved single surfaces. The
// research-only candidate is measured against this same preservation contract.
static Result Verify(const Case& c, const Output& out, const std::vector<std::array<uint16_t, 2>>& m, const std::vector<float>& d) {
    Result r; r.name = c.name; const UINT sw = c.target ? c.rw : c.w, sh = c.target ? c.rh : c.h;
    for (UINT y = 0; y < c.h; ++y) for (UINT x = 0; x < c.w; ++x) {
        const double sx = std::min((double(x) + .5) * c.rw / c.w, double(c.rw) - .5), sy = std::min((double(y) + .5) * c.rh / c.h, double(c.rh) - .5);
        const int ax = std::clamp(int(sx), 0, int(sw) - 1), ay = std::clamp(int(sy), 0, int(sh) - 1);
        const double px = sx - .5, py = sy - .5; const int bx = int(std::floor(px)), by = int(std::floor(py));
        const double fx = px - bx, fy = py - by;
        std::array<double, 2> expected{};
        std::array<float, 2> lo{INFINITY, INFINITY}, hi{-INFINITY, -INFINITY};
        for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
            const size_t at = size_t(std::clamp(by + j, 0, int(sh) - 1)) * sw + std::clamp(bx + i, 0, int(sw) - 1);
            for (int k = 0; k < 2; ++k) { lo[k] = std::min(lo[k], Float(m[at][k])); hi[k] = std::max(hi[k], Float(m[at][k])); }
            const double w = (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
            expected[0] += Float(m[at][0]) * w; expected[1] += Float(m[at][1]) * w;
        }
        // Depth does not alter the production sampler contract.
        expected[0] *= double(c.w) / c.rw; expected[1] *= double(c.h) / c.rh;
        for (int k = 0; k < 2; ++k) {
            ++r.checked; const float got = out.motion[size_t(y) * c.w + x][k]; const float error = std::abs(got - float(expected[k]));
            // Linear texture filtering guarantees finite subtexel precision, not
            // ideal rational weights. Account for one 8-bit weight step plus RG16F.
            const float gain = k == 0 ? float(c.w) / c.rw : float(c.h) / c.rh;
            const float tolerance = std::max(.025f, std::abs(float(expected[k])) * .002f) + (hi[k] - lo[k]) * gain / 256.f;
            if (!std::isfinite(got) || error > tolerance) { ++r.failures; if (r.first.empty()) { std::ostringstream o; o << "motion(" << x << ',' << y << "," << k << ") expected=" << expected[k] << " actual=" << got; r.first = o.str(); } }
            if (std::isfinite(error)) r.worst = std::max(r.worst, error);
        }
        ++r.checked; const float expectedDepth = d[size_t(ay) * sw + ax], gotDepth = out.depth[size_t(y) * c.w + x];
        if (!(std::isnan(expectedDepth) ? std::isnan(gotDepth) : gotDepth == expectedDepth)) { ++r.failures; if (r.first.empty()) r.first = "Nearest depth value differs"; }
    }
    r.pass = r.failures == 0; return r;
}

int main(int argc, char** argv) {
    const char* output = argc >= 4 ? argv[3] : "warp-results.json";
    Warp gpu; std::vector<Result> results, baselineResults; Result negative; bool negativeRan = false; std::string fatal;
    try {
        if (argc != 4 && argc != 5) throw std::runtime_error("Usage: warp.exe production.hlsl baseline.hlsl output.json [research-candidate.hlsl]");
        gpu.Init(); const auto production = gpu.Compile(Read(argv[1]), "exact-production-extract");
        const auto baseline = gpu.Compile(Read(argv[2]), "baseline-from-git");
        ComPtr<ID3D12PipelineState> candidate;
        if (argc == 5) candidate = gpu.Compile(Read(argv[4]), "deferred-research-candidate-only");
        const Case cases[] = {
            {"reversed-foreground-2-to-4", 2,2,4,4,true,true,true,false,false},
            {"forward-foreground-2-to-4", 2,2,4,4,true,true,false,false,false},
            {"same-depth-original-bilinear", 2,2,4,4,true,true,true,true,false},
            {"real-depth-disabled-original-bilinear", 2,2,4,4,true,false,true,false,false},
            {"in-place-original-bilinear-padding", 2,2,4,4,false,true,true,false,false},
            {"native-1x-original-samples", 3,3,3,3,true,true,true,false,false},
            {"odd-extents-3x3-to-7x5", 3,3,7,5,true,true,true,false,false},
            {"nan-depth-bilinear-fallback", 2,2,4,4,true,true,true,false,true},
            {"sloped-affine-reversed-preserves-bilinear", 2,2,4,4,true,true,true,false,false,1},
            {"sloped-affine-forward-preserves-bilinear", 2,2,4,4,true,true,false,false,false,1},
            {"curved-single-surface-preserves-bilinear", 3,3,6,6,true,true,true,false,false,2},
        };
        for (const auto& c : cases) {
            std::vector<std::array<uint16_t, 2>> m; std::vector<float> d; Inputs(c, m, d);
            results.push_back(Verify(c, gpu.Run(production.Get(), c, m, d), m, d));
            baselineResults.push_back(Verify(c, gpu.Run(baseline.Get(), c, m, d), m, d));
            if (candidate && c.pattern == 1 && c.reversed) {
                negative = Verify(c, gpu.Run(candidate.Get(), c, m, d, true), m, d);
                negative.name = "deferred-candidate-must-fail-affine-preservation"; negativeRan = true;
            }
        }
    } catch (const std::exception& e) { fatal = e.what(); }
    const auto errors = gpu.Errors();
    const bool ok = fatal.empty() && results.size() == 11 && std::all_of(results.begin(), results.end(), [](const Result& r) {return r.pass;}) && baselineResults.size() == results.size() && std::all_of(baselineResults.begin(), baselineResults.end(), [](const Result& r) {return r.pass;}) && (!negativeRan || !negative.pass) && errors.empty();
    std::ofstream out(output, std::ios::binary);
    if (!out) { std::cerr << "Cannot write result JSON\n"; return 2; }
    out << "{\n\"schema\":\"fg-surface-warp157-v1\",\n\"pass\":" << (ok ? "true" : "false")
        << ",\n\"adapter\":{\"description\":" << Json(gpu.description) << ",\"software\":" << (gpu.software ? "true" : "false") << "},"
        << "\n\"runtime_shader_compile\":" << (gpu.shadersCompiled ? "true" : "false") << ",\n\"shaders_compiled\":" << gpu.shadersCompiled << ",\n\"warp_dispatches_completed\":" << gpu.dispatchesCompleted << ",\n\"compiler\":\"D3DCompile\",\n\"profile\":\"cs_5_0\",\n\"compiler_flags\":0,\n\"physical_gpu_tested\":false,\n\"anr_tested\":false,\n\"xefg_tested\":false,"
        << "\n\"debug_layer_available\":" << (gpu.debug ? "true" : "false") << ",\n\"debug_info_queue_available\":" << (gpu.info ? "true" : "false") << ",\n\"fatal\":" << Json(fatal) << ",\n\"compiler_messages\":" << Json(gpu.compileMessages) << ",\n\"cases\":[";
    for (size_t i = 0; i < results.size(); ++i) { const auto& r = results[i]; if (i) out << ','; out << "\n{\"name\":" << Json(r.name) << ",\"pass\":" << (r.pass ? "true" : "false") << ",\"checked\":" << r.checked << ",\"failures\":" << r.failures << ",\"max_abs_motion_error\":" << r.worst << ",\"first_failure\":" << Json(r.first) << '}'; }
    out << "\n],\n\"candidate_research_control\":{\"executed\":" << (negativeRan ? "true" : "false") << ",\"rejected_as_expected\":" << (negativeRan && !negative.pass ? "true" : "false") << ",\"mismatches\":" << negative.failures << ",\"first_difference\":" << Json(negative.first) << "},\n\"baseline_control\":{\"executed_cases\":" << baselineResults.size() << ",\"all_pass\":" << (baselineResults.size() == 11 && std::all_of(baselineResults.begin(), baselineResults.end(), [](const Result& r){return r.pass;}) ? "true" : "false") << "},\n\"debug_errors\":[";
    for (size_t i = 0; i < errors.size(); ++i) { if (i) out << ','; out << Json(errors[i]); }
    out << "]\n}\n"; out.close();
    std::cout << (ok ? "PASS" : "FAIL") << " software D3D12 WARP: " << results.size() << " cases; baseline cases " << baselineResults.size() << "; optional deferred candidate " << (negativeRan ? (!negative.pass ? "rejected" : "UNEXPECTED PASS") : "not supplied") << "; debug errors " << errors.size() << '\n';
    if (!fatal.empty()) std::cerr << fatal << '\n';
    return ok ? 0 : 1;
}
