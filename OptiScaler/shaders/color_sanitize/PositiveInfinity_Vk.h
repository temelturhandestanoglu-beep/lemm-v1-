#pragma once

#include <shaders/Shader_Vk.h>
#include "PositiveInfinityVkBytecode.h"

// One immutable descriptor set and output per retained command recording.
class PositiveInfinityVk final : public Shader_Vk
{
  public:
    PositiveInfinityVk(VkDevice device, VkPhysicalDevice physical)
        : Shader_Vk("FSR4 INT8 positive infinity", device, physical) {}

    ~PositiveInfinityVk() override
    {
        if (_descriptorPool) vkDestroyDescriptorPool(_device, std::exchange(_descriptorPool, {}), nullptr);
        if (_pipeline) vkDestroyPipeline(_device, std::exchange(_pipeline, {}), nullptr);
        if (_pipelineLayout) vkDestroyPipelineLayout(_device, std::exchange(_pipelineLayout, {}), nullptr);
        if (_descriptorSetLayout) vkDestroyDescriptorSetLayout(_device, std::exchange(_descriptorSetLayout, {}), nullptr);
        if (_intermediateImageView) vkDestroyImageView(_device, std::exchange(_intermediateImageView, {}), nullptr);
        if (_intermediateImage) vkDestroyImage(_device, std::exchange(_intermediateImage, {}), nullptr);
        if (_intermediateMemory) vkFreeMemory(_device, std::exchange(_intermediateMemory, {}), nullptr);
    }

    bool Record(VkCommandBuffer cmd, VkImageView input, VkFormat format, VkExtent2D extent)
    {
        const bool fp16 = format == VK_FORMAT_R16G16B16A16_SFLOAT;
        constexpr auto usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT;
        VkImageFormatProperties properties {};
        if (vkGetPhysicalDeviceImageFormatProperties(_physicalDevice, format, VK_IMAGE_TYPE_2D,
                VK_IMAGE_TILING_OPTIMAL, usage, 0, &properties) != VK_SUCCESS ||
            extent.width > properties.maxExtent.width || extent.height > properties.maxExtent.height ||
            !CreateImageResource(extent.width, extent.height, format, usage))
            return false;

        CreateLayouts({ CreateBinding(0, VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE),
                        CreateBinding(1, VK_DESCRIPTOR_TYPE_STORAGE_IMAGE) });
        if (!_descriptorSetLayout || !_pipelineLayout)
            return false;
        CreateDescriptorPool({ {VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 1},
                               {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 1} }, 1);
        if (!_descriptorPool)
            return false;
        _maxFramesInFlight = 1;
        CreateDescriptorSets(_descriptorSetLayout, _descriptorPool, _descriptorSets);
        if (_descriptorSets.empty() || !_descriptorSets.front())
            return false;

        const auto* bytes = reinterpret_cast<const char*>(fp16 ? PositiveInfinityVk16 : PositiveInfinityVk32);
        const auto size = fp16 ? sizeof(PositiveInfinityVk16) : sizeof(PositiveInfinityVk32);
        if (!CreateComputePipeline(_device, _pipelineLayout, &_pipeline, {bytes, bytes + size}, "main"))
            return false;

        const auto set = _descriptorSets.front();
        const VkDescriptorImageInfo src { {}, input, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL };
        const VkDescriptorImageInfo dst { {}, _intermediateImageView, VK_IMAGE_LAYOUT_GENERAL };
        const VkWriteDescriptorSet writes[] = {
            {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, nullptr, set, 0, 0, 1, VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, &src},
            {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, nullptr, set, 1, 0, 1, VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, &dst}
        };
        vkUpdateDescriptorSets(_device, 2, writes, 0, nullptr);

        VkImageMemoryBarrier barrier { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER };
        barrier.image = _intermediateImage;
        barrier.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
        barrier.srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        barrier.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        barrier.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
        barrier.newLayout = VK_IMAGE_LAYOUT_GENERAL;
        barrier.dstAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                             0, 0, nullptr, 0, nullptr, 1, &barrier);

        vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, _pipeline);
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, _pipelineLayout, 0, 1, &set, 0, nullptr);
        vkCmdDispatch(cmd, (extent.width + 15) / 16, (extent.height + 15) / 16, 1);

        barrier.oldLayout = VK_IMAGE_LAYOUT_GENERAL;
        barrier.newLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
        barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        barrier.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                             0, 0, nullptr, 0, nullptr, 1, &barrier);
        return true;
    }
};
