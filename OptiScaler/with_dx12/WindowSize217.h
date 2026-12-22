#pragma once
// A swapchain may be resized to 0 x 0: "as large as its window". On the DX11 to DX12 bridge the game's own chain sits
// on a hidden 1x1 window (misc/HiddenWindow.h), so such a resize left the game with a one-pixel picture while the D3D12
// chain on the game's window took the right size. The size is found here before either chain is resized: the game's
// window where it is a real one, otherwise (minimized, hidden) the size the chain has now.
// The rule is that of janblade's OptiScaler-F5-DLSSNR-Multipass (pull request 486, kedaitinh12, GPL-3.0).
namespace WindowSize217
{
struct Size
{
    unsigned width = 0, height = 0;
};
constexpr unsigned kSmallestWindow = 16;

constexpr Size Resolve(Size asked, Size window, Size chain)
{
    const bool real = window.width >= kSmallestWindow && window.height >= kSmallestWindow;
    const Size full = real ? window : chain;
    return { asked.width ? asked.width : full.width, asked.height ? asked.height : full.height };
}
} // namespace WindowSize217
