// Read only the lab-generated, pre-checked two-row scratch database.
// The legacy writer has a reproducible identity and stays untouched.
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <algorithm>
#include "../records.h"
#include <filesystem>
#include <fstream>
#pragma comment(lib,"d3d12.lib")
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion=D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath=".\\D3D12\\";
}
static_assert(D3D12_SDK_VERSION==621 && sizeof(void*)==8);

namespace {
using namespace asd_gc;
using Microsoft::WRL::ComPtr;
using Tag=D3D12_PIPELINE_STATE_SUBOBJECT_TYPE;
struct Reader {
    ComPtr<ID3D12StateObjectDatabase1> db;
    Writer result;
    unsigned count=0;
    bool ok=true;
};

template<class T> T take(Cursor& cursor) {
    struct alignas(void*) Part {Tag tag; T value;};
    return cursor.get<Part>().value;
}

// The full stream, application and keys were validated by lab v-inspect.
// Retain only three bounded inputs. Pointers expire on callback return.
void __stdcall receive(const D3D12_DATABASE_GROUP_KEY*,const UINT*,UINT,
                       const D3D12_DATABASE_PIPELINE_STATE_KEY*,
                       const D3D12_PIPELINE_STATE_STREAM_DESC* desc,void* ptr) {
    auto& r=*static_cast<Reader*>(ptr);
    try {
        require(r.count<2 && desc && desc->pPipelineStateSubobjectStream &&
                desc->SizeInBytes<=65536,"unexpected stream");
        Cursor c{View{static_cast<const unsigned char*>(desc->pPipelineStateSubobjectStream),desc->SizeInBytes}};
        std::array<View,3> blobs{};
        while(!c.rest.empty()) {
            auto peek=c;
            const auto tag=peek.get<Tag>();
            switch(tag) {
            case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SERIALIZED_ROOT_SIGNATURE: {
                auto s=take<D3D12_SERIALIZED_ROOT_SIGNATURE_DESC>(c);
                require(blobs[0].empty() && s.pSerializedBlob && s.SerializedBlobSizeInBytes>=36 &&
                        s.SerializedBlobSizeInBytes<=(1u<<20),"signature");
                blobs[0]=View{static_cast<const unsigned char*>(s.pSerializedBlob),s.SerializedBlobSizeInBytes};
                break;
            }
            case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS:
            case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PS: {
                auto s=take<D3D12_SHADER_BYTECODE>(c);
                auto& b=blobs[tag==D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS?1:2];
                require(b.empty() && s.pShaderBytecode && s.BytecodeLength>=36 &&
                        s.BytecodeLength<=(1u<<20),"shader");
                b=View{static_cast<const unsigned char*>(s.pShaderBytecode),s.BytecodeLength};
                break;
            }
#define SKIP(name,type) case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_##name: take<type>(c); break
            SKIP(CS,D3D12_SHADER_BYTECODE);
            SKIP(GS,D3D12_SHADER_BYTECODE);
            SKIP(HS,D3D12_SHADER_BYTECODE);
            SKIP(DS,D3D12_SHADER_BYTECODE);
            SKIP(AS,D3D12_SHADER_BYTECODE);
            SKIP(MS,D3D12_SHADER_BYTECODE);
            SKIP(STREAM_OUTPUT,D3D12_STREAM_OUTPUT_DESC);
            SKIP(CACHED_PSO,D3D12_CACHED_PIPELINE_STATE);
            SKIP(VIEW_INSTANCING,D3D12_VIEW_INSTANCING_DESC);
            SKIP(BLEND,D3D12_BLEND_DESC);
            SKIP(RASTERIZER,D3D12_RASTERIZER_DESC);
            SKIP(RASTERIZER1,D3D12_RASTERIZER_DESC1);
            SKIP(RASTERIZER2,D3D12_RASTERIZER_DESC2);
            SKIP(DEPTH_STENCIL,D3D12_DEPTH_STENCIL_DESC);
            SKIP(DEPTH_STENCIL1,D3D12_DEPTH_STENCIL_DESC1);
            SKIP(DEPTH_STENCIL2,D3D12_DEPTH_STENCIL_DESC2);
            SKIP(INPUT_LAYOUT,D3D12_INPUT_LAYOUT_DESC);
            SKIP(RENDER_TARGET_FORMATS,D3D12_RT_FORMAT_ARRAY);
            SKIP(SAMPLE_DESC,DXGI_SAMPLE_DESC);
            SKIP(IB_STRIP_CUT_VALUE,UINT);
            SKIP(PRIMITIVE_TOPOLOGY,UINT);
            SKIP(DEPTH_STENCIL_FORMAT,UINT);
            SKIP(SAMPLE_MASK,UINT);
            SKIP(NODE_MASK,UINT);
            SKIP(FLAGS,UINT);
#undef SKIP
            default: throw std::runtime_error("unknown subobject");
            }
        }
        for(auto bytes:blobs) {
            require(!bytes.empty(),"incomplete");
            r.result.put(narrow(bytes.size()));
            r.result.append(bytes);
        }
        ++r.count;
    } catch(...) { r.ok=false; }
}

BOOL __stdcall visit(const D3D12_DATABASE_GROUP_KEY*,const UINT*,UINT,
                     const D3D12_DATABASE_PIPELINE_STATE_KEY* key,void* ptr) {
    auto& r=*static_cast<Reader*>(ptr);
    const auto before=r.count;
    if(!key || !key->pKey || !key->KeySize || !r.ok || before>=2 ||
       FAILED(r.db->FindPipelineStateDesc1(nullptr,key,D3D12_FIND_PIPELINE_STATE_DESC_FLAG_NO_GROUPS,
                                          receive,nullptr,nullptr,ptr)) || r.count!=before+1)
        r.ok=false;
    return r.ok?TRUE:FALSE;
}
} // namespace

int main() try {
    namespace fs=std::filesystem;
    require(fs::is_regular_file("sample.sodb") && !fs::exists("dc-bindings.bin"),"scratch");
    ComPtr<ID3D12StateObjectDatabaseFactory> factory;
    ComPtr<ID3D12StateObjectDatabase> db;
    Reader reader;
    require(SUCCEEDED(D3D12GetInterface(CLSID_D3D12StateObjectFactory,IID_PPV_ARGS(&factory))),"factory");
    require(SUCCEEDED(factory->CreateStateObjectDatabaseFromFile(fs::absolute("sample.sodb").c_str(),
            D3D12_STATE_OBJECT_DATABASE_FLAG_NONE,IID_PPV_ARGS(&db))) && SUCCEEDED(db.As(&reader.db)),"database");
    require(SUCCEEDED(reader.db->EnumeratePipelineStates(visit,&reader)) && reader.ok && reader.count==2,"enumeration");
    std::ofstream out("dc-bindings.bin",std::ios::binary);
    out.write(reinterpret_cast<const char*>(reader.result.data.data()),reader.result.data.size());
    out.close();
    require(out.good(),"write");
    std::puts("DC_BINDINGS rows=2 device=0");
    return 0;
} catch(const std::exception& e) {
    std::fprintf(stderr,"DC_BINDINGS FAIL %s\n",e.what());
    return 1;
}
