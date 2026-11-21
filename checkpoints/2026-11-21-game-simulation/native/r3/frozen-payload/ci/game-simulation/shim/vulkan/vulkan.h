#pragma once
// Unused in the D3D12 driver. These types appear in IFGNvngx's Vulkan signatures.
struct VkInstance_T; using VkInstance = VkInstance_T*;
struct VkPhysicalDevice_T; using VkPhysicalDevice = VkPhysicalDevice_T*;
struct VkDevice_T; using VkDevice = VkDevice_T*;
struct VkCommandBuffer_T; using VkCommandBuffer = VkCommandBuffer_T*;
using PFN_vkGetInstanceProcAddr = void(*)();
using PFN_vkGetDeviceProcAddr = void(*)();
