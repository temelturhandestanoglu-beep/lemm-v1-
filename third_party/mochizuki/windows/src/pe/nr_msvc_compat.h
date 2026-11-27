#pragma once
// The official PE route is built with MinGW; this target uses the retained MSVC Windows SDK.
#include <windows.h>
#include <rpcndr.h>
#ifdef small
#undef small
#endif
// The native menu is a separate ImGui instance. Keep upstream's embedded stb font
// rasterizer without changing the host menu's FreeType build configuration.
#if defined(NR_EMBEDDED_OWNER)
#include "imconfig.h"
#undef IMGUI_ENABLE_FREETYPE
#define IMGUI_ENABLE_STB_TRUETYPE
#endif
