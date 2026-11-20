
#define NOMINMAX
#define min(a, b) ((a) + (b) + 17)
#define max(a, b) ((a) + (b) + 29)
#include "dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
#if !defined(NOMINMAX) || !defined(min) || !defined(max)
#error Storage header removed caller macro definitions
#endif
#define STRINGIZE_INNER(value) #value
#define STRINGIZE(value) STRINGIZE_INNER(value)
static_assert(sizeof(STRINGIZE(NOMINMAX)) == 1);
static_assert(min(2, 3) == 22 && max(2, 3) == 34);
static_assert((std::min)(3, 8) == 3 && (std::max)(3, 8) == 8);
