#pragma once
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <vector>

namespace lnr {
using Clock = std::chrono::steady_clock;
inline double elapsed(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}
inline void require(bool ok, const char *message) {
    if (!ok)
        throw std::runtime_error(message);
}
struct Header {
    uint32_t magic, w, h, id, scene, flags, reserved[2];
    float time, exposure, padding[2];
    size_t pixels() const {
        require(magic == 0x31524e4c && flags < 16 && !reserved[0] && !reserved[1] && !padding[0] &&
                    !padding[1] && std::isfinite(time) && time >= 0 && std::isfinite(exposure) &&
                    exposure > 0,
                "bad frame format");
        require(w && h && w <= 4096 && h <= 4096 && w * h <= 4096 * 2160, "bad dimensions");
        return size_t(w) * h;
    }
};
static_assert(sizeof(Header) == 48 && sizeof(float) == 4);

using RGB = std::array<float, 3>;
using Pixel = std::array<float, 7>;
using Weights = std::array<float, 316>;
static_assert(sizeof(Pixel) == 28 && sizeof(RGB) == 12);
inline Weights load(const char *name) {
    uint32_t h[4]{};
    Weights m{};
    std::ifstream file(name, std::ios::binary);
    file.read(reinterpret_cast<char *>(h), sizeof(h));
    file.read(reinterpret_cast<char *>(m.data()), sizeof(m));
    require(file && file.peek() == EOF && h[0] == 0x314d4e4c && h[1] == 1 && h[2] == 316,
            "missing, truncated or incompatible model");
    auto raw = reinterpret_cast<const unsigned char *>(m.data());
    uint32_t sum = 2166136261u;
    for (size_t i = 0; i < sizeof(m); i++)
        sum = (sum ^ raw[i]) * 16777619u;
    require(sum == h[3], "weight checksum");
    for (float v : m)
        require(std::isfinite(v) && std::abs(v) <= 16, "invalid weight");
    require(m.back() >= 0 && m.back() <= 1, "invalid blend");
    return m;
}

template <int In, int Out> inline void linear(const float *m, const float *x, float *z, bool relu) {
    for (int j = 0; j < Out; j++)
        z[j] = m[In * Out + j];
    for (int i = 0; i < In; i++)
        for (int j = 0; j < Out; j++)
            z[j] += m[j * In + i] * x[i];
    if (relu)
        for (int j = 0; j < Out; j++)
            z[j] = std::max(0.f, z[j]);
}

class Session {
    Weights m;
    Header last{};
    bool valid = false;
    int mode;
    bool debug;
    std::vector<Pixel> previous;
    std::vector<RGB> history, blend, low;

    void infer(const Pixel *x, int w, int h) {
        int stride = (w + 3) / 4;
        for (int j = 0; j < h; j += 4)
            for (int i = 0; i < w; i += 4) {
                RGB b{};
                for (int r = j; r < j + 4; r++)
                    for (int u = i; u < i + 4; u++) {
                        auto &p = x[std::min(h - 1, r) * w + std::min(w - 1, u)];
                        for (int c = 0; c < 3; c++)
                            b[c] += p[c] * .0625f;
                    }
                low[(j / 4) * stride + i / 4] = b;
            }
        for (int j = 0; j < h; j++)
            for (int i = 0; i < w; i++) {
                int k = j * w + i;
                float f[9], a[12], b[12];
                for (int c = 0; c < 3; c++) {
                    f[c] = x[k][c];
                    f[c + 3] = f[c] - .25f * (x[j + 1 < h ? k + w : k][c] + x[j ? k - w : k][c] +
                                              x[i + 1 < w ? k + 1 : k][c] + x[i ? k - 1 : k][c]);
                    f[c + 6] = low[(j / 4) * stride + i / 4][c];
                }
                linear<9, 12>(m.data(), f, a, true);
                linear<12, 12>(m.data() + 120, a, b, true);
                linear<12, 3>(m.data() + 276, b, delta[k].data(), false);
            }
    }

