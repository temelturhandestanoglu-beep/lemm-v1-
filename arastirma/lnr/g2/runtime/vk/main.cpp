#include "../model.h"
#include "device.h"
#include <iomanip>
#include <iostream>

struct Sample {
    double read = 0, validate = 0, submit = 0, wait = 0, upload = 0, model = 0, compose = 0,
           download = 0, total = 0, write = 0;
    int64_t heap = -1;
};

struct Slot {
    Buffer staging, readback;
    VkFence fence{};
    VkCommandBuffer cmd{};
    Sample sample{};
};

// Original OIHW weights become blocks of four output lanes, bias first.
// Only the output head needs a padding lane, which is never exported.
static vector<float> pack(const g2::Model &m) {
    vector<float> packed;
    const float *p = m.p.data();
    auto append = [&](int inputs, int outputs) {
        auto bias = p + inputs * outputs;
        for (int base = 0; base < outputs; base += 4) {
            for (int i = -1; i < inputs; ++i) {
                for (int lane = 0; lane < 4; ++lane) {
                    int o = base + lane;
                    packed.push_back(o >= outputs ? 0.f : i < 0 ? bias[o] : p[o * inputs + i]);
                }
            }
        }
        p = bias + outputs;
    };
    append(27, m.w);
    append(m.w * 9, m.w);
    append(m.w, 3);
    check(p == m.p.data() + m.p.size(), "Weight count");
    return packed;
}

struct Player {
    Device &d;
    int w, h, c, strip;
    bool layers, bench, gate, fused;
    size_t rgb, hidden, output;
    Buffer model, x, a, b, delta, y;
    VkDescriptorSet set{};
    Slot slots[Slots];
    size_t sent = 0, done = 0;
    vector<Sample> samples;

    Player(Device &device, int width, int height, const g2::Model &m, int stripHeight, bool dump,
           bool timing, bool fusion)
        : d(device), w(width), h(height), c(m.w), strip(min(stripHeight, height)), layers(dump),
          bench(timing), gate(m.version == 3), fused(fusion), rgb(size_t(w) * h * 12),
          hidden(size_t(w) * h * c * 4 * (gate ? 3 : 1)),
          output(bench    ? 0
                 : layers ? hidden + (gate ? rgb : hidden) + 2 * rgb
                          : rgb) {}

