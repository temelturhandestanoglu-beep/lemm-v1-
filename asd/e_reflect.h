#pragma once
// Reflection for the lab's rootless SM6 fixtures. Only the four dense space0
// ranges can be reconstructed from counts alone. Reject any other layout.
#include <windows.h>
#include <d3d12shader.h>
#include <dxcapi.h>
#include <wrl/client.h>
#include <bit>
#include <cstdint>
#include <cstdio>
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

    ECounts read(const std::vector<unsigned char>& blob, char stage) const {
        using Microsoft::WRL::ComPtr;
        if (blob.empty() || blob.size() > UINT32_MAX)
            throw std::runtime_error("E invalid container size");
        ComPtr<IDxcBlobEncoding> data;
        check("CreateBlobFromPinned", utils->CreateBlobFromPinned(
              blob.data(), static_cast<UINT32>(blob.size()), DXC_CP_ACP, &data));
        ComPtr<IDxcContainerReflection> container;
        check("IDxcContainerReflection", create(CLSID_DxcContainerReflection, IID_PPV_ARGS(&container)));
        check("Load", container->Load(data.Get()));
        UINT32 parts = 0, dxil = UINT32_MAX;
        check("GetPartCount", container->GetPartCount(&parts));
        for (UINT32 i = 0; i < parts; ++i) {
            UINT32 kind = 0;
            check("GetPartKind", container->GetPartKind(i, &kind));
            if (kind == DXC_PART_ROOT_SIGNATURE) throw std::runtime_error("E embedded root signature");
            if (kind != DXC_PART_DXIL) continue;
            if (dxil != UINT32_MAX) throw std::runtime_error("E duplicate DXIL part");
            dxil = i;
        }
        if (dxil == UINT32_MAX) throw std::runtime_error("E missing DXIL part");
        ComPtr<ID3D12ShaderReflection> shader;
        check("GetPartReflection", container->GetPartReflection(dxil, IID_PPV_ARGS(&shader)));
        D3D12_SHADER_DESC desc{};
        check("GetDesc", shader->GetDesc(&desc));
        const auto type = D3D12_SHVER_GET_TYPE(desc.Version);
        if (D3D12_SHVER_GET_MAJOR(desc.Version) != 6 ||
            !((stage == 'v' && type == D3D12_SHVER_VERTEX_SHADER) ||
              (stage == 'p' && type == D3D12_SHVER_PIXEL_SHADER) ||
              (stage == 'c' && type == D3D12_SHVER_COMPUTE_SHADER)))
            throw std::runtime_error("E shader stage or model mismatch");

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
};
