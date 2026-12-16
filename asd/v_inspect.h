#pragma once
// Phase V. Only trusted U fixtures, copied to fresh temporary storage by
// the caller. No device, replay, registration, or SDK setters. open_db(false)
// still uses FLAG_NONE because SDK 621 rejected the classic READ_ONLY flag.
namespace v_sdk {
using Tag = D3D12_PIPELINE_STATE_SUBOBJECT_TYPE;
struct Inspection {
    ID3D12StateObjectDatabase1* db;
    UINT expected = 0, graphics = 0, compute = 0, callbacks = 0;
    bool matched = false;
    const char* error = nullptr;
    std::vector<asd_gc::Buffer> keys;
    asd_gc::Writer* evidence = nullptr;
};

void __stdcall app_desc(const D3D12_APPLICATION_DESC* app, REFGUID id, void* context) {
    auto& s = *static_cast<Inspection*>(context);
    if (s.matched || !app) { s.error = "V invalid application callback"; return; }
    const auto expected = c_desc();
    if (!app->pExeFilename || !app->pName || !app->pEngineName ||
        wcscmp(app->pExeFilename, expected.pExeFilename) ||
        wcscmp(app->pName, expected.pName) ||
        wcscmp(app->pEngineName, expected.pEngineName) ||
        app->Version.Version != expected.Version.Version ||
        app->EngineVersion.Version != expected.EngineVersion.Version ||
        !IsEqualGUID(id, c_id)) {
        s.error = "V unexpected application identity";
        return;
    }
    s.matched = true;
    identity(app, nullptr);
}

// Match the pointer-aligned Win64 record layout used in Stream::add.
// SDK reads can include defaulted subobjects even if the writer omitted them.
template<class T> T take(Bytes& bytes) {
#pragma warning(suppress: 4324)
    struct alignas(void*) Item { Tag tag; T value; };
    asd_gc::require(bytes.size() >= sizeof(Item), "V truncated stream");
    Item item{};
    std::memcpy(&item, bytes.data(), sizeof(item));
    bytes = bytes.subspan(sizeof(item));
    return item.value;
}

bool is_compute(const D3D12_PIPELINE_STATE_STREAM_DESC& desc, asd_gc::Writer* evidence) {
    asd_gc::require(desc.pPipelineStateSubobjectStream && desc.SizeInBytes &&
                    desc.SizeInBytes <= 65536, "V invalid stream size");
    Bytes bytes{static_cast<const unsigned char*>(desc.pPipelineStateSubobjectStream), desc.SizeInBytes};
    bool root = false, vs = false, ps = false, cs = false;
    std::array<Bytes,3> parts{};
    std::array<bool, D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_MAX_VALID> seen{};
    while (!bytes.empty()) {
        UINT raw = 0;
        static_assert(sizeof(Tag) == sizeof(raw));
        asd_gc::require(bytes.size() >= sizeof(raw), "V truncated tag");
        std::memcpy(&raw, bytes.data(), sizeof(raw));
        asd_gc::require(raw < seen.size() && !seen[raw], "V unknown or duplicate tag");
        seen[raw] = true;
        const auto tag = static_cast<Tag>(raw);
        switch (tag) {
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SERIALIZED_ROOT_SIGNATURE: {
            const auto sig = take<D3D12_SERIALIZED_ROOT_SIGNATURE_DESC>(bytes);
            root = sig.pSerializedBlob && sig.SerializedBlobSizeInBytes;
            if (root && evidence)
                parts[0]=Bytes{static_cast<const unsigned char*>(sig.pSerializedBlob),sig.SerializedBlobSizeInBytes};
            break;
        }
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_GS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_HS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_AS:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_MS: {
            const auto shader = take<D3D12_SHADER_BYTECODE>(bytes);
            if (!shader.BytecodeLength) break;
            asd_gc::require(shader.pShaderBytecode != nullptr, "V missing shader bytes");
            if (tag == D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS) vs = true;
            else if (tag == D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PS) ps = true;
            else if (tag == D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CS) cs = true;
            else throw std::runtime_error("V unsupported shader stage");
            if (evidence && tag!=D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CS)
                parts[tag==D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VS?1:2]=
                    Bytes{static_cast<const unsigned char*>(shader.pShaderBytecode),shader.BytecodeLength};
            break;
        }
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_STREAM_OUTPUT: {
            const auto so = take<D3D12_STREAM_OUTPUT_DESC>(bytes);
            asd_gc::require(!so.NumEntries && !so.NumStrides,"V stream output");
            break;
        }
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CACHED_PSO:
            asd_gc::require(!take<D3D12_CACHED_PIPELINE_STATE>(bytes).CachedBlobSizeInBytes,
                            "V cached blob");
            break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_VIEW_INSTANCING:
            asd_gc::require(!take<D3D12_VIEW_INSTANCING_DESC>(bytes).ViewInstanceCount,
                            "V view instancing");
            break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_BLEND: take<D3D12_BLEND_DESC>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RASTERIZER: take<D3D12_RASTERIZER_DESC>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RASTERIZER1: take<D3D12_RASTERIZER_DESC1>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RASTERIZER2: take<D3D12_RASTERIZER_DESC2>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL: take<D3D12_DEPTH_STENCIL_DESC>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL1: take<D3D12_DEPTH_STENCIL_DESC1>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL2: take<D3D12_DEPTH_STENCIL_DESC2>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_INPUT_LAYOUT: take<D3D12_INPUT_LAYOUT_DESC>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_RENDER_TARGET_FORMATS: take<D3D12_RT_FORMAT_ARRAY>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SAMPLE_DESC: take<DXGI_SAMPLE_DESC>(bytes); break;
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_IB_STRIP_CUT_VALUE:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_PRIMITIVE_TOPOLOGY:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL_FORMAT:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SAMPLE_MASK:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_NODE_MASK:
        case D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_FLAGS: take<UINT>(bytes); break;
        default: throw std::runtime_error("V unsupported subobject");
        }
    }
    asd_gc::require(root, "V missing serialized root");
    asd_gc::require(cs ? !vs && !ps : vs && ps, "V incomplete or mixed stages");
    // SDK-owned pointers expire when the callback returns. Only the two
    // source rows of the private DirectCraft recovery trial opt into this.
    if (evidence) {
        for (auto bytes : parts) {
            asd_gc::require(bytes.size()>=36 && bytes.size()<=(1u<<20),"DC invalid binding");
            evidence->put(asd_gc::narrow(bytes.size()));
            evidence->append(bytes);
        }
    }
    return cs;
}

void __stdcall receive(const D3D12_DATABASE_GROUP_KEY*, const UINT*, UINT,
                       const D3D12_DATABASE_PIPELINE_STATE_KEY* key,
                       const D3D12_PIPELINE_STATE_STREAM_DESC* desc, void* context) {
    auto& s = *static_cast<Inspection*>(context);
    try {
        const auto& wanted = s.keys.back();
        if (++s.callbacks != 1 || !desc || !key || !key->pKey || key->KeySize != wanted.size() ||
            std::memcmp(wanted.data(), key->pKey, wanted.size())) {
            s.error = "V missing or mismatched PSO";
            return;
        }
        if (is_compute(*desc,s.evidence)) ++s.compute;
        else ++s.graphics;
    } catch (const std::exception& e) {
        std::printf("V stream error=%s\n",e.what());
        s.error = "V invalid descriptor";
    } catch (...) { s.error = "V read exception"; }
}

BOOL __stdcall enumerate(const D3D12_DATABASE_GROUP_KEY*, const UINT*, UINT,
                         const D3D12_DATABASE_PIPELINE_STATE_KEY* key, void* context) {
    auto& s = *static_cast<Inspection*>(context);
    if (s.error || !key || !key->pKey || !key->KeySize || key->KeySize > 1024 ||
        s.keys.size() >= s.expected) {
        s.error = "V invalid enumeration";
        return FALSE;
    }
    try {
        const auto* p = static_cast<const unsigned char*>(key->pKey);
        s.keys.emplace_back(p, p+key->KeySize);
        s.callbacks = 0;
        auto hr = s.db->FindPipelineStateDesc1(nullptr, key,
            D3D12_FIND_PIPELINE_STATE_DESC_FLAG_NO_GROUPS, receive, nullptr, nullptr, context);
        if (FAILED(hr)) {
            std::printf("V FindPipelineStateDesc1 hr=0x%08lX\n",static_cast<unsigned long>(hr));
            s.error = "V lookup failed";
        } else if (s.callbacks != 1) s.error = "V lookup callback count";
    } catch (...) { s.error = "V enumeration exception"; }
    return s.error ? FALSE : TRUE;
}
} // namespace v_sdk

