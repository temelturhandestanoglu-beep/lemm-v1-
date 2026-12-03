#pragma once
// 1.1.7.1 (upstream 0753c44a / Util::IsOverlaySwapchain): an overlay creates a
// tiny swapchain. A zero width or height is not tiny: DXGI takes the window's
// client size for it. Game swapchains created 0x0 were skipped as overlays.
namespace Lemmylevni::Overlay
{
constexpr bool TinySwapchain(unsigned width, unsigned height)
{
    return (width != 0 && width < 100) || (height != 0 && height < 100);
}
}
