//{{NO_DEPENDENCIES}}
// Microsoft Visual C++ generated include file.
// Used by OptiScaler.rc
//
#define VS_VERSION_INFO 1

// Next default values for new objects
//
#ifdef APSTUDIO_INVOKED
#ifndef APSTUDIO_READONLY_SYMBOLS
#define _APS_NEXT_RESOURCE_VALUE 101
#define _APS_NEXT_COMMAND_VALUE 40001
#define _APS_NEXT_CONTROL_VALUE 1001
#define _APS_NEXT_SYMED_VALUE 101
#endif
#endif

#define STRINGIZE_(s) #s
#define STRINGIZE(s) STRINGIZE_(s)

#define VER_MAJOR_VERSION 10
#define VER_MINOR_VERSION 0
#define VER_HOTFIX_VERSION 0
#define VER_BUILD_NUMBER 1

#define VER_DEV_RELEASE
// #define VER_PRE_RELEASE

// Fork display and PE versions. VER_MAJOR/MINOR/HOTFIX remain the upstream
// base used by the update check and NGX identification; they do not label our PE files.
#define VER_FORK_VERSION "1.1.4"
#define VER_FORK_RELEASE_BUILD "release-1.1.4"
#define VER_FORK_FILE_VERSION 1, 1, 4, 0
#define VER_FORK_LABEL VER_FORK_VERSION
#ifndef VER_FORK_TAG
#define VER_FORK_TAG "-lemmylevni"
#endif

#define VER_FILE_VERSION VER_FORK_FILE_VERSION
#define VER_FILE_VERSION_STR VER_FORK_VERSION
#define OPTI_VERSION STRINGIZE(VER_MAJOR_VERSION) "." STRINGIZE(VER_MINOR_VERSION) "." STRINGIZE(VER_HOTFIX_VERSION)

// Windows fixed versions are 1.1.3.0; both visible PE version strings are 1.1.3.
#define VER_PRODUCT_VERSION VER_FORK_FILE_VERSION
#define VER_PRODUCT_VERSION_STR VER_FORK_VERSION

#ifdef OPTISCALER_BUILD_METADATA
#ifdef _DEBUG
#define VER_BUILD_DATE "Debug Build"
#define VER_BUILD_COMMIT "Debug"
#else
#include "resource_build_date.h"
#include "resource_build_commit.h"
#endif // !_DEBUG

#ifdef VER_DEV_RELEASE
#define VER_DISPLAY_VERSION_STR VER_FORK_LABEL VER_FORK_TAG " (" VER_BUILD_COMMIT ") (" VER_BUILD_DATE ")"
#elif VER_PRE_RELEASE
#define VER_DISPLAY_VERSION_STR                                                                                        \
    VER_FORK_LABEL "-pre" STRINGIZE(VER_BUILD_NUMBER) VER_FORK_TAG " (" VER_BUILD_COMMIT ") (" VER_BUILD_DATE ")"
#else
#define VER_DISPLAY_VERSION_STR VER_FORK_LABEL VER_FORK_TAG " (" VER_BUILD_COMMIT ")"
#endif // VER_PRE_RELEASE

#define VER_PRODUCT_NAME "OptiScaler v" VER_DISPLAY_VERSION_STR
#endif // OPTISCALER_BUILD_METADATA
