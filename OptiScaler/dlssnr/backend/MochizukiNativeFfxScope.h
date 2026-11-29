#pragma once
#include <windows.h>

namespace nr::embedded {
inline bool IsPrivateNrCarrier(HMODULE module) {
    // Daniel's copy adapter shares an FFX basename with game providers. Its
    // context/dispatch hooks belong to the Daniel host, including while that
    // host is still starting. Inspect public markers without calling them.
    return module && GetProcAddress(module, "LemmylevniFfxCopyIdentity") &&
        GetProcAddress(module, "LemmylevniFfxCopyBind") &&
        GetProcAddress(module, "LemmylevniFfxCopyObserve");
}
}