    void init(const g2::Model &m) {
        const size_t scratch =
            gate ? (layers ? size_t(w) * strip * 3 * c * 4 : 4) : size_t(w) * (strip + 2) * c * 4;
        const size_t second = gate ? (layers ? size_t(w) * strip * 12 : 4) : size_t(w) * strip * c * 4;
        check(max(rgb, scratch) <= d.props.limits.maxStorageBufferRange, "maxStorageBufferRange");
        check(output <= 1024ull * 1024 * 1024, "Diagnostic output exceeds 1 GiB per frame");
        auto p = gate ? m.p : pack(m);
        model.init(d, p.size() * 4, true);
        memcpy(model.mapped, p.data(), p.size() * 4);
        x.init(d, rgb);
        a.init(d, scratch);
        b.init(d, second);
        delta.init(d, fused && !layers ? 4 : rgb);
        y.init(d, rgb);

        VkDescriptorSetAllocateInfo si{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        si.descriptorPool = d.descriptors;
        si.descriptorSetCount = 1;
        si.pSetLayouts = &d.layout;
        VK(vkAllocateDescriptorSets(d.dev, &si, &set));
        VkBuffer buffers[Bindings] = {model.buf, x.buf, a.buf, b.buf, delta.buf, y.buf};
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
        vkUpdateDescriptorSets(d.dev, Bindings, writes, 0, nullptr);
        for (unsigned i = 0; i < Slots; ++i) {
            auto &s = slots[i];
            s.staging.init(d, rgb, true);
            if (!bench)
                s.readback.init(d, output, true);
            VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
            VK(vkCreateFence(d.dev, &fi, nullptr, &s.fence));
            VkCommandBufferAllocateInfo ci{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
            ci.commandPool = d.commands;
            ci.commandBufferCount = 1;
            VK(vkAllocateCommandBuffers(d.dev, &ci, &s.cmd));
            record(s, i * Stamps);
        }
    }

    void record(Slot &s, unsigned query) {
        auto cmd = s.cmd;
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        VK(vkBeginCommandBuffer(cmd, &bi));
        constexpr auto gpu = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT;
        auto barrier = [&]() {
            VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            bar.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
            bar.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_TRANSFER_READ_BIT |
                                VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
            vkCmdPipelineBarrier(cmd, gpu, gpu, 0, 1, &bar, 0, nullptr, 0, nullptr);
        };
        auto stamp = [&](int i) {
            vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, d.times, query + i);
        };
        auto read = [&](Buffer &source, size_t from, size_t to, size_t bytes) {
            VkBufferCopy copy{from, to, bytes};
            vkCmdCopyBuffer(cmd, source.buf, s.readback.buf, 1, &copy);
        };
        auto run = [&](int first, int rows, int stage) {
            Params params{w, h, c, first, rows, stage};
            vkCmdPushConstants(cmd, d.pipelineLayout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(params),
                               &params);
            vkCmdDispatch(cmd, (w + 7) / 8, (rows + (stage == 0 ? 2 : 0) + 7) / 8,
                          stage < 2 ? c / 4 : 1);
        };

        // Serialize shared device scratch on the queue, while host uploads
        // and delayed host reads remain isolated in their own slots.
        barrier();
        vkCmdResetQueryPool(cmd, d.times, query, Stamps);
        stamp(0);
        VkBufferCopy transfer{0, 0, rgb};
        vkCmdCopyBuffer(cmd, s.staging.buf, x.buf, 1, &transfer);
        barrier();
        stamp(1);
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, d.pipelineLayout, 0, 1, &set, 0,
                                nullptr);
        vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, d.net);
        for (int first = 0; first < h; first += strip) {
            int rows = min(strip, h - first);
            if (gate) {
                // Gate features live in registers unless explicitly requested.
                run(first, rows, 3 + int(layers) + 2 * int(fused));
                barrier();
                if (layers) {
                    const size_t stride = size_t(w) * 12;
                    read(a, 0, first * stride * c, rows * stride * c);
                    read(b, 0, hidden + first * stride, rows * stride);
                    barrier();
                }
                continue;
            }
            run(first, rows, 0);
            barrier();
            run(first, rows, 1);
            barrier();
            run(first, rows, 2);
            barrier();
            if (layers) {
                size_t line = size_t(w) * c * 4;
                read(a, line, first * line, rows * line);
                read(b, 0, hidden + first * line, rows * line);
                barrier();
            }
        }
        stamp(2);
        if (!fused) {
            vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, d.post);
            run(0, h, 3);
            barrier();
        }
        stamp(3);
        if (!bench) {
            if (layers)
                read(delta, 0, output - 2 * rgb, rgb);
            read(y, 0, output - rgb, rgb);
            VkMemoryBarrier bar{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            bar.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            bar.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1,
                                 &bar, 0, nullptr, 0, nullptr);
        }
        stamp(4);
        VK(vkEndCommandBuffer(cmd));
    }

    void retire() {
        Slot &s = slots[done % Slots];
        auto &t = s.sample;
        auto start = Clock::now();
        VK(vkWaitForFences(d.dev, 1, &s.fence, VK_TRUE, UINT64_MAX));
        VK(vkResetFences(d.dev, 1, &s.fence));
        t.wait = elapsed(start);
        uint64_t ticks[Stamps]{};
        VK(vkGetQueryPoolResults(d.dev, d.times, unsigned(done % Slots) * Stamps, Stamps, sizeof(ticks),
                                 ticks, sizeof(uint64_t), VK_QUERY_RESULT_64_BIT));
        uint64_t mask = UINT64_MAX >> (64 - d.bits);
        auto duration = [&](int i, int j) {
            return double((ticks[j] - ticks[i]) & mask) * d.props.limits.timestampPeriod / 1e6;
        };
        t.upload = duration(0, 1);
        t.model = duration(1, 2);
        t.compose = duration(2, 3);
        t.download = duration(3, 4);
        t.total = duration(0, 4);
        t.heap = d.heapUsage();
        if (!bench) {
            start = Clock::now();
            for (size_t i = 0; i < output / 4; i++)
                if (!isfinite(s.readback.mapped[i]))
                    throw runtime_error("nonfinite output");
            cout.write(reinterpret_cast<const char *>(s.readback.mapped), output);
            check(cout.good(), "Output write failed");
            t.write = elapsed(start);
        }
        samples.push_back(t);
        ++done;
    }

    void play() {
        while (cin.peek() != EOF) {
            if (sent - done == Slots)
                retire();
            Slot &s = slots[sent % Slots];
            s.sample = {};
            auto start = Clock::now();
            cin.read(reinterpret_cast<char *>(s.staging.mapped), rgb);
            check(cin.good(), "Truncated frame");
            s.sample.read = elapsed(start);
            start = Clock::now();
            for (size_t i = 0; i < rgb / 4; i++) {
                float v = s.staging.mapped[i];
                if (!(v >= 0 && v <= 1))
                    throw runtime_error("Expected linear SDR");
            }
            s.sample.validate = elapsed(start);
            start = Clock::now();
            VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
            submit.commandBufferCount = 1;
            submit.pCommandBuffers = &s.cmd;
            VK(vkQueueSubmit(d.queue, 1, &submit, s.fence));
            s.sample.submit = elapsed(start);
            ++sent;
        }
        check(sent && !cin.bad(), "Empty or unreadable frames");
        while (done != sent)
            retire();
        cout.flush();
        check(cout.good(), "Output flush failed");
    }

    ~Player() {
        if (sent != done)
            vkDeviceWaitIdle(d.dev);
        for (auto &s : slots) {
            vkDestroyFence(d.dev, s.fence, nullptr);
            if (s.cmd)
                vkFreeCommandBuffers(d.dev, d.commands, 1, &s.cmd);
        }
        vkResetDescriptorPool(d.dev, d.descriptors, 0);
    }
};

