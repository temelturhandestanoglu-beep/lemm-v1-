#include "pch.h"
#include "menu_overlay_base.h"
#include "menu_common.h"

#include <Config.h>
#include <State.h>
#include <dlssnr/FrameBeat219.h>
#include <framegen/IFGFeature_Dx12.h>
#include <framegen/openfg/OpenFG_Pacer.h>
#include <menu/input/input_system.h>
#include <Logger.h>
#include <resource.h>

// #include "imgui/imgui.h"
// #include "imgui/imgui_impl_win32.h"

HWND MenuOverlayBase::Handle() { return MenuCommon::Handle(); }

void MenuOverlayBase::Dx11Ready() { MenuCommon::Dx11Inited(); }

void MenuOverlayBase::Dx12Ready() { MenuCommon::Dx12Inited(); }

void MenuOverlayBase::VulkanReady() { MenuCommon::VulkanInited(); }

bool MenuOverlayBase::IsInited() { return MenuCommon::IsInited(); }

bool MenuOverlayBase::IsVisible() { return MenuCommon::IsVisible(); }

void MenuOverlayBase::Init(HWND InHandle, bool isUWP)
{
    if (!Config::Instance()->OverlayMenu.value_or_default())
        return;

    LOG_FUNC();
    MenuCommon::Init(InHandle, isUWP);
}

bool MenuOverlayBase::RenderMenu()
{
    if (!Config::Instance()->OverlayMenu.value_or_default())
        return false;

    return MenuCommon::RenderMenu();
}

void MenuOverlayBase::Present() { MenuCommon::Present(); }

void MenuOverlayBase::Shutdown() { MenuCommon::Shutdown(); }

void MenuOverlayBase::HideMenu() { MenuCommon::HideMenu(); }

void MenuOverlayBase::ApplyThemeStyle() { MenuCommon::ApplyThemeStyle(); }

// Read by tools/dx9-x86's 64-bit host after each Present it makes for a 32-bit D3D9 game, so the
// game side can hold the game's input while the menu is open. Bit 0: menu visible. Bit 1: frame
// generation active. Bit 2: OptiScaler wrapped a swap chain (its DXGI hooks are in place). Bit 3: the game side
// may let the game begin its frames later ([DlssNr] Game32LateStart).
extern "C" __declspec(dllexport) uint32_t OptiScalerOverlayState()
{
    uint32_t state = MenuCommon::IsVisible() ? 1u : 0u;
    auto fg = State::Instance().currentFG;
    if (fg != nullptr && fg->IsActive() && !fg->IsPaused())
    {
        state |= 2u;
        // Reserved ACK bits 4..7. Report the current output multiplier, including the FFX-fed
        // OpenFG pacer, as in the FPS overlay. Zero is unknown, not an inferred 2X.
        auto count = fg->GetInterpolatedFrameCount();
        if (count && OpenFG::PacerFed())
            if (const auto own = OpenFG::PacerOwnFrames())
                count = own;
        if (count < 15)
            state |= (count + 1u) << 4;
    }
    if (State::Instance().currentWrappedSwapchain != nullptr)
        state |= 4u;
    if (Config::Instance()->Game32LateStart.value_or_default())
        state |= 8u;
    return state;
}

// With bit 3 set, read by the same host after each Present: when the graphics card was free for the frame it presented and
// how long that frame had lain ready by then, in ticks of the performance counter. 0: NR did not take the frame.
extern "C" __declspec(dllexport) void OptiScalerFrameBeat(int64_t* freed, int64_t* ready)
{
    DlssNr::Beat219::Take(freed, ready);
    // The x86 host consumes the beat even when the OpenFG overlay delays a frame.
    // Mark menu samples as gaps. A real gameplay cooldown survives a gap, but menu
    // stalls cannot start another one. Re-measure spare time after closing the menu.
    if (State::Instance().openFgActive && MenuCommon::IsVisible())
        *freed = *ready = 0;
}

// The first of the two as it comes, on the presenting thread: the game side holds the game's next frame until then.
extern "C" __declspec(dllexport) void OptiScalerOnFrameBeat(void (*tell)(int64_t))
{
    DlssNr::Beat219::heard = tell;
}

// Text typed into the 32-bit game's window while the menu is open, passed on by the same host:
// OptiScaler cannot hook a window procedure in another process, so its text fields get it here.
extern "C" __declspec(dllexport) void OptiScalerAddText(const wchar_t* text, uint32_t count)
{
    if (text != nullptr)
        OptiInput::AddTextInput(text, count);
}
