// Offline QPC ETL reader. Only the standalone --self-test creates a WARP device.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <cstdio>
#include <cwchar>
#include <cerrno>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <format>
#include <string>
#define LOG_INFO(msg, ...) std::puts(std::format(msg, __VA_ARGS__).c_str())
#include "../OptiScaler/dlssnr/Creation217.h"
#undef LOG_INFO

#pragma comment(lib, "advapi32.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "d3dcompiler.lib")

namespace
{
// Microsoft DirectX-Headers/include/directx/D3D12Events.h. 0x3f/0x40 (create/destroy) describe
// graphics PSO *lifetime*. They cannot serve as an API begin/end pair.
constexpr GUID D3D12Provider = { 0x5d8087dd, 0x3a9b, 0x4f56, { 0x90, 0xdf, 0x49, 0x19, 0x6c, 0xdc, 0x4f, 0x11 } };
bool Supported(const EVENT_DESCRIPTOR& e)
{
    if (e.Id == 72)
        return e.Task == 32 && e.Opcode == 1 && e.Version == 0;
    if (e.Id == 91)
        return e.Task == 38 && e.Opcode == 1 && e.Version <= 1;
    if (e.Id < 155 || e.Id > 160)
        return false;
    const unsigned n = e.Id - 155;
    return e.Version == 0 && e.Task == 66 + n / 2 && e.Opcode == 1 + n % 2;
}

struct Decoder
{
    ULONG pid;
    unsigned long long count = 0;
    bool test = false;
};

void WINAPI Decode(EVENT_RECORD* record)
{
    auto& ctx = *static_cast<Decoder*>(record->UserContext);
    const auto& h = record->EventHeader;
    if (h.ProcessId != ctx.pid || !IsEqualGUID(h.ProviderId, D3D12Provider) || !Supported(h.EventDescriptor) ||
        h.ThreadId == 0 || h.TimeStamp.QuadPart <= 0)
        return;
    ++ctx.count;
    if (ctx.test)
        return;
    // ActivityId matches only within this local trace and is not part of the JSON report.
    const auto& a = h.ActivityId;
    std::printf("%u %lu %lld %08lx%04x%04x", unsigned(h.EventDescriptor.Id), h.ThreadId, h.TimeStamp.QuadPart, a.Data1,
                unsigned(a.Data2), unsigned(a.Data3));
    for (const auto b : a.Data4)
        std::printf("%02x", unsigned(b));
    std::putchar('\n');
}

// Standalone counter check. No game process, trace session, swap chain or frame producer involved.
int TestDevice()
{
    using Microsoft::WRL::ComPtr;
    using namespace DlssNr::Creation217;
    if (Begin() != 0)
        return 7;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    ComPtr<ID3D12Device> d;
    if (FAILED(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory))) ||
        FAILED(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp))) ||
        FAILED(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&d))))
        return 8;

    D3D12_RESOURCE_DESC desc {};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width = 4096;
    desc.Height = 1;
    desc.DepthOrArraySize = 1;
    desc.MipLevels = 1;
    desc.SampleDesc.Count = 1;
    desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_DESC heapDesc {};
    heapDesc.SizeInBytes = D3D12_DEFAULT_RESOURCE_PLACEMENT_ALIGNMENT;
    heapDesc.Properties.Type = D3D12_HEAP_TYPE_DEFAULT;
    heapDesc.Properties.CreationNodeMask = heapDesc.Properties.VisibleNodeMask = 1;
    heapDesc.Flags = D3D12_HEAP_FLAG_ALLOW_ONLY_BUFFERS;
    ComPtr<ID3D12Heap> heap;
    if (FAILED(d->CreateHeap(&heapDesc, IID_PPV_ARGS(&heap))))
        return 9;

    ComPtr<ID3DBlob> cs, signature, error;
    ComPtr<ID3D12RootSignature> root;
    constexpr char source[] = "RWByteAddressBuffer b : register(u0); [numthreads(1,1,1)] void main(){ b.Store(0,7); }";
    D3D12_ROOT_PARAMETER param {};
    param.ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
    D3D12_ROOT_SIGNATURE_DESC rs {};
    rs.NumParameters = 1;
    rs.pParameters = &param;
    if (FAILED(D3DCompile(source, sizeof(source) - 1, "test", nullptr, nullptr, "main", "cs_5_0", 0, 0, &cs, &error)) ||
        FAILED(D3D12SerializeRootSignature(&rs, D3D_ROOT_SIGNATURE_VERSION_1, &signature, &error)) ||
        FAILED(
            d->CreateRootSignature(0, signature->GetBufferPointer(), signature->GetBufferSize(), IID_PPV_ARGS(&root))))
        return 10;
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
    pd.pRootSignature = root.Get();
    pd.CS = { cs->GetBufferPointer(), cs->GetBufferSize() };
    LARGE_INTEGER hz {};
    if (!QueryPerformanceFrequency(&hz) || hz.QuadPart <= 0)
        return 11;
    meter.frequency = static_cast<Tick>(hz.QuadPart);
    meter.exe = { reinterpret_cast<std::uintptr_t>(&meter), 1 };
    enabled = true;
    Tick sum = 0;
    constexpr unsigned N = 32;
    for (unsigned i = 0; i < N; ++i)
    {
        ComPtr<ID3D12Resource> committed, placed;
        ComPtr<ID3D12PipelineState> pipeline;
        auto t = Begin();
        HRESULT hr = d->CreateCommittedResource(&heapDesc.Properties, D3D12_HEAP_FLAG_NONE, &desc,
                                                D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&committed));
        End(Api::Committed, &meter, t, FAILED(hr));
        if (FAILED(hr))
            return 12;
        t = Begin();
        hr = d->CreatePlacedResource(heap.Get(), 0, &desc, D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&placed));
        End(Api::Placed, &meter, t, FAILED(hr));
        if (FAILED(hr))
            return 13;
        t = Begin();
        hr = d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline));
        const auto stop = Clock();
        if (FAILED(hr) || !t || stop < t)
            return 14;
        sum += stop - t;
    }
    if (meter.rows[0].calls != N || meter.rows[3].calls != N || meter.drops.load() != 0)
        return 15;
    Poll();
    std::printf("PASS WARP %u committed, %u placed, %u compute PSOs, PSO wall total %.3f ms\n", N, N, N,
                double(sum) * 1000. / double(meter.frequency));
    return 0;
}

