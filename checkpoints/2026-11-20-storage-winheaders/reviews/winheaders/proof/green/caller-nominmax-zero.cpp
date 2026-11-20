
#define NOMINMAX 0
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#ifndef NOMINMAX
#error Caller NOMINMAX was removed
#endif
#if NOMINMAX != 0 || defined(min) || defined(max)
#error Caller NOMINMAX value changed or min/max leaked
#endif
#include "dlssnr/backend/LemmylevniControlsSettings.h"
static_assert(std::min(3, 8) == 3 && std::max(3, 8) == 8);
