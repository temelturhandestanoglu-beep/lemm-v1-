// GPL-3.0. Same-frame references for bidirectional Mochizuki Frame Reuse.
#pragma once
#include <cstdint>
#include <utility>

namespace LemmySdr
{
// The Present context reuses its input only after its normal completion fence. Rotate the input
// at that point, keeping the last two originals as textures, without copying either one.
template <class Texture> struct FrameReferences
{
    static constexpr uint64_t maxBytes = 64ull << 20;
    Texture previous[2] {};
    uint64_t ids[2] {}, current = 0;
    bool unavailable = false;

    void Invalidate() noexcept { current = ids[0] = ids[1] = 0; }
    void Reset() noexcept
    {
        Invalidate();
        previous[0].Reset();
        previous[1].Reset();
        unavailable = false;
    }

    // Allocate both surfaces or neither. Do not retry a failed optional allocation every frame.
    template <class Size, class Make> bool Prepare(Size bytesPerTexture, Make make) noexcept
    {
        if (unavailable || previous[0])
            return !unavailable;
        unavailable = true;
        try
        {
            const uint64_t bytes = bytesPerTexture();
            if (!bytes || bytes > maxBytes / 2)
                return false;
            Texture a = make(), b = make();
            if (!a || !b)
                return false;
            previous[0] = std::move(a);
            previous[1] = std::move(b);
            unavailable = false;
            return true;
        }
        catch (...)
        {
            return false;
        }
    }

    bool Rotate(Texture& input) noexcept
    {
        if (!current)
            return false;
        std::swap(previous[1], previous[0]);
        std::swap(input, previous[0]);
        ids[1] = ids[0];
        ids[0] = std::exchange(current, 0);
        return true;
    }

    // Called between enqueue and consumer execution. A warm-up may name the new input without yet
    // having an answer. Never infer which image was shown from the reuse mode or from a cadence.
    template <class Origin> auto Resolve(const Texture& input, const Origin& origin) noexcept -> decltype(input.Get())
    {
        if (!origin.currentId || (ids[0] && origin.currentId - 1 != ids[0]))
            Invalidate();
        current = origin.currentId;
        if (!origin.valid || !origin.sourceId || origin.age > 2 || current < origin.sourceId ||
            current - origin.sourceId != origin.age)
            return nullptr;
        if (!origin.age)
            return input.Get();
        const unsigned index = origin.age - 1;
        return ids[index] == origin.sourceId ? previous[index].Get() : nullptr;
    }
};
} // namespace LemmySdr
