#pragma once

#include <d3d9.h>
#include "../../tools/dx9-x86/d3d9_scene_depth.h"

// D3D9 frames for the final-image NR and XeFG. A classic D3D9 device cannot share a texture, so there each frame
// crosses to D3D12 through system memory; a D3D9Ex device shares it with D3D12. Without frame generation the
// processed frame goes back into the D3D9 backbuffer and the menu is drawn there. With XeFG chosen at startup
// (FGInput upscaler, FGOutput XeFG) a D3D12 XeFG swapchain takes over the game window, as the D3D11 route does, and
// the D3D9 Present is skipped.
namespace Dx9WithDx12
{
// Returns true when the frame went out through the D3D12 swapchain.
bool Present(IDirect3DDevice9* device, IDirect3DSwapChain9* chain, HWND overrideWindow);
// Releases the default-pool objects, which a device Reset requires, and the XeFG swapchain before exclusive
// fullscreen.
void BeforeReset(IDirect3DDevice9* device, const D3DPRESENT_PARAMETERS* params);
// Lemmylevni 1.3.1: the game's scene depth for the guides (INTZ depth buffers; D3D9_Proxy.cpp's hooks feed it), wanted
// with final-image XeFG and [DlssNr] SceneDepth.
d3d9depth::SceneDepth& SceneDepth();
bool DepthWanted();
} // namespace Dx9WithDx12
