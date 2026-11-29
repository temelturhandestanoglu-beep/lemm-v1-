#include "pch.h"

#define OPTISCALER_BUILD_METADATA
#include "resource.h"

#include "BuildInfo.h"
#if !defined(_DEBUG) && __has_include("resource_build_revision.h")
#include "resource_build_revision.h"
#else
#define OPTI_SOURCE_REVISION "unknown"
#endif

namespace BuildInfo
{
const char* ProductName() { return VER_PRODUCT_NAME; }

const char* ProductVersion() { return VER_PRODUCT_VERSION_STR; }
const char* SourceRevision() { return OPTI_SOURCE_REVISION; }
} // namespace BuildInfo
