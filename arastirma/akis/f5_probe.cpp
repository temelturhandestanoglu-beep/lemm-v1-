// GPL-3.0. Isolated WARP diagnostic. Reuse the existing test's resource helpers.
#define main unusedMotionHarness
#include "../../tests/motion/warp.cpp"
#undef main
#include <d3d12sdklayers.h>
#include <cstring>
#include <cmath>

static Gpu* active;
static unsigned step;
static bool trace;
static unsigned issues;

static LONG WINAPI fault(EXCEPTION_POINTERS* info)
{
    const auto& r = *info->ExceptionRecord;
    if (r.ExceptionCode == EXCEPTION_ACCESS_VIOLATION)
    {
        HMODULE module = nullptr;
        char path[MAX_PATH] = "unknown";
        if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                              static_cast<LPCSTR>(r.ExceptionAddress), &module))
            GetModuleFileNameA(module, path, MAX_PATH);
        const char* sep = std::strrchr(path, '\\');
        std::fprintf(stderr, "AV module=%s operation=%llu step=%u\n", sep ? sep + 1 : path,
                     (unsigned long long)r.ExceptionInformation[0], step);
    }
    return EXCEPTION_CONTINUE_SEARCH;
}

static void CALLBACK message(D3D12_MESSAGE_CATEGORY, D3D12_MESSAGE_SEVERITY severity, D3D12_MESSAGE_ID id,
                             LPCSTR description, void*)
{
    if (severity <= D3D12_MESSAGE_SEVERITY_WARNING && issues++ < 20)
        std::fprintf(stderr, "Validation %u %u %.512s\n", (unsigned)severity, (unsigned)id, description);
}

static void flushList(Gpu& g)
{
    Check(g.cmd->Close(), "close");
    ID3D12CommandList* lists[] = {g.cmd.Get()};
    g.queue->ExecuteCommandLists(1, lists);
    g.Wait();
    Check(g.device->GetDeviceRemovedReason(), "removed");
}

// Called only in a temporary trace build, after a dispatch and before the next pass rebinds its state.
void probeBoundary(const char* name, unsigned w, unsigned h)
{
    if (!trace) return;
    auto& g = *active;
    std::fprintf(stderr, "Dispatch frame=%u %s %ux%u\n", step, name, w, h);
    flushList(g);
    Check(g.allocator->Reset(), "allocator");
    Check(g.cmd->Reset(g.allocator.Get(), nullptr), "list");
}

