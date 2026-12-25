// 2.1.19: the SDR black-level restore's Auto on the real RenoDX stage. fast217.cpp's fixture (uploads, the network stand-in's
// pipeline) is reused, its main renamed by dark219.sh. No trained weights, no physical GPU and no game are involved.
//   dark219 net.spv shaders OUT record      every mode, method and frame into OUT, bit for bit
//   dark219 net.spv shaders OUT check       the same, and what Auto must hold
//   dark219 net.spv shaders OUT expect-red  Auto as it was: it must fail the first of them
//   dark219 net.spv shaders OUT missing     shaders without Auto's two files: it goes by the block, as it did, and NR runs on
//   dark219 net.spv shaders OUT black       Extrapolation alone, the restore off: black stays under the dark around it
//   dark219 net.spv shaders OUT black-red   Extrapolation as it was: it must fail that
#include "fast217_fixture.inc"
#include <cmath>

namespace
{
constexpr int Frames = 8;
// The numbers of Settings::sdr_black_restore.
enum Restore : uint32_t { Off, EveryBlock, Smooth, Auto };
enum Method { Real, Extrapolated, Sade };
// Where the network's answer comes from: at the frame's size, at two thirds of it (enlarged by the look stage), and shaped by
// Adjust NR's look (the user's own lift of the shadows: what Auto measures is the network's, not that).
enum Shape { Plain, Small, Shaped };
struct Case
{
    const char* name;
    Method method;
    Shape shape;
    float strength = 2.f;
    bool patches = false;   // Patches instead of Scene
};
constexpr Case Cases[] = { { "Real", Real, Plain }, { "Extrapolation", Extrapolated, Plain }, { "Sade", Sade, Plain },
                           { "Sade, network at 2/3", Sade, Small }, { "Sade, shaped", Sade, Shaped } };
constexpr float Gate = .061f * 255.f;   // of the game's own luminance, in codes: nothing at or above it may change

float luma(const uint8_t* p) { return .2126f * p[0] + .7152f * p[1] + .0722f * p[2]; }
// A dark sleeve and wall (5 codes) that nothing moves on, a bright lamp that passes in front of its lower part, a ramp from 0 to
// 40 codes, and a bright wall. The lamp enters and leaves the 32 x 32 blocks the restore measures in.
struct Scene
{
    static bool lamp(int x, int y, int t)
    {
        const int dx = x - (int(W) / 6 + 9 * t), dy = y - int(H) / 3;
        return dx * dx + dy * dy < 100;
    }
    static bool still(int x, int y, int t) { return y < int(H) * 2 / 3 && x < int(W) * 3 / 4 && !lamp(x, y, t); }
    static std::array<uint8_t, 4> at(int x, int y, int t)
    {
        if (lamp(x, y, t))
            return { 214, 188, 120, 255 };
        if (y >= int(H) * 2 / 3)
        {
            const float ramp = 40.f * float(x) / float(W);
            return { uint8_t(ramp), uint8_t(ramp * .96f), uint8_t(ramp * .82f), 255 };
        }
        if (x >= int(W) * 3 / 4)
            return { uint8_t(70 + (x * 7 + y * 3) % 90), uint8_t(64 + (x * 5 + y) % 80), uint8_t(52 + (x + y * 5) % 70), 255 };
        return { 6, 5, 4, 255 };
    }
};
// Four flat patches of 0, 1, 2 and 3 codes beside a textured wall. Reach: how far Extrapolation's guided filter carries what
// it sees in one place (nine cells of four pixels and the cell itself, and two pixels of its fine part).
struct Patches
{
    static constexpr int Wide = 40, Dark = 4 * Wide, Reach = 48;
    static std::array<uint8_t, 4> at(int x, int y)
    {
        if (x < Dark)
            return { uint8_t(x / Wide), uint8_t(x / Wide), uint8_t(x / Wide), 255 };
        return { uint8_t(24 + (x * 7 + y * 3) % 130), uint8_t(20 + (x * 5 + y) % 120), uint8_t(16 + (x + y * 5) % 110), 255 };
    }
};
struct Played
{
    std::vector<Image> game, shown;
};
// Surrogate::record for a picture of any size.
void answer(Surrogate& net, const nr::ColourFrame& shown, const nr::ColourFrame& out)
{
    require(shown.image != out.image && shown.width == out.width && shown.height == out.height && shown.format == out.format &&
                shown.format == VK_FORMAT_R16G16B16A16_SFLOAT, "unexpected network images");
    const auto dev = net.gpu.device;
    const auto cmd = net.gpu.cmd;
    VkDescriptorSetAllocateInfo ai { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
    ai.descriptorPool = net.pool;
    ai.descriptorSetCount = 1;
    ai.pSetLayouts = &net.layout;
    VkDescriptorSet set {};
    VK_OK(vkAllocateDescriptorSets(dev, &ai, &set));
    for (unsigned i = 0; i < 2; ++i)
    {
        VkImageViewCreateInfo vi { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
        vi.image = i ? out.image : shown.image;
        vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
        vi.format = shown.format;
        vi.subresourceRange = range;
        VkDescriptorImageInfo image {};
        image.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
        VK_OK(vkCreateImageView(dev, &vi, nullptr, &image.imageView));
        net.views.push_back(image.imageView);
        VkWriteDescriptorSet write { VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET };
        write.dstSet = set;
        write.dstBinding = i;
        write.descriptorCount = 1;
        write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
        write.pImageInfo = &image;
        vkUpdateDescriptorSets(dev, 1, &write, 0, nullptr);
    }
    const auto sync = [&]
    {
        VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
        b.srcAccessMask = b.dstAccessMask = rw;
        vkCmdPipelineBarrier(cmd, all, all, 0, 1, &b, 0, nullptr, 0, nullptr);
    };
    sync();
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, net.pipeline);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, net.pl, 0, 1, &set, 0, nullptr);
    vkCmdDispatch(cmd, (shown.width + 7) / 8, (shown.height + 7) / 8, 1);
    sync();
}
Played play(Gpu& gpu, Surrogate& net, const char* shaders, const Case& what, uint32_t restore, bool direct)
{
    const Method method = what.method;
    StageConfig cfg {};
    cfg.shaders = shaders;
    cfg.width = W;
    cfg.height = H;
    cfg.nr_width = what.shape == Small ? W * 2 / 3 : W;
    cfg.nr_height = what.shape == Small ? H * 2 / 3 : H;
    Frame colour { gpu }, motion { gpu };
    cfg.frame_format = VK_FORMAT_R16G16_SFLOAT;
    motion.create(cfg, cfg.frame_format);
    cfg.frame_format = VK_FORMAT_R8G8B8A8_UNORM;
    colour.create(cfg, cfg.frame_format);
    auto& s = cfg.settings;
    s.passes = 2;
    s.passes_mode = method != Real;
    s.fast_method = method == Extrapolated ? 1 : 0;
    s.fast_interleaved_passes = s.fast_interleaved_preset = 2;
    s.fast_sade = method == Sade ? 3u : 0u;
    if (method == Extrapolated)
        s.fast_passes[0] = what.strength;
    s.sdr_black_restore = restore;
    if (what.shape == Shaped)
    {
        s.look_mode = true;
        s.look_shadows = 1.5f;
    }
    Stage stage(gpu, cfg);
    Played out;
    for (int t = 0; t < Frames; ++t)
    {
        Image game(size_t(W) * H * 3);
        for (int y = 0; y < int(H); ++y)
            for (int x = 0; x < int(W); ++x)
            {
                const auto rgb = what.patches ? Patches::at(x, y) : Scene::at(x, y, t);
                const _Float16 back[2] { static_cast<_Float16>(t && !what.patches && Scene::lamp(x, y, t) ? -9 : 0), 0 };
                std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb.data(), 4);
                std::memcpy(motion.mapped + y * motion.pitch + x * 4, back, 4);
                std::memcpy(game.data() + (size_t(y) * W + size_t(x)) * 3, rgb.data(), 3);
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
        f.fast_motion_available = true;
        f.motion_scale_x = 1.f / float(W);
        f.motion_scale_y = 1.f / float(H);
        unsigned calls = 0;
        const Stage::Network network = [&](uint32_t, const auto& p, const auto& n, bool) { ++calls; answer(net, p, n); };
        VkImage result = colour.image;
        if (direct)
            result = stage.record_for_readback(cmd, f, network);
        else
            require(stage.record(cmd, f, network) == calls, "wrong pass count");
        require(result && calls, "the stage did not run");
        transition(cmd, result, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all, VK_ACCESS_MEMORY_WRITE_BIT,
                   transfer, VK_ACCESS_TRANSFER_READ_BIT);
        VkBufferImageCopy c {};
        c.bufferOffset = colour.plane;
        c.bufferRowLength = colour.pitch / 4;
        c.bufferImageHeight = H;
        c.imageExtent = { W, H, 1 };
        c.imageSubresource = layer;
        vkCmdCopyImageToBuffer(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, colour.staging, 1, &c);
        if (direct && result != colour.image)
            transition(cmd, result, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL, transfer,
                       VK_ACCESS_TRANSFER_READ_BIT, all, rw);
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
        Image shown(size_t(W) * H * 3);
        for (size_t y = 0; y < H; ++y)
            for (size_t x = 0; x < W; ++x)
                std::memcpy(shown.data() + (y * W + x) * 3, colour.mapped + colour.plane + y * colour.pitch + x * 4, 3);
        out.game.push_back(std::move(game));
        out.shown.push_back(std::move(shown));
    }
    return out;
}
// The hardest step between two neighbours in what the restore takes from the still dark wall, which is one flat colour in the
// game's own frame. (From the picture itself it cannot be told: Extrapolation draws a soft ring around the lamp of its own.)
int hardestStep(const Played& off, const Played& clip)
{
    int worst = 0;
    for (int t = 0; t < Frames; ++t)
        for (int y = 1; y < int(H) * 2 / 3; ++y)
            for (int x = 1; x < int(W) * 3 / 4; ++x)
                for (int c = 0; c < 3; ++c)
                {
                    const auto taken = [&](int px, int py)
                    {
                        const size_t at = (size_t(py) * W + size_t(px)) * 3 + size_t(c);
                        return int(off.shown[size_t(t)][at]) - int(clip.shown[size_t(t)][at]);
                    };
                    if (!Scene::still(x, y, t))
                        continue;
                    if (Scene::still(x - 1, y, t))
                        worst = std::max(worst, std::abs(taken(x, y) - taken(x - 1, y)));
                    if (Scene::still(x, y - 1, t))
                        worst = std::max(worst, std::abs(taken(x, y) - taken(x, y - 1)));
                }
    return worst;
}
// How far the still dark wall is above the game's own, in codes.
double lift(const Played& clip)
{
    double sum = 0;
    size_t count = 0;
    for (int t = 0; t < Frames; ++t)
        for (int y = 0; y < int(H); ++y)
            for (int x = 0; x < int(W); ++x)
                if (Scene::still(x, y, t))
                {
                    const size_t at = (size_t(y) * W + size_t(x)) * 3;
                    sum += luma(&clip.shown[size_t(t)][at]) - luma(&clip.game[size_t(t)][at]);
                    ++count;
                }
    return sum / double(count);
}
void check(const Played& off, const Played& dark, const Case& what)
{
    const int step = hardestStep(off, dark);
    int jump = 0, below = 0, most = 0;
    size_t above = 0, changed = 0;
    const double lifted = lift(off), kept = lift(dark);
    for (int t = 0; t < Frames; ++t)
        for (int y = 0; y < int(H); ++y)
            for (int x = 0; x < int(W); ++x)
            {
                const size_t at = (size_t(y) * W + size_t(x)) * 3;
                const uint8_t *game = &dark.game[size_t(t)][at], *a = &off.shown[size_t(t)][at], *b = &dark.shown[size_t(t)][at];
                if (luma(game) >= Gate)
                {
                    ++above;
                    changed += std::memcmp(a, b, 3) != 0;
                    for (int c = 0; c < 3; ++c)
                        most = std::max(most, std::abs(int(a[c]) - int(b[c])));
                }
                // (a code for the restore's own slack, and one for the rounding of each channel)
                below = std::max(below, int(std::lround(std::min(luma(game), luma(a)) - luma(b))));
                if (t > 2 && Scene::still(x, y, t) && Scene::still(x, y, t - 1))
                    for (int c = 0; c < 3; ++c)
                        jump = std::max(jump, std::abs(int(b[c]) - int(dark.shown[size_t(t) - 1][at + size_t(c)])));
            }
    std::printf("%s: hardest step on the flat dark wall %d code(s), change from frame to frame %d, lift of the wall %.2f -> %.2f codes, "
                "below the game's own %d, %zu of %zu pixels above the gate changed (by %d)\n", what.name, step, jump, lifted, kept, below, changed, above, most);
    require(lifted > 1.5, "the stand-in no longer lifts the wall");
    require(step <= 1, "Auto draws an edge on a flat dark wall");
    require(jump <= 1, "Auto's amount moves with the lamp");
    // (A quarter of it stays at 5 codes, on purpose: legacy_dark.hlsli's ramp. Two real passes no more than one: it is taken once,
    // off what both of them made.)
    require(kept < (what.shape == Shaped ? .5 : .4) * lifted, "Auto leaves the lift on the darkest wall");
    require(below <= 2, "Auto goes below the game's own black");
    // (Off enlarges and decodes in one pass, unlike every restore: there a value may round to the other side.)
    require(above > 1000 && most <= (what.shape == Small ? 1 : 0), "Auto changed a pixel above its gate");
}
// Extrapolation carries the network's lift further in OKLab's lightness, where one code above black is a long way: the black
// patch came out brighter than the one a code above it. Away from the dark patches nothing may change: written out, to compare.
void black(Gpu& gpu, Surrogate& net, const char* shaders, std::ofstream& stream, bool red)
{
    for (const float strength : { 2.f, 3.f })
    {
        const Played clip = play(gpu, net, shaders, { "Extrapolation", Extrapolated, Plain, strength, true }, Off, false);
        double mean[4] {};
        const Image& image = clip.shown.back();
        size_t count = 0;
        for (int y = 12; y < int(H) - 12; ++y)
            for (int x = 12; x < Patches::Wide - 12; ++x, ++count)
                for (int i = 0; i < 4; ++i)
                    mean[i] += luma(&image[(size_t(y) * W + size_t(x + i * Patches::Wide)) * 3]);
        for (double& one : mean)
            one /= double(count);
        std::printf("Extrapolation %.2f%s: patches of 0, 1, 2 and 3 codes come out at %.2f, %.2f, %.2f and %.2f\n", strength,
                    red ? ", as before" : "", mean[0], mean[1], mean[2], mean[3]);
        if (red)
            require(mean[0] > mean[1] + 3, "the old Extrapolation no longer draws black brighter than the dark beside it");
        else
            require(mean[0] < mean[1] && mean[0] < 8, "Extrapolation draws black brighter than the dark beside it");
        for (const Image& shown : clip.shown)
            for (size_t y = 0; y < H; ++y)
                stream.write(reinterpret_cast<const char*>(&shown[(y * W + Patches::Dark + Patches::Reach) * 3]),
                             std::streamsize((W - Patches::Dark - Patches::Reach) * 3));
    }
}
} // namespace

