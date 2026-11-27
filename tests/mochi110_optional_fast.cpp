#include "../third_party/mochizuki/windows/src/core/nr_runtime.hpp"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFast110.hpp"
#include <cassert>

int main() {
    using mochi110::optional_fast_failure;
    assert(optional_fast_failure(std::runtime_error("cannot open optional Fast shader")));
    assert(!optional_fast_failure(std::bad_alloc{}));
    assert(!optional_fast_failure(nrvk::HostMemoryError("vkMapMemory: VkResult=-5")));
    for (auto result : {VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_DEVICE_LOST})
        assert(!optional_fast_failure(nr::binary::VkFailure("fatal device/build error", result)));
    assert(optional_fast_failure(nr::binary::VkFailure("unsupported optional kernel", VK_ERROR_FEATURE_NOT_PRESENT)));
    auto lease = nr::OwnedBuildLease104::TryAcquire();
    std::atomic<bool> cancel{false}; bool lost = false;
    const nr::OwnedBuildScope104 scope(lease, &cancel, &lost);
    assert(optional_fast_failure(std::runtime_error("missing optional shader")));
    cancel = true;
    assert(!optional_fast_failure(std::runtime_error("stopped: the session is being destroyed")));
}