int number(const char *s, int limit) {
    size_t end = 0;
    int n = stoi(s, &end);
    check(end == strlen(s) && n > 0 && n <= limit, "Invalid size");
    return n;
}

int main(int argc, char **argv) try {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    check(argc >= 4, "usage: g2vk MODEL W H [layers|bench] [fp16|fp32] [stripe=N] [fuse]");
    int w = number(argv[2], 4096), h = number(argv[3], 4096);
    check(w * h <= 4096 * 2160, "Frame too large");
    bool layers = false, bench = false, half = false, fused = false;
    int stripe = 64;
    for (int i = 4; i < argc; i++) {
        string s = argv[i];
        if (s == "layers")
            layers = true;
        else if (s == "fuse")
            fused = true;
        else if (s == "bench")
            bench = true;
        else if (s == "fp16" || s == "fp32")
            half = s == "fp16";
        else if (s.rfind("stripe=", 0) == 0)
            stripe = number(argv[i] + 7, 128);
        else
            throw runtime_error("Unknown argument");
    }
    check(!layers || !bench, "Benchmark disallows diagnostic copies");
    auto start = Clock::now();
    g2::Model model(argv[1]);
    check(!fused || model.version == 3, "Fusion only for G2-F");
    Device d;
    d.init(half, model.version == 3);
    double load = elapsed(start) - d.compileMs, init, wall;
    int64_t heap = d.heapUsage(), peak = heap;
    vector<Sample> samples;
    {
        Player player(d, w, h, model, stripe, layers, bench, fused);
        start = Clock::now();
        player.init(model);
        init = elapsed(start);
        start = Clock::now();
        player.play();
        wall = elapsed(start);
        samples = move(player.samples);
    }
    for (auto &t : samples)
        peak = max(peak, t.heap);
    cerr << setprecision(12) << "{\"device\":" << quoted(d.props.deviceName)
         << ",\"type\":" << quoted(d.props.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU ? "CPU" : "GPU")
         << ",\"driver\":" << d.props.driverVersion << ",\"api\":" << d.props.apiVersion
         << ",\"w\":" << w << ",\"h\":" << h << ",\"channels\":" << model.w
         << ",\"version\":" << model.version << ",\"model_id\":" << model.id << ",\"fused\":" << fused
         << ",\"bench\":" << bench << ",\"layers\":" << layers << ",\"stripe\":" << stripe
         << ",\"precision\":" << quoted(half ? "fp16" : "fp32") << ",\"load_ms\":" << load
         << ",\"compile_ms\":" << d.compileMs << ",\"init_ms\":" << init << ",\"wall_ms\":" << wall
         << ",\"peak_alloc_bytes\":" << d.peak << ",\"live_alloc_bytes\":" << d.allocated
         << ",\"heap_start\":" << heap << ",\"heap_peak\":" << peak << ",\"heap_end\":" << d.heapUsage()
         << ",\"frames\":[";
    for (auto &t : samples) {
        if (&t != samples.data())
            cerr << ",";
        cerr << "{\"read_ms\":" << t.read << ",\"validate_ms\":" << t.validate
             << ",\"submit_ms\":" << t.submit << ",\"wait_ms\":" << t.wait
             << ",\"upload_ms\":" << t.upload << ",\"model_ms\":" << t.model
             << ",\"compose_ms\":" << t.compose << ",\"download_ms\":" << t.download
             << ",\"total_ms\":" << t.total << ",\"write_ms\":" << t.write
             << ",\"heap_bytes\":" << t.heap << "}";
    }
    cerr << "]}\n";
    return 0;
} catch (const exception &e) {
    cerr << "g2vk: " << e.what() << '\n';
    return 1;
}
