#pragma once
#include "device.h"
#include <fstream>

#include "../session.h"
using Header = lnr::Header;

struct Timing {
    Header frame{};
    double read = 0, prep = 0, submit = 0, wait = 0, write = 0;
    double gpu = 0, upload = 0, model = 0, post = 0, readback = 0;
    int64_t heap = -1;
    bool reset = false, duplicate = false;
};
struct Slot {
    Device *owner{};
    unsigned index = 0;
    Buffer staging, x, guide, delta, y, blend, aligned, confidence, read;
    VkDescriptorSet set{};
    VkCommandBuffer cmd{};
    VkFence fence{};
    Timing sample{};
    vector<Timing> copies;
    void init(Device &d, size_t n, int debug, unsigned slot) {
        owner = &d;
        index = slot;
        staging.init(d, n * 32, true);
        x.init(d, n * 16);
        guide.init(d, n * 16);
        delta.init(d, n * 12);
        y.init(d, n * 12);
        blend.init(d, n * 12);
        // Debug-only arrays still need valid descriptors in performance mode.
        aligned.init(d, debug == 1 ? n * 12 : 4);
        confidence.init(d, debug == 1 ? n * 12 : 4);
        if (debug != 2)
            read.init(d, n * 12 * (debug ? 5 : 1), true);
        VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        VK(vkCreateFence(d.dev, &fi, nullptr, &fence));
        VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ai.commandPool = d.commands;
        ai.commandBufferCount = 1;
        VK(vkAllocateCommandBuffers(d.dev, &ai, &cmd));
        VkDescriptorSetAllocateInfo si{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        si.descriptorPool = d.descriptors;
        si.descriptorSetCount = 1;
        si.pSetLayouts = &d.layout;
        VK(vkAllocateDescriptorSets(d.dev, &si, &set));
    }
    void link(Buffer &model, Slot &prev) {
        VkBuffer buffers[Bindings] = {model.buf, x.buf, guide.buf, prev.x.buf,  prev.blend.buf,
                                      delta.buf, y.buf, blend.buf, aligned.buf, confidence.buf};
        VkDescriptorBufferInfo info[Bindings]{};
        VkWriteDescriptorSet writes[Bindings]{};
        for (unsigned i = 0; i < Bindings; i++) {
            info[i] = {buffers[i], 0, VK_WHOLE_SIZE};
            writes[i].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
            writes[i].dstSet = set;
            writes[i].dstBinding = i;
            writes[i].descriptorCount = 1;
            writes[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            writes[i].pBufferInfo = &info[i];
        }
        vkUpdateDescriptorSets(owner->dev, Bindings, writes, 0, nullptr);
    }
    ~Slot() {
        if (!owner)
            return;
        vkDestroyFence(owner->dev, fence, nullptr);
        if (cmd)
            vkFreeCommandBuffers(owner->dev, owner->commands, 1, &cmd);
    }
    void record(const Params &p) {
        auto &d = *owner;
        VkDeviceSize pixels = VkDeviceSize(p.w) * p.h;
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK(vkResetCommandBuffer(cmd, 0));
        VK(vkBeginCommandBuffer(cmd, &bi));
        uint32_t first = index * Stamps;
        vkCmdResetQueryPool(cmd, d.times, first, Stamps);
        auto stamp = [&](int i) {
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, d.times, first + i);
        };
        auto sync = [&](VkPipelineStageFlags from, VkPipelineStageFlags to, VkAccessFlags src,
                        VkAccessFlags dst) {
            VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            bar.srcAccessMask = src;
            bar.dstAccessMask = dst;
            vkCmdPipelineBarrier(cmd, from, to, 0, 1, &bar, 0, nullptr, 0, nullptr);
        };
        // A later command may still consume this slot's old X or blend despite this
        // slot's host fence. Order reuse and the preceding frame's history on-queue.
        constexpr auto compute = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT;
        constexpr auto transfer = VK_PIPELINE_STAGE_TRANSFER_BIT;
        sync(compute | transfer, compute | transfer, VK_ACCESS_SHADER_WRITE_BIT,
             VK_ACCESS_SHADER_READ_BIT);
        stamp(0);
        VkBufferCopy a{0, 0, pixels * 16}, b{pixels * 16, 0, pixels * 16};
        vkCmdCopyBuffer(cmd, staging.buf, x.buf, 1, &a);
        vkCmdCopyBuffer(cmd, staging.buf, guide.buf, 1, &b);
        sync(transfer, compute, VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_SHADER_READ_BIT);
        stamp(1);
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, d.pipelineLayout, 0, 1, &set, 0,
                                nullptr);
        vkCmdPushConstants(cmd, d.pipelineLayout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(p), &p);
        auto run = [&](VkPipeline proc) {
            vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, proc);
            vkCmdDispatch(cmd, (p.w + 7) / 8, (p.h + 7) / 8, 1);
        };
        run(d.net);
        sync(compute, compute, VK_ACCESS_SHADER_WRITE_BIT, VK_ACCESS_SHADER_READ_BIT);
        stamp(2);
        run(d.post);
        stamp(3);
        if (p.debug != 2) {
            sync(compute, transfer, VK_ACCESS_SHADER_WRITE_BIT, VK_ACCESS_TRANSFER_READ_BIT);
            VkBuffer tensors[] = {y.buf, delta.buf, aligned.buf, confidence.buf, blend.buf};
            for (unsigned i = 0; i < (p.debug ? 5u : 1u); i++) {
                VkBufferCopy copy{0, i * pixels * 12, pixels * 12};
                vkCmdCopyBuffer(cmd, tensors[i], read.buf, 1, &copy);
            }
            sync(transfer, VK_PIPELINE_STAGE_HOST_BIT, VK_ACCESS_TRANSFER_WRITE_BIT,
                 VK_ACCESS_HOST_READ_BIT);
        }
        stamp(4);
        VK(vkEndCommandBuffer(cmd));
    }
};

