// Karma uzun kosu: yontem (Ortak Hizli, Sade V1-V3, Ekstrapolasyon), guc, stil ve derinlik rastgele anlarda degisir. Gercek nr::renodx::Stage, yapay ag (tests/fast217.comp), gercek resim uzerinde gezen kamera, figurler, ani isik, kesme, eksik ve bozuk vektor.
// karma NET.spv SPV TOHUM TAKAS(00|12|23: iki Sade surumunun yeri degisir) KARE DERINLIK CIKTI.rgb CIKTI.ozet RESIM.rgb RW RH ; eski bicim: KURAL(S|O) GUC KARE DERINLIK CIKTI.rgb CIKTI.ozet RESIM.rgb RW RH  -> her kare: goruntu (ham rgb), ag girdisinin ozeti
#include "fast217_fixture.inc"
#include <cstdio>
#include <cmath>
#include <fstream>
#include <limits>
#include <random>
#ifdef ORTAK
extern void* g_gpu;
#endif
namespace {
struct Tap { Gpu& gpu; VkBuffer buffer[2]{}; VkDeviceMemory memory[2]{}; void* mapped[2]{}; static constexpr size_t bytes = size_t(W) * H * 8;
  explicit Tap(Gpu& g) : gpu(g) { for (int i = 0; i < 2; ++i) { VkBufferCreateInfo ci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; ci.size = bytes; ci.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT; VK_OK(vkCreateBuffer(gpu.device, &ci, nullptr, &buffer[i]));
    VkMemoryRequirements r{}; vkGetBufferMemoryRequirements(gpu.device, buffer[i], &r); gpu.allocate(r, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, memory[i]); VK_OK(vkBindBufferMemory(gpu.device, buffer[i], memory[i], 0)); VK_OK(vkMapMemory(gpu.device, memory[i], 0, VK_WHOLE_SIZE, 0, &mapped[i])); } }
  ~Tap() { for (int i = 0; i < 2; ++i) { vkDestroyBuffer(gpu.device, buffer[i], nullptr); vkFreeMemory(gpu.device, memory[i], nullptr); } }
  void take(unsigned call, VkImage image) { VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; b.srcAccessMask = rw; b.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT; vkCmdPipelineBarrier(gpu.cmd, all, transfer, 0, 1, &b, 0, nullptr, 0, nullptr);
    VkBufferImageCopy c{}; c.imageSubresource = layer; c.imageExtent = {W, H, 1}; vkCmdCopyImageToBuffer(gpu.cmd, image, VK_IMAGE_LAYOUT_GENERAL, buffer[call], 1, &c);
    b.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; b.dstAccessMask = VK_ACCESS_HOST_READ_BIT; vkCmdPipelineBarrier(gpu.cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &b, 0, nullptr, 0, nullptr); } };
std::vector<uint8_t> pic; int RW, RH;
double tri(double x) { x = std::fmod(x, 2.0); if (x < 0) x += 2; return x < 1 ? x : 2 - x; }
struct Cam { int x, y; };
Cam cam(int t) { const int cut = t / 150; const double u = t - 150 * cut; const double hiz = (cut % 4 == 0) ? 7 : (cut % 4 == 1) ? 0 : (cut % 4 == 2) ? 23 : 2.6;
  const double x = 37 * (cut * 53 % 11) + hiz * u + 14 * std::sin(u / 9.), y = 29 * (cut * 31 % 7) + 9 * std::sin(u / 17. + cut) * (hiz != 0);
  return {int(std::lround(tri(x / (RW - W)) * (RW - W))), int(std::lround(tri(y / (RH - H)) * (RH - H)))}; }
bool keser(int t) { return t % 300 == 0; }                       // oyunun bildirdigi kesme; 150'deki bildirilmez
bool vektor(int t) { const int u = t % 150; return !(u >= 90 && u < 97); }
float isik(int t) { const int u = t % 150; return u == 60 || u == 61 ? 1.7f : u == 62 ? 1.35f : (u >= 110 && u < 120) ? .35f : 1.f; }
struct Fig { double cx, cy, a, b; int r, g, bl; };
void figs(int t, Fig* f, int& n) { const double u = t % 150; n = 0; f[n++] = {W * .52 + 3 * std::sin(t * .3), H * .62 + 2 * std::cos(t * .37), W * .085, H * .24, 60, 72, 58};
  for (int k = 0; k < 3; ++k) { const double v = 4.5 + 3 * k; f[n++] = {std::fmod(u * v + 170 * k, W + 60.) - 30, H * (.3 + .2 * k), W * .012 * (k + 1), H * .035 * (k + 1), 200 - 60 * k, 60 + 70 * k, 90}; } }
int fig_at(int x, int y, const Fig* f, int n) { for (int k = 0; k < n; ++k) { const double dx = (x - f[k].cx) / f[k].a, dy = (y - f[k].cy) / f[k].b; if (dx * dx + dy * dy < 1) return k; } return -1; }
void drawLong(Frame& colour, Frame& motion, Frame& depth, int t)
{
    const Cam c = cam(t), p = cam(t ? t - 1 : 0); Fig f[4], g[4]; int n, m; figs(t, f, n); figs(t ? t - 1 : 0, g, m); const float L = isik(t); const bool bozuk = t % 150 >= 130 && t % 150 < 138, kaba = (t / 75) % 2;
    for (int y = 0; y < int(H); ++y) for (int x = 0; x < int(W); ++x) {
        const int k = fig_at(x, y, f, n); const uint8_t* q = &pic[(size_t(c.y + y) * RW + c.x + x) * 3]; const unsigned h = (unsigned(x) * 73856093u) ^ (unsigned(y) * 19349663u) ^ (unsigned(t) * 83492791u);
        float v[3]; for (int i = 0; i < 3; ++i) v[i] = k < 0 ? q[i] : (i == 0 ? f[k].r : i == 1 ? f[k].g : f[k].bl) + float((unsigned((x - int(f[k].cx)) * 7 + (y - int(f[k].cy)) * 13) & 15u)) * 1.5f;
        uint8_t rgb[4]; for (int i = 0; i < 3; ++i) rgb[i] = uint8_t(std::clamp(v[i] * L + float((h >> 9) % 3) - 1.f, 0.f, 255.f)); rgb[3] = 255;
        float mx = k < 0 ? float(c.x - p.x) : float(g[k].cx - f[k].cx), my = k < 0 ? float(c.y - p.y) : float(g[k].cy - f[k].cy); if (std::abs(mx) > 200 || std::abs(my) > 200) mx = my = 0;
        if (kaba) { const unsigned b = (unsigned(x / 16) * 2654435761u) ^ (unsigned(y / 16) * 40503u * 65537u) ^ (unsigned(t) * 97u); mx += float(int(b >> 20 & 255) - 128) / 230.f; my += float(int(b >> 11 & 255) - 128) / 230.f; }
        if (bozuk) { const unsigned b = h % 11; if (b == 0) mx = std::numeric_limits<float>::quiet_NaN(); if (b == 1) my = std::numeric_limits<float>::infinity(); if (b == 2) mx = -60000.f; if (b == 3) my = 4000.f; }
        const _Float16 mv[2]{static_cast<_Float16>(mx), static_cast<_Float16>(my)}; const float z = k < 0 ? .8f : .2f + .05f * k;
        std::memcpy(colour.mapped + y * colour.pitch + x * 4, rgb, 4); std::memcpy(motion.mapped + y * motion.pitch + x * 4, mv, 4); std::memcpy(depth.mapped + y * depth.pitch + x * 4, &z, 4); }
}
uint64_t ozet(const void* d, size_t n) { const uint64_t* p = static_cast<const uint64_t*>(d); uint64_t h = 1469598103934665603ull; for (size_t i = 0; i < n / 8; ++i) { h ^= p[i]; h *= 1099511628211ull; h ^= h >> 29; } return h; }
}
#ifndef ANA
#define ANA main
#endif
int ANA(int argc, char** argv)
try {
    require(argc >= 12, "uzun NET SPV KURAL GUC KARE DERINLIK RGB OZET RESIM RW RH"); option("NR_RENODX_ROBUST", "1"); option("NR_RDX_CD", "0"); option("NR_RENODX_PROF", "0"); option("NR_RDX_SDR_INPLACE", "1");
    struct Plan { int yontem; float guc; unsigned stil; bool hizli; }; const int kare = std::atoi(argv[5]); std::vector<Plan> plan(static_cast<size_t>(kare)); const int t1 = argv[4][0] - '0', t2 = argv[4][1] - '0';
    { std::mt19937 g(unsigned(std::atoi(argv[3]))); Plan p{}; int kalan = 0; for (auto& q : plan) { if (!kalan--) { kalan = int(g() % 38) + 1; if (g() % 5) p.yontem = int(g() % 5); p.guc = (const float[]){1.f, 1.5f, 2.f, 2.f, 2.4f, 3.f, 3.f}[g() % 7]; if (g() % 4 == 0) { p.stil = g() % 3; p.hizli = g() % 2; } } q = p; if (t1) q.yontem = p.yontem == t1 ? t2 : p.yontem == t2 ? t1 : p.yontem; } } const bool der = argv[6][0] == '1'; RW = std::atoi(argv[10]); RH = std::atoi(argv[11]);
    pic.resize(size_t(RW) * RH * 3); std::ifstream(argv[9], std::ios::binary).read(reinterpret_cast<char*>(pic.data()), std::streamsize(pic.size())); std::ofstream rgbo(argv[7], std::ios::binary), ozo(argv[8]);
#ifdef ORTAK
    if (!g_gpu) { auto* yeni = new Gpu; yeni->open(false); g_gpu = yeni; }
    Gpu& gpu = *static_cast<Gpu*>(g_gpu);
#else
    Gpu gpu; gpu.open(false);
#endif
    Surrogate net(gpu, argv[1]); Tap tap(gpu); StageConfig cfg{}; cfg.shaders = argv[2]; cfg.width = cfg.nr_width = W; cfg.height = cfg.nr_height = H;
    Frame colour{gpu}, motion{gpu}, depth{gpu}; auto init = [&](Frame& f, VkFormat format) { cfg.frame_format = format; f.create(cfg, format); }; init(motion, VK_FORMAT_R16G16_SFLOAT); init(depth, VK_FORMAT_R32_SFLOAT); init(colour, VK_FORMAT_R8G8B8A8_UNORM);
    Stage stage(gpu, cfg); std::vector<uint8_t> rgb(size_t(W) * H * 3);
    for (int i = 0; i < kare; ++i) {
        auto s = cfg.settings; const Plan& P = plan[size_t(i)]; const bool E = P.yontem == 4; const float guc = P.guc;
        s.passes_mode = 1; s.fast_method = E ? 1u : 0u; s.fast_interleaved_passes = s.fast_interleaved_preset = 2; s.fast_strength = guc; if (E) s.fast_passes[0] = guc; s.fast_sade = E ? 0u : uint32_t(P.yontem); s.style = P.stil; stage.set(s); drawLong(colour, motion, depth, i);
        const auto cmd = gpu.cmd; VK_OK(vkResetCommandBuffer(cmd, 0)); VK_OK(vkResetDescriptorPool(gpu.device, net.pool, 0)); VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT; VK_OK(vkBeginCommandBuffer(cmd, &bi));
        StageFrame f{}; f.reset = keser(i); f.after_upscale = false; f.output = f.colour = upload(colour); if (der && guc > 2.f && !E) f.depth = upload(depth); f.style_grade = P.stil != 0; f.style_grade_accel = P.stil != 0 && P.hizli; f.depth_gain_only = true; const bool valid = vektor(i); f.fast_motion_available = valid; if (valid) f.motion = upload(motion); f.motion_scale_x = 1.f / W; f.motion_scale_y = 1.f / H;
        unsigned calls = 0; Stage::Network network = [&](uint32_t pass, const auto& p, const auto& n, bool) { require(pass < 2 && calls < 2, "ag"); tap.take(calls++, p.image); net.record(p, n); };
        require(stage.record(cmd, f, network) == calls, "ag sayisi"); { const uint32_t v = stage.sade_active(); require(E || P.yontem == 0 ? !v : !v || v == uint32_t(P.yontem), "calisan yontem"); require(!(P.yontem >= 1 && P.yontem <= 3 && valid) || v, "Sade calismadi"); }
        for (unsigned k = 0; k < calls; ++k) {}
        transition(cmd, colour.image, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, all, VK_ACCESS_MEMORY_WRITE_BIT, transfer, VK_ACCESS_TRANSFER_READ_BIT);
        VkBufferImageCopy c{}; c.bufferOffset = colour.plane; c.bufferRowLength = colour.pitch / 4; c.bufferImageHeight = H; c.imageExtent = {W, H, 1}; c.imageSubresource = layer; vkCmdCopyImageToBuffer(cmd, colour.image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, colour.staging, 1, &c);
        VkMemoryBarrier v{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; v.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; v.dstAccessMask = VK_ACCESS_HOST_READ_BIT; vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &v, 0, nullptr, 0, nullptr); VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &cmd; VK_OK(vkQueueSubmit(gpu.queue, 1, &si, VK_NULL_HANDLE)); VK_OK(vkQueueWaitIdle(gpu.queue)); net.clear();
        for (unsigned y = 0; y < H; ++y) for (unsigned x = 0; x < W; ++x) std::memcpy(&rgb[(size_t(y) * W + x) * 3], colour.mapped + colour.plane + y * colour.pitch + x * 4, 3);
        rgbo.write(reinterpret_cast<char*>(rgb.data()), std::streamsize(rgb.size())); { size_t kotu = 0; for (unsigned k = 0; k < calls; ++k) { const uint16_t* z = static_cast<const uint16_t*>(tap.mapped[k]); for (size_t q = 0; q < Tap::bytes / 2; ++q) kotu += (z[q] & 0x7C00u) == 0x7C00u; } require(!kotu, "aga gecersiz sayi girdi"); }
        ozo << i << ' ' << calls << ' ' << stage.sade_active() << ' ' << P.yontem; for (unsigned k = 0; k < calls; ++k) ozo << ' ' << std::hex << ozet(tap.mapped[k], Tap::bytes) << std::dec; ozo << '\n';
        if (i % 100 == 99) { long rss = 0; std::ifstream st("/proc/self/statm"); long a; st >> a >> rss; std::printf("%d. kare, bellek %ld MB\n", i + 1, rss * 4 / 1024); std::fflush(stdout); }
    }
    std::puts("BITTI"); return 0;
} catch (const std::exception& e) { std::fprintf(stderr, "HATA %s\n", e.what()); return 1; }
