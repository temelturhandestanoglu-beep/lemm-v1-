// Kare yeniden kullanim (nr::frame_reuse::Stage) + Ekstrapolasyon, GERCEK ag ile. Urun koduna girmez.
// fr KOK SPV FRSPV KARELER.bin SAHNE KARE CIKTI KIP GUC   KIP: 0 her kare ag, 1 tek yonlu bolunmus, 2 tek yonlu tek kare

#include "/dev/shm/fr/kalite_inc.cpp"

#include "nr_frame_reuse.hpp"
#include "nr_frame_reuse_policy.hpp"
int main(int ac, char** av) try {
    require(ac == 10, "args"); option("NR_RENODX_ROBUST", "1"); option("NR_RDX_CD", "0"); option("NR_RENODX_PROF", "0"); option("NR_RDX_SDR_INPLACE", "1");
    Gpu gpu; gpu.open(false); const char *kay = std::getenv("FR_KAYIT"), *oyn = std::getenv("FR_OYNAT"); auto net = oyn ? nullptr : std::make_unique<Net>(gpu, av[1]); std::ofstream ko; std::ifstream ki; if (kay) ko.open(kay, std::ios::binary); if (oyn) { ki.open(oyn, std::ios::binary); require(ki.good(), "FR_OYNAT"); }
    constexpr size_t N = size_t(W) * H * 8; VkBuffer kb[4]{}; VkDeviceMemory km[4]{}; char* kp[4]{}; for (int i = 0; i < 4; ++i) { VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; c.size = N; c.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT; VK_OK(vkCreateBuffer(gpu.device, &c, nullptr, &kb[i])); VkMemoryRequirements r{}; vkGetBufferMemoryRequirements(gpu.device, kb[i], &r); gpu.allocate(r, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, km[i]); VK_OK(vkBindBufferMemory(gpu.device, kb[i], km[i], 0)); VK_OK(vkMapMemory(gpu.device, km[i], 0, VK_WHOLE_SIZE, 0, (void**)&kp[i])); } unsigned kn = 0;
    const auto kop = [&](VkCommandBuffer c, VkImage im, unsigned b, bool oku) { VkMemoryBarrier q{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; q.srcAccessMask = q.dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT; vkCmdPipelineBarrier(c, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &q, 0, nullptr, 0, nullptr); VkBufferImageCopy r{}; r.imageSubresource = layer; r.imageExtent = {W, H, 1}; if (oku) vkCmdCopyBufferToImage(c, kb[b], im, VK_IMAGE_LAYOUT_GENERAL, 1, &r); else vkCmdCopyImageToBuffer(c, im, VK_IMAGE_LAYOUT_GENERAL, kb[b], 1, &r); vkCmdPipelineBarrier(c, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &q, 0, nullptr, 0, nullptr); }; const unsigned S = std::atoi(av[5]), L = std::atoi(av[6]), kip = std::atoi(av[8]); const float guc = float(std::atof(av[9]));
    Frame motion{gpu}, depth{gpu}, colour{gpu}; StageConfig cfg{}; cfg.shaders = av[2]; cfg.width = cfg.nr_width = W; cfg.height = cfg.nr_height = H;
    auto init = [&](Frame& f, VkFormat t) { cfg.frame_format = t; f.create(cfg, t); }; init(motion, VK_FORMAT_R16G16_SFLOAT); init(depth, VK_FORMAT_R32_SFLOAT); init(colour, CF);
    auto& s = cfg.settings; s.passes_mode = 1; s.passes = 2; s.fast_method = 1; s.fast_strength = guc; s.fast_passes[0] = guc;
    std::ifstream in(av[4], std::ios::binary); std::ofstream out(av[7], std::ios::binary); const size_t plane = size_t(W) * H * 4; unsigned ag = 0;
    for (unsigned sc = 0; sc < S; ++sc) {
        Stage st(gpu, cfg); std::unique_ptr<nr::frame_reuse::Stage> fr;
        if (kip) { nr::frame_reuse::Stage::Config c; c.width = W; c.height = H; c.frame_format = CF; c.guides = {W, H, W, H}; c.period = 2; const bool whole = nr::frame_reuse::mode_whole(kip); c.bidi = false; c.bidi_whole = false; c.uni_whole = whole; c.delay = true; c.display_filter = false;
            const bool d = !std::getenv("DERINLIKSIZ"); c.context = d; c.fwd_check = !d; c.stay_fixed = 6.f; nr::HostDevice h = gpu; h.queue = gpu.queue; h.arch = nr::Arch::rdna2; fr = std::make_unique<nr::frame_reuse::Stage>(h, c, av[3]); }
        for (unsigned t = 0; t < L; ++t) {
            auto rd = [&](Frame& d, unsigned l) { require(d.pitch == W * 4, "pitch"); in.seekg(std::streamoff((size_t(sc) * L + t) * 4 + l) * std::streamoff(plane)); in.read((char*)d.mapped, plane); require(in.good(), "frames"); };
            rd(colour, 0); rd(motion, 2); rd(depth, 3); auto cmd = gpu.cmd; VK_OK(vkResetCommandBuffer(cmd, 0)); if (net) VK_OK(vkResetDescriptorPool(gpu.device, net->pool, 0));
            VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT; VK_OK(vkBeginCommandBuffer(cmd, &bi));
            StageFrame f{}; f.reset = t == 0; f.after_upscale = false; f.output = f.colour = upload(colour); f.motion = upload(motion); f.fast_motion_available = true; if (!std::getenv("DERINLIKSIZ")) f.depth = upload(depth); f.depth_inverted = false; f.depth_gain_only = true; f.motion_scale_x = 1.f / W; f.motion_scale_y = 1.f / H;
            VkCommandBuffer netCmd = cmd; const StageFrame* rf = nullptr; nr::frame_reuse::Stage::Split parts; unsigned calls = 0;
            Stage::Network nw = [&](uint32_t pass, const nr::ColourFrame& p, const nr::ColourFrame& n, bool reset) {
                if (oyn) { const unsigned b = kn++ % 4; ki.seekg(std::streamoff(size_t(sc) * L + t) * std::streamoff(N)); ki.read(kp[b], N); require(ki.good(), "kayit"); if (parts.tail) netCmd = parts.rest_count ? parts.rest[parts.rest_count - 1] : parts.tail; kop(netCmd, n.image, b, true); ++calls; return; }
                nr::EngineFrame e{}; const auto& mv = rf ? rf->motion : f.motion; e.colour = p; e.target = n; e.motion = mv; e.motion_scale_x = rf ? rf->motion_scale_x : f.motion_scale_x; e.motion_scale_y = rf ? rf->motion_scale_y : f.motion_scale_y; e.motion_texture_width = mv.width; e.motion_texture_height = mv.height; e.reset = reset; e.feature = pass + 1;
                const auto nm = st.network_motion(); require(!nm.use && !nm.history.image, "beklenmeyen gecmis"); nr::Controls c{}; if (nm.raw) { c.intensity = 1.f; net->rt->set_style_grade(false); } else net->rt->set_style_grade(true);
                if (fr) net->rt->set_history_strength(1.f / float(std::max(1u, fr->gap())));
                if (parts.tail) { std::array<nr::NetworkSplit, nr::frame_reuse::Stage::kMaxPieces - 1> cuts{}; const uint32_t steps = net->rt->network_steps(); for (uint32_t i = 0; i <= parts.rest_count; ++i) { const float share = parts.cuts ? parts.cuts[i] : parts.share; cuts[i].second = i ? parts.rest[i - 1] : parts.tail; cuts[i].before_step = uint32_t(std::lround(share * steps)); if (i < parts.rest_count) cuts[i].next = &cuts[i + 1]; }
                    net->rt->record_engine_split(netCmd, e, c, cuts.front()); netCmd = cuts[parts.rest_count].second; }
                else net->rt->record_engine(netCmd, e, c);
                if (kay) kop(netCmd, n.image, 0, false);
                ++calls; };
            if (fr) { auto r = fr->record(cmd, f, [&](VkCommandBuffer head, const StageFrame& input) { rf = &input; parts = fr->split(); netCmd = head; return parts.tail ? st.record_split(head, input, nw, [&](VkCommandBuffer) { return netCmd; }) : st.record(head, input, nw); }, {}); require(r.ok, "yeniden kullanim"); }
            else st.record(cmd, f, nw);
            ag += calls; auto r = colour.image; transition(cmd, r, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all, VK_ACCESS_MEMORY_WRITE_BIT, transfer, VK_ACCESS_TRANSFER_READ_BIT);
            VkBufferImageCopy bc{}; bc.bufferOffset = colour.plane; bc.bufferRowLength = colour.pitch / colour.texel; bc.bufferImageHeight = H; bc.imageExtent = {W, H, 1}; bc.imageSubresource = layer; vkCmdCopyImageToBuffer(cmd, r, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, colour.staging, 1, &bc);
            VkMemoryBarrier vis{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; vis.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; vis.dstAccessMask = VK_ACCESS_HOST_READ_BIT; vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &vis, 0, nullptr, 0, nullptr); VK_OK(vkEndCommandBuffer(cmd));
            VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &cmd; const auto t0 = std::chrono::steady_clock::now(); VK_OK(vkQueueSubmit(gpu.queue, 1, &si, VK_NULL_HANDLE)); VK_OK(vkQueueWaitIdle(gpu.queue));
            if (kay) ko.write(kp[0], N);
            std::printf("sahne %u kare %u ag %u  %.0f ms\n", sc, t, calls, std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count()); std::fflush(stdout);
            std::vector<uint8_t> row(size_t(W) * H * 3); for (size_t i = 0; i < size_t(W) * H; ++i) std::memcpy(&row[i * 3], colour.mapped + colour.plane + i * 4, 3); out.write((char*)row.data(), std::streamsize(row.size()));
        }
        if (fr) { fr->cancel(); fr.reset(); } if (net) { for (int k = 1; k < 9; ++k) net->rt->release_feature(k); net->rt->forget_history(); }
    }
    std::printf("BITTI ag cagrisi %u / %u kare\n", ag, S * L); return 0;
} catch (const std::exception& e) { std::fprintf(stderr, "HATA %s\n", e.what()); return 1; }
