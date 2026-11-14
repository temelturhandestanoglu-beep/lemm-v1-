#pragma once

#include <array>
#include <bit>
#include <cstdint>
#include <cstring>
#include <algorithm>
#include <cmath>

namespace TemporalCamera
{
using Matrix = std::array<float, 16>;
inline constexpr Matrix Identity { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 };

struct Frame
{
    Matrix forward {};
    Matrix inverse {};
    uint64_t stamp = 0;
    bool valid = false;
};

inline bool AreInverses(const Matrix& forward, const Matrix& inverse)
{
    for (size_t i = 0; i < forward.size(); ++i)
    {
        // Streamline uses FLT_MAX as its missing-value marker. Check bits under /fp:fast.
        if ((std::bit_cast<uint32_t>(forward[i]) & 0x7fffffffu) >= 0x7f7fffffu ||
            (std::bit_cast<uint32_t>(inverse[i]) & 0x7fffffffu) >= 0x7f7fffffu)
            return false;
    }
    for (unsigned row = 0; row < 4; ++row)
    {
        for (unsigned col = 0; col < 4; ++col)
        {
            double value = 0, magnitude = 0;
            for (unsigned k = 0; k < 4; ++k)
            {
                const double term = double(forward[row * 4 + k]) * inverse[k * 4 + col];
                value += term;
                magnitude += std::abs(term);
            }
            if (std::abs(value - Identity[row * 4 + col]) > .001 * std::max(1.0, magnitude))
                return false;
        }
    }
    return true;
}

template<class GameMatrix>
void Save(Frame& slot, uint64_t stamp, const GameMatrix& forward, const GameMatrix& inverse)
{
    static_assert(sizeof(GameMatrix) == sizeof(Matrix));
    std::memcpy(slot.forward.data(), &forward, sizeof(Matrix));
    std::memcpy(slot.inverse.data(), &inverse, sizeof(Matrix));
    slot.stamp = stamp;
    slot.valid = AreInverses(slot.forward, slot.inverse);
}

template<class GameMatrix>
void Resolve(const Frame& slot, uint64_t stamp, bool reset, bool active, GameMatrix& forward, GameMatrix& inverse)
{
    static_assert(sizeof(GameMatrix) == sizeof(Matrix));
    if (!active || reset || !slot.valid || slot.stamp != stamp)
        return;
    std::memcpy(&forward, slot.forward.data(), sizeof(Matrix));
    std::memcpy(&inverse, slot.inverse.data(), sizeof(Matrix));
}
}