int main(int argc, char** argv)
try
{
    require(argc == 5, "net.spv shaders OUT record|check|expect-red|missing|black|black-red");
    const std::string what = argv[4];
    const char* place = std::getenv("NR_RDX_SDR_INPLACE");
    const bool inPlace = !place || *place != '0';
    option("NR_RENODX_ROBUST", "1");
    option("NR_RDX_CD", "0");
    option("NR_RENODX_PROF", "0");
    Gpu gpu;
    gpu.open(false);
    Surrogate net(gpu, argv[1]);
    std::ofstream stream(argv[3], std::ios::binary);
    stream.exceptions(std::ios::failbit | std::ios::badbit);
    if (what == "missing")
    {
        const Played off = play(gpu, net, argv[2], Cases[0], Off, false), clip = play(gpu, net, argv[2], Cases[0], Auto, false);
        const int step = hardestStep(off, clip);
        std::printf("Real, without Auto's files: hardest step on the flat dark wall %d code(s)\n", step);
        require(step >= 3, "without its files Auto does not go by the block");
        return 0;
    }
    if (what == "black" || what == "black-red")
    {
        black(gpu, net, argv[2], stream, what == "black-red");
        stream.close();
        return 0;
    }
    for (const Case& one : Cases)
    {
        Played off;
        for (const uint32_t restore : { Off, EveryBlock, Smooth, Auto })
        {
            const auto clip = play(gpu, net, argv[2], one, restore, false);
            // The bridge reads the answer straight from the stage where the frame is decoded in place.
            if (inPlace)
                require(play(gpu, net, argv[2], one, restore, true).shown == clip.shown, "the read-back picture is not the stored one");
            if (restore == Off)
                off = clip;
            else if (restore == Auto && what == "expect-red")
            {
                const int step = hardestStep(off, clip);
                std::printf("%s, as before: hardest step on the flat dark wall %d code(s), lift of the wall %.2f -> %.2f codes\n",
                            one.name, step, lift(off), lift(clip));
                require(step >= 3, "the old rule no longer draws the edge this test is about");
            }
            else if (restore == Auto && what == "check")
                check(off, clip, one);
            // (Sade's own pictures are another engine's since 2.1.19: compare218.sh and ghost219.sh look at them. The restore is
            // the same code for every method.)
            if (restore != Auto && one.method != Sade)
                for (const Image& image : clip.shown)
                    stream.write(reinterpret_cast<const char*>(image.data()), std::streamsize(image.size()));
        }
    }
    stream.close();
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "%s\n", e.what());
    return 1;
}
