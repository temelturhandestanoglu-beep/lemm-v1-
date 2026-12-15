#include <dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h>
#include <type_traits>
#include <cstdio>
#include <cstddef>
static_assert(std::is_standard_layout_v<MochizukiNrFrameInfo>);
static_assert(MZ_NR_ABI_VERSION == 1);
static_assert(MZ_NR_CREATE_FLAG_ZERO_OUTPUT_FALLBACK == 1);
static_assert(MZ_NR_CREATE_FLAG_ACO == 2);
static_assert(MZ_NR_FRAME_FLAG_TEMPORAL == 8);
int main()
{
    std::printf("Mochizuki ABI sizes %zu %zu %zu\n", sizeof(MochizukiNrApi), sizeof(MochizukiNrFrameInfo),
                sizeof(MochizukiNrCreateInfo));
}
