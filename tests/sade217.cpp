// 2.1.18: Real, Sade and Extrapolation on the real RenoDX stage. Shared is the ABI fallback and input reference.
// fast217.cpp's fixture (scenes, uploads, deterministic surrogate) is reused, its main renamed by sade217.sh. No
// trained weights, no physical GPU and no game are involved.
#include "fast217_fixture.inc"
#include <chrono>
#include <filesystem>

namespace
{
// The scenes below are drawn for a picture 128 pixels wide. They are judged on one five times that size, S: at 128 an 8 x 8 block,
// for which the settled wall is worked out (il.comp, step 2), is as wide as all it is read from. No game is that small.
constexpr int S = int(W) / 128;
enum Rule { Shared, Real, Extrapolated, V3 };
constexpr Rule Pairs[] = { Shared, V3 };
constexpr Rule Sade[] = { V3 };
constexpr const char* Names[] = { "the shared pair", "Real", "Extrapolation", "Sade" };
struct Choice
{
    Rule rule = Shared;
    float strength = 2.f;
    bool operator==(const Choice&) const = default;
};
enum class Effect { None, Blur, Hit, Blast };
constexpr unsigned EffectOn = 4, EffectOff = 6;
struct Setup
{
    const char* name;
    bool guides = false;  // the product's depth guide, bound above 2.00 only
    bool dropouts = false; // frames without motion vectors
    unsigned style = 0;
    bool light = false; // drawLight() in place of the fixture's scenes
    int wall = 0; // drawWall(): 1 the wall alone, 2 with a figure in front of it; 3 drawPan(); drawRun(): 4 alone, 5 figure
    bool unsettled = false; // unsettle()
    Effect effect = Effect::None;
    bool loseMotion = false; // just during the effect
};
// A 5x5 box blur, a red veil on the same blur, or a bright flash fading over it.
// Apply the post effect to the game's RGB only. Motion and depth still describe the original scene.
void postEffect(Frame& colour, Effect effect, unsigned i)
{
    const Image source(colour.mapped, colour.mapped + colour.pitch * H);
    for (int y = 0; y < int(H); ++y)
        for (int x = 0; x < int(W); ++x)
            for (int c = 0; c < 3; ++c)
            {
                int sum = 0;
                for (int dy = -2; dy <= 2; ++dy)
                    for (int dx = -2; dx <= 2; ++dx)
                        sum += source[std::clamp(y + dy, 0, int(H) - 1) * colour.pitch +
                                      std::clamp(x + dx, 0, int(W) - 1) * 4 + c];
                int v = (sum + 12) / 25;
                if (effect == Effect::Hit)
                    v = (v + (c ? 12 : 224)) / 2;
                if (effect == Effect::Blast)
                    v = i == EffectOn ? (v + 3 * 255) / 4 : (v + 255) / 2;
                colour.mapped[y * colour.pitch + x * 4 + c] = uint8_t(v);
            }
}
// A smooth still wall. Two frames of a light over all of it, but for one small lamp that stays as it was: the only
// place whose reprojected increments are still usable then.
constexpr int LightOn = 5, LightOff = 7, LampX = 20 * S, LampY = 24 * S, LampSize = 6 * S;
bool lamp(int x, int y) { return x >= LampX && x < LampX + LampSize && y >= LampY && y < LampY + LampSize; }
void drawLight(Frame& colour, Frame& motion, unsigned i)
{
    const int t = int(i) % int(Length);
    const float gain = t == LightOn ? 1.9f : t == LightOff - 1 ? 1.45f : 1.f;
    for (int y = 0; y < int(H); ++y)
        for (int x = 0; x < int(W); ++x)
        {
            const float wall = (74.f + (.12f * float(x) + .1f * float(y)) / float(S)) * gain;
            const uint8_t rgb[4] { uint8_t(lamp(x, y) ? 128 : wall), uint8_t(lamp(x, y) ? 122 : wall * .96f),
                                   uint8_t(lamp(x, y) ? 131 : wall * .9f), 255 };
            const _Float16 still[2] {};
            std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb, 4);
            std::memcpy(motion.mapped + y * motion.pitch + x * 4, still, 4);
        }
}
// A turning camera: an almost plain wall slides by, a bright figure in front of it stays where it is on the screen (a
// character seen from behind, a weapon). The wall that comes out from behind it looks the same in place as a frame ago.
constexpr int Slide = 11 * S, FigureX = 58 * S, FigureY = 36 * S, Apart = 3 * S; // (Apart: how far from a figure its marks are looked for)
bool figure(int x, int y, int grow = 0)
{
    const long long dx = x - FigureX, dy = y - FigureY, a = 13 * S + grow, b = 20 * S + grow;
    return dx * dx * b * b + dy * dy * a * a < a * a * b * b;
}
void drawWall(Frame& colour, Frame& motion, Frame& depth, unsigned i, bool withFigure)
{
    const int t = int(i) % int(Length);
    for (int y = 0; y < int(H); ++y)
        for (int x = 0; x < int(W); ++x)
        {
            const bool front = withFigure && figure(x, y), knob = (x / (4 * S) + y / (5 * S)) % 3 == 0;
            const float wall = 61.f + (.06f * float(x + Slide * t) + .05f * float(y)) / float(S);
            const uint8_t rgb[4] { uint8_t(front ? (knob ? 236 : 168) : wall), uint8_t(front ? (knob ? 232 : 121) : wall * .71f),
                                   uint8_t(front ? (knob ? 214 : 190) : wall * .62f), 255 };
            const _Float16 back[2] { static_cast<_Float16>(front || !t ? 0 : Slide), 0 };
            const float z = front ? .18f : .82f;
            std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb, 4);
            std::memcpy(motion.mapped + y * motion.pitch + x * 4, back, 4);
            std::memcpy(depth.mapped + y * depth.pitch + x * 4, &z, 4);
        }
}
// The same turn over a wall full of fine detail, by whole pixels and with the right vectors.
constexpr int Pan = 3;
void drawPan(Frame& colour, Frame& motion, Frame& depth, unsigned i)
{
    const int t = int(i) % int(Length);
    for (int y = 0; y < int(H); ++y)
        for (int x = 0; x < int(W); ++x)
        {
            const unsigned u = unsigned(x + Pan * t), v = unsigned(y);
            const unsigned grain = ((u * 73856093u) ^ (v * 19349663u)) >> 7 & 31u;
            const bool joint = v % 9 == 0 || (u + (v / 9 % 2) * 8) % 17 == 0;
            const float wall = (joint ? 58.f : 104.f + 9.f * float((u / 17 + v / 9) % 3)) + float(grain);
            const uint8_t rgb[4] { uint8_t(wall), uint8_t(wall * .86f), uint8_t(wall * .7f), 255 };
            const _Float16 back[2] { static_cast<_Float16>(t ? Pan : 0), 0 };
            const float z = .6f;
            std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb, 4);
            std::memcpy(motion.mapped + y * motion.pitch + x * 4, back, 4);
            std::memcpy(depth.mapped + y * depth.pitch + x * 4, &z, 4);
        }
}
// A figure runs along a still wall. What it uncovers showed the figure a frame ago: no old increment is usable there, and
// the nearest ones around are partly the figure's own.
constexpr int Run = 7 * S, RunFrom = 22 * S;
bool runner(int x, int y, int t, int grow = 0) { return figure(x - (RunFrom + Run * t) + FigureX, y, grow); }
void drawRun(Frame& colour, Frame& motion, Frame& depth, unsigned i, bool withFigure)
{
    const int t = int(i) % int(Length);
    for (int y = 0; y < int(H); ++y)
        for (int x = 0; x < int(W); ++x)
        {
            const bool front = withFigure && runner(x, y, t);
            const float wall = 118.f + (.05f * float(x) + .04f * float(y)) / float(S);
            const uint8_t rgb[4] { uint8_t(front ? 30 : wall), uint8_t(front ? 208 : wall * .93f),
                                   uint8_t(front ? 226 : wall * .84f), 255 };
            const _Float16 back[2] { static_cast<_Float16>(front && t ? -Run : 0), 0 };
            const float z = front ? .18f : .82f;
            std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb, 4);
            std::memcpy(motion.mapped + y * motion.pitch + x * 4, back, 4);
            std::memcpy(depth.mapped + y * depth.pitch + x * 4, &z, 4);
        }
}
// What the runner leaves on the wall it has just uncovered: the mean difference to the wall without it, in codes.
float trailOnTheWall(const Image& with, const Image& without, int t)
{
    double sum = 0;
    size_t count = 0;
    for (int y = 2; y < int(H) - 2; ++y)
        for (int x = 2; x < int(W) - 2; ++x)
            if (runner(x, y, t - 1) && !runner(x, y, t, Apart))
                for (int c = 0; c < 3; ++c, ++count)
                {
                    const size_t at = (size_t(y) * W + size_t(x)) * 3 + size_t(c);
                    sum += std::abs(float(with[at]) - float(without[at]));
                }
    return count ? float(sum / double(count)) : 0.f;
}
// The real network needs a few frames for a place it has not seen before. A stand-in for that: in what the runner has
// uncovered within three frames the answer is what the network was shown, without its effect.
constexpr int Unsettled = 3;
bool uncovered(int x, int y, int t, int grow = 0)
{
    for (int k = 1; k <= Unsettled && k <= t; ++k)
        if (runner(x, y, t - k))
            return !runner(x, y, t, grow);
    return false;
}
void unsettle(Gpu& gpu, const nr::ColourFrame& shown, const nr::ColourFrame& answer, int t)
{
    std::vector<VkImageCopy> rows;
    for (int y = 0; y < int(H); ++y)
        for (int x = 0, from = -1; x <= int(W); ++x)
        {
            const bool in = x < int(W) && uncovered(x, y, t);
            if (in && from < 0)
                from = x;
            if (!in && from >= 0)
            {
                VkImageCopy c {};
                c.srcSubresource = c.dstSubresource = layer;
                c.srcOffset = c.dstOffset = { from, y, 0 };
                c.extent = { uint32_t(x - from), 1, 1 };
                rows.push_back(c);
                from = -1;
            }
        }
    if (rows.empty())
        return;
    VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
    b.srcAccessMask = rw;
    b.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    vkCmdPipelineBarrier(gpu.cmd, all, transfer, 0, 1, &b, 0, nullptr, 0, nullptr);
    vkCmdCopyImage(gpu.cmd, shown.image, VK_IMAGE_LAYOUT_GENERAL, answer.image, VK_IMAGE_LAYOUT_GENERAL, uint32_t(rows.size()), rows.data());
    b.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    b.dstAccessMask = rw;
    vkCmdPipelineBarrier(gpu.cmd, transfer, all, 0, 1, &b, 0, nullptr, 0, nullptr);
}
// What 3.00 adds to 2.00 on the wall the runner has just uncovered, against the wall without a runner: the mean
// difference, in codes.
float unevenStrength(const Image& with3, const Image& with2, const Image& wall3, const Image& wall2, int t)
{
    double sum = 0;
    size_t count = 0;
    for (int y = 2; y < int(H) - 2; ++y)
        for (int x = 2; x < int(W) - 2; ++x)
            if (uncovered(x, y, t, Apart))
                for (int c = 0; c < 3; ++c, ++count)
                {
                    const size_t at = (size_t(y) * W + size_t(x)) * 3 + size_t(c);
                    sum += std::abs((float(with3[at]) - float(with2[at])) - (float(wall3[at]) - float(wall2[at])));
                }
    return count ? float(sum / double(count)) : 0.f;
}
// How far the wall the runner has uncovered within the last frames is from the same wall without a runner, in codes; and the
// line along each of the outlines it had then: how much that difference changes across it, over a pixel on either side.
float wrongTone(const Image& with, const Image& without, int t)
{
    double sum = 0;
    size_t count = 0;
    for (int y = 2; y < int(H) - 2; ++y)
        for (int x = 2; x < int(W) - 2; ++x)
            if (uncovered(x, y, t, Apart))
                for (int c = 0; c < 3; ++c, ++count)
                {
                    const size_t at = (size_t(y) * W + size_t(x)) * 3 + size_t(c);
                    sum += std::abs(float(with[at]) - float(without[at]));
                }
    return count ? float(sum / double(count)) : 0.f;
}
float oldOutlines(const Image& with, const Image& without, int t)
{
    const auto off = [&](int x, int y)
    {
        const size_t at = (size_t(y) * W + size_t(x)) * 3;
        return float(with[at + 1]) - float(without[at + 1]);
    };
    double sum = 0;
    size_t count = 0;
    for (int k = 1; k <= Unsettled + 1 && k <= t; ++k)
        for (int y = 3; y < int(H) - 3; ++y)
            for (int x = 3; x < int(W) - 3; ++x)
                if (runner(x, y, t - k) && !runner(x - 1, y, t - k) && !runner(x + 1, y, t, Apart))
                {
                    sum += std::abs(off(x + 1, y) - off(x - 2, y));
                    ++count;
                }
    return count ? float(sum / double(count)) : 0.f;
}
// The settled wall's values are worked out for a block of pixels at once (il.comp, step 2). What they add to the picture must not
// jump where one block ends and the next begins: the mean step over the whole edge of a block, and as a measure the one through
// the blocks' middles, on the wall the runner has uncovered within the last frames.
struct Edges
{
    double at = 0, inside = 0;
    size_t count = 0;
    float worst = 0;
    void add(const Image& with, const Image& without, int t)
    {
        const int side = W >= 1440 ? 16 : 8;
        const auto off = [&](int x, int y)
        {
            const size_t k = (size_t(y) * W + size_t(x)) * 3;
            return .2126f * (float(with[k]) - float(without[k])) + .7152f * (float(with[k + 1]) - float(without[k + 1])) +
                   .0722f * (float(with[k + 2]) - float(without[k + 2]));
        };
        for (int down = 0; down < 2; ++down)
            for (int a = side; a + side < int(down ? H : W); a += side)
                for (int b = 0; b + side <= int(down ? W : H); b += side)
                    for (int middle = 0; middle < 2; ++middle)
                    {
                        float sum = 0;
                        bool in = true;
                        for (int k = 0; k < side && in; ++k)
                        {
                            const int u = a + middle * side / 2, x = down ? b + k : u, y = down ? u : b + k;
                            const int px = down ? x : x - 1, py = down ? y - 1 : y;
                            in = uncovered(x, y, t, Apart) && uncovered(px, py, t, Apart);
                            if (in)
                                sum += off(x, y) - off(px, py);
                        }
                        if (!in)
                            continue;
                        const float step = std::abs(sum) / float(side);
                        (middle ? inside : at) += step;
                        count += !middle;
                        if (!middle)
                            worst = std::max(worst, step);
                    }
    }
    void check(const char* name, float strength) const
    {
        std::printf("%s %.2f, %ux%u: mean step at the edge of a block %.4f, through its middle %.4f, largest at an edge %.2f codes (%zu edges)\n",
                    name, strength, W, H, at / double(count), inside / double(count), worst, count);
        require(count > 100 && at <= 1.2 * inside && worst <= 2.f, "the settled wall jumps from one block to the next");
    }
};
// The largest difference a figure makes to the picture of the wall, away from where it stands and from the border the
// wall comes in at. The network looks one pixel around: nothing of the figure belongs there.
float markOnTheWall(const Image& with, const Image& without)
{
    float worst = 0;
    for (int y = 2; y < int(H) - 2; ++y)
        for (int x = 2; x < int(W) - Slide - 12 * S; ++x)
            if (!figure(x, y, Apart))
                for (int c = 0; c < 3; ++c)
                {
                    const size_t at = (size_t(y) * W + size_t(x)) * 3 + size_t(c);
                    worst = std::max(worst, std::abs(float(with[at]) - float(without[at])));
                }
    return worst;
}
// The hardest step in what the pass added (output - input), over 4 pixels of the scene, away from the lamp and the border.
float hardestStep(const Image& out, const Image& in)
{
    const auto edit = [&](int x, int y, int c)
    {
        float sum = 0;
        for (int j = -1; j <= 1; ++j)
            for (int k = -1; k <= 1; ++k)
            {
                const size_t at = (size_t(y + j) * W + size_t(x + k)) * 3 + size_t(c);
                sum += float(out[at]) - float(in[at]);
            }
        return sum / 9.f;
    };
    const auto far = [](int x, int y)
    { return x < LampX - 8 * S || x >= LampX + LampSize + 8 * S || y < LampY - 8 * S || y >= LampY + LampSize + 8 * S; };
    float worst = 0;
    constexpr int step = 4 * S;
    for (int y = 4; y < int(H) - 2 * step; ++y)
        for (int x = 4; x < int(W) - 2 * step; ++x)
            for (int c = 0; c < 3; ++c)
            {
                if (far(x, y) && far(x + step, y))
                    worst = std::max(worst, std::abs(edit(x + step, y, c) - edit(x, y, c)));
                if (far(x, y) && far(x, y + step))
                    worst = std::max(worst, std::abs(edit(x, y + step, c) - edit(x, y, c)));
            }
    return worst;
}
struct Played
{
    Clip rgb, shown; // the picture, and the game's frame it was made from
    std::vector<std::vector<Image>> inputs; // what each network call was shown, bit for bit
    std::vector<std::vector<bool>> restarts; // the reset flag each call got
    std::vector<uint32_t> version; // as reported by the stage: 0 none, 3 Sade
};
// How much of what the stage adds to a place of that wall changes from one frame to the next, in codes.
float flicker(const Played& clip, unsigned from)
{
    double sum = 0;
    size_t count = 0;
    for (unsigned i = from; i < clip.rgb.size(); ++i)
        for (int y = 12; y < int(H) - 12; ++y)
            for (int x = 12; x < int(W) - Pan - 24; ++x)
                for (int c = 0; c < 3; ++c, ++count)
                {
                    const size_t now = (size_t(y) * W + size_t(x)) * 3 + size_t(c), was = now + size_t(Pan) * 3;
                    sum += std::abs((float(clip.rgb[i][now]) - float(clip.shown[i][now])) -
                                    (float(clip.rgb[i - 1][was]) - float(clip.shown[i - 1][was])));
                }
    return float(sum / double(count));
}

