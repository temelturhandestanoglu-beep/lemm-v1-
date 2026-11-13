#pragma once
// Lemmylevni Edition: a small in-game panel for the settings in lemmy_settings.hpp, over the swap chain the game (or
// OpenNR's 32-bit host, OptiScalerDx9Host.exe) presents: Ctrl+F12 opens and closes it, Up/Down pick a line, Left/Right
// change it. Keys only: in the 32-bit route the window the frames are shown in belongs to the game's process, so this
// process polls the keyboard (as OptiScaler's own input layer does there) and takes no mouse. The keys are not taken
// from the game.
//
// DXGI's IDXGISwapChain::Present and Present1 are hooked (MinHook) where dlssnr-amd\nr_present_probe.exe (DLSSNR-AMD's)
// finds them in a process of its own; drawn on D3D11 swap chains (the 32-bit host's, and D3D11 games').
#include <string>

namespace lemmy::panel
{
// Once a process: the probe and the hooks, on a thread of their own. `folder` is the DLL's (dlssnr-amd\ beside it).
void Install(const std::string& folder);

// What the panel shows besides the settings, from the frames (MochizukiNrRuntime.cpp, PrepareFrame).
// network: 0 CC_SMALL_FP8, 1 CC_SMALL_FP8_EXPERIMENTAL, 2 CC_SILVER_AARDWOLD (310.8), 3 its int4 mixed.
void SetStatus(int network, uint32_t passes, float networkMs, float networkMsP95);
} // namespace lemmy::panel
