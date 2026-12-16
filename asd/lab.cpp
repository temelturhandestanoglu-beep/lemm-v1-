// Synthetic-only ASD lab. No hardware adapter is selected, even for replay.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#ifdef LAB_PHASE4
#include <d3d12sdklayers.h>
#endif
#ifdef LAB_PHASE10
#include <d3dshadercacheregistration.h>
#include <dxcore.h>
#pragma comment(lib, "dxcore.lib")
#endif
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <initializer_list>
#include <iterator>
#include <limits>
#include <memory>
#include <span>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Microsoft::WRL::ComPtr;
#include "cases.h"
#include "records.h"
#ifdef LAB_PHASE5
#include "e_reflect.h"
#endif
#ifdef LAB_PHASE3
#include "states.h"
#ifdef LAB_PHASE5
#include "pair_state.h"
#endif
#ifdef LAB_PROBE
inline void kit_submit(ID3D12Device2* device) {
    for (int i = 0; i < 128; ++i) {
        Case item;
        make_state(item, i/16, i%16, device);
        ComPtr<ID3D12PipelineState> pso;
        HRESULT hr = device->CreateGraphicsPipelineState(&item.g, IID_PPV_ARGS(&pso));
        if (FAILED(hr)) {
            std::printf("C DEVICE PSO=%d hr=0x%08lX\n", i, static_cast<unsigned long>(hr));
            throw std::runtime_error("CreateGraphicsPipelineState");
        }
    }
}
#include "device_probe.h"
#endif
#endif
#ifdef LAB_PHASE2
#include "extended.h"
#include "streams.h"
#include "upstream.h"
#endif

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#ifndef LAB_SDK
#define LAB_SDK D3D12_SDK_VERSION
#endif
static_assert(LAB_SDK == D3D12_SDK_VERSION && LAB_SDK >= 620);
static_assert(sizeof(void*) == 8);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = LAB_SDK;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

namespace {
namespace fs = std::filesystem;
using Bytes = std::span<const unsigned char>;

void require_ok(const char* label, HRESULT hr) {
    if (FAILED(hr)) {
        std::printf("%s hr=0x%08lX\n", label, static_cast<unsigned long>(hr));
        throw std::runtime_error(label);
    }
}

ComPtr<ID3D12Device2> warp() {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device2> device;
    require_ok("CreateDXGIFactory2", CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)));
    require_ok("EnumWarpAdapter", factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    DXGI_ADAPTER_DESC1 info{};
    require_ok("GetDesc1", adapter->GetDesc1(&info));
    if (!(info.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)) throw std::runtime_error("expected software WARP");
    std::printf("WARP name=%ls vendor=%04X device=%04X\n", info.Description, info.VendorId, info.DeviceId);
    require_ok("D3D12CreateDevice(WARP)", D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)));
    return device;
}

ComPtr<ID3D12StateObjectDatabase> open_db(const fs::path& file, bool write) {
    if (write && fs::exists(file)) throw std::runtime_error("output database already exists");
    ComPtr<ID3D12StateObjectDatabaseFactory> factory;
    ComPtr<ID3D12StateObjectDatabase> db;
    require_ok("D3D12GetInterface", D3D12GetInterface(CLSID_D3D12StateObjectFactory, IID_PPV_ARGS(&factory)));
    if (!write && !fs::is_regular_file(file)) throw std::runtime_error("missing copy for inspection");
    // SDK 621 returned E_INVALIDARG for READ_ONLY. Inspect only disposable copies.
    const auto flags = D3D12_STATE_OBJECT_DATABASE_FLAG_NONE;
    require_ok("CreateStateObjectDatabaseFromFile", factory->CreateStateObjectDatabaseFromFile(
        fs::absolute(file).c_str(), flags, IID_PPV_ARGS(&db)));
    return db;
}

