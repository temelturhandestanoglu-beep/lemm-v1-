#include "pch.h"
#include <misc/Benchmark222.h>

#include "menu_overlay_gl.h"
#include "menu_overlay_base.h"

#include <Logger.h>
#include <State.h>
#include <hooks/GL_Hooks.h>

#include <imgui/imgui_impl_opengl3.h>

typedef const unsigned char*(WINAPI* PFN_glGetString)(unsigned int);

static bool _backend = false;
static uint32_t _generation = 0;
static uint32_t _unsupportedGeneration = 0;
static bool _visible = false;
static bool _loggedDraw = false;
static bool _loggedOpenDraw = false;

// Desktop GL 1.x has no shader backend. Do not leave a partially loaded ImGui GL table on a failed init.
static const char* GlslVersion()
{
    auto getString = (PFN_glGetString) GLHooks::GetProc("glGetString");
    auto version = getString != nullptr ? (const char*) getString(0x1F02) : nullptr; // GL_VERSION
    LOG_INFO("OpenGL menu: context version {}", version != nullptr ? version : "unknown");
    if (version != nullptr && version[0] == '1' && version[1] == '.')
        return nullptr;

    return version != nullptr && atoi(version) >= 3 ? "#version 130" : "#version 120";
}

bool MenuOverlayGl::NeedsContext(HWND hwnd)
{
    if (!Config::Instance()->OverlayMenu.value_or_default())
        return false;

    return !_backend || !MenuOverlayBase::IsInited() || MenuOverlayBase::Handle() != hwnd;
}

void MenuOverlayGl::Setup(HWND hwnd, uint32_t generation)
{
    if (MenuOverlayBase::IsInited() && (MenuOverlayBase::Handle() != hwnd || generation != _generation))
    {
        // Objects of an older OptiScaler context are left to it; only this context's can be deleted.
        if (_backend && generation == _generation)
            ImGui_ImplOpenGL3_Shutdown();

        _backend = false;
        MenuOverlayBase::Shutdown();
    }

    // A new overlay context gets a fresh capability check, even on the same window.
    if (generation != 0 && generation == _unsupportedGeneration)
        return;

    const auto glsl = GlslVersion();
    if (glsl == nullptr)
    {
        _unsupportedGeneration = generation;
        LOG_INFO("OpenGL menu: GL 1.x context, skipping renderer for generation {}", generation);
        return;
    }

    if (!MenuOverlayBase::IsInited())
        MenuOverlayBase::Init(hwnd, false);

    if (!MenuOverlayBase::IsInited() || _backend)
        return;

    _backend = ImGui_ImplOpenGL3_Init(glsl);
    _generation = generation;
    LOG_INFO("OpenGL menu: ImGui renderer {} for window {:X}", _backend ? "ready" : "failed", (size_t) hwnd);
}

bool MenuOverlayGl::Frame()
{
    if (!_backend || !MenuOverlayBase::IsInited())
        return false;


    if (LemmyBench222::meter.Active())
        LemmyBench222::GamePresent(MenuOverlayBase::Handle(), 4);
    const bool haveFrame = MenuOverlayBase::RenderMenu();

    if (MenuOverlayBase::IsVisible() != _visible)
    {
        _visible = !_visible;
        LOG_INFO("OpenGL menu: {}", _visible ? "opened" : "closed");
    }

    if (!haveFrame)
        return false;

    ImGui::Render();
    return true;
}

void MenuOverlayGl::Draw(uint32_t generation)
{
    // The backend's objects belong to an older context; Setup rebuilds them next frame.
    if (generation != _generation)
    {
        _backend = false;
        return;
    }

    auto drawData = ImGui::GetDrawData();
    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplOpenGL3_RenderDrawData(drawData);

    if (drawData != nullptr && drawData->CmdListsCount > 0 && (!_loggedDraw || (_visible && !_loggedOpenDraw)))
    {
        _loggedDraw = true;
        _loggedOpenDraw = _visible;
        LOG_INFO("OpenGL menu: frame drawn{}, {} draw lists, {} vertices", _visible ? " with the menu open" : "",
                 drawData->CmdListsCount, drawData->TotalVtxCount);
    }
}
