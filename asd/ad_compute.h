#pragma once
// MiniEngine/Core at the revision in NOTICE. Microsoft (MIT).
// CI-only experiment. The engine witness and the candidate intentionally have
// separate implementations. Neither binds a signature to a running program.
namespace ad {

// Source order of the 20 compute programs in ab_source.prepare(). The caller
// must verify that order. This side never inspects any embedded signature.
inline ab::Blob engine_root(unsigned index) {
    D3D12_ROOT_PARAMETER p[5]{};
    D3D12_DESCRIPTOR_RANGE ranges[2]{};
    D3D12_STATIC_SAMPLER_DESC s[3]{};
    UINT params = 4, count = 0;
    auto constants = [&](UINT slot, UINT reg, UINT words) {
        p[slot].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        p[slot].Constants = {reg, 0, words};
    };
    auto table = [&](UINT slot, UINT k, D3D12_DESCRIPTOR_RANGE_TYPE kind, UINT n) {
        ranges[k] = {kind, n, 0, 0, D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND};
        p[slot].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        p[slot].DescriptorTable = {1, &ranges[k]};
    };
    auto cbv = [&](UINT slot) {
        p[slot].ParameterType = D3D12_ROOT_PARAMETER_TYPE_CBV;
        p[slot].Descriptor = {1, 0};
    };
    // RootSignature.cpp:33-85,155-158, SamplerManager.h:26-39 and
    // GraphicsCommon.cpp:128-147. Visibility ALL and space 0 throughout.
    auto sampler = [&](D3D12_FILTER filter, D3D12_TEXTURE_ADDRESS_MODE mode) {
        auto& a = s[count];
        a.ShaderRegister = count++;
        a.Filter = filter;
        a.AddressU = a.AddressV = a.AddressW = mode;
        a.MaxAnisotropy = 16;
        a.ComparisonFunc = static_cast<D3D12_COMPARISON_FUNC>(0);
        a.BorderColor = mode == D3D12_TEXTURE_ADDRESS_MODE_BORDER
            ? D3D12_STATIC_BORDER_COLOR_TRANSPARENT_BLACK : D3D12_STATIC_BORDER_COLOR_OPAQUE_WHITE;
        a.MaxLOD = D3D12_FLOAT32_MAX;
    };
    switch (index) {
    case 0: case 1: case 11: case 17: // SSAO.cpp:89-107
        params = 5;
        constants(0, 0, 4);
        cbv(1);
        table(2, 0, D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 5);
        table(3, 1, D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 5);
        p[4].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV;
        p[4].Descriptor = {5, 0};
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_CLAMP);
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_BORDER);
        break;
    case 2: case 3: case 4: case 5: case 6: // BitonicSort.cpp:53-71
        constants(0, 0, 2);
        table(1, 0, D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1);
        table(2, 1, D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1);
        constants(3, 1, 2);
        break;
    case 7: case 10: case 12: case 13: case 14: case 19: // PostEffects.cpp:126-162
        constants(0, 0, 5);
        table(1, 0, D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 4);
        table(2, 1, D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 4);
        cbv(3);
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_CLAMP);
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_BORDER);
        break;
    case 8: case 9: case 15: case 16: case 18: // GraphicsCommon.cpp:265-284
        // TemporalEffects.cpp:59-67 and MotionBlur.cpp:52-80 also use g_CommonRS.
        constants(0, 0, 4);
        table(1, 0, D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 10);
        table(2, 1, D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 10);
        cbv(3);
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_CLAMP);
        sampler(D3D12_FILTER_MIN_MAG_MIP_POINT, D3D12_TEXTURE_ADDRESS_MODE_BORDER);
        sampler(D3D12_FILTER_MIN_MAG_MIP_LINEAR, D3D12_TEXTURE_ADDRESS_MODE_BORDER);
        break;
    default:
        throw std::runtime_error("AD unknown compute slot");
    }
    return ab::serialize({params, p, count, count ? s : nullptr, D3D12_ROOT_SIGNATURE_FLAG_NONE});
}

