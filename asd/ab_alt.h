#pragma once
// Alternate root experiment. Reference settings from Microsoft MiniEngine.
// Copyright (c) Microsoft. All rights reserved. MIT License. See NOTICE.
namespace ab {
using Blob = std::vector<unsigned char>;

inline Blob serialize(const D3D12_ROOT_SIGNATURE_DESC& d) {
    ComPtr<ID3DBlob> data, error;
    require_ok("AB serialize 1.0", D3D12SerializeRootSignature(&d,
        D3D_ROOT_SIGNATURE_VERSION_1_0, &data, &error));
    const auto p = static_cast<const unsigned char*>(data->GetBufferPointer());
    return Blob(p, p + data->GetBufferSize());
}

// Independent oracle for Display.cpp. No deserialization or shader inputs.
inline Blob runtime_root() {
    D3D12_DESCRIPTOR_RANGE ranges[] = {
        {D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND},
        {D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND}
    };
    D3D12_ROOT_PARAMETER args[4]{};
    args[0].ParameterType = args[3].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    args[0].DescriptorTable = {1, &ranges[0]};
    args[3].DescriptorTable = {1, &ranges[1]};
    args[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
    args[1].Constants = {0, 0, 6};
    args[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV;
    args[2].Descriptor = {2, 0};
    args[2].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
    D3D12_STATIC_SAMPLER_DESC samplers[2]{};
    for (UINT i = 0; i != 2; ++i) {
        auto& s = samplers[i];
        s.ShaderRegister = i;
        s.Filter = i ? D3D12_FILTER_MIN_MAG_MIP_POINT : D3D12_FILTER_MIN_MAG_MIP_LINEAR;
        s.AddressU = s.AddressV = s.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        s.MaxAnisotropy = 16;
        s.ComparisonFunc = static_cast<D3D12_COMPARISON_FUNC>(0); // NONE
        s.BorderColor = D3D12_STATIC_BORDER_COLOR_OPAQUE_WHITE;
        s.MaxLOD = D3D12_FLOAT32_MAX;
    }
    return serialize({4, args, 2, samplers, D3D12_ROOT_SIGNATURE_FLAG_NONE});
}

// Candidate from the embedded signature, with a preselected sampler policy.
// Does not infer the engine policy from shader code. Never bind in an application.
inline void alternate() {
    std::ifstream f("ab-input.rs", std::ios::binary | std::ios::ate);
    const std::streamoff n = f.tellg();
    asd_gc::require(n >= 32 && n <= 65536, "AB root size");
    Blob input(static_cast<size_t>(n));
    f.seekg(0);
    if (!f.read(reinterpret_cast<char*>(input.data()), n)) throw std::runtime_error("AB root read");
    ComPtr<ID3D12VersionedRootSignatureDeserializer> reader;
    require_ok("AB deserialize", D3D12CreateVersionedRootSignatureDeserializer(
        input.data(), input.size(), IID_PPV_ARGS(&reader)));
    const D3D12_VERSIONED_ROOT_SIGNATURE_DESC* v = nullptr;
    require_ok("AB convert", reader->GetRootSignatureDescAtVersion(D3D_ROOT_SIGNATURE_VERSION_1_0, &v));
    auto d = v->Desc_1_0;
    asd_gc::require(d.NumStaticSamplers > 0 && d.NumStaticSamplers <= 16, "AB sampler count");
    std::vector<D3D12_STATIC_SAMPLER_DESC> samplers(d.pStaticSamplers, d.pStaticSamplers+d.NumStaticSamplers);
    for (auto& s : samplers) {
        asd_gc::require(s.AddressU == D3D12_TEXTURE_ADDRESS_MODE_CLAMP &&
            s.AddressV == s.AddressU && s.AddressW == s.AddressU &&
            (s.Filter == D3D12_FILTER_MIN_MAG_MIP_LINEAR || s.Filter == D3D12_FILTER_MIN_MAG_MIP_POINT),
            "AB sampler outside profile");
        std::printf("AB sampler reg=%u comparison=%u anisotropy=%u border=%u\n", s.ShaderRegister,
                    unsigned(s.ComparisonFunc), s.MaxAnisotropy, unsigned(s.BorderColor));
        s.ComparisonFunc = static_cast<D3D12_COMPARISON_FUNC>(0);
        s.MaxAnisotropy = 16;
        s.BorderColor = D3D12_STATIC_BORDER_COLOR_OPAQUE_WHITE;
        s.MinLOD = 0;
        s.MaxLOD = D3D12_FLOAT32_MAX;
        s.MipLODBias = 0;
    }
    d.pStaticSamplers = samplers.data();
    const auto bytes = serialize(d);
    std::ofstream out("ab-alt.rs", std::ios::binary);
    out.write(reinterpret_cast<const char*>(bytes.data()), bytes.size());
    out.close();
    if (!out) throw std::runtime_error("AB alternate file");
    std::printf("AB alternative from=%u to=1 bytes=%zu device=0\n",
        unsigned(reader->GetUnconvertedRootSignatureDesc()->Version), bytes.size());
}
} // namespace ab