int main(int argc, char** argv)
{
    if (argc != 7) return 2;
    std::setvbuf(stderr, nullptr, _IONBF, 0);
    SetErrorMode(SEM_NOGPFAULTERRORBOX | SEM_FAILCRITICALERRORS);
    AddVectoredExceptionHandler(1, fault);
    const UINT w=std::atoi(argv[2]), h=std::atoi(argv[3]), n=std::atoi(argv[4]), flags=std::atoi(argv[5]);
    const std::string mode=argv[6];
    trace=mode=="trace";
    ComPtr<ID3D12Debug> debug;
    if (mode=="debug")
    {
        if (FAILED(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)))) return 50;
        debug->EnableDebugLayer();
    }
    Gpu g;
    active=&g;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> warp;
    Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "factory");
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "adapter");
    Check(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_12_0, IID_PPV_ARGS(&g.device)), "device");
    ComPtr<ID3D12InfoQueue1> info;
    DWORD cookie=0;
    if (debug && SUCCEEDED(g.device.As(&info)))
        Check(info->RegisterMessageCallback(message,D3D12_MESSAGE_CALLBACK_FLAG_NONE,nullptr,&cookie), "callback");
    D3D12_COMMAND_QUEUE_DESC q {};
    Check(g.device->CreateCommandQueue(&q,IID_PPV_ARGS(&g.queue)), "queue");
    Check(g.device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&g.allocator)), "allocator");
    Check(g.device->CreateCommandList(0,q.Type,g.allocator.Get(),nullptr,IID_PPV_ARGS(&g.cmd)), "list");
    Check(g.cmd->Close(), "init");
    Check(g.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&g.fence)), "fence");
    auto frame=g.Texture(w,h,DXGI_FORMAT_R8G8B8A8_UNORM);
    auto motion=g.Texture(w,h,DXGI_FORMAT_R16G16_FLOAT);
    auto desc=frame->GetDesc(), md=motion->GetDesc();
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT in {}, out {};
    UINT64 inBytes=0, outBytes=0;
    g.device->GetCopyableFootprints(&desc,0,1,0,&in,nullptr,nullptr,&inBytes);
    g.device->GetCopyableFootprints(&md,0,1,0,&out,nullptr,nullptr,&outBytes);
    auto upload=g.Buffer(inBytes,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
    auto read=g.Buffer(outBytes,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
    AmdPresentExperimental::F5Flow engine;
    if (!engine.Init(g.device.Get())) return 3;
    AmdPresentExperimental::F5Flow::Settings tuning {bool(flags&1),bool(flags&2),bool(flags&4),bool(flags&8)};
    std::ifstream src(argv[1],std::ios::binary);
    std::ofstream dst(std::string(argv[1])+".out",std::ios::binary);
    std::vector<unsigned char> rgba(size_t(w)*h*4);
    constexpr auto sr=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    for (step=0; step<n; ++step)
    {
        if (!src.read(reinterpret_cast<char*>(rgba.data()),rgba.size())) return 4;
        unsigned char* map=nullptr;
        Check(upload->Map(0,nullptr,reinterpret_cast<void**>(&map)), "map");
        for (UINT y=0; y<h; ++y)
            std::memcpy(map+y*size_t(in.Footprint.RowPitch),rgba.data()+size_t(y)*w*4,w*4);
        upload->Unmap(0,nullptr);
        Check(g.allocator->Reset(), "reset");
        Check(g.cmd->Reset(g.allocator.Get(),nullptr), "reset list");
        if (step) Barrier(g.cmd.Get(),frame.Get(),sr,D3D12_RESOURCE_STATE_COPY_DEST);
        else Barrier(g.cmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_COPY_DEST,sr);
        D3D12_TEXTURE_COPY_LOCATION a {}, b {};
        a.pResource=frame.Get();
        b.pResource=upload.Get();
        b.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        b.PlacedFootprint=in;
        g.cmd->CopyTextureRegion(&a,0,0,0,&b,nullptr);
        Barrier(g.cmd.Get(),frame.Get(),D3D12_RESOURCE_STATE_COPY_DEST,sr);
        bool cut=engine.ReadSceneCut();
        bool valid=engine.Record(g.cmd.Get(),frame.Get(),desc.Format,nullptr,false,motion.Get(),w,h,tuning);
        if (engine.Failed() || (step && !valid)) return 5;
        if (valid)
        {
            Barrier(g.cmd.Get(),motion.Get(),sr,D3D12_RESOURCE_STATE_COPY_SOURCE);
            a.pResource=motion.Get();
            b.pResource=read.Get();
            b.PlacedFootprint=out;
            g.cmd->CopyTextureRegion(&b,0,0,0,&a,nullptr);
            Barrier(g.cmd.Get(),motion.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,sr);
        }
        std::fprintf(stderr,"Submit %u valid=%d cut=%d\n",step,valid,cut);
        flushList(g);
        std::fprintf(stderr,"Completed %u\n",step);
        if (valid)
        {
            Check(read->Map(0,nullptr,reinterpret_cast<void**>(&map)),"read");
            for (UINT y=0; y<h; ++y)
                dst.write(reinterpret_cast<char*>(map+size_t(y)*out.Footprint.RowPitch),w*4);
            D3D12_RANGE empty {};
            read->Unmap(0,&empty);
            if (!dst) return 6;
        }
    }
    if (cookie && info) info->UnregisterMessageCallback(cookie);
    std::fprintf(stderr,"Validation messages=%u\n",issues);
    return 0;
}
