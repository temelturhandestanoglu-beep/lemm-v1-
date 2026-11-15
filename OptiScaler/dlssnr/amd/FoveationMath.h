#pragma once

#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>

// Derived from OpenNR-OptiScaler 710dee8165726738edd767727cfec835261a5e5d,
// OptiScaler/dlssnr/amd/Foveation.h. The density profile, its integral and inverse
// originate in maximedgoulet/FoveatedDLSS5 (MIT, Copyright (c) 2025 Carlos Lopez Jr.).
// Preserve Licenses/FoveatedDLSS5_LICENSE.txt with distributions.
namespace AmdPreSr::Foveation
{
inline constexpr std::uint32_t kMaxExtent = 16384;
inline constexpr float kMinEdge = .2f;
inline constexpr double kMinSaving = .05;

// The host builds with /fp:fast. Bit checks remain valid when the compiler is
// allowed to assume ordinary floating-point arithmetic contains no NaNs/Infs.
inline bool Finite(float x) {return (std::bit_cast<std::uint32_t>(x) & 0x7f800000u) != 0x7f800000u;}
inline bool Finite(double x) {return (std::bit_cast<std::uint64_t>(x) & 0x7ff0000000000000ull) != 0x7ff0000000000000ull;}

struct Axis
{
    float a = 1, b = 0, e = 1, g = 1;
    bool operator==(const Axis&) const = default;
};
inline bool Valid(const Axis& p)
{
    return Finite(p.a) && Finite(p.b) && Finite(p.e) && Finite(p.g) &&
           p.a >= 0 && p.a <= 1 && p.b >= 0 && p.b <= 2 && p.e >= kMinEdge && p.e <= 1 &&
           p.g > 0 && p.g <= 1;
}
inline double G(double tau, const Axis& p)
{
    if (tau <= p.a) return tau;
    const double k = 1.0 - p.e, end = p.a + p.b, area = p.b * (1.0 - .5 * k);
    if (tau >= end) return p.a + area + p.e * (tau - end);
    const double q = (tau - p.a) / p.b, q2 = q * q;
    return p.a + p.b * (q - k * (q2 * q - .5 * q2 * q2));
}
inline double GInverse(double g, const Axis& p)
{
    if (g <= p.a) return g;
    const double k = 1.0 - p.e, area = p.b * (1.0 - .5 * k);
    if (g >= p.a + area) return p.a + p.b + (g - p.a - area) / p.e;
    const double r = (g - p.a) / p.b;
    double q = r;
    for (unsigned i = 0; i != 4; ++i)
    {
        const double q2 = q * q;
        q = std::clamp(q - (q - k * (q2 * q - .5 * q2 * q2) - r) /
                               (1 - k * (3 * q2 - 2 * q2 * q)), 0.0, 1.0);
    }
    return p.a + p.b * q;
}
inline double Warp(double n, const Axis& p)
{
    if (p.g >= 1) return n;
    const double t = 2 * n - 1;
    return .5 + .5 * (t < 0 ? -1 : 1) * G(std::abs(t), p) / p.g;
}
inline double Unwarp(double v, const Axis& p)
{
    if (p.g >= 1) return v;
    const double s = 2 * v - 1;
    return .5 + .5 * (s < 0 ? -1 : 1) * GInverse(std::abs(s) * p.g, p);
}
inline double SolveEdge(double a, double b, double g)
{
    if (a >= 1) return g == 1 ? 1 : -1;
    if (b <= 0) return (g - a) / (1 - a);
    if (a + b <= 1) return (g - a - .5 * b) / (1 - a - .5 * b);
    const double q = (1 - a) / b, s = q * q * q - .5 * q * q * q * q;
    return s > 0 ? 1 - (a + b * q - g) / (b * s) : -1;
}
struct Params
{
    float centreWidth = .5f, centreHeight = .6f, falloff = .12f, edge = .5f;
};
inline bool Valid(const Params& p)
{
    return Finite(p.centreWidth) && Finite(p.centreHeight) && Finite(p.falloff) &&
           Finite(p.edge) && p.centreWidth >= 0 && p.centreWidth <= 1 &&
           p.centreHeight >= 0 && p.centreHeight <= 1 && p.falloff >= 0 && p.falloff <= 1 &&
           p.edge >= kMinEdge && p.edge <= 1;
}
// 0 Kapalı, 1 Hafif, 2 Dengeli, 3 Agresif. Unknown persisted values fail closed.
inline Params Preset(int preset)
{
    switch (preset)
    {
    case 1: return {.60f, .70f, .15f, .60f};
    case 2: return {.50f, .60f, .12f, .50f};
    case 3: return {.40f, .50f, .10f, .35f};
    default: return {1, 1, 0, 1};
    }
}
struct Grid
{
    std::uint32_t width = 0, height = 0, workWidth = 0, workHeight = 0;
    Axis x{}, y{};
    bool Valid() const
    {
        return width > 0 && height > 0 && width <= kMaxExtent && height <= kMaxExtent &&
               workWidth > 0 && workHeight > 0 && workWidth <= width && workHeight <= height &&
               Foveation::Valid(x) && Foveation::Valid(y);
    }
    bool Active() const {return Valid() && (workWidth != width || workHeight != height);}
    double Share() const
    {
        return Valid() ? double(workWidth) * workHeight / (double(width) * height) : 1.0;
    }
    // The shape matters even if two presets round to the same working dimensions.
    // Reusing that history would reinterpret old motion in a different coordinate grid.
    bool operator==(const Grid&) const = default;
};
inline Axis MakeAxis(std::uint32_t full, std::uint32_t& work, double centre,
                     double falloffPx, double edge, std::uint32_t align)
{
    work = full;
    if (full < 64 || full > kMaxExtent || align == 0 || align > kMaxExtent ||
        !Finite(centre) || !Finite(falloffPx) || !Finite(edge) ||
        centre < 0 || centre >= 1 || falloffPx < 0 || edge < kMinEdge || edge >= 1)
        return {};
    Axis p;
    p.a = float(centre);
    p.b = float(std::clamp(falloffPx / (.5 * full), 0.0, 2.0));
    Axis want = p;
    want.e = float(edge);
    const auto low = std::uint32_t(std::floor(G(1, want) * full / align)) * align;
    double best = 2;
    for (std::uint32_t w : {low, low + align})
    {
        if (w == 0 || w > full) continue;
        if ((full - w) & 1u) --w;
        const double e = SolveEdge(p.a, p.b, double(w) / full);
        if (w == 0 || w >= full || !Finite(e) || e < kMinEdge || e >= 1 ||
            std::abs(e - edge) >= best) continue;
        best = std::abs(e - edge);
        work = w;
    }
    if (work == full) return {};
    p.g = float(double(work) / full);
    p.e = float(SolveEdge(p.a, p.b, p.g));
    if (!Valid(p)) {work = full; return {};}
    return p;
}
inline Grid MakeGrid(std::uint32_t width, std::uint32_t height, const Params& params,
                     std::uint32_t align = 64)
{
    Grid grid{width, height, width, height};
    if (!grid.Valid() || !Valid(params) || align == 0 || align > kMaxExtent) return grid;
    const double falloffPx = double(params.falloff) * height;
    grid.x = MakeAxis(width, grid.workWidth, params.centreWidth, falloffPx, params.edge, align);
    grid.y = MakeAxis(height, grid.workHeight, params.centreHeight, falloffPx, params.edge, align);
    if (!grid.Valid() || grid.Share() > 1 - kMinSaving)
        return {width, height, width, height};
    return grid;
}
} // namespace AmdPreSr::Foveation
