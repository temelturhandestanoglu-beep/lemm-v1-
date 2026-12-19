#pragma once

#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>

namespace FrameWarp216
{
// Keep invalid camera checks effective in /fp:fast builds.
inline bool Finite(float v) { return (std::bit_cast<uint32_t>(v) & 0x7f800000U) != 0x7f800000U; }

struct Axis
{
    float xx = 0, xy = 0, yy = 0;
    unsigned count = 0;

    float Update(float mouse, float angle)
    {
        // Never infer vertical sensitivity or inversion from a horizontal pan (or vice versa).
        if (mouse != 0 || std::abs(angle) > 0.0001f)
        {
            xx = 0.95f * xx + mouse * mouse;
            xy = 0.95f * xy + mouse * angle;
            yy = 0.95f * yy + angle * angle;
            if (mouse != 0 && count < 20)
                ++count;
        }
        if (count < 20 || xx < 1e-8f || yy < 1e-8f || xy * xy < 0.90f * xx * yy)
            return 0;
        const float gain = xy / xx;
        const float predicted = mouse * gain;
        if (std::abs(gain) > 8.0f || std::abs(predicted - angle) > 0.001f + 0.35f * std::abs(angle))
            return 0;
        return gain;
    }
};

struct Input
{
    int32_t dx = 0, dy = 0;
    int32_t x = 0, y = 0;
    int32_t startX = 0, startY = 0;
    uint64_t timestamp = 0;
};

inline float Dot(const float* a, const float* b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

inline bool Basis(const float* right, const float* up, const float* forward, const float* position)
{
    for (int i = 0; i < 3; ++i)
    {
        if (!Finite(right[i]) || !Finite(up[i]) || !Finite(forward[i]) || !Finite(position[i]) ||
            std::abs(position[i]) > 1.0e12f)
            return false;
    }
    return std::abs(Dot(right, right) - 1) < 0.01f && std::abs(Dot(up, up) - 1) < 0.01f &&
           std::abs(Dot(forward, forward) - 1) < 0.01f && std::abs(Dot(right, up)) < 0.01f &&
           std::abs(Dot(forward, up)) < 0.01f && std::abs(Dot(forward, right)) < 0.01f;
}

struct Tracker
{
    Axis horizontal, vertical;
    uint64_t last = 0, lastTime = 0;
    uint32_t width = 0, height = 0;
    float fov = 0, aspect = 0;
    unsigned orientation = 0;

    // False means no work at all. A valid but uncalibrated camera can still collect motion statistics.
    template <class Frame, class Constants>
    bool Prepare(const Frame& d, const Input& mouse, uint64_t now, unsigned flip, Constants& p)
    {
        if (!d.hasPrevCamera || d.fakeFrame || d.reset || !d.hasMotionVectors || !d.mvWidth || !d.mvHeight ||
            !Finite(d.mvScaleX) || !Finite(d.mvScaleY) || !d.mvScaleX || !d.mvScaleY || !d.screenWidth ||
            !d.screenHeight || !Finite(d.cameraVFov) || !Finite(d.cameraAspectRatio) || d.cameraVFov < 0.15f ||
            d.cameraVFov > 2.85f || d.cameraAspectRatio < 0.4f || d.cameraAspectRatio > 5 ||
            !Basis(d.cameraRight, d.cameraUp, d.cameraForward, d.cameraPosition) ||
            !Basis(d.cameraPrevRight, d.cameraPrevUp, d.cameraPrevForward, d.cameraPrevPosition) || !mouse.timestamp ||
            now < mouse.timestamp || now - mouse.timestamp > 80000000ULL || mouse.dx < -8192 || mouse.dx > 8192 ||
            mouse.dy < -8192 || mouse.dy > 8192 || Dot(d.cameraForward, d.cameraPrevForward) < 0.98f ||
            Dot(d.cameraRight, d.cameraPrevRight) < 0.98f || Dot(d.cameraUp, d.cameraPrevUp) < 0.98f)
        {
            *this = {};
            return false;
        }

        if (!lastTime || d.frameId != last + 1 || mouse.timestamp <= lastTime ||
            mouse.timestamp - lastTime > 80000000ULL || width != d.screenWidth || height != d.screenHeight ||
            flip != orientation || std::abs(fov - d.cameraVFov) > 0.002f ||
            std::abs(aspect - d.cameraAspectRatio) > 0.002f)
        {
            horizontal = {};
            vertical = {};
            width = d.screenWidth;
            height = d.screenHeight;
            orientation = flip;
            fov = d.cameraVFov;
            aspect = d.cameraAspectRatio;
            last = d.frameId;
            lastTime = mouse.timestamp;
            return false;
        }

        last = d.frameId;
        lastTime = mouse.timestamp;
        // Log map of the new centre ray, expressed in the previous camera's own coordinate system.
        const float x = Dot(d.cameraForward, d.cameraPrevRight);
        const float y = Dot(d.cameraForward, d.cameraPrevUp);
        const float z = Dot(d.cameraForward, d.cameraPrevForward);
        const float radius = std::sqrt(x * x + y * y);
        const float scale = radius > 1e-6f ? std::atan2(radius, z) / radius : 1.0f;
        const float tanY = std::tan(d.cameraVFov * 0.5f);
        const float tanX = tanY * d.cameraAspectRatio;
        const float step = 2.0f * std::atan(tanY / d.screenHeight);
        const float gx = horizontal.Update(mouse.dx * step, x * scale);
        const float gy = vertical.Update(mouse.dy * step, y * scale);
        p.Calibration = { gx, 0, 0, gy };
        p.PixelAngle = step;
        // Reuse two slots of the original DX12 latch ABI for view-space bounds.
        p.YawSign = std::min(0.04f, std::atan(0.04f * tanX));
        p.PitchSign = std::min(0.04f, std::atan(0.04f * tanY));
        p.LateLatch = d.lateLatch;
        p.MouseDelta = { mouse.x, mouse.y };
        p.SimStartMouse = { mouse.startX, mouse.startY };
        return true;
    }
};
} // namespace FrameWarp216
