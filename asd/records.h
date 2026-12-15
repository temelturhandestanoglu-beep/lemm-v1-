#pragma once
// Synthetic raw B + C/G fixtures. Format references and attribution in NOTICE.
// This subset excludes stream-output declarations, stream PSOs and plan overrides.
#include <windows.h>
#include <wincrypt.h>
#include <d3d12.h>
#include <wrl/client.h>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <map>
#include <span>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>
#include "cases.h"

#pragma comment(lib, "crypt32.lib")

namespace asd_gc {
using Buffer = std::vector<unsigned char>;
using View = std::span<const unsigned char>;
using Key = std::array<unsigned char, 20>;
using Compute = D3D12_COMPUTE_PIPELINE_STATE_DESC;
using Graphics = D3D12_GRAPHICS_PIPELINE_STATE_DESC;
static_assert(std::endian::native == std::endian::little && sizeof(UINT) == 4);
static_assert(sizeof(D3D12_BLEND_DESC) == 328 && sizeof(D3D12_RASTERIZER_DESC) == 44
              && sizeof(D3D12_DEPTH_STENCIL_DESC) == 52);

inline void require(bool ok, const char* why) {
    if (!ok) throw std::runtime_error(why);
}

inline UINT narrow(size_t size) {
    require(size <= UINT32_MAX, "G/C length overflow");
    return static_cast<UINT>(size);
}

// SHA-1 serves as the wire-format blob identifier, not a package trust check.
inline Key key(View bytes) {
    Key k{};
    DWORD n = narrow(k.size());
    require(CryptHashCertificate(0, CALG_SHA1, 0, bytes.data(), narrow(bytes.size()),
                                 k.data(), &n) && n == k.size(), "G/C SHA-1 failed");
    return k;
}

struct Writer {
    Buffer data;
    void append(View bytes) { data.insert(data.end(), bytes.begin(), bytes.end()); }
    template<class T> void put(const T& v) {
        static_assert(std::is_trivially_copyable_v<T> && !std::is_pointer_v<T>);
        append({reinterpret_cast<const unsigned char*>(&v), sizeof(T)});
    }
    void frame(char tag, View payload) {
        put(tag);
        put(narrow(payload.size()));
        append(payload);
    }
};

struct Encoder {
    Writer db, body;
    void reference(View bytes) {
        if (bytes.empty()) {
            body.put(Key{});
            return;
        }
        Key k = key(bytes);
        Writer blob;
        blob.put(k);
        blob.append(bytes);
        db.frame('B', blob.data);
        body.put(k);
    }
    void shader(D3D12_SHADER_BYTECODE code) {
        if (!code.BytecodeLength) return reference({});
        require(code.pShaderBytecode != nullptr, "G/C missing shader");
        View bytes{static_cast<const unsigned char*>(code.pShaderBytecode), code.BytecodeLength};
        if (bytes.size() >= 28 && std::memcmp(bytes.data(), "DXBC", 4) == 0) {
            UINT length;
            std::memcpy(&length, bytes.data() + 24, sizeof(length));
            require(length >= 28 && length <= bytes.size(), "G/C DXBC container size");
            bytes = bytes.first(length);
        }
        reference(bytes);
    }
    void encode(const Compute& c, View root) {
        reference(root);
        shader(c.CS);
        body.put(c.NodeMask);
        body.put(c.Flags);
        require(body.data.size() == 48, "C payload length");
        db.frame('C', body.data);
    }
    void encode(const Graphics& g, View root) {
        require(!g.StreamOutput.NumEntries && g.NumRenderTargets <= 8, "G unsupported fields");
        reference(root);
        for (auto code : {g.VS, g.PS, g.DS, g.HS, g.GS}) shader(code);
        // Clear padding before writing Win64 fixed-size structures.
        auto blend = g.BlendState;
        for (auto& rt : blend.RenderTarget) {
            constexpr size_t from = offsetof(D3D12_RENDER_TARGET_BLEND_DESC, RenderTargetWriteMask) + 1;
            std::memset(reinterpret_cast<unsigned char*>(&rt) + from, 0, sizeof(rt) - from);
        }
        auto depth = g.DepthStencilState;
        constexpr size_t from = offsetof(D3D12_DEPTH_STENCIL_DESC, StencilWriteMask) + 1;
        std::memset(reinterpret_cast<unsigned char*>(&depth) + from, 0,
                    offsetof(D3D12_DEPTH_STENCIL_DESC, FrontFace) - from);
        body.put(blend);
        body.put(g.SampleMask);
        body.put(g.RasterizerState);
        body.put(depth);
        require(body.data.size() == 548, "G layout offset");
        body.put(g.InputLayout.NumElements);
        for (UINT i = 0; i < g.InputLayout.NumElements; ++i) {
            auto& e = g.InputLayout.pInputElementDescs[i];
            require(e.SemanticName != nullptr, "G missing semantic");
            UINT n = narrow(std::strlen(e.SemanticName));
            body.put(n);
            body.append({reinterpret_cast<const unsigned char*>(e.SemanticName), n});
            body.put(e.SemanticIndex);
            body.put(e.Format);
            body.put(e.InputSlot);
            body.put(e.AlignedByteOffset);
            body.put(e.InputSlotClass);
            body.put(e.InstanceDataStepRate);
        }
        body.put(g.IBStripCutValue);
        body.put(g.PrimitiveTopologyType);
        body.put(g.NumRenderTargets);
        for (UINT i = 0; i < 8; ++i)
            body.put(i < g.NumRenderTargets ? g.RTVFormats[i] : DXGI_FORMAT_UNKNOWN);
        body.put(g.DSVFormat);
        body.put(g.SampleDesc);
        body.put(g.NodeMask);
        body.put(g.Flags);
        db.frame('G', body.data);
    }
};

struct Cursor {
    View rest;
    View take(size_t n) {
        require(n <= rest.size(), "G/C truncated record");
        View bytes = rest.first(n);
        rest = rest.subspan(n);
        return bytes;
    }
    template<class T> T get() {
        static_assert(std::is_trivially_copyable_v<T> && !std::is_pointer_v<T>);
        T value;
        std::memcpy(&value, take(sizeof(T)).data(), sizeof(T));
        return value;
    }
};

using OnC = std::function<void(const Compute&, View)>;
using OnG = std::function<void(const Graphics&, View)>;

// A fixture contains its own blob dictionary followed by exactly one pipeline.
// Shader pointers and input names stay alive until the Store callback returns.
inline void decode(const Buffer& wire, ID3D12Device* device, const OnC& onC, const OnG& onG, bool verbose=true) {
    Cursor file{wire};
    std::map<Key, View> blobs;
    for (;;) {
        char tag = file.get<char>();
        UINT size = file.get<UINT>();
        Cursor body{file.take(size)};
        if (tag == 'B') {
            Key k = body.get<Key>();
            require(!body.rest.empty() && k == key(body.rest), "B bytes do not match SHA-1");
            blobs.emplace(k, body.rest);
            continue;
        }
        require(file.rest.empty() && (tag == 'G' || tag == 'C'), "G/C unexpected framing");
        auto resolve = [&]() -> View {
            Key k = body.get<Key>();
            if (k == Key{}) return {};
            auto found = blobs.find(k);
            require(found != blobs.end(), "G/C unresolved blob");
            return found->second;
        };
        View root = resolve();
        require(!root.empty(), "G/C missing root");
        Microsoft::WRL::ComPtr<ID3D12RootSignature> object;
        if (device)
            require(SUCCEEDED(device->CreateRootSignature(0, root.data(), root.size(),
                    IID_PPV_ARGS(object.GetAddressOf()))), "G/C CreateRootSignature failed");
        auto shader = [&]() -> D3D12_SHADER_BYTECODE {
            View bytes = resolve();
            return {bytes.data(), bytes.size()};
        };
        auto submit = [&](const auto& desc, const auto& store) {
            require(body.rest.empty(), "G/C trailing or unsupported fields");
            Encoder check;
            check.encode(desc, root);
            require(check.db.data == wire, "G/C re-encoding mismatch");
            if (verbose) std::printf("gc tag=%c payload=%u blobs=%zu bytes=%zu roundtrip=ok\n",
                        tag, size, blobs.size(), wire.size());
            store(desc, root);
        };
        if (tag == 'C') {
            require(size == 48, "C length must be 48");
            Compute c{};
            c.pRootSignature = object.Get();
            c.CS = shader();
            c.NodeMask = body.get<UINT>();
            c.Flags = body.get<D3D12_PIPELINE_STATE_FLAGS>();
            return submit(c, onC);
        }
        Graphics g{};
        g.pRootSignature = object.Get();
        for (auto* stage : {&g.VS, &g.PS, &g.DS, &g.HS, &g.GS}) *stage = shader();
        g.BlendState = body.get<D3D12_BLEND_DESC>();
        g.SampleMask = body.get<UINT>();
        g.RasterizerState = body.get<D3D12_RASTERIZER_DESC>();
        g.DepthStencilState = body.get<D3D12_DEPTH_STENCIL_DESC>();
        UINT count = body.get<UINT>();
        require(count <= D3D12_IA_VERTEX_INPUT_STRUCTURE_ELEMENT_COUNT, "G input count");
        std::vector<D3D12_INPUT_ELEMENT_DESC> layout(count);
        std::vector<std::string> names(count);
        for (UINT i = 0; i < count; ++i) {
            View name = body.take(body.get<UINT>());
            names[i].assign(reinterpret_cast<const char*>(name.data()), name.size());
            layout[i] = {names[i].c_str(), body.get<UINT>(), body.get<DXGI_FORMAT>(),
                         body.get<UINT>(), body.get<UINT>(), body.get<D3D12_INPUT_CLASSIFICATION>(),
                         body.get<UINT>()};
        }
        g.InputLayout = {count ? layout.data() : nullptr, count};
        require(body.rest.size() == 64, "G tail must be 64 bytes without stream output");
        g.IBStripCutValue = body.get<D3D12_INDEX_BUFFER_STRIP_CUT_VALUE>();
        g.PrimitiveTopologyType = body.get<D3D12_PRIMITIVE_TOPOLOGY_TYPE>();
        g.NumRenderTargets = body.get<UINT>();
        require(g.NumRenderTargets <= 8, "G render target count");
        for (auto& format : g.RTVFormats) format = body.get<DXGI_FORMAT>();
        g.DSVFormat = body.get<DXGI_FORMAT>();
        g.SampleDesc = body.get<DXGI_SAMPLE_DESC>();
        g.NodeMask = body.get<UINT>();
        g.Flags = body.get<D3D12_PIPELINE_STATE_FLAGS>();
        return submit(g, onG);
    }
}
} // namespace asd_gc

inline void gc_roundtrip(Case& input, ID3D12Device* device,
                         const asd_gc::OnC& onC, const asd_gc::OnG& onG) {
    asd_gc::Encoder source;
    if (input.compute) source.encode(input.c, input.root);
    else source.encode(input.g, input.root);
    asd_gc::decode(source.db.data, device, onC, onG);
}
