#pragma once
#include "AmdMfgPolicy22.h"
#include <Util.h>

namespace LemmyAmd22
{
inline bool NativeWindows11(bool wine)
{
    static const bool supported = []
    {
        OSVERSIONINFOW os {};
        const bool known = Util::GetRealWindowsVersion(os);
        return Windows11Version(known, os.dwMajorVersion, os.dwMinorVersion, os.dwBuildNumber);
    }();
    return !wine && supported;
}
} // namespace LemmyAmd22