// Each stream element starts on a pointer boundary. Its payload uses natural alignment.
// All shader and input-layout pointers stay valid through StorePipelineStateDesc.
class Stream {
    std::vector<std::uint64_t> storage;
    template<class T> void add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE type, const T& value) {
        // The stream ABI requires exactly this trailing alignment, including for UINT payloads.
#pragma warning(suppress: 4324)
        struct alignas(void*) Item { D3D12_PIPELINE_STATE_SUBOBJECT_TYPE type; T value; };
        static_assert(sizeof(Item) % 8 == 0);
        const Item item{type, value};
        const auto offset = storage.size();
        storage.resize(offset + sizeof(Item) / 8);
        std::memcpy(storage.data() + offset, &item, sizeof(item));
    }
public:
    explicit Stream(Bytes root) {
        if (!root.empty()) add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SERIALIZED_ROOT_SIGNATURE,
                               D3D12_SERIALIZED_ROOT_SIGNATURE_DESC{root.data(), root.size()});
    }
    void fill(const D3D12_COMPUTE_PIPELINE_STATE_DESC& c) {
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CS, c.CS);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_NODE_MASK, c.NodeMask);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_FLAGS, c.Flags);
    }
    void fill(const D3D12_GRAPHICS_PIPELINE_STATE_DESC& g) {
        D3D12_RT_FORMAT_ARRAY formats{};
        if (g.NumRenderTargets > 8) throw std::runtime_error("invalid RT count");
        formats.NumRenderTargets = g.NumRenderTargets;
        std::copy_n(g.RTVFormats, g.NumRenderTargets, formats.RTFormats);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS, g.VS);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PS, g.PS);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_BLEND, g.BlendState);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SAMPLE_MASK, g.SampleMask);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RASTERIZER, g.RasterizerState);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL, g.DepthStencilState);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_INPUT_LAYOUT, g.InputLayout);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_IB_STRIP_CUT_VALUE, g.IBStripCutValue);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PRIMITIVE_TOPOLOGY, g.PrimitiveTopologyType);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RENDER_TARGET_FORMATS, formats);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL_FORMAT, g.DSVFormat);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SAMPLE_DESC, g.SampleDesc);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_NODE_MASK, g.NodeMask);
        add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_FLAGS, g.Flags);
    }
    HRESULT store(ID3D12StateObjectDatabase* db, const std::string& key) {
        D3D12_PIPELINE_STATE_STREAM_DESC desc{storage.size() * 8, storage.data()};
        return db->StorePipelineStateDesc(key.data(), static_cast<UINT>(key.size()), 1, &desc);
    }
};

void corrupt_dxil(std::vector<unsigned char>& cs) {
    // Break LLVM bitcode magic, leaving the outer DXBC framing and serialized root intact.
    const unsigned char magic[] = {0x42, 0x43, 0xC0, 0xDE};
    auto i = std::search(cs.begin(), cs.end(), std::begin(magic), std::end(magic));
    if (i == cs.end()) throw std::runtime_error("DXIL bitcode signature not found");
    std::printf("corrupt DXIL offset=%zu BC C0 DE -> XC C0 DE (checksum unchanged)\n",
                static_cast<size_t>(i - cs.begin()));
    *i = 0x58;
}

