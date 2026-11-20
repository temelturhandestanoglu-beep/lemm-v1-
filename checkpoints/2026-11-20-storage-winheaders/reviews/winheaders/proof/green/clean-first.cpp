
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if defined(NOMINMAX) || defined(min) || defined(max)
#error Storage header leaked Win32 configuration or min/max macros
#endif
#include "dlssnr/backend/LemmylevniControlsSettings.h"
static_assert(std::min(3, 8) == 3 && std::max(3, 8) == 8);
