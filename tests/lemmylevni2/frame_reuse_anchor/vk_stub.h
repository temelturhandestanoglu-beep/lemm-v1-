#pragma once
#include <vulkan/vulkan.h>

#include <map>
#include <vector>

namespace vkstub {
// What a command buffer holds, in order: notes the harness wrote into it (`tag`), with the notes of every secondary
// it executes copied in at vkCmdExecuteCommands.
struct Event
{
    enum Kind { Execute, Note } kind;
    VkCommandBuffer secondary;
    long long tag;
};
std::map<VkCommandBuffer, std::vector<Event>>& events();
} // namespace vkstub