struct Ring {
    Device &d;
    ofstream &output;
    vector<Timing> &timings;
    int debug;
    Slot slots[Slots];
    size_t sent = 0, done = 0;
    Ring(Device &device, ofstream &out, vector<Timing> &data, int dbg)
        : d(device), output(out), timings(data), debug(dbg) {}
    void init(size_t pixels, Buffer &model) {
        check(pixels * 16 <= d.props.limits.maxStorageBufferRange,
              "Frame exceeds maxStorageBufferRange");
        for (int i = 0; i < Slots; i++)
            slots[i].init(d, pixels, debug, i);
        for (int i = 0; i < Slots; i++)
            slots[i].link(model, slots[(i + Slots - 1) % Slots]);
    }
    // The last staging buffer stays mapped and read-only until reuse. A repeat
    // needs neither a second dispatch nor a host wait for the previous output.
    void duplicate(const Header &h, const float *input, double diskTime) {
        auto start = Clock::now();
        auto &s = slots[(sent - 1) % Slots];
        check(!memcmp(&h, &s.sample.frame, sizeof(h)), "Conflicting duplicate header");
        size_t count = h.pixels();
        const float *x = s.staging.mapped, *guide = x + 4 * count;
        for (size_t i = 0; i < count; i++, input += 7, x += 4, guide += 4)
            if (x[0] != input[0] || x[1] != input[1] || x[2] != input[2] || x[3] != input[5] ||
                guide[0] != input[3] || guide[1] != input[4] || guide[2] != input[6])
                throw runtime_error("Conflicting duplicate pixels");
        Timing copy{};
        copy.frame = h;
        copy.read = diskTime;
        copy.prep = elapsed(start);
        copy.duplicate = true;
        s.copies.push_back(copy);
    }
    void submit(const Header &h, const Header &prev, const float *input, int mode, double diskTime,
                bool first) {
        if (sent - done == Slots)
            retire();
        auto &s = slots[sent % Slots];
        auto &t = s.sample;
        t = Timing{};
        t.frame = h;
        t.read = diskTime;
        auto start = Clock::now();
        bool reset = !sent || first || (h.flags & 1) || h.id <= prev.id || h.id != prev.id + 1 ||
                     h.scene != prev.scene || h.time <= prev.time || h.time - prev.time > 0.25f ||
                     ((h.flags ^ prev.flags) & 14);
        t.reset = reset;
        Params params{
            int(h.w), int(h.h), int(h.flags) | int(reset),
            mode,     debug,    clamp(1.f - 4.f * abs(prev.exposure / h.exposure - 1.f), 0.f, 1.f)};
        size_t count = h.pixels();
        float *x = s.staging.mapped, *guide = x + 4 * count;
        for (size_t i = 0; i < count; i++, input += 7, x += 4, guide += 4) {
            for (int j = 0; j < 7; j++)
                if (!isfinite(input[j]))
                    throw runtime_error("Non-finite input");
            for (int j = 0; j < 3; j++)
                if (input[j] < 0 || input[j] > 1)
                    throw runtime_error("RGB out of range");
            if (abs(input[3]) > 32768 || abs(input[4]) > 32768)
                throw runtime_error("Motion out of range");
            if (input[5] < 0 || input[5] > 1 || input[6] < 0 || input[6] > 1)
                throw runtime_error("Invalid depth or HUD");
            x[0] = input[0];
            x[1] = input[1];
            x[2] = input[2];
            x[3] = input[5];
            guide[0] = input[3];
            guide[1] = input[4];
            guide[2] = input[6];
            guide[3] = 0;
        }
        t.prep = elapsed(start);
        start = Clock::now();
        s.record(params);
        VkSubmitInfo info{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        info.commandBufferCount = 1;
        info.pCommandBuffers = &s.cmd;
        VK(vkQueueSubmit(d.queue, 1, &info, s.fence));
        t.submit = elapsed(start);
        sent++;
    }
    void retire() {
        auto &s = slots[done % Slots];
        auto &t = s.sample;
        auto start = Clock::now();
        VK(vkWaitForFences(d.dev, 1, &s.fence, VK_TRUE, UINT64_MAX));
        VK(vkResetFences(d.dev, 1, &s.fence));
        t.wait = elapsed(start);
        uint64_t ticks[Stamps]{};
        VK(vkGetQueryPoolResults(d.dev, d.times, s.index * Stamps, Stamps, sizeof(ticks), ticks,
                                 sizeof(uint64_t), VK_QUERY_RESULT_64_BIT));
        uint64_t mask = UINT64_MAX >> (64 - d.bits);
        auto diff = [&](int a, int b) {
            return double((ticks[b] - ticks[a]) & mask) * d.props.limits.timestampPeriod / 1e6;
        };
        t.upload = diff(0, 1);
        t.model = diff(1, 2);
        t.post = diff(2, 3);
        t.readback = diff(3, 4);
        t.gpu = diff(0, 4);
        auto finishFrame = [&](Timing &sample) {
            sample.heap = d.heapUsage();
            if (debug != 2) {
                auto writeStart = Clock::now();
                size_t bytes = sample.frame.pixels() * 12 * (debug ? 5 : 1);
                output.write(reinterpret_cast<const char *>(s.read.mapped), bytes);
                check(output.good(), "Output write failed");
                sample.write = elapsed(writeStart);
            }
            timings.push_back(sample);
        };
        finishFrame(t);
        for (auto &copy : s.copies)
            finishFrame(copy);
        s.copies.clear();
        done++;
    }
    void finish() {
        while (done != sent)
            retire();
    }
    ~Ring() {
        if (sent != done)
            vkDeviceWaitIdle(d.dev); // exception path
        vkResetDescriptorPool(d.dev, d.descriptors, 0);
    }
};
