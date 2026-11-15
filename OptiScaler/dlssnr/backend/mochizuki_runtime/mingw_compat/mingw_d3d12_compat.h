#pragma once
// MinGW-w64's d3d12.h has no PFN_D3D12_SERIALIZE_ROOT_SIGNATURE, which Dear ImGui's D3D12 backend takes D3D12's
// serializer through. Force-included into imgui_impl_dx12.cpp (as DLSSNR-AMD's build does).
#include <d3d12.h>
#ifdef __MINGW32__
typedef HRESULT(WINAPI* PFN_D3D12_SERIALIZE_ROOT_SIGNATURE)(const D3D12_ROOT_SIGNATURE_DESC*, D3D_ROOT_SIGNATURE_VERSION,
                                                            ID3DBlob**, ID3DBlob**);
#endif
