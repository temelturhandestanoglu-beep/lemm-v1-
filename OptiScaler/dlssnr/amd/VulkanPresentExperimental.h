#pragma once

#include <vulkan/vulkan.h>
#include <vector>

namespace AmdVkPresent
{
void ProtectedPresent(const VkPresentInfoKHR& present);
VkPhysicalDevice LivePhysicalDevice(VkDevice device);
void Created(VkInstance instance, VkPhysicalDevice physicalDevice, VkDevice device, HWND hwnd,
             uint32_t graphicsFamily, std::vector<VkQueue> graphicsQueues, VkSwapchainKHR swapchain,
             const VkSwapchainCreateInfoKHR& description);
void Destroyed(VkDevice device, VkSwapchainKHR swapchain);
// Both return false only when the device is lost. Any other failure turns NR off and the frame still presents.
bool Process(VkQueue queue, VkPresentInfoKHR& present);
// After OptiScaler's overlay is drawn: XeFG presents that image with the generated frames.
bool PresentGenerated(VkPresentInfoKHR& present);
}