int Test()
{
    Decoder decoder { 43, 0, true };
    EVENT_RECORD event {};
    event.UserContext = &decoder;
    auto& h = event.EventHeader;
    h.ProviderId = D3D12Provider;
    h.ProcessId = 43;
    h.ThreadId = 1;
    h.TimeStamp.QuadPart = 10;
    h.EventDescriptor = { 155, 0, 18, 4, 1, 66, 0 };
    Decode(&event);
    h.EventDescriptor = { 156, 0, 18, 4, 2, 66, 0 };
    Decode(&event);
    h.EventDescriptor = { 72, 0, 16, 0, 1, 32, 0 };
    Decode(&event);
    h.EventDescriptor = { 91, 1, 16, 0, 1, 38, 0 };
    Decode(&event);
    if (decoder.count != 4)
        return 1;
    h.EventDescriptor = { 64, 0, 16, 0, 2, 29, 0 }; // lifetime end
    Decode(&event);
    h.EventDescriptor = { 155, 1, 18, 4, 1, 66, 0 }; // unknown schema
    Decode(&event);
    h.EventDescriptor = { 155, 0, 18, 4, 2, 66, 0 }; // wrong opcode
    Decode(&event);
    h.EventDescriptor = { 155, 0, 18, 4, 1, 66, 0 };
    h.ProcessId = 45;
    Decode(&event);
    h.ProcessId = 43;
    h.ProviderId = {};
    Decode(&event);
    if (decoder.count != 4)
        return 1;
    std::puts("PASS D3D12 event selection, CPU call boundaries and lifetime filter");
    return TestDevice();
}
} // namespace

int wmain(int argc, wchar_t** argv)
{
    if (argc == 2 && !std::wcscmp(argv[1], L"--self-test"))
        return Test();
    if (argc != 3)
    {
        std::fputs("TraceCreation217.exe <trace.etl> <game-pid>\n", stderr);
        return 2;
    }
    wchar_t* tail = nullptr;
    errno = 0;
    const auto pid = std::wcstoul(argv[2], &tail, 10);
    if (errno || *tail || !pid || *argv[2] == L'-')
        return 2;
    Decoder decoder { pid };
    EVENT_TRACE_LOGFILEW file {};
    file.LogFileName = argv[1];
    file.ProcessTraceMode = PROCESS_TRACE_MODE_EVENT_RECORD | PROCESS_TRACE_MODE_RAW_TIMESTAMP;
    file.EventRecordCallback = Decode;
    file.Context = &decoder;
    TRACEHANDLE trace = OpenTraceW(&file);
    if (trace == INVALID_PROCESSTRACE_HANDLE)
    {
        std::fprintf(stderr, "OpenTrace error %lu\n", GetLastError());
        return 3;
    }
    const auto& header = file.LogfileHeader;
    if (header.ReservedFlags != 1 || header.PerfFreq.QuadPart <= 0)
    {
        std::fputs("A QPC trace (-ct perf) is required\n", stderr);
        CloseTrace(trace);
        return 4;
    }
    const auto lost = static_cast<unsigned long long>(header.EventsLost) + header.BuffersLost;
    std::printf("D3D12Trace217 pid=%lu qpc_freq=%lld lost=%llu\n", pid, header.PerfFreq.QuadPart, lost);
    const auto status = ProcessTrace(&trace, 1, nullptr, nullptr);
    CloseTrace(trace);
    if (status != ERROR_SUCCESS)
    {
        std::fprintf(stderr, "ProcessTrace error %lu\n", status);
        return 5;
    }
    std::printf("D3D12End217 count=%llu\n", decoder.count);
    return std::fflush(stdout) || std::ferror(stdout) ? 6 : 0;
}
