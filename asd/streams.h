#pragma once
// SCSKiller raw S record interoperability. See NOTICE for format references.
// This experiment accepts the complete fields of our CS and VS+PS fixtures.
// It does not import arbitrary streams, plans, cached PSOs or stream output.
#include "records.h"
#include <algorithm>
#include <cstddef>
#include <utility>

namespace asd_stream {
using namespace asd_gc;
using Submit = std::function<void(const D3D12_PIPELINE_STATE_STREAM_DESC&)>;
using Type = D3D12_PIPELINE_STATE_SUBOBJECT_TYPE;
static_assert(sizeof(Type) == 4 && sizeof(void*) == 8);
static_assert(sizeof(D3D12_DEPTH_STENCIL_DESC1) == 56 &&
              offsetof(D3D12_DEPTH_STENCIL_DESC1, DepthBoundsTestEnable) == 52);

// Wire order is meaningful. Keep it separately from decoded values. The wire
// never contains live pointers or padding between consecutive subobjects.
inline std::vector<UINT> order(bool compute, unsigned variant) {
    std::vector<UINT> tags = compute ? std::vector<UINT>{0, 6, 18, 20}
        : std::vector<UINT>{0, 1, 2, 8, 9, 10, (variant & 4) ? 21u : 11u,
                            12, 13, 14, 15, 16, 17, 18, 20};
    switch (variant & 3) {
        case 1: std::reverse(tags.begin(), tags.end()); break;
        case 2: std::rotate(tags.begin(), tags.begin() + 1, tags.end()); break;
        case 3:
            for (size_t i = 1; i < tags.size(); i += 2) std::swap(tags[i - 1], tags[i]);
            break;
    }
    return tags;
}

struct Fields {
    View root;
    D3D12_SHADER_BYTECODE cs{};
    Graphics g{};
    D3D12_DEPTH_STENCIL_DESC1 depth1{};
    D3D12_RT_FORMAT_ARRAY rt{};

    // Wire type IDs are the D3D12 stream enum values. Keeping the payload types
    // here makes the wire reader, writer and native packer use one mapping.
    template<class F> void visit(UINT tag, F&& f) {
        switch (tag) {
            case 0:  return f(root);
            case 1:  return f(g.VS);
            case 2:  return f(g.PS);
            case 6:  return f(cs);
            case 8:  return f(g.BlendState);
            case 9:  return f(g.SampleMask);
            case 10: return f(g.RasterizerState);
            case 11: return f(g.DepthStencilState);
            case 12: return f(g.InputLayout);
            case 13: return f(g.IBStripCutValue);
            case 14: return f(g.PrimitiveTopologyType);
            case 15: return f(rt);
            case 16: return f(g.DSVFormat);
            case 17: return f(g.SampleDesc);
            case 18: return f(g.NodeMask);
            case 20: return f(g.Flags);
            case 21: return f(depth1);
            default: throw std::runtime_error("S unsupported subobject type");
        }
    }
};

struct Output {
    Encoder blobs;
    void write(View bytes) { blobs.reference(bytes); }
    void write(const D3D12_SHADER_BYTECODE& code) { blobs.shader(code); }
    void write(const D3D12_INPUT_LAYOUT_DESC& layout) {
        auto& out = blobs.body;
        out.put(layout.NumElements);
        for (UINT i = 0; i < layout.NumElements; ++i) {
            const auto& e = layout.pInputElementDescs[i];
            require(e.SemanticName != nullptr, "S missing semantic");
            UINT n = narrow(std::strlen(e.SemanticName));
            out.put(n);
            out.append({reinterpret_cast<const unsigned char*>(e.SemanticName), n});
            out.put(e.SemanticIndex);
            out.put(e.Format);
            out.put(e.InputSlot);
            out.put(e.AlignedByteOffset);
            out.put(e.InputSlotClass);
            out.put(e.InstanceDataStepRate);
        }
    }
    void write(const D3D12_RT_FORMAT_ARRAY& rt) {
        // The count is FIRST on disk and LAST in the native Win64 struct.
        blobs.body.put(rt.NumRenderTargets);
        blobs.body.put(rt.RTFormats);
    }
    template<class T> void write(const T& v) {
        auto& out = blobs.body;
        const size_t start = out.data.size();
        out.put(v);
        // Zero Win64 structure padding deterministically.
        if constexpr (std::is_same_v<T, D3D12_BLEND_DESC>) {
            for (size_t i = 0; i < 8; ++i)
                std::memset(out.data.data() + start + 8 + 40 * i + 37, 0, 3);
        } else if constexpr (std::is_same_v<T, D3D12_DEPTH_STENCIL_DESC> ||
                             std::is_same_v<T, D3D12_DEPTH_STENCIL_DESC1>) {
            std::memset(out.data.data() + start + 18, 0, 2);
        }
    }
    Buffer finish(Fields& fields, const std::vector<UINT>& tags) {
        blobs.body.put(narrow(tags.size()));
        for (auto tag : tags) {
            blobs.body.put(tag);
            fields.visit(tag, [&](auto& v) { write(v); });
        }
        blobs.db.frame('S', blobs.body.data);
        return std::move(blobs.db.data);
    }
};

inline Buffer encode(const Case& c, unsigned variant) {
    Fields fields{};
    fields.root = c.root;
    if (c.compute) {
        fields.cs = c.c.CS;
        fields.g.NodeMask = c.c.NodeMask;
        fields.g.Flags = c.c.Flags;
    } else {
        const auto& g = c.g;
        require(g.NumRenderTargets <= 8 && !g.StreamOutput.NumEntries &&
                !g.HS.BytecodeLength && !g.DS.BytecodeLength && !g.GS.BytecodeLength,
                "S unsupported graphics fields");
        fields.g = g;
        fields.rt.NumRenderTargets = g.NumRenderTargets;
        std::copy_n(g.RTVFormats, g.NumRenderTargets, fields.rt.RTFormats);
        // DESC1 appends a disabled DepthBoundsTestEnable to the DESC layout.
        std::memcpy(&fields.depth1, &g.DepthStencilState, sizeof(g.DepthStencilState));
    }
    return Output{}.finish(fields, order(c.compute, variant));
}

struct Input {
    std::map<Key, View> blobs;
    std::vector<std::string> names;
    std::vector<D3D12_INPUT_ELEMENT_DESC> elements;
    Cursor body{};

