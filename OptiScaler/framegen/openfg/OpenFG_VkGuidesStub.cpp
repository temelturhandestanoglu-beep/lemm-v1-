// Lemmylevni 1.1.8: OpenNR's OpenFG_VkGuides.cpp compiles the FidelityFX SDK v2.4 optical flow as SPIR-V
// (tools/gen_ffx_opticalflow.ps1 with the Vulkan SDK's dxc), which this build does not carry. Without it the Vulkan
// final-image / native OpenFG routes report the guides as unavailable; the D3D12 routes are unaffected.
#include "pch.h"
#include "OpenFG_VkGuides.h"

namespace OpenFG
{
struct VkGuides::State
{
};

VkGuides::VkGuides() = default;
VkGuides::~VkGuides() = default;
bool VkGuides::Create(VkPhysicalDevice, VkDevice, PFN_vkGetDeviceProcAddr, uint32_t, uint32_t) { return false; }
void VkGuides::Destroy() {}
bool VkGuides::Record(VkCommandBuffer, VkImageView, VkImageLayout) { return false; }
bool VkGuides::SceneCut() const { return false; }
bool VkGuides::Failed() const { return true; }
const char* VkGuides::Status() const { return "Vulkan optical-flow guides are not in this build (Lemmylevni 1.1.8)"; }
VkImage VkGuides::Motion() const { return VK_NULL_HANDLE; }
VkImage VkGuides::Depth() const { return VK_NULL_HANDLE; }
VkImageView VkGuides::MotionView() const { return VK_NULL_HANDLE; }
VkImageView VkGuides::DepthView() const { return VK_NULL_HANDLE; }
} // namespace OpenFG
