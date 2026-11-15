#pragma once

#include "SysUtils.h"
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <memory>

class IFGFeature;
namespace DlssNr::LegacyFrame { struct SourceStamp; }

namespace MenuOverlayDx
{
ID3D12GraphicsCommandList* MenuCommandList();
// Resize callers must stop on failure: menu backbuffer references are still held.
HRESULT CleanupRenderTarget(bool clearQueue, HWND hWnd);
// nativeOwner is the caller's retained native swapchain key, identical across
// Present/Present1 interface aliases. A missing owner returns E_POINTER; callers
// must not interpret a capture error as absence of resources.
// A captured ticket names only this source's current renderer resources. It is
// retired only by successful native resource cleanup, never by source mismatch.
struct RenderTargetGeneration;
HRESULT CaptureRenderTargetGeneration(IUnknown* nativeOwner,
                                      std::shared_ptr<RenderTargetGeneration>& generation);
HRESULT CleanupRenderTargetGeneration(const std::shared_ptr<RenderTargetGeneration>& generation);
// Completion preflight for callers that change FG state before cleanup.
HRESULT PrepareRenderTargetCleanup(bool clearQueue);
// While held, Present draws nothing and creates no render targets, so a swapchain can be resized from another thread.
void HoldForResize(bool hold);
// pSwapChain is the interface used to render; nativeOwner is the stable lifetime key.
void Present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags,
             const DXGI_PRESENT_PARAMETERS* pPresentParameters, IUnknown* pDevice, HWND hWnd, bool isUWP,
             IUnknown* nativeOwner, ID3D12Resource* sceneDepth = nullptr);
// Final-image NR on a native D3D12 game's frame at the frame generation swapchain's Present, before
// frame generation reads it, and the optical-flow motion and depth for XeFG.
void FinalImageFrameGen(IDXGISwapChain* fgSwapChain, IFGFeature* sourceLease = nullptr);
// The game's present into frame generation is about to start, or has returned, with final-image NR on D3D12.
void FrameGenerationPresent();
void FrameGenerationReturned(DlssNr::LegacyFrame::SourceStamp source);
void DiscardFrameGenerationTiming();
// Called before the swapchain frame generation presents to is locked: spaces XeFG's own presents while the final image
// generates frames.
void SpaceFrameGenerationPresent(UINT flags);
// From the game's thread, on each frame final-image XeFG generates (D3D12 and D3D11 through D3D12): XeFG's presents are
// spaced for the next quarter second and the pacing hooks only forward, unless XeFG\ExtraPacing=true.
void SpaceFrameGeneration();
void ApplyThemeStyle();
} // namespace MenuOverlayDx