int generate(const std::string& mode, const fs::path& path) {
    const bool capture = mode == "capture" || mode == "capture-gc", sm5 = mode == "sm5", missing = mode == "missing";
    const bool both = capture || mode == "gc";
    int cs = (missing || sm5 || mode == "corrupt") ? 1 : (both || mode == "compute") ? 50 : 0;
    int gs = sm5 ? 1 : (both || mode == "graphics") ? 20 : 0;
    if (cs + gs == 0) throw std::runtime_error("invalid write mode");
    ComPtr<ID3D12Device2> device;
    ComPtr<ID3D12StateObjectDatabase> db;
    if (capture) {
        device = warp();
    } else {
        db = open_db(path, true);
        D3D12_APPLICATION_DESC app{};
        app.pExeFilename = L"lab.exe";
        app.pName = L"LemmylevniASD";
        app.pEngineName = L"Lab";
        app.Version.Version = app.EngineVersion.Version = 0x0001000000000000ULL;
        require_ok("SetApplicationDesc", db->SetApplicationDesc(&app));
    }

    int done = 0;
    for (int n = 0; n < cs + gs; ++n) {
        const bool compute = n < cs;
        const int index = compute ? n : n - cs;
        const std::string key = std::string(compute ? "C" : "G") + std::to_string(index);
        try {
            Case item{};
            make_case(item, compute, missing ? -1 : index, sm5, device.Get());
            if (mode == "corrupt") corrupt_dxil(item.cs);
            HRESULT hr = E_UNEXPECTED;
            auto submit = [&](const auto& desc, Bytes root) {
                if (root.empty() != missing) throw std::runtime_error("unexpected serialized root status");
                Stream stream(root);
                stream.fill(desc);
                hr = stream.store(db.Get(), key);
            };
            if (capture) {
                ComPtr<ID3D12PipelineState> pso;
                auto createC = [&](const auto& desc, Bytes) {
                    hr = device->CreateComputePipelineState(&desc, IID_PPV_ARGS(&pso));
                };
                auto createG = [&](const auto& desc, Bytes) {
                    hr = device->CreateGraphicsPipelineState(&desc, IID_PPV_ARGS(&pso));
                };
                if (mode == "capture-gc") gc_roundtrip(item, device.Get(), createC, createG);
                else if (compute) createC(item.c, item.root);
                else createG(item.g, item.root);
            } else if (mode == "gc") {
                gc_roundtrip(item, nullptr, submit, submit);
            } else if (compute) {
                submit(item.c, missing ? Bytes{} : Bytes{item.root});
            } else {
                submit(item.g, item.root);
            }
            if (SUCCEEDED(hr)) ++done;
            else std::printf("%s key=%s hr=0x%08lX\n", capture ? "WARP.CreatePSO" : "StorePipelineStateDesc",
                             key.c_str(), static_cast<unsigned long>(hr));
        } catch (const std::exception& e) {
            std::printf("case key=%s error=%s\n", key.c_str(), e.what());
        }
    }
    db.Reset();
    if (capture) std::printf("capture requested=%d created=%d rejected=%d\n", cs + gs, done, cs + gs - done);
    else std::printf("write mode=%s requested=%d stored=%d rejected=%d\n", mode.c_str(), cs + gs, done, cs + gs - done);
    return done == cs + gs ? 0 : 1;
}

void __stdcall identity(const D3D12_APPLICATION_DESC* app, void*) {
    auto safe = [](LPCWSTR v) { return v ? v : L"(null)"; };
    std::printf("identity exe=%ls app=%ls version=%016llX engine=%ls engineVersion=%016llX\n",
                safe(app->pExeFilename), safe(app->pName), app->Version.Version,
                safe(app->pEngineName), app->EngineVersion.Version);
}

struct Replay {
    ID3D12StateObjectDatabase1* db;
    ID3D12Device2* device;
    std::vector<std::string> keys;
    UINT read = 0, created = 0;
};

void __stdcall recreate(const D3D12_DATABASE_GROUP_KEY*, const UINT*, UINT,
                         const D3D12_DATABASE_PIPELINE_STATE_KEY*, const D3D12_PIPELINE_STATE_STREAM_DESC* desc,
                         void* context) {
    auto& r = *static_cast<Replay*>(context);
    if (!desc) return;
    ++r.read;
    ComPtr<ID3D12PipelineState> pso;
    // SDK 620+ accepts SERIALIZED_ROOT_SIGNATURE directly at runtime.
    const HRESULT hr = r.device->CreatePipelineState(desc, IID_PPV_ARGS(&pso));
    if (SUCCEEDED(hr)) ++r.created;
    else std::printf("WARP.CreatePipelineState key=%s hr=0x%08lX\n", r.keys.back().c_str(), static_cast<unsigned long>(hr));
}

BOOL __stdcall visit(const D3D12_DATABASE_GROUP_KEY*, const UINT*, UINT,
                     const D3D12_DATABASE_PIPELINE_STATE_KEY* key, void* context) {
    auto& r = *static_cast<Replay*>(context);
    try {
        std::string hex;
        constexpr char digits[] = "0123456789abcdef";
        for (unsigned char b : Bytes{static_cast<const unsigned char*>(key->pKey), key->KeySize}) {
            hex += digits[b >> 4];
            hex += digits[b & 15];
        }
        r.keys.push_back(std::move(hex));
    } catch (...) { return FALSE; }
    const HRESULT hr = r.db->FindPipelineStateDesc1(nullptr, key, D3D12_FIND_PIPELINE_STATE_DESC_FLAG_NO_GROUPS,
                                                   recreate, nullptr, nullptr, context);
    if (FAILED(hr)) std::printf("FindPipelineStateDesc1 key=%s hr=0x%08lX\n", r.keys.back().c_str(), static_cast<unsigned long>(hr));
    return TRUE;
}

