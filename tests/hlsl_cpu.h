// The small part of HLSL that the halo rule (GoruntuKoruma.h, EdgeLine) uses, so that the same text runs on the CPU in
// tests/lemmylevni2/outline223.py. float32 throughout, as in the shader.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

struct float2
{
    float x, y;
    float2(float a = 0, float b = 0) : x(a), y(b) {}
};
struct int2
{
    int x, y;
    int2(int a = 0, int b = 0) : x(a), y(b) {}
    explicit int2(float2 v) : x(int(v.x)), y(int(v.y)) {}
};
struct float3
{
    union { float x, r; };
    union { float y, g; };
    union { float z, b; };
    float3(float a = 0) : x(a), y(a), z(a) {}
    float3(float a, float b, float c) : x(a), y(b), z(c) {}
};
struct int3
{
    int x, y, z;
    int3(int2 p, int c) : x(p.x), y(p.y), z(c) {}
};
inline int2 operator+(int2 a, int2 b) { return { a.x + b.x, a.y + b.y }; }
inline int2 operator-(int2 a, int2 b) { return { a.x - b.x, a.y - b.y }; }
inline float2 operator*(float2 a, float b) { return { a.x * b, a.y * b }; }
inline float3 operator*(float3 a, float b) { return { a.x * b, a.y * b, a.z * b }; }
inline float3 operator*(float3 a, float3 b) { return { a.x * b.x, a.y * b.y, a.z * b.z }; }
inline float3 operator/(float3 a, float3 b) { return { a.x / b.x, a.y / b.y, a.z / b.z }; }
inline float3 operator/(float3 a, float b) { return { a.x / b, a.y / b, a.z / b }; }
inline float3 operator+(float3 a, float3 b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; }
inline float3 operator+(float3 a, float b) { return { a.x + b, a.y + b, a.z + b }; }
inline float3 operator-(float3 a, float b) { return a + -b; }
inline float3& operator+=(float3& a, float3 b) { return a = a + b; }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
// A literal such as 8./255. is a float in the shader and a double here.
inline float max(float a, float b) { return a > b ? a : b; }
inline float min(float a, float b) { return a < b ? a : b; }
inline float3 max(float3 a, float3 b) { return { max(a.x, b.x), max(a.y, b.y), max(a.z, b.z) }; }
inline float3 min(float3 a, float3 b) { return { min(a.x, b.x), min(a.y, b.y), min(a.z, b.z) }; }
inline float min(int a, float b) { return min(float(a), b); }
inline float lerp(float a, float b, float t) { return a + (b - a) * t; }
inline float3 lerp(float3 a, float3 b, float t) { return { lerp(a.x, b.x, t), lerp(a.y, b.y, t), lerp(a.z, b.z, t) }; }
inline float max(float a, double b) { return max(a, float(b)); }
inline float max(double a, float b) { return max(float(a), b); }
inline float max(double a, double b) { return max(float(a), float(b)); }
inline float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
inline int2 clamp(int2 a, int lo, int2 hi) { return { std::clamp(a.x, lo, hi.x), std::clamp(a.y, lo, hi.y) }; }
inline float smoothstep(float a, float b, float x)
{
    const float t = saturate((x - a) / (b - a));
    return t * t * (3 - 2 * t);
}
inline float2 round(float2 a) { return { std::nearbyint(a.x), std::nearbyint(a.y) }; }
using std::abs;
using std::pow;
using std::sqrt;
using uint = unsigned;
struct Texture
{
    const float* data;
    struct Texel
    {
        float3 rgb;
    };
    Texel Load(int3 p) const;
};
inline Texture frame, answer;
inline uint w, h;
inline Texture::Texel Texture::Load(int3 p) const
{
    const float* q = data + (size_t(p.y) * w + p.x) * 3;
    return { { q[0], q[1], q[2] } };
}
