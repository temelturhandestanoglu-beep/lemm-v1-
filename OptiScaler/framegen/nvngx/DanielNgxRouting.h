#pragma once
#include <string_view>

namespace DanielNgxRouting
{
// NeuralHub's bootstrap redirects core NGX module lookup globally. Keep game
// calls on Opti's existing core (including parameter ownership and Mochi seams).
// The verified host and our explicit GetExport bypass keep their original API.
// The call-site checks ordinal pointers before passing a name here.
inline bool UseOpti(bool verifiedHostModule, bool verifiedHostCaller, const char* name)
{
    return verifiedHostModule && !verifiedHostCaller && name &&
           std::string_view(name).starts_with("NVSDK_NGX_");
}
}