int inspect(const fs::path& path) {
    auto base = open_db(path, false);
    ComPtr<ID3D12StateObjectDatabase1> db;
    require_ok("QueryInterface(Database1)", base.As(&db));
    UINT psos = 0, objects = 0;
    require_ok("GetPipelineStateDescCount", db->GetPipelineStateDescCount(&psos));
    require_ok("GetStateObjectDescCount", db->GetStateObjectDescCount(&objects));
    std::printf("database pso=%u so=%u\n", psos, objects);
    const HRESULT hr = db->GetApplicationDesc(identity, nullptr);
    if (FAILED(hr)) std::printf("GetApplicationDesc hr=0x%08lX\n", static_cast<unsigned long>(hr));
    auto device = warp();
    Replay r{db.Get(), device.Get(), {}};
    require_ok("EnumeratePipelineStates", db->EnumeratePipelineStates(visit, &r));
    std::printf("replay seen=%zu read=%u created=%u failed=%u\n", r.keys.size(), r.read, r.created, psos - r.created);
    if (!psos || r.keys.size() != psos) throw std::runtime_error("empty or incomplete enumeration");
    std::sort(r.keys.begin(), r.keys.end());
    auto keyfile = path;
    keyfile += ".keys";
    std::ofstream output(keyfile, std::ios::binary);
    for (const auto& key : r.keys) output << key << '\n';
    output.close();
    if (!output) throw std::runtime_error("key list write failed");
    return r.read == psos && r.created == psos ? 0 : 1;
}
#ifdef LAB_PHASE3
#include "phase3.h"
#ifdef LAB_PHASE10
#include "phase10.h"
#endif
#ifdef LAB_PHASE4
#include "phase4.h"
#ifdef LAB_PHASE5
int write_pair_bank(unsigned bank, const fs::path& path) {
    auto db = open_db(path,true);
    ComPtr<ID3D12StateObjectDatabase1> ext;
    require_ok("Database1", db.As(&ext));
    auto app = c_desc();
    require_ok("SetApplicationDesc1", ext->SetApplicationDesc1(&app,c_id));
    for (unsigned i=0;i<128;++i) {
        Case c;
        make_paired(c,bank*32+i/4,i%4,nullptr);
        Stream stream(c.root);
        stream.fill(c.g);
        require_ok("StorePipelineStateDesc", stream.store(db.Get(),"K"+std::to_string(i)));
    }
    std::printf("K4 STORED arm=%u count=128\n",bank);
    return 0;
}
#include "phase5.h"
#include "u_roots.h"
#include "v_inspect.h"
#include "g_check.h"
#endif
#endif
#endif
#ifdef LAB_PHASE2
#include "phase2.h"
#endif
} // namespace