    explicit Input(View wire) {
        Cursor file{wire};
        for (;;) {
            const char tag = file.get<char>();
            const UINT size = file.get<UINT>();
            body.rest = file.take(size);
            if (tag == 'S') {
                require(file.rest.empty(), "S trailing data");
                return;
            }
            require(tag == 'B' && size > 20, "S invalid blob frame");
            const Key id = body.get<Key>();
            require(id == key(body.rest), "S blob SHA-1 mismatch");
            blobs.emplace(id, body.rest);
        }
    }
    void read(View& bytes) {
        const auto it = blobs.find(body.get<Key>());
        require(it != blobs.end(), "S unresolved reference");
        bytes = it->second;
    }
    void read(D3D12_SHADER_BYTECODE& code) {
        View bytes;
        read(bytes);
        code = {bytes.data(), bytes.size()};
    }
    void read(D3D12_INPUT_LAYOUT_DESC& layout) {
        const UINT n = body.get<UINT>();
        require(n <= D3D12_IA_VERTEX_INPUT_STRUCTURE_ELEMENT_COUNT, "S excessive input count");
        names.resize(n);
        elements.resize(n);
        for (UINT i = 0; i < n; ++i) {
            View name = body.take(body.get<UINT>());
            require(!name.empty() && !std::memchr(name.data(), 0, name.size()), "S invalid semantic");
            names[i].assign(reinterpret_cast<const char*>(name.data()), name.size());
            elements[i] = {names[i].c_str(), body.get<UINT>(), body.get<DXGI_FORMAT>(),
                           body.get<UINT>(), body.get<UINT>(), body.get<D3D12_INPUT_CLASSIFICATION>(),
                           body.get<UINT>()};
        }
        layout = {n ? elements.data() : nullptr, n};
    }
    void read(D3D12_RT_FORMAT_ARRAY& rt) {
        rt.NumRenderTargets = body.get<UINT>();
        require(rt.NumRenderTargets <= 8, "S too many render targets");
        for (UINT i = 0; i < 8; ++i) {
            rt.RTFormats[i] = body.get<DXGI_FORMAT>();
            require(i < rt.NumRenderTargets || rt.RTFormats[i] == DXGI_FORMAT_UNKNOWN,
                    "S unused render target not zero");
        }
    }
    template<class T> void read(T& v) { v = body.get<T>(); }
    std::vector<UINT> parse(Fields& fields) {
        const UINT count = body.get<UINT>();
        require(count == 4 || count == 15, "S unexpected subobject count");
        std::vector<UINT> tags;
        for (UINT i = 0; i < count; ++i) {
            const UINT tag = body.get<UINT>();
            require(std::find(tags.begin(), tags.end(), tag) == tags.end(), "S duplicate subobject");
            fields.visit(tag, [&](auto& v) { read(v); });
            tags.push_back(tag);
        }
        require(body.rest.empty(), "S extra subobject bytes");
        const bool depth1 = std::find(tags.begin(), tags.end(), 21u) != tags.end();
        const auto expected = order(count == 4, depth1 ? 4 : 0);
        require(std::is_permutation(tags.begin(), tags.end(), expected.begin(), expected.end()),
                "S invalid or mixed stage set");
        return tags;
    }
};

inline View payload(View wire) { return Input(wire).body.rest; }

struct Native {
    std::vector<std::uint64_t> words;
    template<class T> void add(Type type, const T& value) {
#pragma warning(suppress: 4324)
        struct alignas(void*) Part { Type id; T data; };
        static_assert(sizeof(Part) % 8 == 0 && alignof(Part) == 8);
        const Part part{type, value};
        const auto start = words.size();
        words.resize(start + sizeof(Part) / 8);
        std::memcpy(words.data() + start, &part, sizeof(Part));
    }
};

// The input, identity-resolved blobs, layout, root object and aligned stream
// all remain valid until the synchronous callback returns.
inline void decode(View wire, ID3D12Device* device, const Submit& submit) {
    Input in(wire);
    Fields fields{};
    const auto tags = in.parse(fields);
    const Buffer check = Output{}.finish(fields, tags);
    require(std::equal(check.begin(), check.end(), wire.begin(), wire.end()), "S wire mismatch");
    Native native;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    for (UINT tag : tags) {
        fields.visit(tag, [&](const auto& value) {
            if constexpr (std::is_same_v<std::remove_cvref_t<decltype(value)>, View>) {
                if (device) {
                    require(SUCCEEDED(device->CreateRootSignature(0, value.data(), value.size(),
                            IID_PPV_ARGS(root.GetAddressOf()))), "S CreateRootSignature failed");
                    native.add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_ROOT_SIGNATURE, root.Get());
                } else {
                    native.add(D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_SERIALIZED_ROOT_SIGNATURE,
                               D3D12_SERIALIZED_ROOT_SIGNATURE_DESC{value.data(), value.size()});
                }
            } else {
                native.add(static_cast<Type>(tag), value);
            }
        });
    }
    submit({native.words.size() * 8, native.words.data()});
}
} // namespace asd_stream

