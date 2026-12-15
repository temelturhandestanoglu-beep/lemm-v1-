#pragma once
#include <vulkan/vulkan.h>
#include <cstdint>
#include <array>
#include <algorithm>

// C++20. No heap or GPU allocation. Caller owns both resources. Only one axis may shrink.
// Edge samples are always copied as raw bits. No filtering, load/store conversion or old history.
namespace nrfit
{
struct Extent
{
    uint32_t w, h, W, H;
};
struct Plane
{
    VkBuffer buffer;
    VkImage image;
    VkDeviceSize offset, limit;
    uint32_t pitchPixels, bytes;
};
struct Cost
{
    uint32_t commands = 0, barriers = 0, regions = 0;
    uint64_t payload = 0;
};
inline bool drawable(Extent e) noexcept
{
    return e.w && e.h && e.W <= 16384 && e.H <= 16384 && e.w <= e.W && e.h <= e.H && ((e.w == e.W) != (e.h == e.H)) &&
           uint64_t(e.w) * e.h * 3 >= uint64_t(e.W) * e.H * 2;
}
inline bool allowed(Extent e, const Plane& p) noexcept
{
    if (!drawable(e) || !p.buffer || !p.image || p.pitchPixels < e.w || p.pitchPixels > 65536 ||
        (p.bytes != 4 && p.bytes != 8) || p.offset % p.bytes || p.offset > p.limit)
        return false;
    const uint64_t texels = uint64_t(p.pitchPixels) * (e.h - 1) + e.w;
    return texels * p.bytes <= p.limit - p.offset;
}
inline bool ready(Extent e, const Plane& a, const Plane& b) noexcept
{
    return allowed(e, a) && allowed(e, b) && a.image != b.image && a.buffer != b.buffer;
}
inline void fence(VkCommandBuffer c, const Plane& p, VkImageLayout prev, VkImageLayout target,
                  VkPipelineStageFlags from, VkAccessFlags src, VkPipelineStageFlags to, VkAccessFlags dst)
{
    VkImageMemoryBarrier b { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER };
    b.srcAccessMask = src;
    b.dstAccessMask = dst;
    b.oldLayout = prev;
    b.newLayout = target;
    b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
    b.image = p.image;
    b.subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
    vkCmdPipelineBarrier(c, from, to, 0, 0, nullptr, 0, nullptr, 1, &b);
}
constexpr auto tr = VK_PIPELINE_STAGE_TRANSFER_BIT;
constexpr auto wr = VK_ACCESS_TRANSFER_WRITE_BIT;
constexpr auto rw = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
constexpr auto any = VK_PIPELINE_STAGE_ALL_COMMANDS_BIT;
constexpr auto general = VK_IMAGE_LAYOUT_GENERAL;
constexpr auto upload = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
constexpr VkImageSubresourceLayers layer { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 };
inline void begin(VkCommandBuffer c, const Plane& p) { fence(c, p, VK_IMAGE_LAYOUT_UNDEFINED, upload, any, 0, tr, wr); }
inline void end(VkCommandBuffer c, const Plane& p, VkImageLayout old)
{
    fence(c, p, old, general, tr, rw, any, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT);
}
// Radix 4/8/16. At each level all source texels predate all writes of that level.
// Synchronize the two planes together only between levels.
template <uint32_t R> inline Cost send(VkCommandBuffer c, Extent e, const Plane& colour, const Plane& motion)
{
    static_assert(R >= 2 && R <= 64);
    if (!ready(e, colour, motion))
        return {};
    const Plane ps[] { colour, motion };
    const bool rows = e.w == e.W;
    const uint32_t len = 1 + (rows ? e.H - e.h : e.W - e.w);
    const uint32_t start = (rows ? e.h : e.w) - 1;
    const uint32_t seed = std::min(R, len);
    const auto pos = [&](uint32_t n) -> VkOffset3D
    { return rows ? VkOffset3D { 0, int32_t(n), 0 } : VkOffset3D { int32_t(n), 0, 0 }; };
    const auto span = [&](uint32_t n) -> VkExtent3D
    { return rows ? VkExtent3D { e.W, n, 1 } : VkExtent3D { n, e.H, 1 }; };
    Cost cost { 2, 0, 2 * seed, (uint64_t(e.W) * e.H - uint64_t(e.w) * e.h) * (colour.bytes + motion.bytes) };
    for (auto& p : ps)
    {
        begin(c, p);
        VkBufferImageCopy list[R];
        list[0] = { p.offset, p.pitchPixels, e.h, layer, { 0, 0, 0 }, { e.w, e.h, 1 } };
        const VkDeviceSize edge = p.offset + uint64_t(start) * (rows ? p.pitchPixels : 1) * p.bytes;
        for (uint32_t i = 1; i < seed; i++)
            list[i] = { edge, p.pitchPixels, e.h, layer, pos(start + i), span(1) };
        vkCmdCopyBufferToImage(c, p.buffer, p.image, upload, seed, list);
    }
    uint32_t n = seed;
    while (n < len)
    {
        VkImageMemoryBarrier b[2] {};
        for (int i = 0; i < 2; i++)
        {
            b[i].sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER;
            b[i].srcAccessMask = wr;
            b[i].dstAccessMask = rw;
            b[i].oldLayout = (n == seed ? upload : general);
            b[i].newLayout = general;
            b[i].srcQueueFamilyIndex = b[i].dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
            b[i].image = ps[i].image;
            b[i].subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
        }
        vkCmdPipelineBarrier(c, tr, tr, 0, 0, nullptr, 0, nullptr, 2, b);
        ++cost.barriers;
        VkImageCopy regions[R - 1];
        uint32_t k = 0;
        for (uint32_t base = n; k < R - 1 && n < len; k++)
        {
            auto size = std::min(base, len - n);
            regions[k] = { layer, pos(start), layer, pos(start + n), span(size) };
            n += size;
        }
        for (auto& p : ps)
            vkCmdCopyImage(c, p.image, general, p.image, general, k, regions);
        cost.commands += 2;
        cost.regions += 2 * k;
    }
    for (auto& p : ps)
        end(c, p, seed == len ? upload : general);
    return cost;
}
} // namespace nrfit
