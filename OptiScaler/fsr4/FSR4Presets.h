#pragma once

#include "SysUtils.h"

// Overrides the FSR 4 preset, the network weights tuned for a specific upscale ratio
//
// FSR 4 picks the preset in its dispatch from the upscale ratio and passes it to the function that creates the
// network. The optional override is available only for modules with one verified call.
// The SDK upscaler and the driver may expose different capabilities in the same process.
class FSR4Presets
{
  public:
    // Safe to call more than once for the same module
    static void Hook(HMODULE module);

    static bool IsModuleHooked(HMODULE module);
};