inline void stream_roundtrip(Case& c, ID3D12Device* device, unsigned variant,
                             const asd_stream::Submit& submit) {
    const auto wire = asd_stream::encode(c, variant);
    asd_stream::decode(wire, device, submit);
    std::printf("stream stage=%s order=%u noncanonical=%u depth1=%u bytes=%zu roundtrip=ok\n",
                c.compute ? "CS" : "VSPS", variant & 3u, (variant & 3u) ? 1u : 0u,
                (!c.compute && (variant & 4u)) ? 1u : 0u, wire.size());
}

inline void stream_selftest(Case& cs, Case& gfx) {
    using namespace asd_gc;
    require(cs.compute && !gfx.compute, "S fixture roles");
    unsigned good = 0, rejected = 0;
    for (Case* fixture : {&cs, &gfx}) {
        for (unsigned variant = 0; variant < (fixture->compute ? 4u : 8u); ++variant) {
            const auto wire = asd_stream::encode(*fixture, variant);
            asd_stream::decode(wire, nullptr, [&](const auto& d) {
                require(d.SizeInBytes && d.SizeInBytes % 8 == 0 &&
                        reinterpret_cast<uintptr_t>(d.pPipelineStateSubobjectStream) % 8 == 0,
                        "S bad native alignment");
                ++good;
            });
        }
        const Buffer valid = asd_stream::encode(*fixture, 0);
        const size_t start = valid.size() - asd_stream::payload(valid).size();
        auto invalid = [&](Buffer wire, const char* why) {
            bool submitted = false;
            try {
                asd_stream::decode(wire, nullptr, [&](const auto&) { submitted = true; });
            } catch (const std::runtime_error& e) {
                require(!submitted, "S submitted invalid fixture");
                ++rejected;
                std::printf("stream negative stage=%s case=%s rejected=%s\n",
                            fixture->compute ? "CS" : "VSPS", why, e.what());
                return;
            }
            throw std::runtime_error(std::string("S accepted malformed input: ") + why);
        };
        auto replace = [&](size_t offset, UINT value, const char* why) {
            Buffer wire = valid;
            require(offset + sizeof(UINT) <= wire.size(), "S negative test offset");
            std::memcpy(wire.data() + offset, &value, sizeof(value));
            invalid(std::move(wire), why);
        };
        Buffer wire = valid;
        wire.pop_back();
        invalid(wire, "truncation");
        wire = valid;
        wire.push_back(0);
        invalid(wire, "extra_frame_byte");
        wire = valid;
        wire.at(25) ^= 1;
        invalid(wire, "bad_blob_hash");
        wire = valid;
        wire.at(start + 8) ^= 1;
        invalid(wire, "missing_root_blob");
        replace(start, UINT32_MAX, "bad_count");
        replace(start + 4, 0xFFFFFFFEu, "unknown_type");
        replace(start + 28, 0, "duplicate_root");
        replace(start + 28, fixture->compute ? 1u : 6u, "mixed_stages");
        if (!fixture->compute) {
            // count + 3 references + blend + sample mask + rasterizer + depth
            constexpr size_t layout = 4 + 3 * 24 + 332 + 8 + 48 + 56;
            replace(start + layout + 4, 33, "excess_inputs");
            if (gfx.g.InputLayout.NumElements)
                replace(start + layout + 8, UINT32_MAX, "semantic_overrun");
            // RT array + DSV format + samples + node + flags end the body.
            replace(valid.size() - (40 + 8 + 12 + 8 + 8) + 4, 9, "excess_rts");
        }
    }
    require(good == 12 && rejected == (gfx.g.InputLayout.NumElements ? 19u : 18u),
            "S parser selftest totals");
    std::printf("stream selftest valid=%u rejected=%u unexpected=0\n", good, rejected);
}