// Only use complete, trusted DXC root containers from the pinned sample.
// This transformation is a profile hypothesis, not a general inference rule.
inline ab::Blob convert(const ab::Blob& embedded) {
    using asd_gc::require;
    require(embedded.size() >= 32 && embedded.size() <= 65536, "AD root size");
    ComPtr<ID3D12VersionedRootSignatureDeserializer> reader;
    require_ok("AD deserialize", D3D12CreateVersionedRootSignatureDeserializer(
        embedded.data(), embedded.size(), IID_PPV_ARGS(&reader)));
    const auto* raw = reader->GetUnconvertedRootSignatureDesc();
    require(raw && (raw->Version == D3D_ROOT_SIGNATURE_VERSION_1_0 ||
                    raw->Version == D3D_ROOT_SIGNATURE_VERSION_1_1), "AD version");
    // Reject unsupported flags before a 1.0 downgrade would erase them.
    if (raw->Version == D3D_ROOT_SIGNATURE_VERSION_1_1) {
        const auto& d = raw->Desc_1_1;
        require(d.NumParameters == 4 && d.pParameters, "AD versioned parameter count");
        for (UINT i = 0; i < 4; ++i) {
            const auto& p = d.pParameters[i];
            if (p.ParameterType == D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE) {
                const auto& t = p.DescriptorTable;
                require(t.NumDescriptorRanges == 1 && t.pDescriptorRanges &&
                        t.pDescriptorRanges[0].Flags == D3D12_DESCRIPTOR_RANGE_FLAG_NONE, "AD range flags");
            } else if (p.ParameterType == D3D12_ROOT_PARAMETER_TYPE_CBV) {
                require(p.Descriptor.Flags == D3D12_ROOT_DESCRIPTOR_FLAG_NONE, "AD CBV flags");
            } else {
                require(p.ParameterType == D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS, "AD parameter type");
            }
        }
    }
    const D3D12_VERSIONED_ROOT_SIGNATURE_DESC* v = nullptr;
    require_ok("AD convert", reader->GetRootSignatureDescAtVersion(D3D_ROOT_SIGNATURE_VERSION_1_0, &v));
    require(v && v->Version == D3D_ROOT_SIGNATURE_VERSION_1_0, "AD conversion result");
    auto d = v->Desc_1_0;
    require(d.Flags == D3D12_ROOT_SIGNATURE_FLAG_NONE && d.NumParameters == 4 && d.pParameters &&
            d.NumStaticSamplers <= 3 && (!d.NumStaticSamplers || d.pStaticSamplers), "AD root shape");
    D3D12_ROOT_PARAMETER p[5]{};
    for (UINT i = 0; i < 4; ++i) {
        p[i] = d.pParameters[i];
        require(p[i].ShaderVisibility == D3D12_SHADER_VISIBILITY_ALL, "AD visibility");
    }
    auto constants = [&](UINT slot, UINT reg, UINT words) {
        const auto& a = p[slot];
        return a.ParameterType == D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS &&
            a.Constants.ShaderRegister == reg && !a.Constants.RegisterSpace &&
            a.Constants.Num32BitValues == words;
    };
    auto cbv = [&](UINT slot) {
        const auto& a = p[slot];
        return a.ParameterType == D3D12_ROOT_PARAMETER_TYPE_CBV &&
            a.Descriptor.ShaderRegister == 1 && !a.Descriptor.RegisterSpace;
    };
    auto table = [&](UINT slot, D3D12_DESCRIPTOR_RANGE_TYPE kind, UINT n) {
        const auto& a = p[slot];
        if (a.ParameterType != D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE ||
            a.DescriptorTable.NumDescriptorRanges != 1 || !a.DescriptorTable.pDescriptorRanges) return false;
        const auto& r = a.DescriptorTable.pDescriptorRanges[0];
        return r.RangeType == kind && r.NumDescriptors == n && !r.BaseShaderRegister &&
            !r.RegisterSpace && r.OffsetInDescriptorsFromTableStart == D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND;
    };
    constexpr auto srv = D3D12_DESCRIPTOR_RANGE_TYPE_SRV, uav = D3D12_DESCRIPTOR_RANGE_TYPE_UAV;
    const bool sort = !d.NumStaticSamplers && constants(0,0,2) && table(1,srv,1) &&
        table(2,uav,1) && constants(3,1,2);
    const bool common = d.NumStaticSamplers == 3 && constants(0,0,4) && table(1,srv,10) &&
        table(2,uav,10) && cbv(3);
    const bool post = d.NumStaticSamplers == 2 && constants(0,0,5) && table(1,uav,4) &&
        table(2,srv,4) && cbv(3);
    const bool ssao = d.NumStaticSamplers == 2 && constants(0,0,4) && cbv(1) &&
        table(2,uav,5) && table(3,srv,5);
    require(sort || common || post || ssao, "AD unknown compute profile");

    D3D12_STATIC_SAMPLER_DESC s[3]{};
    for (UINT i = 0; i < d.NumStaticSamplers; ++i) {
        auto& a = s[i];
        a = d.pStaticSamplers[i];
        const auto mode = i ? D3D12_TEXTURE_ADDRESS_MODE_BORDER : D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        const auto filter = common && i == 1 ? D3D12_FILTER_MIN_MAG_MIP_POINT : D3D12_FILTER_MIN_MAG_MIP_LINEAR;
        const auto color = i ? D3D12_STATIC_BORDER_COLOR_TRANSPARENT_BLACK : D3D12_STATIC_BORDER_COLOR_OPAQUE_WHITE;
        require(a.ShaderRegister == i && !a.RegisterSpace && a.ShaderVisibility == D3D12_SHADER_VISIBILITY_ALL &&
                a.Filter == filter && a.AddressU == mode && a.AddressV == mode && a.AddressW == mode &&
                a.BorderColor == color && a.MipLODBias == 0 && a.MinLOD == 0 && a.MaxLOD == D3D12_FLOAT32_MAX &&
                a.MaxAnisotropy == 16 && a.ComparisonFunc == D3D12_COMPARISON_FUNC_LESS_EQUAL,
                "AD unsupported embedded sampler");
        a.ComparisonFunc = static_cast<D3D12_COMPARISON_FUNC>(0);
    }
    // SSAORS.hlsli omits the engine's fifth parameter. This is known only
    // from the MiniEngine profile, never inferred from a binding at t5.
    if (ssao) {
        p[4].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV;
        p[4].Descriptor = {5, 0};
        d.NumParameters = 5;
    }
    d.pParameters = p;
    d.pStaticSamplers = d.NumStaticSamplers ? s : nullptr;
    return ab::serialize(d);
}
} // namespace ad
