
#include <windows.h>
#if !defined(min) || !defined(max) || defined(NOMINMAX)
#error Probe requires the real Windows default macro state
#endif
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if !defined(min) || !defined(max) || defined(NOMINMAX)
#error Storage header changed the pre-existing Windows macro state
#endif
static_assert(min(3, 8) == 3 && max(3, 8) == 8);
static_assert((std::min)(3, 8) == 3 && (std::max)(3, 8) == 8);
