#pragma once
// GPL-3.0. The draggable divider follows OpenNR-OptiScaler 66498b53348.
// Only an identified, current answer can reveal the corresponding game's pixels.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>

namespace Divider222
{
using Request = std::uint32_t;
inline constexpr unsigned Unit = 10000;
enum class Status : unsigned { Waiting, Shown, Unverified, Reused, Geometry, Colour, Upscaler, Recording };

inline unsigned Position(float value) noexcept
{
    return std::isfinite(value) ? unsigned(std::clamp(value, 0.f, 1.f) * Unit + .5f) : Unit / 2;
}
inline unsigned Columns(unsigned width, unsigned position) noexcept
{
    return unsigned((std::uint64_t(width) * std::min(position, Unit) + Unit / 2) / Unit);
}

template<class Origin> Status CheckFrame(const Origin& origin, bool ran, bool geometry, bool colour) noexcept
{
    if (!colour)
        return Status::Colour;
    if (!geometry)
        return Status::Geometry;
    if (origin.valid && origin.age)
        return Status::Reused;
    if (!ran || !origin.valid || !origin.currentId || origin.sourceId != origin.currentId)
        return Status::Unverified;
    return Status::Shown;
}

struct Control
{
    // Only the menu writes the request. The recording path publishes a single-use overlay ticket
    // after it has queued the copy. A stale ticket from a previous menu session cannot draw a line.
    std::atomic<Request> request { 0 };
    std::atomic<std::uint64_t> message { 0 };
    unsigned generation = 0;
    float split = .5f;
    Status last = Status::Waiting;
    bool dragging = false;

    Request Read() const noexcept { return request.load(std::memory_order_relaxed); }
    bool Enabled() const noexcept { return Read() != 0; }

    void Set(bool on, float value) noexcept
    {
        split = float(Position(value)) / Unit;
        if (!on || !Enabled())
        {
            ++generation;
            dragging = false;
            last = Status::Waiting;
        }
        request.store(on ? ((generation << 16) | 0x8000u | Position(split)) : 0u, std::memory_order_relaxed);
    }
    void Move(bool visible, bool overWindow, bool down, bool clicked, float mouseX, float width, float height) noexcept
    {
        if (!visible || !down || !(width > 0.f) || !(height > 0.f) || !std::isfinite(mouseX))
        {
            dragging = false;
            return;
        }
        if (clicked && !overWindow && std::abs(mouseX - split * width) <= std::max(8.f, height * .01f))
            dragging = true;
        if (dragging)
            Set(true, mouseX / width);
    }
    void Publish(Request id, Status status) noexcept
    {
        if (id && Read() == id)
            message.store((std::uint64_t(id) << 32) | unsigned(status), std::memory_order_release);
    }
    bool Consume() noexcept
    {
        const auto result = message.exchange(0, std::memory_order_acquire);
        if (!Enabled() || result >> 32 != Read())
        {
            if (last == Status::Shown)
                last = Status::Waiting;
            return false;
        }
        last = Status(unsigned(result));
        return last == Status::Shown;
    }
};
inline Control control;
} // namespace Divider222
