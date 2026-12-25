// 2.1.19: what Sade hands the network as its history, on the real RenoDX stage. A dark figure moves in front of a wall; the
// stand-in for the network keeps a quarter of what its history shows. Every scene is drawn twice, with the figure and without:
// on the wall it has just left, the two pictures must be one. fast217.cpp's fixture, its main renamed by ghost219.sh.
//   ghost219 net.spv shaders OUT check        no ghost; the scenes without a figure into OUT, and those with a pattern on it
//   ghost219 net.spv shaders OUT expect-red   Sade as it was: the figure's shape must be seen
//   ghost219 net.spv shaders - mosaic         a wall whose patches the network edits each in its own way: the option leaves it alone
//   ghost219 A B compare                      two of those files: the same picture where nothing is uncovered, and on the figure
#include "fast217_fixture.inc"
#include <cmath>

namespace
{
constexpr int Frames = 12, Seen = 6;
struct Scene
{
    const char* name;
    float camera;    // how far the wall goes a frame, in pixels
    float figure;    // and the figure, across the screen (it turns back halfway)
    float strength;
    bool depth;      // (whether the game's depth reaches the stage: the rule asks for none, and must do as well without)
    bool pattern;    // (three pixels wide, moved by parts of a pixel: no colour test knows it again, and it is not uncovered)
    float gain = 0.f;   // (pixels a frame by which the camera's speed grows)
    bool mosaic = false;   // (patches of many colours, and what the network does to each: what lies around says nothing of a place)
};
constexpr Scene Scenes[] = { { "still camera, 2.00", 0.f, 16.f, 2.f, true, false },
                             { "still camera, 3.00", 0.f, 16.f, 3.f, true, false },
                             { "camera turns, 2.00", 7.f, 4.f, 2.f, true, false },
                             { "camera turns, 3.00", 7.f, 4.f, 3.f, true, false },
                             { "camera creeps, 3.00", 2.5f, 11.f, 3.f, true, false },
                             { "patterned figure, 2.00", 0.f, 7.4f, 2.f, true, true },
                             { "patterned figure, 3.00", 2.f, 7.4f, 3.f, true, true },
                             { "patterned figure without depth, 3.00", 2.5f, 7.4f, 3.f, false, true },
                             { "camera gathers speed, no depth, 3.00", 1.f, 9.f, 3.f, false, false, 1.2f } };
constexpr Scene Mosaics[] = { { "mosaic, still camera, 3.00", 0.f, 16.f, 3.f, true, false, 0.f, true },
                              { "mosaic, camera turns, 2.00", 7.f, 4.f, 2.f, false, false, 0.f, true } };
float place(const Scene& s, int t) { return float(W) / 4 + s.figure * float(t <= Frames / 2 ? t : Frames - t); }
bool covers(const Scene& s, int x, int y, int t, float more = 0.f)
{
    const float dx = float(x) - place(s, t), dy = float(y) - float(H) / 3;
    const float r = 30.f + more;
    return dx * dx + dy * dy < r * r || (dy > 24.f - more && std::abs(dx) < 44.f + more);
}
// How far the wall has gone to the left by frame t: at the camera's speed, or at one that grows by `gain` each frame.
float gone(const Scene& s, int t) { return s.camera * float(t) + s.gain * float(t * (t - 1) / 2); }
float luma(const uint8_t* p) { return .2126f * p[0] + .7152f * p[1] + .0722f * p[2]; }
std::array<uint8_t, 3> wall(const Scene& s, int x, int y, int t)
{
    const float u = float(x) + gone(s, t), v = float(y);   // (the camera turns right: the wall goes left)
    if (s.mosaic)
    {
        constexpr std::array<uint8_t, 3> Patch[] = { { 206, 188, 150 }, { 96, 34, 28 }, { 60, 92, 138 }, { 150, 150, 154 }, { 222, 214, 204 }, { 118, 138, 66 }, { 176, 104, 52 } };
        const int a = int(std::floor(u / 22.f)) + 64, b = int(std::floor(v / 18.f));
        return Patch[size_t((a * 5 + b * 3 + a * b) % 7)];
    }
    const float tone = 146.f + 9.f * std::sin(u / 23.f) + 6.f * std::sin(v / 17.f + u / 61.f);
    return { uint8_t(std::lround(tone * 1.04f)), uint8_t(std::lround(tone)), uint8_t(std::lround(tone * .9f)) };
}
struct Network
{
    Gpu& gpu;
    VkDescriptorSetLayout layout {};
    VkPipelineLayout pl {};
    VkShaderModule module {};
    VkPipeline pipeline {};
    VkDescriptorPool pool {};
    std::vector<VkImageView> views;
    Network(Gpu& g, const char* path) : gpu(g)
    {
        std::ifstream file(path, std::ios::binary);
        const std::string code((std::istreambuf_iterator<char>(file)), {});
        require(code.size() > 20 && code.size() % 4 == 0, "the stand-in's shader");
        std::vector<uint32_t> words(code.size() / 4);
        std::memcpy(words.data(), code.data(), code.size());
        VkDescriptorSetLayoutBinding b[4] {};
        for (uint32_t i = 0; i < 4; ++i)
            b[i] = { i, i < 2 ? VK_DESCRIPTOR_TYPE_STORAGE_IMAGE : VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr };
        VkDescriptorSetLayoutCreateInfo li { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
        li.bindingCount = 4;
        li.pBindings = b;
        VK_OK(vkCreateDescriptorSetLayout(gpu.device, &li, nullptr, &layout));
        const VkPushConstantRange push { VK_SHADER_STAGE_COMPUTE_BIT, 0, 12 };
        VkPipelineLayoutCreateInfo pi { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
        pi.setLayoutCount = 1;
        pi.pSetLayouts = &layout;
        pi.pushConstantRangeCount = 1;
        pi.pPushConstantRanges = &push;
        VK_OK(vkCreatePipelineLayout(gpu.device, &pi, nullptr, &pl));
        VkShaderModuleCreateInfo mi { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
        mi.codeSize = code.size();
        mi.pCode = words.data();
        VK_OK(vkCreateShaderModule(gpu.device, &mi, nullptr, &module));
        VkComputePipelineCreateInfo ci { VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO };
        ci.stage = { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0, VK_SHADER_STAGE_COMPUTE_BIT, module, "main", nullptr };
        ci.layout = pl;
        VK_OK(vkCreateComputePipelines(gpu.device, VK_NULL_HANDLE, 1, &ci, nullptr, &pipeline));
        const VkDescriptorPoolSize sizes[] = { { VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 16 }, { VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE, 16 } };
        VkDescriptorPoolCreateInfo di { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
        di.maxSets = 8;
        di.poolSizeCount = 2;
        di.pPoolSizes = sizes;
        VK_OK(vkCreateDescriptorPool(gpu.device, &di, nullptr, &pool));
    }
    ~Network()
    {
        clear();
        vkDestroyDescriptorPool(gpu.device, pool, nullptr);
        vkDestroyPipeline(gpu.device, pipeline, nullptr);
        vkDestroyShaderModule(gpu.device, module, nullptr);
        vkDestroyPipelineLayout(gpu.device, pl, nullptr);
        vkDestroyDescriptorSetLayout(gpu.device, layout, nullptr);
    }
    void clear()
    {
        for (VkImageView v : views)
            vkDestroyImageView(gpu.device, v, nullptr);
        views.clear();
    }
    void record(const nr::ColourFrame& in, const nr::ColourFrame& out, const nr::ColourFrame& given, const Stage::NetworkMotion& nm, bool reset)
    {
        const bool has = !reset && nm.history.image;
        const nr::ColourFrame& motion = nm.use ? nm.motion : given;
        const nr::ColourFrame* const image[4] = { &in, &out, has ? &nm.history : &in, &motion };
        VkDescriptorSetAllocateInfo ai { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
        ai.descriptorPool = pool;
        ai.descriptorSetCount = 1;
        ai.pSetLayouts = &layout;
        VkDescriptorSet set {};
        VK_OK(vkAllocateDescriptorSets(gpu.device, &ai, &set));
        for (uint32_t i = 0; i < 4; ++i)
        {
            VkImageViewCreateInfo vi { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
            vi.image = image[i]->image;
            vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
            vi.format = image[i]->format;
            vi.subresourceRange = range;
            VkDescriptorImageInfo info {};
            info.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
            VK_OK(vkCreateImageView(gpu.device, &vi, nullptr, &info.imageView));
            views.push_back(info.imageView);
            VkWriteDescriptorSet w { VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET };
            w.dstSet = set;
            w.dstBinding = i;
            w.descriptorCount = 1;
            w.descriptorType = i < 2 ? VK_DESCRIPTOR_TYPE_STORAGE_IMAGE : VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
            w.pImageInfo = &info;
            vkUpdateDescriptorSets(gpu.device, 1, &w, 0, nullptr);
        }
        const auto sync = [&]
        {
            VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
            b.srcAccessMask = b.dstAccessMask = rw;
            vkCmdPipelineBarrier(gpu.cmd, all, all, 0, 1, &b, 0, nullptr, 0, nullptr);
        };
        const float push[3] = { nm.use ? float(in.width) : 1.f, nm.use ? float(in.height) : 1.f, has ? .25f : 0.f };
        sync();
        vkCmdBindPipeline(gpu.cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
        vkCmdBindDescriptorSets(gpu.cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &set, 0, nullptr);
        vkCmdPushConstants(gpu.cmd, pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof push, push);
        vkCmdDispatch(gpu.cmd, (in.width + 7) / 8, (in.height + 7) / 8, 1);
        sync();
    }
};
unsigned version = 0;   // (Sade's, as the engine says it: 3, or 4 with the option)
std::vector<Image> play(Gpu& gpu, Network& net, const char* shaders, const Scene& s, bool figure, unsigned sade = 4)
{
    StageConfig cfg {};
    cfg.shaders = shaders;
    cfg.width = cfg.nr_width = W;
    cfg.height = cfg.nr_height = H;
    Frame colour { gpu }, motion { gpu }, depth { gpu };
    cfg.frame_format = VK_FORMAT_R16G16_SFLOAT;
    motion.create(cfg, cfg.frame_format);
    cfg.frame_format = VK_FORMAT_R32_SFLOAT;
    depth.create(cfg, cfg.frame_format);
    cfg.frame_format = VK_FORMAT_R8G8B8A8_UNORM;
    colour.create(cfg, cfg.frame_format);
    cfg.settings.passes = 2;
    cfg.settings.passes_mode = 1;
    cfg.settings.fast_method = 0;
    cfg.settings.fast_interleaved_passes = cfg.settings.fast_interleaved_preset = 2;
    cfg.settings.fast_sade = sade;   // (4: 2.1.18's engine knows one Sade, and takes this for it)
    cfg.settings.fast_strength = s.strength;
    Stage stage(gpu, cfg);
    std::vector<Image> shown;
    for (int t = 0; t < Frames; ++t)
    {
        for (int y = 0; y < int(H); ++y)
            for (int x = 0; x < int(W); ++x)
            {
                const bool on = figure && covers(s, x, y, t);
                const auto w = wall(s, x, y, t);
                const float wave = s.pattern ? 40.f * (1.f + std::sin((float(x) - place(s, t)) * 2.1f) * std::sin(float(y) * 1.9f)) : 0.f;
                const uint8_t lit = uint8_t(std::lround(wave));
                const uint8_t px[4] = { on ? uint8_t(34 + (y / 9) % 2 * 10 + lit) : w[0], on ? uint8_t(31 + lit) : w[1],
                                        on ? uint8_t(29 + lit) : w[2], 255 };
                const float back = !t ? 0.f : on ? place(s, t - 1) - place(s, t) : gone(s, t) - gone(s, t - 1), far = on ? .2f : .75f;
                const _Float16 mv[2] { static_cast<_Float16>(back), 0 };
                std::memcpy(colour.mapped + y * colour.pitch + x * 4, px, 4);
                std::memcpy(motion.mapped + y * motion.pitch + x * 4, mv, 4);
                std::memcpy(depth.mapped + y * depth.pitch + x * 4, &far, 4);
            }
        const auto cmd = gpu.cmd;
        VK_OK(vkResetCommandBuffer(cmd, 0));
        VK_OK(vkResetDescriptorPool(gpu.device, net.pool, 0));
        VkCommandBufferBeginInfo bi { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK_OK(vkBeginCommandBuffer(cmd, &bi));
        StageFrame f {};
        f.reset = !t;
        f.after_upscale = false;
        f.output = f.colour = upload(colour);
        f.motion = upload(motion);
        if (s.depth)
            f.depth = upload(depth);
        f.depth_inverted = false;
        f.depth_gain_only = true;   // (as MochizukiNrRuntime.cpp hands it over)
        f.fast_motion_available = true;
        f.motion_scale_x = 1.f / float(W);
        f.motion_scale_y = 1.f / float(H);
        unsigned calls = 0;
        const uint32_t ran = stage.record(cmd, f, [&](uint32_t, const auto& p, const auto& n, bool reset)
                                          { ++calls; net.record(p, n, f.motion, stage.network_motion(), reset); });
        require(ran == calls && calls == (t ? 1u : 2u), "Sade ran another number of passes");
        version = stage.sade_active();
        transition(cmd, colour.image, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all, VK_ACCESS_MEMORY_WRITE_BIT,
                   transfer, VK_ACCESS_TRANSFER_READ_BIT);
        VkBufferImageCopy c {};
        c.bufferOffset = colour.plane;
        c.bufferRowLength = colour.pitch / 4;
        c.bufferImageHeight = H;
        c.imageExtent = { W, H, 1 };
        c.imageSubresource = layer;
        vkCmdCopyImageToBuffer(cmd, colour.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, colour.staging, 1, &c);
        VkMemoryBarrier visible { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
        visible.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
        visible.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &visible, 0, nullptr, 0, nullptr);
        VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo si { VK_STRUCTURE_TYPE_SUBMIT_INFO };
        si.commandBufferCount = 1;
        si.pCommandBuffers = &cmd;
        VK_OK(vkQueueSubmit(gpu.queue, 1, &si, VK_NULL_HANDLE));
        VK_OK(vkQueueWaitIdle(gpu.queue));
        net.clear();
        Image out(size_t(W) * H * 3);
        for (size_t y = 0; y < H; ++y)
            for (size_t x = 0; x < W; ++x)
                std::memcpy(out.data() + (y * W + x) * 3, colour.mapped + colour.plane + y * colour.pitch + x * 4, 3);
        shown.push_back(std::move(out));
    }
    return shown;
}
// How long ago the figure stood where this pixel's piece of wall was: 0 now, up to Seen frames; 99 longer, or never.
int uncovered(const Scene& s, int x, int y, int t)
{
    for (int k = 0; k <= std::min(t, Seen); ++k)
        if (covers(s, int(std::lround(float(x) + gone(s, t) - gone(s, t - k))), y, t - k))
            return k;
    return 99;
}
// The hardest and the mean difference the figure leaves on the wall it has uncovered, by how long ago (means of 5 x 5, 4 pixels
// and more from the figure), and the hardest farther away.
void look(const Scene& s, const std::vector<Image>& with, const std::vector<Image>& without, bool red)
{
    double sum[Seen + 1] {}, most[Seen + 1] {}, away = 0;
    size_t count[Seen + 1] {};
    for (int t = 3; t < Frames; ++t)
        for (int y = 6; y < int(H) - 6; ++y)
            for (int x = 40; x < int(W) - 40; ++x)
            {
                const int age = uncovered(s, x, y, t);
                if (!age)
                    continue;
                bool clear = true;
                for (int dy = -6; dy <= 6 && clear; dy += 3)
                    for (int dx = -6; dx <= 6 && clear; dx += 3)
                        clear = !covers(s, x + dx, y + dy, t);
                if (!clear)
                    continue;
                double d = 0;
                for (int dy = -2; dy <= 2; ++dy)
                    for (int dx = -2; dx <= 2; ++dx)
                    {
                        const size_t at = (size_t(y + dy) * W + size_t(x + dx)) * 3;
                        d += luma(&with[size_t(t)][at]) - luma(&without[size_t(t)][at]);
                    }
                d = std::abs(d / 25);
                if (age > Seen)
                    away = std::max(away, d);
                else
                {
                    sum[age] += d;
                    most[age] = std::max(most[age], d);
                    ++count[age];
                }
            }
    double worst = 0;
    std::printf("%s%s: what the figure leaves on the wall, mean (hardest) in codes by frames since:", s.name, red ? ", as it was" : "");
    for (int k = 1; k <= Seen; ++k)
    {
        if (!count[k])
            continue;
        worst = std::max(worst, most[k]);
        std::printf("  %d: %.2f (%.2f)", k, sum[k] / double(count[k]), most[k]);
    }
    std::printf("; farther away %.2f\n", away);
    require(count[1] > 500, "nothing was uncovered");
    if (red && s.pattern)
        return;   // (there for the figure's sake)
    if (red)
        require(worst > 6, "Sade as it was leaves no ghost here: the test shows nothing");
    else
        require(worst <= 2 && away <= 1.5, "the figure's shape stays on the wall");
}
// NR does something else to every patch of the wall, so a guess from around would put a wrong edit on the ground just uncovered,
// and leave more of a shape there than the history it replaces. With the option on the picture is the one without it.
void alone(Gpu& gpu, Network& net, const char* shaders)
{
    double worst = 0;
    for (const Scene& s : Mosaics)
    {
        const auto on = play(gpu, net, shaders, s, true, 4);
        require(version == 4u, "the option's own program did not run");
        const auto off = play(gpu, net, shaders, s, true, 3);
        require(version == 3u, "another version of Sade ran");
        int most = 0;
        size_t two = 0, asked = 0;
        for (int t = 0; t < Frames; ++t)
            for (int y = 0; y < int(H); ++y)
                for (int x = 16; x < int(W) - 16; ++x)
                {
                    asked += t && uncovered(s, x, y, t) == 1;
                    for (size_t k = 0; k < 3; ++k)
                    {
                        const size_t at = (size_t(y) * W + size_t(x)) * 3 + k;
                        const int d = std::abs(int(on[size_t(t)][at]) - int(off[size_t(t)][at]));
                        most = std::max(most, d);
                        two += d > 1;
                    }
                }
        std::printf("%s: %zu pixels uncovered, %zu values differ from Sade without the option by more than a code, by %d at most\n", s.name, asked, two, most);
        require(asked > 5000, "nothing was uncovered");
        worst = std::max(worst, double(most));
    }
    require(worst <= 1, "the option changes a wall it can say nothing about");
    std::puts("PASS a wall NR does not edit evenly stays as it is without the option");
}
int compare(const char* a, const char* b)
{
    std::ifstream f(a, std::ios::binary), g(b, std::ios::binary);
    const std::string x((std::istreambuf_iterator<char>(f)), {}), y((std::istreambuf_iterator<char>(g)), {});
    const size_t one = size_t(W) * H * 3 * Frames;
    size_t patterns = 0;
    for (const Scene& s : Scenes)
        patterns += s.pattern;
    require(x.size() == y.size() && x.size() == one * (std::size(Scenes) + patterns), "two records of different scenes");
    size_t extra = std::size(Scenes);
    for (size_t i = 0; i < std::size(Scenes); ++i)
    {
        int most = 0;
        size_t changed = 0, two = 0;
        for (size_t t = 0; t < size_t(Frames); ++t)
            for (size_t r = 0; r < H; ++r)
                for (size_t c = 16 * 3; c < (W - 16) * 3; ++c)   // (not what comes in from outside the picture)
                {
                    const size_t at = i * one + ((t * H + r) * W) * 3 + c;
                    const int d = std::abs(int(uint8_t(x[at])) - int(uint8_t(y[at])));
                    most = std::max(most, d);
                    changed += d != 0;
                    two += d > 1;
                }
        std::printf("%s, no figure: %zu values differ from Sade as it was, by %d code(s) at most\n", Scenes[i].name, changed, most);
        require(!two, "the wall is drawn differently where nothing was uncovered");
        if (!Scenes[i].pattern)
            continue;
        // The figure itself, 14 pixels and more inside its outline: nothing stood in front of it. (Nearer to it the network's
        // five taps bring in the wall beside it, which is another one now, a quarter of it each frame.)
        most = 0;
        changed = two = 0;
        size_t seen = 0;
        for (int t = 0; t < Frames; ++t)
            for (int r = 0; r < int(H) - 8; ++r)
                for (int c = 0; c < int(W); ++c)
                {
                    if (!covers(Scenes[i], c, r, t, -14.f))
                        continue;
                    for (size_t k = 0; k < 3; ++k)
                    {
                        const size_t at = extra * one + ((size_t(t) * H + size_t(r)) * W + size_t(c)) * 3 + k;
                        const int d = std::abs(int(uint8_t(x[at])) - int(uint8_t(y[at])));
                        most = std::max(most, d);
                        changed += d != 0;
                        two += d > 1;
                        ++seen;
                    }
                }
        ++extra;
        std::printf("%s: %zu of %zu values on the figure differ, by %d code(s) at most\n", Scenes[i].name, changed, seen, most);
        require(seen > 100000 && !two, "the picture is another one, though nothing says that something was uncovered");
    }
    std::puts("PASS where nothing is uncovered the picture is the one it was");
    return 0;
}
} // namespace

int main(int argc, char** argv)
try
{
    if (argc == 4 && std::string(argv[3]) == "compare")
        return compare(argv[1], argv[2]);
    require(argc == 5, "net.spv shaders OUT check|expect-red|mosaic");
    const bool red = std::string(argv[4]) == "expect-red";
    option("NR_RENODX_ROBUST", "1");
    option("NR_RDX_CD", "0");
    option("NR_RENODX_PROF", "0");
    Gpu gpu;
    gpu.open(false);
    Network net(gpu, argv[1]);
    if (std::string(argv[4]) == "mosaic")
    {
        alone(gpu, net, argv[2]);
        return 0;
    }
    std::ofstream stream(argv[3], std::ios::binary);
    std::vector<Image> figures;
    for (const Scene& s : Scenes)
    {
        const auto without = play(gpu, net, argv[2], s, false);
        auto with = play(gpu, net, argv[2], s, true);
        require(version == (red ? 3u : 4u), "another version of Sade ran");
        look(s, with, without, red);
        for (const Image& i : without)
            stream.write(reinterpret_cast<const char*>(i.data()), std::streamsize(i.size()));
        if (s.pattern)
            for (Image& i : with)
                figures.push_back(std::move(i));
    }
    for (const Image& i : figures)
        stream.write(reinterpret_cast<const char*>(i.data()), std::streamsize(i.size()));
    std::puts(red ? "PASS Sade as it was leaves the figure's shape on the wall" : "PASS the figure leaves nothing on the wall it uncovers");
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "FAIL %s\n", e.what());
    return 1;
}
