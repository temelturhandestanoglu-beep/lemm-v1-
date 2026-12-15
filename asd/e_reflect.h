#pragma once
// E reconstructs dense space0 counts for rootless SM6 fixtures.
// G independently checks stage linkage for the D fixtures with embedded roots.
#include <windows.h>
#include <d3d12shader.h>
#include <dxcapi.h>
#include <wrl/client.h>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <type_traits>
#include <vector>

struct ECounts { unsigned srv, sampler, uav, cb; };

class EReflect {
    // Member destruction order keeps the DLL loaded until COM releases finish.
    std::unique_ptr<std::remove_pointer_t<HMODULE>, decltype(&FreeLibrary)>
        module{nullptr, &FreeLibrary};
    DxcCreateInstanceProc create{};
    Microsoft::WRL::ComPtr<IDxcUtils> utils;

    static void check(const char* api, HRESULT hr) {
        if (SUCCEEDED(hr)) return;
        char msg[160];
        std::snprintf(msg, sizeof msg, "E reflection %s hr=0x%08lX", api,
                      static_cast<unsigned long>(hr));
        throw std::runtime_error(msg);
    }

    static unsigned count(unsigned mask) {
        if (mask & (mask + 1u)) throw std::runtime_error("E sparse register range");
        return static_cast<unsigned>(std::popcount(mask));
    }

public:
    explicit EReflect(const std::filesystem::path& absoluteDllPath) {
        if (!absoluteDllPath.is_absolute() || absoluteDllPath.filename() != L"dxcompiler.dll")
            throw std::runtime_error("E expected absolute SDK dxcompiler.dll path");
        module.reset(LoadLibraryExW(absoluteDllPath.c_str(), nullptr,
                     LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32));
        if (!module) check("LoadLibraryExW", HRESULT_FROM_WIN32(GetLastError()));
        create = std::bit_cast<DxcCreateInstanceProc>(GetProcAddress(module.get(), "DxcCreateInstance"));
        if (!create) throw std::runtime_error("E missing DxcCreateInstance");
        check("IDxcUtils", create(CLSID_DxcUtils, IID_PPV_ARGS(&utils)));
    }

private:
    // Keep the pinned container and reflection alive while using semantic names.
    struct Reflection {
        Microsoft::WRL::ComPtr<IDxcBlobEncoding> data;
        Microsoft::WRL::ComPtr<IDxcContainerReflection> container;
        Microsoft::WRL::ComPtr<ID3D12ShaderReflection> shader;
        D3D12_SHADER_DESC desc{};
        Microsoft::WRL::ComPtr<IDxcBlob> root;
    };

    Reflection inspect(const std::vector<unsigned char>& blob, char stage, bool embedded) const {
        Reflection result;
        auto& [data, container, shader, desc, root] = result;
        if (blob.empty() || blob.size() > UINT32_MAX)
            throw std::runtime_error("E invalid container size");
        check("CreateBlobFromPinned", utils->CreateBlobFromPinned(
              blob.data(), static_cast<UINT32>(blob.size()), DXC_CP_ACP, &data));
        check("IDxcContainerReflection", create(CLSID_DxcContainerReflection, IID_PPV_ARGS(&container)));
        check("Load", container->Load(data.Get()));
        UINT32 parts = 0, dxil = UINT32_MAX;
        check("GetPartCount", container->GetPartCount(&parts));
        for (UINT32 i = 0; i < parts; ++i) {
            UINT32 kind = 0;
            check("GetPartKind", container->GetPartKind(i, &kind));
            if (kind == DXC_PART_ROOT_SIGNATURE) {
                if (!embedded) throw std::runtime_error("E embedded root signature");
                if (root) throw std::runtime_error("G duplicate root signature");
                check("GetPartContent", container->GetPartContent(i, &root));
            }
            if (kind != DXC_PART_DXIL) continue;
            if (dxil != UINT32_MAX) throw std::runtime_error("E duplicate DXIL part");
            dxil = i;
        }
        if (dxil == UINT32_MAX) throw std::runtime_error("E missing DXIL part");
        if (embedded && (!root || !root->GetBufferSize()))
            throw std::runtime_error("G missing embedded root signature");
        check("GetPartReflection", container->GetPartReflection(dxil, IID_PPV_ARGS(&shader)));
        check("GetDesc", shader->GetDesc(&desc));
        const auto type = D3D12_SHVER_GET_TYPE(desc.Version);
        if (D3D12_SHVER_GET_MAJOR(desc.Version) != 6 ||
            !((stage == 'v' && type == D3D12_SHVER_VERTEX_SHADER) ||
              (stage == 'p' && type == D3D12_SHVER_PIXEL_SHADER) ||
              (stage == 'c' && type == D3D12_SHVER_COMPUTE_SHADER)))
            throw std::runtime_error("E shader stage or model mismatch");
        return result;
    }

public:
    ECounts read(const std::vector<unsigned char>& blob, char stage) const {
        const auto state = inspect(blob, stage, false);
        const auto& shader = state.shader;
        const auto& desc = state.desc;
        ECounts masks{};
        for (UINT i = 0; i < desc.BoundResources; ++i) {
            D3D12_SHADER_INPUT_BIND_DESC b{};
            check("GetResourceBindingDesc", shader->GetResourceBindingDesc(i, &b));
            if (b.Space || b.BindPoint >= 3 || !b.BindCount || b.BindCount > 3 - b.BindPoint)
                throw std::runtime_error("E register space or range outside fixture");
            unsigned* mask;
            switch (b.Type) {
            case D3D_SIT_TEXTURE:
            case D3D_SIT_STRUCTURED: mask = &masks.srv; break;
            case D3D_SIT_SAMPLER: mask = &masks.sampler; break;
            case D3D_SIT_UAV_RWTYPED:
            case D3D_SIT_UAV_RWSTRUCTURED: mask = &masks.uav; break;
            case D3D_SIT_CBUFFER: mask = &masks.cb; break;
            default: throw std::runtime_error("E unsupported resource type");
            }
            unsigned bits = ((1u << b.BindCount) - 1u) << b.BindPoint;
            if (*mask & bits) throw std::runtime_error("E overlapping registers");
            *mask |= bits;
        }
        return {count(masks.srv), count(masks.sampler), count(masks.uav), count(masks.cb)};
    }