int main(int argc, char** argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    try {
#ifdef LAB_PHASE10
        if (argc == 3 && !std::strcmp(argv[1], "j")) return j_test(argv[2]);
#endif
#ifdef LAB_PHASE3
#ifdef LAB_PHASE4
#ifdef LAB_PHASE5
        if (argc == 3 && !std::strcmp(argv[1], "pair-in")) return write_pair_bank(0,argv[2]);
        if (argc == 3 && !std::strcmp(argv[1], "pair-out")) return write_pair_bank(1,argv[2]);
        if (argc == 3 && !std::strcmp(argv[1], "trio-reference")) return write_pair_bank(2,argv[2]);
        if (argc == 3 && !std::strcmp(argv[1], "o-ref")) return d_reference(argv[2],false,true,OMode::capture);
        if (argc == 3 && !std::strcmp(argv[1], "o-rt10")) return d_reference(argv[2],false,true,OMode::rt10);
        if (argc == 3 && !std::strcmp(argv[1], "o-scan")) return d_reference(argv[2],false,true,OMode::scan);
        if (argc == 4 && !std::strcmp(argv[1], "i-stress")) return d_import(argv[2],argv[3],BatchKind::matrix);
        if (argc == 4 && !std::strcmp(argv[1], "s-merged")) return d_import(argv[2],argv[3],BatchKind::merged);
        if (argc == 3 && !std::strcmp(argv[1], "v-inspect")) return v_inspect(argv[2]);
        if (argc == 2 && !std::strcmp(argv[1], "dc-recover")) return v_inspect("sample.sodb",true);
        if (argc == 3 && !std::strcmp(argv[1], "u-roots")) return u_roots(argv[2]);
        if (argc == 4 && !std::strcmp(argv[1], "u-import")) return d_import(argv[2],argv[3],BatchKind::linked);
        if (argc == 4 && !std::strcmp(argv[1], "t-expand")) return d_import(argv[2],argv[3],BatchKind::expanded);
        if (argc == 3 && !std::strcmp(argv[1], "t-ref")) return d_reference(argv[2],false,true,OMode::combination);
        if (argc == 3 && !std::strcmp(argv[1], "s-bgra")) return d_reference(argv[2],false,true,OMode::bgra);
        if (argc == 3 && !std::strcmp(argv[1], "s-srgb")) return d_reference(argv[2],false,true,OMode::srgb);
        if (argc == 3 && !std::strcmp(argv[1], "s-back")) return d_reference(argv[2],false,true,OMode::back);
        if (argc == 3 && !std::strcmp(argv[1], "s-reverse")) return d_reference(argv[2],false,true,OMode::reversedDepth);
        if (argc == 3 && !std::strcmp(argv[1], "g-check")) return g_check(argv[2]);
        if (argc == 3 && !std::strcmp(argv[1], "e-infer")) return e_infer(argv[2]);
        if (argc == 3 && !std::strcmp(argv[1], "e-ref")) return d_reference(argv[2],true);
        if (argc == 4 && !std::strcmp(argv[1], "e-cs")) return e_compute(argv[2],argv[3]);
#endif
        if (argc == 3 && !std::strcmp(argv[1], "f-ref")) return d_reference(argv[2],false,true);
        if (argc == 3 && !std::strcmp(argv[1], "d-ref")) return d_reference(argv[2]);
        if (argc == 4 && !std::strcmp(argv[1], "d-import")) return d_import(argv[2],argv[3]);
#endif
        if (argc == 4 && !std::strcmp(argv[1], "states")) return c_write(argv[2], argv[3]);
#ifdef LAB_PROBE
        if (argc == 5 && !std::strcmp(argv[1], "probe") &&
            (!std::strcmp(argv[2], "warp") || !std::strcmp(argv[2], "amd"))) {
            fs::path psdb;
            if (std::strcmp(argv[3], "-")) psdb = fs::absolute(argv[3]);
            return c_probe(argv[2], psdb, std::stoull(argv[4]));
        }
#endif
#endif
#ifdef LAB_PHASE2
        if ((argc == 3 || argc == 4) && !std::strcmp(argv[1], "p2"))
            return phase2(argv[2], argc == 4 ? fs::path(argv[3]) : fs::path{});
#endif
        if (argc == 4 && !std::strcmp(argv[1], "write") && std::strncmp(argv[2], "capture", 7))
            return generate(argv[2], argv[3]);
        if (argc == 2 && !std::strcmp(argv[1], "empty")) { auto device = warp(); return 0; }
        if (argc == 2 && (!std::strcmp(argv[1], "capture") || !std::strcmp(argv[1], "capture-gc")))
            return generate(argv[1], {});
        if (argc == 3 && !std::strcmp(argv[1], "inspect")) return inspect(argv[2]);
        std::puts("lab.exe write compute|graphics|gc|sm5|corrupt|missing file.sodb | empty | capture | capture-gc | inspect file.sodb");
    } catch (const std::exception& e) {
        std::printf("fatal %s\n", e.what());
    }
    return 2;
}
