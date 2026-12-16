// DirectCraft++ v1.1.5 source-profile experiment, no window or game startup.
// dc_fragment.inc is generated in scratch from the pinned MIT source. It
// contains the original compileShader and createPipeline through the last PSO.
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include "../records.h"
#include <d3dcompiler.h>
#include <dxgi1_4.h>
#include <algorithm>
#include <filesystem>
#include <string_view>
#include <utility>

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")

namespace {
using Microsoft::WRL::ComPtr;
using asd_gc::Buffer;
using asd_gc::View;
using asd_gc::Graphics;
using asd_gc::require;
using Batch = std::vector<Buffer>;
using State = ComPtr<ID3D12PipelineState>;
constexpr UINT Calls=8, Unique=7;

void check(HRESULT hr, const char* why) {
    if(FAILED(hr)) {
        std::fprintf(stderr,"DC_NATIVE hr=%08x\n",static_cast<unsigned>(hr));
        throw std::runtime_error(why);
    }
}

void save(const char* name,View bytes) {
    std::ofstream out(name,std::ios::binary|std::ios::trunc);
    require(!bytes.empty() && bytes.size()<=(2u<<20),"bad output size");
    out.write(reinterpret_cast<const char*>(bytes.data()),bytes.size());
    out.close();
    require(out.good(),"output failure");
}
void saveBlob(const char* name,ID3DBlob* blob) {
    save(name,{static_cast<const unsigned char*>(blob->GetBufferPointer()),blob->GetBufferSize()});
}
void saveCapture(const Batch& records) {
    asd_gc::Writer writer;
    writer.put(asd_gc::narrow(records.size()));
    for(const auto& record:records) {
        writer.put(asd_gc::narrow(record.size()));
        writer.append(record);
    }
    save("ref.batch",writer.data);
}
Batch loadBatch(const char* path,UINT count) {
    std::ifstream in(path,std::ios::binary|std::ios::ate);
    const std::streamoff size=in.tellg();
    require(size>0 && size<=(2<<20),"invalid batch size");
    Buffer data(static_cast<size_t>(size));
    in.seekg(0);
    require(bool(in.read(reinterpret_cast<char*>(data.data()),size)),"short batch");
    asd_gc::Cursor cursor{data};
    require(cursor.get<UINT>()==count,"bad count");
    Batch result;
    result.reserve(count);
    for(UINT i=0;i<count;++i) {
        auto row=cursor.take(cursor.get<UINT>());
        require(!row.empty() && row.size()<=(256u<<10),"bad record");
        result.emplace_back(row.begin(),row.end());
    }
    require(cursor.rest.empty(),"batch trailing data");
    return result;
}

enum class Mode { Shaders, Reference, Inventory, Verify };

// The upstream fragment depends on just two device methods. The reference
// always forwards both. The inventory pass records descriptors without a
// device, so no byte from an input file can reach WARP before exact matching.
struct Adapter {
    Mode mode;
    ComPtr<ID3D12Device> device;
    Buffer signature;
    ComPtr<ID3D12RootSignature> shared;
    Batch records;
    std::map<Buffer,State> ready;
    UINT hits=0,created=0;