int v_inspect(const fs::path& path, bool recover=false) {
    auto base = open_db(path, false);
    ComPtr<ID3D12StateObjectDatabase1> db;
    require_ok("V Database1",base.As(&db));
    v_sdk::Inspection s{};
    s.db = db.Get();
    require_ok("V identity",db->GetApplicationDesc1(v_sdk::app_desc, &s));
    asd_gc::require(s.matched && !s.error, "V application identity mismatch");
    UINT objects = 0;
    require_ok("V PSO count",db->GetPipelineStateDescCount(&s.expected));
    require_ok("V SO count",db->GetStateObjectDescCount(&objects));
    asd_gc::require(!objects && s.expected && s.expected <= 192, "V unsupported PSO/SO count");
    asd_gc::Writer output;
    if (recover) {
        asd_gc::require(s.expected==2 && !fs::exists("dc-bindings.bin"),"DC recovery scope");
        s.evidence=&output;
    }
    require_ok("V enumeration", db->EnumeratePipelineStates(v_sdk::enumerate, &s));
    if (s.error) throw std::runtime_error(s.error);
    std::sort(s.keys.begin(),s.keys.end());
    asd_gc::require(s.keys.size()==s.expected && s.compute+s.graphics==s.expected &&
                    std::adjacent_find(s.keys.begin(),s.keys.end())==s.keys.end(),
                    "V incomplete or duplicate PSOs");
    if (recover) {
        asd_gc::require(s.graphics==2 && !s.compute,"DC graphics only");
        std::ofstream stream("dc-bindings.bin",std::ios::binary);
        stream.write(reinterpret_cast<const char*>(output.data.data()),output.data.size());
        stream.close();
        asd_gc::require(stream.good(),"DC write failed");
    }
    std::printf("V SDK graphics=%u compute=%u\n",s.graphics,s.compute);
    return 0;
}
