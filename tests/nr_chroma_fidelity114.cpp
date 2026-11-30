#include "../OptiScaler/dlssnr/amd/NrColourGuardPalette.h"
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <stdexcept>

// Independent double-precision SDR oracle; do not call production transfer
// helpers when calculating the expected luminance/chromaticity.
using Linear = std::array<double, 3>;
static double Decode114(float x) {
    return x <= .04045f ? double(x) / 12.92 : std::pow((double(x) + .055) / 1.055, 2.4);
}
static float Encode114(double x) {
    return float(x <= .0031308 ? x * 12.92 : 1.055 * std::pow(x, 1.0 / 2.4) - .055);
}
static NcgColour Encoded114(Linear x, float alpha = .37f) {
    return {Encode114(x[0]), Encode114(x[1]), Encode114(x[2]), alpha};
}
static Linear Linear114(NcgColour x) { return {Decode114(x.r), Decode114(x.g), Decode114(x.b)}; }
static double Luma114(Linear x) { return .2126 * x[0] + .7152 * x[1] + .0722 * x[2]; }
static void Require114(bool yes, const char* what) { if (!yes) throw std::runtime_error(what); }
static bool Same114(NcgColour a, NcgColour b) { return std::memcmp(&a, &b, sizeof a) == 0; }

int main() {
    try {
        unsigned cases = 0;
        const NcgColour source = Encoded114({.18, .24, .12});
        // A zero setting must return every bit, including signed zero and NaN
        // payloads. This rejects an accidental decode/encode on the disabled path.
        for (unsigned i = 0; i < 4096; ++i) {
            NcgColour corrected{float(i) / 4095.f, float((i * 7) % 4096) / 4095.f,
                                float((i * 13) % 4096) / 4095.f, std::bit_cast<float>(0x80000000u)};
            Require114(Same114(NcgChromaFidelity(corrected, source, 0.f), corrected), "fidelity=0 changed bits");
        }
        for (std::uint32_t bits : {0x80000000u, 0x7fc12345u, 0x7f800000u, 0xff800000u}) {
            NcgColour corrected{std::bit_cast<float>(bits), .4f, .7f, std::bit_cast<float>(bits)};
            Require114(Same114(NcgChromaFidelity(corrected, source, 0.f), corrected), "fidelity=0 altered special bits");
        }
        ++cases;

        const std::array<Linear, 5> sources{{{.12, .24, .18}, {.26, .16, .11}, {.2, .2, .2},
                                           {.08, .2, .26}, {.31, .17, .28}}};
        double worstLuma = 0, worstChroma = 0, worstMiddle = 0;
        for (unsigned i = 0; i < 64; ++i) {
            auto corrected = Encoded114({.09 + .002 * i, .11 + .001 * i, .17 + .0015 * i});
            auto original = Encoded114(sources[i % sources.size()]);
            const auto n = Linear114(corrected), s = Linear114(original);
            const double ny = Luma114(n), sy = Luma114(s);
            const auto full = NcgChromaFidelity(corrected, original, 1.f);
            const auto q = Linear114(full);
            const double qy = Luma114(q);
            worstLuma = std::max(worstLuma, std::abs(qy - ny));
            worstChroma = std::max({worstChroma, std::abs(q[0] / qy - s[0] / sy), std::abs(q[2] / qy - s[2] / sy)});
            Require114(std::abs(qy - ny) <= 1e-5, "fidelity=1 changed NR linear luminance");
            Require114(std::abs(q[0] / qy - s[0] / sy) <= 1e-4 && std::abs(q[2] / qy - s[2] / sy) <= 1e-4,
                       "fidelity=1 did not retain source chromaticity");
            Require114(std::bit_cast<std::uint32_t>(full.a) == std::bit_cast<std::uint32_t>(corrected.a), "fidelity=1 changed alpha");
            const auto middle = Linear114(NcgChromaFidelity(corrected, original, .5f));
            for (unsigned c = 0; c < 3; ++c) {
                const double target = s[c] * ny / sy;
                Require114(target < 1.0, "test input unexpectedly requires gamut limiting");
                const double error = std::abs(middle[c] - .5 * (n[c] + target));
                worstMiddle = std::max(worstMiddle, error);
                Require114(error <= 1e-5, "fidelity=.5 is not the linear midpoint");
            }
        }
        cases += 2;

        // Saturated source requires a common gamut scale; channel clipping would
        // violate the luminance invariant even if it kept each channel <= 1.
        for (auto saturated : {Linear{.95, .001, .001}, Linear{.001, .95, .001}, Linear{.001, .001, .95}}) {
            const auto corrected = Encoded114({.8, .8, .8});
            const auto result = NcgChromaFidelity(corrected, Encoded114(saturated), 1.f);
            Require114(result.r >= 0.f && result.r <= 1.f && result.g >= 0.f && result.g <= 1.f && result.b >= 0.f && result.b <= 1.f,
                       "gamut-limited channel exceeds [0,1]");
            Require114(std::abs(Luma114(Linear114(result)) - Luma114(Linear114(corrected))) <= 1e-5,
                       "gamut limiting changed luminance");
        }
        ++cases;

        for (auto black : {Encoded114({0, 0, 0}), Encoded114({1e-9, 1e-9, 1e-9})}) {
            Require114(Same114(NcgChromaFidelity(source, black, 1.f), source), "black source did not bypass exactly");
            Require114(Same114(NcgChromaFidelity(black, source, 1.f), black), "black NR did not bypass exactly");
        }
        ++cases;
        for (float invalid : {-0.1f, 1.1f, std::numeric_limits<float>::infinity(), std::numeric_limits<float>::quiet_NaN()}) {
            auto bad = source; bad.g = invalid;
            Require114(Same114(NcgChromaFidelity(source, bad, 1.f), source), "invalid source did not bypass exactly");
            Require114(Same114(NcgChromaFidelity(bad, source, 1.f), bad), "invalid NR did not bypass exactly");
        }
        ++cases;
        std::cout << "nr_chroma_fidelity114: cases=" << cases << " worst_luma=" << worstLuma
                  << " worst_chroma=" << worstChroma << " worst_middle=" << worstMiddle << " passed\n";
    } catch (const std::exception& error) {
        std::cerr << "nr_chroma_fidelity114 FAILED: " << error.what() << '\n';
        return 1;
    }
}