  public:
    std::vector<RGB> y, delta, aligned, confidence;
    double model_ms = 0;
    bool duplicate = false, reset_frame = false;
    explicit Session(const char *path, int which, bool record)
        : m(load(path)), mode(which), debug(record) {
        require(mode >= 0 && mode <= 2, "mode");
    }
    void reset() { valid = false; }
    void reload(const char *path) {
        m = load(path);
        reset();
    }
    void reserve(const Header &h) {
        size_t n = h.pixels();
        y.resize(n);
        delta.resize(n);
        previous.resize(n);
        history.resize(n);
        blend.resize(n);
        low.resize(((h.w + 3) / 4) * ((h.h + 3) / 4));
        if (debug) {
            aligned.resize(n);
            confidence.resize(n);
        }
    }
    size_t bytes() const {
        return sizeof(Pixel) * previous.capacity() +
               sizeof(RGB) * (y.capacity() + delta.capacity() + history.capacity() + blend.capacity() +
                              aligned.capacity() + confidence.capacity() + low.capacity());
    }
    void process(const Header &h, const std::vector<Pixel> &x) {
        size_t n = h.pixels();
        require(n == x.size(), "tensor size");
        for (const auto &p : x)
            for (int c = 0; c < 7; c++)
                require(std::isfinite(p[c]) &&
                            ((c == 3 || c == 4) ? std::abs(p[c]) <= 32768 : p[c] >= 0 && p[c] <= 1),
                        "invalid pixel");
        duplicate = valid && h.id == last.id && h.scene == last.scene;
        if (duplicate) {
            require(!std::memcmp(&h, &last, sizeof(h)) && previous == x, "conflicting duplicate");
            model_ms = 0;
            return;
        }
        reset_frame = !valid || (h.flags & 1) || ((last.flags ^ h.flags) & 14) ||
                      h.scene != last.scene || h.w != last.w || h.h != last.h || h.id <= last.id ||
                      h.id - last.id != 1 || h.time <= last.time || h.time - last.time > .25f;
        reserve(h);
        auto start = Clock::now();
        infer(x.data(), h.w, h.h);
        model_ms = elapsed(start);
        const float light =
            reset_frame ? 0 : std::max(0.f, 1 - 4 * std::abs(last.exposure / h.exposure - 1));
        for (size_t k = 0; k < n; k++) {
            auto &p = x[k];
            bool hud = (h.flags & 8) && p[6] >= .5f, flow = h.flags & 2;
            float u = float(k % h.w) + (flow ? p[3] : 0), v = float(k / h.w) + (flow ? p[4] : 0);
            float trust = 0;
            RGB a{};
            if (mode && !reset_frame && u >= 0 && v >= 0 && u <= h.w - 1 && v <= h.h - 1) {
                uint32_t i = uint32_t(u), j = uint32_t(v);
                size_t ul = j * h.w + i, ur = ul + (i + 1 < h.w), off = j + 1 < h.h ? h.w : 0;
                auto sample = [&](const auto &field, int c) {
                    auto row = [&](size_t d) {
                        return field[ul + d][c] * (1 - (u - i)) + field[ur + d][c] * (u - i);
                    };
                    return row(0) * (1 - (v - j)) + row(off) * (v - j);
                };
                float diff = 0;
                for (int c = 0; c < 3; c++) {
                    a[c] = sample(history, c);
                    diff = std::max(diff, std::abs(sample(previous, c) - p[c]));
                }
                trust = 1;
                if (mode == 2) {
                    trust = std::max(0.f, 1 - 10 * diff) * light * (flow ? 1.f : .5f);
                    if ((h.flags & 4) && std::abs(sample(previous, 5) - p[5]) > .03f)
                        trust = 0;
                }
                if (hud)
                    trust = 0;
            }
            if (debug) {
                aligned[k] = a;
                confidence[k].fill(trust);
            }
            for (int c = 0; c < 3; c++) {
                float d = delta[k][c];
                blend[k][c] = hud ? 0 : d + (a[c] - d) * trust * m.back();
                y[k][c] = std::clamp(p[c] + blend[k][c], 0.f, 1.f);
            }
        }
        previous = x;
        history.swap(blend);
        last = h;
        valid = true;
    }
    const auto &correction() const { return history; }
};
} // namespace lnr
