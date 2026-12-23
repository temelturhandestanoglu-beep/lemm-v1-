#pragma once
#include <d3d12.h>

namespace DlssNr::Submission
{
// OpenNR 0.8.1's OpenFG calls ask for the list to hand to their runtime. Upstream takes Streamline's, ReShade's or our
// own wrapper off it for vkd3d-proton alone; this package is for Windows, where the list goes on as it came.
inline ID3D12GraphicsCommandList* InteropList(ID3D12GraphicsCommandList* list) { return list; }
} // namespace DlssNr::Submission