// Host copies of the network's own input, taken before each call.
struct Tap
{
    Gpu& gpu;
    VkBuffer buffer[2] {};
    VkDeviceMemory memory[2] {};
    void* mapped[2] {};
    static constexpr size_t bytes = size_t(W) * H * 8;
    explicit Tap(Gpu& g) : gpu(g)
    {
        for (int i = 0; i < 2; ++i)
        {
            VkBufferCreateInfo ci { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
            ci.size = bytes;
            ci.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
            VK_OK(vkCreateBuffer(gpu.device, &ci, nullptr, &buffer[i]));
            VkMemoryRequirements r {};
            vkGetBufferMemoryRequirements(gpu.device, buffer[i], &r);
            gpu.allocate(r, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, memory[i]);
            VK_OK(vkBindBufferMemory(gpu.device, buffer[i], memory[i], 0));
            VK_OK(vkMapMemory(gpu.device, memory[i], 0, VK_WHOLE_SIZE, 0, &mapped[i]));
        }
    }
    ~Tap()
    {
        for (int i = 0; i < 2; ++i)
        {
            vkDestroyBuffer(gpu.device, buffer[i], nullptr);
            vkFreeMemory(gpu.device, memory[i], nullptr);
        }
    }
    void take(unsigned call, VkImage image)
    {
        VkMemoryBarrier b { VK_STRUCTURE_TYPE_MEMORY_BARRIER };
        b.srcAccessMask = rw;
        b.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
        vkCmdPipelineBarrier(gpu.cmd, all, transfer, 0, 1, &b, 0, nullptr, 0, nullptr);
        VkBufferImageCopy c {};
        c.imageSubresource = layer;
        c.imageExtent = { W, H, 1 };
        vkCmdCopyImageToBuffer(gpu.cmd, image, VK_IMAGE_LAYOUT_GENERAL, buffer[call], 1, &c);
        b.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
        b.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(gpu.cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &b, 0, nullptr, 0, nullptr);
    }
};

// Frames [first, last) of the fixture's clip on one stage, the choice of each frame as the menu would set it.
// The stage is new at `first`, so a second call that starts at a switch knows nothing of what ran before it.
Played play(Gpu& gpu, Surrogate& net, Tap& tap, const std::string& shaders, const std::vector<Choice>& plan,
            unsigned first, unsigned last, const Setup& setup)
{
    StageConfig cfg {};
    cfg.shaders = shaders;
    cfg.width = cfg.nr_width = W;
    cfg.height = cfg.nr_height = H;
    Frame colour { gpu }, motion { gpu }, depth { gpu };
    auto init = [&](Frame& f, VkFormat format)
    {
        cfg.frame_format = format;
        f.create(cfg, format);
    };
    init(motion, VK_FORMAT_R16G16_SFLOAT);
    init(depth, VK_FORMAT_R32_SFLOAT);
    init(colour, VK_FORMAT_R8G8B8A8_UNORM);
    Stage stage(gpu, cfg);
    Mode scene { "sade217", 0 };
    scene.intermittent = setup.dropouts;
    Played out;
    for (unsigned i = first; i < last; ++i)
    {
        const Choice now = plan[i];
        // FillMochizukiControls: the same pair settings for both rules, API 0 with the strength for Extrapolation.
        auto s = cfg.settings;
        s.passes = 2;
        s.passes_mode = now.rule == Real ? 0u : 1u;
        s.fast_method = now.rule == Extrapolated ? 1u : 0u;
        s.fast_interleaved_passes = s.fast_interleaved_preset = 2;
        s.fast_strength = now.strength;
        if (now.rule == Extrapolated)
            s.fast_passes[0] = now.strength;
        s.fast_sade = now.rule == V3 ? 3u : 0u;
        s.style = setup.style;
        stage.set(s);
        draw(colour, motion, depth, i, scene);
        if (setup.light)
            drawLight(colour, motion, i);
        if (setup.wall == 3)
            drawPan(colour, motion, depth, i);
        else if (setup.wall >= 4)
            drawRun(colour, motion, depth, i, setup.wall == 5);
        else if (setup.wall)
            drawWall(colour, motion, depth, i, setup.wall == 2);
        const bool affected = setup.effect != Effect::None && i >= EffectOn && i < EffectOff;
        if (affected)
            postEffect(colour, setup.effect, i);
        out.shown.emplace_back();
        for (unsigned y = 0; y < H; ++y)
            for (unsigned x = 0; x < W; ++x)
            {
                const auto* p = colour.mapped + y * colour.pitch + x * 4;
                out.shown.back().insert(out.shown.back().end(), p, p + 3);
            }
        const auto cmd = gpu.cmd;
        VK_OK(vkResetCommandBuffer(cmd, 0));
        VK_OK(vkResetDescriptorPool(gpu.device, net.pool, 0));
        VkCommandBufferBeginInfo bi { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK_OK(vkBeginCommandBuffer(cmd, &bi));
        StageFrame f {};
        f.reset = resetFrame(i) || i == first;
        f.after_upscale = false;
        f.output = f.colour = upload(colour);
        if (setup.guides && now.strength > 2.f && (now.rule == Shared || now.rule == V3))
            f.depth = upload(depth);
        f.depth_gain_only = true;
        const bool valid = scene.hasMotion(i) && !(affected && setup.loseMotion);
        f.fast_motion_available = valid;
        if (valid)
            f.motion = upload(motion);
        f.motion_scale_x = 1.f / W;
        f.motion_scale_y = 1.f / H;
        f.style_grade = f.style_grade_accel = setup.style != 0;
        unsigned calls = 0;
        out.restarts.emplace_back();
        Stage::Network network = [&](uint32_t pass, const auto& p, const auto& n, bool reset)
        {
            require(pass < 2 && calls < 2, "Unexpected network call");
            tap.take(calls++, p.image);
            out.restarts.back().push_back(reset);
            net.record(p, n);
            if (setup.unsettled)
                unsettle(gpu, p, n, int(i) % int(Length));
        };
        require(stage.record(cmd, f, network) == calls, "Wrong recorded network count");
        if (now.rule == Real || now.rule == Extrapolated)
            require(stage.pass_path() == 1 && !stage.sade_active() && calls == (now.rule == Real ? 2u : 1u),
                    "Expected real passes or one extrapolated pass");
        out.version.push_back(stage.sade_active());
        transition(cmd, colour.image, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all,
                   VK_ACCESS_MEMORY_WRITE_BIT, transfer, VK_ACCESS_TRANSFER_READ_BIT);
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
        VK_OK(vkQueueWaitIdle(gpu.queue)); // Fixture-only synchronization for readback.
        net.clear();
        Image rgb;
        rgb.reserve(W * H * 3);
        for (unsigned y = 0; y < H; ++y)
            for (unsigned x = 0; x < W; ++x)
            {
                const auto* p = colour.mapped + colour.plane + y * colour.pitch + x * 4;
                rgb.insert(rgb.end(), p, p + 3);
            }
        out.rgb.push_back(std::move(rgb));
        out.inputs.emplace_back();
        for (unsigned k = 0; k < calls; ++k)
        {
            const auto* p = static_cast<const uint8_t*>(tap.mapped[k]);
            out.inputs.back().emplace_back(p, p + Tap::bytes);
        }
    }
    return out;
}

std::string at(const Setup& setup, const char* what, unsigned frame)
{
    return std::string(setup.name) + ": " + what + " at frame " + std::to_string(frame);
}

// Mean absolute difference of the RGB readbacks in 8-bit codes. Compare the same camera position
// with and without the effect, not two successive frames of a moving camera.
double rgbDistance(const Image& a, const Image& b)
{
    require(!a.empty() && a.size() == b.size(), "Invalid RGB readback");
    uint64_t sum = 0;
    for (size_t k = 0; k < a.size(); ++k)
        sum += std::abs(int(a[k]) - int(b[k]));
    return double(sum) / double(a.size());
}

void recovery(Gpu& gpu, Surrogate& net, Tap& tap, const std::string& spv, float strength)
{
    const std::vector<Choice> plan(Length, { V3, strength });
    constexpr Setup pan { "clean pan", true, false, 0, false, 3 };
    const auto clean = play(gpu, net, tap, spv, plan, 0, Length, pan);
    const auto fresh = play(gpu, net, tap, spv, plan, EffectOff, EffectOff + 1, pan);
    for (const auto effect : { Effect::Blur, Effect::Hit, Effect::Blast })
        for (const bool lost : { false, true })
        {
            Setup trial = pan;
            trial.name = effect == Effect::Blur ? "blur" : effect == Effect::Hit ? "hit" : "blast";
            trial.effect = effect;
            trial.loseMotion = lost;
            const auto clip = play(gpu, net, tap, spv, plan, 0, Length, trial);
            unsigned settled = 1;
            double least = 1.;
            std::printf("Sade %.2f %s, motion %s, clean-frame RGB MAE:", strength, trial.name, lost ? "lost" : "kept");
            for (unsigned i = 0; i < Length; ++i)
            {
                const bool during = i >= EffectOn && i < EffectOff;
                const bool fallback = lost && during;
                require(clip.version[i] == (fallback ? 0u : uint32_t(V3)), at(trial, "wrong Sade path", i));
                if (!fallback)
                {
                    const bool reset = !i || (lost && i == EffectOff);
                    require(clip.restarts[i] == std::vector<bool>(reset ? 2 : 1, reset), at(trial, "unexpected restart", i));
                }
                if (during)
                {
                    require(rgbDistance(clip.shown[i], clean.shown[i]) > 5., at(trial, "weak test input", i));
                    require(clip.rgb[i] != clean.rgb[i], at(trial, "effect not displayed", i));
                    continue;
                }
                require(clip.shown[i] == clean.shown[i], at(trial, "different clean input", i));
                if (i < EffectOn)
                {
                    require(clip.rgb[i] == clean.rgb[i], at(trial, "different pre-effect picture", i));
                    continue;
                }
                if (lost && i == EffectOff)
                    require(clip.rgb[i] == fresh.rgb[0] && clip.inputs[i] == fresh.inputs[0], at(trial, "old history on return", i));
                const double reference = rgbDistance(clean.rgb[i], clean.shown[i]);
                const double edit = rgbDistance(clip.rgb[i], clip.shown[i]);
                const double residual = rgbDistance(clip.rgb[i], clean.rgb[i]);
                std::printf(" %.3f", residual);
                require(reference > 1. && edit >= reference * .5, at(trial, "effect disappeared after clean input", i));
                least = std::min(least, edit / reference);
                if (residual > 1.)
                    settled = i - EffectOff + 2; // first frame after the LAST excursion, one-based
            }
            std::printf(", settled by clean frame %u, min retained edit %.3f\n", settled, least);
            require(settled <= 4, at(trial, "residual exceeds one code after three clean frames", settled));
        }
}
} // namespace

int main(int argc, char** argv)
try
{
    require(argc == 3 || argc == 5, "Usage: sade217 surrogate.spv current-spv [apart-spv shifted-spv]");
    option("NR_RENODX_ROBUST", "1");
    option("NR_RDX_CD", "0");
    option("NR_RENODX_PROF", "0");
    option("NR_RDX_SDR_INPLACE", "1");
    Gpu gpu;
    gpu.open(false);
    Surrogate net(gpu, argv[1]);
    Tap tap(gpu);
    const std::string spv = argv[2];
    if (argc == 5)
    {
        // The settled wall's places are read once for a whole group of blocks (il.comp, gather), step 1's nine places once for
        // a group of pixels (read_group). The picture is, to the bit, the one of a shader that reads them one by one. One
        // place off is seen in every one of them.
        for (const Setup setup : { Setup { "figure", true, false, 0, false, 5 }, Setup { "figure without depth", false, false, 0, false, 5 },
                                   Setup { "unsettled", true, false, 0, false, 5, true }, Setup { "unsettled without depth", false, false, 0, false, 5, true } })
            for (float strength : { 2.f, 3.f })
            {
                const auto shown = [&](const char* shaders, Rule rule = V3) {
                    return play(gpu, net, tap, shaders, std::vector<Choice>(Length, { rule, strength }), 0, Length, setup).rgb;
                };
                const auto now = shown(argv[2]), apart = shown(argv[3]), shifted = shown(argv[4]);
                unsigned off = 0;
                for (unsigned i = 0; i < Length; ++i)
                {
                    require(now[i] == apart[i], at(setup, "a group's shared reads changed the picture", i));
                    off += now[i] != shifted[i];
                }
                require(off, at(setup, "the scene never reads the settled wall", 0));
                std::printf("PASS %s %.2f: %ux%u, %u frames equal to reads one by one, one place off seen on %u\n", setup.name,
                            strength, W, H, Length, off);
                if (setup.unsettled && W >= 1440)   // (blocks of 16 pixels; those of 8 below)
                {
                    const auto wall = play(gpu, net, tap, spv, std::vector<Choice>(Length, { V3, strength }), 0, Length,
                                           { "still wall", setup.guides, false, 0, false, 4 }).rgb;
                    Edges edges;
                    for (unsigned i = 3; i + 1 < Length; ++i)
                        edges.add(now[i], wall[i], int(i));
                    edges.check(setup.name, strength);
                }
            }
        return 0;
    }
    if (S == 1)
    {
    constexpr Setup setups[] = { { "plain" }, { "guided", true }, { "dropouts", true, true }, { "natural", true, false, 1 } };

    // 1. The rule changes the display only: the network is shown the same bytes, on the same frames, in the same slots.
    for (const auto& setup : setups)
        for (float strength : { 2.f, 3.f })
        {
            const auto shared = play(gpu, net, tap, spv, std::vector<Choice>(N, { Shared, strength }), 0, N, setup);
            for (const Rule rule : Sade)
            {
                const auto plain = play(gpu, net, tap, spv, std::vector<Choice>(N, { rule, strength }), 0, N, setup);
                unsigned differs = 0, active = 0;
                for (unsigned i = 0; i < N; ++i)
                {
                    require(shared.inputs[i] == plain.inputs[i], at(setup, "Sade changed the network's input", i));
                    require(shared.restarts[i] == plain.restarts[i], at(setup, "Sade changed a history restart", i));
                    require(!shared.version[i], at(setup, "the shared pair reports Sade", i));
                    require(!plain.version[i] || plain.version[i] == uint32_t(rule), at(setup, "the other version of Sade ran", i));
                    active += plain.version[i] != 0;
                    if (resetFrame(i))
                        require(shared.rgb[i] == plain.rgb[i], at(setup, "a fresh pair depends on the rule", i));
                    differs += shared.rgb[i] != plain.rgb[i];
                }
                require(differs && active == (setup.dropouts ? N / 2 : N), at(setup, "Sade did not run", active));
                std::printf("PASS %s %.2f, %s: identical network input on %u frames, display differs on %u\n", setup.name,
                            strength, Names[rule], N, differs);
            }
        }
    if (W != 128)   // (an odd size: the rest does not depend on it)
        return 0;

    // 2. After every switch the picture equals a stage that was made at that frame: nothing of the previous method, of
    // its strength or of the shared pair's display stabilizer is left. Alternating 6 and 9 frames switches at both slots.
    // Every directed pair of the three shipping choices, plus every directed pair with the ABI fallback.
    constexpr Rule tour[] = { Shared, Real, Extrapolated, V3, Shared, Extrapolated, Real,
                              V3, Real, Shared, V3, Extrapolated, Shared };
    unsigned seen[4][4] {};
    for (unsigned clip = 0; clip < 3; ++clip)
    for (const auto& setup : setups)
    {
        std::vector<Choice> plan(N);
        std::vector<unsigned> starts;
        for (unsigned i = 0, k = 0, left = 0; i < N; ++i, --left)
        {
            if (!left)
            {
                starts.push_back(i);
                left = k % 2 ? 9 : 6;
                ++k;
            }
            const unsigned at = 9 * clip + k - 1;
            plan[i] = { tour[at % (std::size(tour) - 1)], (k + clip) % 3 ? 3.f : 2.f };
            if (i && plan[i].rule != plan[i - 1].rule)
                ++seen[plan[i - 1].rule][plan[i].rule];
        }
        const auto live = play(gpu, net, tap, spv, plan, 0, N, setup);
        unsigned checked = 0, restarted = 0;
        for (size_t k = 0; k < starts.size(); ++k)
        {
            const unsigned from = starts[k], to = k + 1 < starts.size() ? starts[k + 1] : N;
            // A strength change alone keeps the pair's history by design (2.1.17): it is not a method switch.
            const bool method = !k || plan[from].rule != plan[from - 1].rule;
            if (!method)
                continue;
            unsigned end = to;
            for (size_t j = k + 1; j < starts.size() && plan[starts[j]].rule == plan[from].rule; ++j)
                end = j + 1 < starts.size() ? starts[j + 1] : N;
            const auto cold = play(gpu, net, tap, spv, plan, from, end, setup);
            for (bool r : live.restarts[from])
                require(r, at(setup, "a switched method kept a network history", from));
            restarted += unsigned(live.restarts[from].size());
            for (unsigned i = from; i < end; ++i, ++checked)
            {
                require(live.restarts[i] == cold.restarts[i - from], at(setup, "history flags after a switch", i));
                require(live.inputs[i] == cold.inputs[i - from], at(setup, "old network input after a switch", i));
                require(live.rgb[i] == cold.rgb[i - from], at(setup, "old picture after a switch", i));
                require(live.version[i] == cold.version[i - from], at(setup, "wrong method after a switch", i));
            }
        }
        require(checked == N, at(setup, "frames not compared", checked));
        std::printf("PASS %s: %u method segments, %u frames equal a stage started at the switch, %u fresh network runs\n",
                    setup.name, unsigned(starts.size()), checked, restarted);
    }
    for (int from = 0; from < 4; ++from)
        for (int to = 0; to < 4; ++to)
            require(from == to || seen[from][to] >= std::size(setups), "a switch between two methods was not tried");

    // 3. A choice changed on every frame: always a fresh picture of that choice, no pool or set runs out.
    {
        std::vector<Choice> plan(3 * N);
        for (unsigned i = 0; i < plan.size(); ++i)
            plan[i] = { tour[i % (std::size(tour) - 1)], i / 5 % 2 ? 3.f : 2.f };
        // The clip repeats: frame i shows scene frame i % N, which play() draws from the frame number.
        for (unsigned round = 0; round < 3; ++round)
        {
            const std::vector<Choice> part(plan.begin() + round * N, plan.begin() + (round + 1) * N);
            const auto live = play(gpu, net, tap, spv, part, 0, N, setups[1]);
            for (unsigned i = round; i < N; i += 17)
                require(live.rgb[i] == play(gpu, net, tap, spv, part, i, i + 1, setups[1]).rgb[0],
                        at(setups[1], "a switch on every frame", i));
        }
        std::puts("PASS a new choice on each of 216 frames");
    }

    // 4. A damaged package falls back to the shared pair and says so. Neither other choice should be affected.
    for (const Rule rule : Sade)
    {
        namespace fs = std::filesystem;
        const auto its = [&](const std::string& name)
        {
            return name == "renodx_il_sade.spv" || name == "renodx_il_sade_ga.spv";
        };
        unsigned gone = 0;
        const auto bare = fs::temp_directory_path() / ("sade217-" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
        fs::create_directory(bare);
        for (const auto& f : fs::directory_iterator(spv))
            if (!its(f.path().filename().string()))
                fs::copy_file(f.path(), bare / f.path().filename());
            else
                ++gone;
        require(gone == 2, "Not two shaders of this version");
        const std::vector<Choice> wanted(N, { rule, 3.f }), instead(N, { Shared, 3.f });
        const auto fallback = play(gpu, net, tap, bare.string(), wanted, 0, N, setups[1]);
        const auto shared = play(gpu, net, tap, spv, instead, 0, N, setups[1]);
        for (const Rule other : { Real, Extrapolated })
        {
            const std::vector<Choice> there(N, { other, 3.f });
            const auto left = play(gpu, net, tap, bare.string(), there, 0, N, setups[1]);
            const auto intact = play(gpu, net, tap, spv, there, 0, N, setups[1]);
            require(left.rgb == intact.rgb && left.inputs == intact.inputs && left.restarts == intact.restarts,
                    "Missing Sade files changed another method");
        }
        fs::remove_all(bare);
        require(fallback.rgb == shared.rgb && fallback.inputs == shared.inputs, "Missing Sade files changed the picture");
        require(std::count(fallback.version.begin(), fallback.version.end(), 0u) == N, "Missing Sade files reported as Sade");
        std::printf("PASS missing shaders of %s fall back to the shared pair, bit for bit, the other two still run\n", Names[rule]);
    }
    std::puts("PASS Sade test: network input, method switches, fallback on the real RenoDX stage, synthetic network");
    return 0;
    }
    // 5. A sudden light leaves no usable increment over a wide area but for a few stray pixels. Their increments must
    // not be spread over a block of 64 pixels: on a smooth wall the picture stays smooth, during the light and after it.
    for (float strength : { 2.f, 3.f })
    {
        constexpr Setup light { "sudden light", false, false, 0, true };
        // [rule][0 before the light, 1 from it on]. The network's own input holds the same fill for every rule (part 1), so
        // the shared pair's step is what the network answers to it. Sade must not add one of its own.
        float step[4][2] {};
        for (const Rule rule : Pairs)
        {
            const auto clip = play(gpu, net, tap, spv, std::vector<Choice>(Length, { rule, strength }), 0, Length, light);
            for (unsigned i = 1; i < Length; ++i)
            {
                float& worst = step[rule][i >= unsigned(LightOn)];
                worst = std::max(worst, hardestStep(clip.rgb[i], clip.shown[i]));
            }
        }
        std::printf("sudden light %.2f: hardest step before it / from it on, shared %.2f / %.2f, Sade %.2f / %.2f codes\n",
                    strength, step[Shared][0], step[Shared][1], step[V3][0], step[V3][1]);
        for (const Rule rule : Sade)
            require(step[rule][0] < 2.f && step[rule][1] <= step[Shared][1] + .5f, "sudden light: a plate with hard edges on a smooth wall");
    }
    std::puts("PASS no plate on a smooth wall after a sudden light");
    // 6. A figure that stays on the screen leaves nothing of itself on the wall that slides out from behind it, at 3.00 with
    // the depth guide as well: neither its increments nor the outline of where they were found unusable.
    for (float strength : { 2.f, 3.f })
    {
        constexpr Setup alone { "wall", true, false, 0, false, 1 }, before { "figure", true, false, 0, false, 2 };
        float mark[4] {};
        for (const Rule rule : Pairs)
        {
            const std::vector<Choice> plan(Length, { rule, strength });
            const auto wall = play(gpu, net, tap, spv, plan, 0, Length, alone), both = play(gpu, net, tap, spv, plan, 0, Length, before);
            for (unsigned i = 2; i < Length; ++i)
                mark[rule] = std::max(mark[rule], markOnTheWall(both.rgb[i], wall.rgb[i]));
        }
        std::printf("figure before a sliding wall %.2f: largest mark left on the wall, shared %.0f, Sade %.0f codes\n", strength,
                    mark[Shared], mark[V3]);
        for (const Rule rule : Sade)
            require(mark[rule] <= 2.f, "a figure leaves its outline on the wall behind it");
    }
    std::puts("PASS no outline of a figure on the wall it uncovers");
    // 7. A wall that is followed rightly does not flicker: the other pass's measurement stays in the picture there.
    for (float strength : { 2.f, 3.f })
    {
        constexpr Setup pan { "pan", true, false, 0, false, 3 };
        float moved[4] {};
        for (const Rule rule : Pairs)
            moved[rule] = flicker(play(gpu, net, tap, spv, std::vector<Choice>(Length, { rule, strength }), 0, Length, pan), 6);
        std::printf("a wall followed over %u frames %.2f: change of the effect from frame to frame, shared %.3f, Sade %.3f codes\n",
                    unsigned(Length), strength, moved[Shared], moved[V3]);
        for (const Rule rule : Sade)
            require(moved[rule] <= .05f, "a wall that is followed rightly flickers");
    }
    std::puts("PASS no flicker on a wall that is followed rightly");
    // 8. A wall that a running figure uncovers has the wall's own tone at once, nothing of the figure's.
    for (float strength : { 2.f, 3.f })
    {
        constexpr Setup alone { "still wall", true, false, 0, false, 4 }, before { "runner", true, false, 0, false, 5 };
        float trail[4] {};
        for (const Rule rule : Pairs)
        {
            const std::vector<Choice> plan(Length, { rule, strength });
            const auto wall = play(gpu, net, tap, spv, plan, 0, Length, alone), both = play(gpu, net, tap, spv, plan, 0, Length, before);
            for (unsigned i = 2; i + 1 < Length; ++i)
                trail[rule] += trailOnTheWall(both.rgb[i], wall.rgb[i], int(i)) / float(Length - 3);
        }
        std::printf("figure running along a wall %.2f: left on the wall it uncovers, shared %.2f, Sade %.2f codes\n", strength,
                    trail[Shared], trail[V3]);
        for (const Rule rule : Sade)
            require(trail[rule] <= .3f, "a running figure leaves its tone on the wall");
    }
    std::puts("PASS no soft trail behind a running figure");
    // 9. The network's first answers in a place it has not seen are not settled. 2.00 shows them as they are; what 3.00 adds
    // to them is the settled wall's, so that it draws no band of its own as wide as the figure's way. With the depth guide,
    // and in a game that has none.
    for (const bool guides : { true, false })
    {
        const Setup alone { "still wall", guides, false, 0, false, 4, false }, before { "unsettled", guides, false, 0, false, 5, true };
        float uneven[4] {};
        for (const Rule rule : Pairs)
        {
            Clip shown[2][2];
            for (int over = 0; over < 2; ++over)
            {
                const std::vector<Choice> plan(Length, { rule, over ? 3.f : 2.f });
                shown[0][over] = play(gpu, net, tap, spv, plan, 0, Length, alone).rgb;
                shown[1][over] = play(gpu, net, tap, spv, plan, 0, Length, before).rgb;
            }
            for (unsigned i = 2; i + 1 < Length; ++i)
                uneven[rule] += unevenStrength(shown[1][1][i], shown[1][0][i], shown[0][1][i], shown[0][0][i], int(i)) / float(Length - 3);
        }
        std::printf("a network unsettled for %d frames, %s depth: what 3.00 adds there against the wall around, shared %.2f, Sade %.2f codes off\n",
                    Unsettled, guides ? "with" : "without", uneven[Shared], uneven[V3]);
        for (const Rule rule : Sade)
            require(uneven[rule] <= 1.f, "3.00 draws a band where the network is not settled");
    }
    std::puts("PASS 3.00 has its strength where the network is not settled");
    // 10. Nor does what 2.00 shows there draw the figure's way: the wall it uncovered has the settled wall's tone while the
    // network makes up its mind, and none of the outlines of the last frames is a line on it.
    for (const bool guides : { true, false })
        for (float strength : { 2.f, 3.f })
        {
            const Setup alone { "still wall", guides, false, 0, false, 4, false }, before { "unsettled", guides, false, 0, false, 5, true };
            float tone[4] {}, line[4] {};
            Edges edges;
            for (const Rule rule : Pairs)
            {
                const std::vector<Choice> plan(Length, { rule, strength });
                const auto wall = play(gpu, net, tap, spv, plan, 0, Length, alone).rgb, both = play(gpu, net, tap, spv, plan, 0, Length, before).rgb;
                for (unsigned i = 3; i + 1 < Length; ++i)
                {
                    tone[rule] += wrongTone(both[i], wall[i], int(i)) / float(Length - 4);
                    line[rule] += oldOutlines(both[i], wall[i], int(i)) / float(Length - 4);
                    if (rule == V3)
                        edges.add(both[i], wall[i], int(i));
                }
            }
            std::printf("a network unsettled for %d frames, %s depth %.2f: tone off, shared %.2f, Sade %.2f; step at the old outlines, shared %.2f, Sade %.2f codes\n",
                        Unsettled, guides ? "with" : "without", strength, tone[Shared], tone[V3], line[Shared], line[V3]);
            for (const Rule rule : Sade)
            {
                require(tone[rule] <= 2.5f, "the wall behind a running figure shows the network's unsettled answer");
                require(line[rule] <= 1.3f, "old outlines of a running figure are lines on the wall");
            }
            edges.check(guides ? "unsettled" : "unsettled without depth", strength);
        }
    std::puts("PASS the settled wall's tone behind a running figure, no old outlines, no step from block to block");
    // 11. The two-frame interruption ends before the fixture's next cut. No forced reset on return.
    for (float strength : { 2.f, 3.f })
        recovery(gpu, net, tap, spv, strength);
    std::puts("PASS Sade recovery after blur, red veil and blast with and without motion loss (synthetic network)");
    std::puts("PASS Sade test: sudden light, uncovered wall, steady wall, running figure, unsettled network, old outlines on the real RenoDX stage, synthetic network");
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "FAIL %s\n", e.what());
    return 1;
}