    void warp() {
        ComPtr<IDXGIFactory4> factory;
        ComPtr<IDXGIAdapter> adapter;
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)),"factory");
        check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)),"WARP");
        check(D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&device)),"device");
    }
    HRESULT CreateRootSignature(UINT node,const void* data,SIZE_T size,REFIID iid,void** out) {
        require(!node && size && data && out,"root arguments");
        if(signature.empty()) {
            auto p=static_cast<const unsigned char*>(data);
            signature.assign(p,p+size);
        }
        require(size==signature.size() && !std::memcmp(data,signature.data(),size),"root changed");
        if(mode==Mode::Reference) return device->CreateRootSignature(node,data,size,iid,out);
        if(mode==Mode::Verify) return shared->QueryInterface(iid,out);
        *out=nullptr;
        return S_OK;
    }
    HRESULT CreateGraphicsPipelineState(const Graphics* desc,REFIID iid,void** out) {
        require(desc && out && !signature.empty(),"state arguments");
        *out=nullptr;
        if(mode==Mode::Shaders) return S_OK;
        asd_gc::Encoder encoder;
        encoder.encode(*desc,signature);
        if(mode==Mode::Verify) {
            require(hits<records.size() && records[hits]==encoder.db.data &&
                    desc->pRootSignature==shared.Get(),"unexpected runtime request");
            auto it=ready.find(encoder.db.data);
            require(it!=ready.end() && it->second.Get(),"unprepared state");
            ++hits;
            return it->second->QueryInterface(iid,out);
        }
        records.emplace_back(std::move(encoder.db.data));
        if(mode==Mode::Inventory) return S_OK;
        ++created;
        return device->CreateGraphicsPipelineState(desc,iid,out);
    }
    void validate() {
        require(records.size()==Calls && records[0]==records[4],"missing repeated outline");
        for(const auto& row:records) ready.try_emplace(row);
        require(ready.size()==Unique,"unexpected descriptor count");
    }
    void prepare() {
        require(records==loadBatch("ref.batch",Calls),"reference mismatch");
        auto inputs=loadBatch("ready.batch",Unique);
        // Compare full permutations, not just cardinalities or shader hashes.
        std::sort(inputs.begin(),inputs.end());
        auto current=ready.begin();
        for(const auto& row:inputs) {
            require(current!=ready.end() && current->first==row,"unknown or repeated descriptor");
            ++current;
        }
        warp();
        check(device->CreateRootSignature(0,signature.data(),signature.size(),IID_PPV_ARGS(&shared)),
              "prepared root");
        for(auto& entry:ready) {
            asd_gc::decode(entry.first,nullptr,
                [](const auto&,View){throw std::runtime_error("unexpected compute");},
                [&](Graphics desc,View bytes) {
                    require(bytes.size()==signature.size() &&
                            !std::memcmp(bytes.data(),signature.data(),bytes.size()),"decoded root");
                    desc.pRootSignature=shared.Get();
                    check(device->CreateGraphicsPipelineState(&desc,IID_PPV_ARGS(&entry.second)),
                          "prepared PSO");
                    ++created;
                },false);
        }
        require(created==Unique,"incomplete preparation");
        mode=Mode::Verify;
    }
};

struct D3D12Renderer {
    Adapter* device_;
    bool wireframe_=false;
    ComPtr<ID3D12RootSignature> rootSignature_;
    State outlinePipelineState_,overlayPipelineState_,pipelineState_,packedPipelineState_;
    ComPtr<ID3DBlob> compileShader(const std::filesystem::path&,const char*,const char*);
    void createPipeline();
    void requests() {
        for(bool wire:{false,true}) {
            wireframe_=wire;
            createPipeline();
            if(device_->mode!=Mode::Inventory)
                require(rootSignature_ && outlinePipelineState_ && overlayPipelineState_ &&
                        pipelineState_ && packedPipelineState_,"missing runtime state");
        }
    }
};

#define DIRECTCRAFT_SHADER_DIR "."
#include "dc_fragment.inc"
    if(device_->mode==Mode::Shaders) {
        saveBlob("root.bin",serialized.Get());
        saveBlob("vs.bin",vertexShader.Get());
        saveBlob("packed.bin",packedVertexShader.Get());
        saveBlob("ps.bin",pixelShader.Get());
    }
}
#undef DIRECTCRAFT_SHADER_DIR
} // namespace

int main(int argc,char** argv) try {
    require(argc==2,"expected shaders, reference or verify");
    const std::string_view arg(argv[1]);
    Adapter bridge{Mode::Shaders};
    D3D12Renderer renderer{&bridge};
    if(arg=="shaders") {
        renderer.createPipeline();
        require(!bridge.device && bridge.records.empty() && !bridge.created,"unexpected device");
        std::puts("DC_NATIVE mode=shaders programs=3 roots=1 device=0 created=0");
        return 0;
    }
    require(arg=="reference" || arg=="verify","unknown mode");
    if(arg=="reference") {
        bridge.mode=Mode::Reference;
        bridge.warp();
    } else bridge.mode=Mode::Inventory;
    renderer.requests();
    bridge.validate();
    if(arg=="reference") {
        require(bridge.created==Calls,"reference requests");
        saveCapture(bridge.records);
    } else {
        bridge.prepare();
        renderer.requests();
        require(bridge.hits==Calls && bridge.created==Unique,"incomplete handoff");
    }
    check(bridge.device->GetDeviceRemovedReason(),"WARP removed");
    std::printf("DC_NATIVE mode=%s requests=%u unique=%u created=%u hits=%u adapter=WARP game=0\n",
                argv[1],Calls,Unique,bridge.created,bridge.hits);
    return 0;
} catch(const std::exception& error) {
    std::fprintf(stderr,"DC_NATIVE FAIL %s\n",error.what());
    return 1;
}
