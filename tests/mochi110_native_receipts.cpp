#define NR_EMBEDDED_OWNER 1
#include "third_party/mochizuki/windows/src/pe/nr_vk_receipts.hpp"
#include <cassert>

static int driver_waits = 0, fences_destroyed = 0, semaphores_destroyed = 0;
static VkResult wait_result = VK_NOT_READY;
extern "C" VKAPI_ATTR VkResult VKAPI_CALL vkWaitForFences(VkDevice, uint32_t, const VkFence*, VkBool32, uint64_t) {
    ++driver_waits; return wait_result;
}
extern "C" VKAPI_ATTR void VKAPI_CALL vkDestroyFence(VkDevice, VkFence, const VkAllocationCallbacks*) { ++fences_destroyed; }
extern "C" VKAPI_ATTR void VKAPI_CALL vkDestroySemaphore(VkDevice, VkSemaphore, const VkAllocationCallbacks*) { ++semaphores_destroyed; }

int main() {
    using namespace nr::pe::receipts;
    auto device = reinterpret_cast<VkDevice>(uintptr_t(1));
    auto failed = std::make_shared<Receipt>();
    failed->device = device; failed->fence = reinterpret_cast<VkFence>(uintptr_t(2)); failed->owned = true;
    submitted(failed);
    watch(device, reinterpret_cast<VkSemaphore>(uintptr_t(3)));
    end(device); // no idle proof supplied: must not manufacture one
    assert(!done(failed));
    assert(driver_waits == 0 && fences_destroyed == 0 && semaphores_destroyed == 0);
    auto completed = std::make_shared<Receipt>();
    completed->device = device; completed->fence = reinterpret_cast<VkFence>(uintptr_t(4)); completed->owned = true;
    submitted(completed);
    end(device, true);
    assert(done(completed));
    assert(fences_destroyed == 1 && !done(failed));
}