    // The D fixture contract is deliberately narrower than D3D12 linkage rules.
    // A compatible pair is a candidate only. It need never be used together.
    void validatePair(const std::vector<unsigned char>& vs,
                      const std::vector<unsigned char>& ps) const {
        const auto v = inspect(vs, 'v', true);
        const auto p = inspect(ps, 'p', true);
        if (v.root->GetBufferSize() != p.root->GetBufferSize() ||
            std::memcmp(v.root->GetBufferPointer(), p.root->GetBufferPointer(),
                        v.root->GetBufferSize()) != 0)
            throw std::runtime_error("G incompatible embedded roots");
        if (v.desc.BoundResources || p.desc.BoundResources ||
            v.desc.InputParameters != 4 || v.desc.OutputParameters != 3 ||
            p.desc.InputParameters < 2 || p.desc.InputParameters > 3 ||
            p.desc.OutputParameters != 1)
            throw std::runtime_error("G unexpected D fixture interface");

        using Param = D3D12_SIGNATURE_PARAMETER_DESC;
        static bool logged = false; // the fixture checker is single-threaded
        auto parameter = [&](const Reflection& r, bool input, UINT i) {
            Param d{};
            check("signature parameter", input ? r.shader->GetInputParameterDesc(i, &d)
                                                : r.shader->GetOutputParameterDesc(i, &d));
            if (!d.SemanticName || d.Stream || d.ComponentType != D3D_REGISTER_COMPONENT_FLOAT32)
                throw std::runtime_error("G signature type or stream");
            if (!logged) std::printf("G PARAM %s %s %s%u reg=%u system=%u mask=%u readWrite=%u\n",
                 &r == &v ? "VS" : "PS", input ? "in" : "out", d.SemanticName,
                 d.SemanticIndex,d.Register,unsigned(d.SystemValueType),unsigned(d.Mask),unsigned(d.ReadWriteMask));
            // DXC reports components read on input but never written on output.
            if (!input && (d.ReadWriteMask & d.Mask))
                throw std::runtime_error("G unwritten output components");
            return d;
        };
        constexpr unsigned inputMask[]{7, 3, 15, 3}; // float3, float2, UNORM8x4, float2
        unsigned inputs = 0;
        for (UINT i = 0; i < v.desc.InputParameters; ++i) {
            const auto d = parameter(v, true, i);
            const UINT n = d.SemanticIndex;
            if (_stricmp(d.SemanticName, "ATTRIBUTE") || n >= 4 || (inputs & (1u << n)) ||
                d.SystemValueType != D3D_NAME_UNDEFINED || d.Mask != inputMask[n] ||
                d.ReadWriteMask != d.Mask)
                throw std::runtime_error("G ATTRIBUTE input mismatch");
            inputs |= 1u << n;
        }
        const auto out = parameter(p, false, 0);
        if (_stricmp(out.SemanticName, "SV_TARGET") || out.SemanticIndex || out.Register ||
            out.SystemValueType != D3D_NAME_TARGET || out.Mask != 15)
            throw std::runtime_error("G SV_TARGET0 mismatch");

        auto varying = [](const Param& d) -> unsigned {
            if (d.SemanticIndex == 0) {
                if (!_stricmp(d.SemanticName, "SV_POSITION")) return 0;
                if (!_stricmp(d.SemanticName, "COLOR")) return 1;
                if (!_stricmp(d.SemanticName, "TEXCOORD")) return 2;
            }
            throw std::runtime_error("G varying semantic mismatch");
        };
        Param outputs[3]{};
        for (UINT i = 0; i < v.desc.OutputParameters; ++i) {
            const auto d = parameter(v, false, i);
            const auto k = varying(d);
            if (outputs[k].SemanticName || d.Mask != (k == 2 ? 3 : 15) ||
                d.SystemValueType != (k == 0 ? D3D_NAME_POSITION : D3D_NAME_UNDEFINED))
                throw std::runtime_error("G vertex output mismatch");
            outputs[k] = d;
        }
        unsigned linked = 0;
        for (UINT i = 0; i < p.desc.InputParameters; ++i) {
            const auto d = parameter(p, true, i);
            const auto k = varying(d);
            const auto& src = outputs[k];
            // D's PS does not read SV_Position. DXC may retain it with no reads.
            if ((linked & (1u << k)) || d.SystemValueType != src.SystemValueType ||
                d.Mask != src.Mask || (d.ReadWriteMask && d.Register != src.Register) ||
                (k != 0 && d.ReadWriteMask != d.Mask))
                throw std::runtime_error("G varying linkage mismatch");
            linked |= 1u << k;
        }
        logged = true;
        if ((linked & 6u) != 6u) throw std::runtime_error("G missing active varyings");
    }
};
