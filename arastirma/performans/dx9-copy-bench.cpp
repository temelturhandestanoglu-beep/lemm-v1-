// One CPU copy in isolation. No game, display, D3D transfers, mapped GPU memory or second process.
// Windows uses the bridge's actual helper. Other systems model its two positive-pitch paths.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#ifdef _WIN32
#define NOMINMAX
#include "../../tools/dx9-x86/GpuCopy213.h"
using dx9wire::CopyPackedRows;
static long long ticks()
{
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return t.QuadPart;
}
static double tickMs()
{
    LARGE_INTEGER f;
    QueryPerformanceFrequency(&f);
    return 1000.0 / f.QuadPart;
}
#else
static void CopyPackedRows(unsigned char* dst, const unsigned char* src, unsigned row, unsigned height, unsigned pitch)
{
    if (row == pitch)
        std::memcpy(dst, src, size_t(row) * height);
    else
        for (unsigned y = 0; y < height; ++y)
            std::memcpy(dst + size_t(y) * row, src + size_t(y) * pitch, row);
}
static auto ticks() { return std::chrono::steady_clock::now().time_since_epoch().count(); }
static double tickMs()
{
    using P = std::chrono::steady_clock::period;
    return 1000.0 * P::num / P::den;
}
#endif

static bool bench(unsigned w, unsigned h, unsigned padding, unsigned slots)
{
    const unsigned row = w * 4, pitch = row + padding;
    const size_t frame = size_t(row) * h, stride = size_t(pitch) * h;
    std::vector<unsigned char> src(slots * stride), dst(slots * frame, 0x5a);
    for (size_t i = 0; i < src.size(); ++i)
        src[i] = static_cast<unsigned char>((i * 131u) ^ (i >> 13) ^ (i >> 23));

    constexpr unsigned warmup = 12, rounds = 180;
    const double unit = tickMs();
    std::vector<double> samples;
    samples.reserve(rounds);
    for (unsigned i = 0; i < warmup + rounds; ++i)
    {
        const size_t slot = i % slots;
        auto* s = src.data() + slot * stride;
        auto* d = dst.data() + slot * frame;
        const size_t y = (i * 113u) % h;
        s[y * pitch] ^= 0xff;
        const auto begin = ticks();
        std::atomic_signal_fence(std::memory_order_seq_cst);
        CopyPackedRows(d, s, row, h, pitch);
        std::atomic_signal_fence(std::memory_order_seq_cst);
        const auto end = ticks();
        if (d[y * row] != s[y * pitch] || end <= begin)
            return false;
        if (i >= warmup)
            samples.push_back((end - begin) * unit);
    }
    for (size_t k = 0; k < slots; ++k)
        for (size_t y = 0; y < h; ++y)
            if (std::memcmp(src.data() + k * stride + y * pitch, dst.data() + k * frame + y * row, row) != 0)
                return false;

    std::sort(samples.begin(), samples.end());
    auto p = [&](unsigned pct) { return samples[(pct * rounds + 99) / 100 - 1]; };
    std::printf("%u,%u,%u,%u,%zu,%u,%.4f,%.4f,%.4f,%.4f\n", w, h, padding, slots, frame, rounds,
                p(50), p(95), p(99), frame * 72.0 / 1e9);
    return true;
}

int main()
{
    std::puts("width,height,padding_bytes,slots,frame_bytes,rounds,p50_ms,p95_ms,p99_ms,payload_72fps_GB_s");
    for (unsigned height : { 1080u, 1440u, 2160u })
        for (unsigned slots : { 1u, 3u })
            for (unsigned padding : { 0u, 64u })
                if (!bench(height * 16 / 9, height, padding, slots))
                {
                    std::fputs("Invalid copy or timing sample\n", stderr);
                    return 1;
                }
    return 0;
}
