"""Exercise the XeFG dispatch projection block with a scalar DirectXMath stand-in."""
import os
from pathlib import Path
import subprocess
import tempfile


source = (Path(__file__).resolve().parents[2] / "OptiScaler/framegen/xefg/XeFG_Dx12.cpp").read_text(encoding="utf-8-sig")
start = source.index("\n    }\n", source.index("// Final-image optical flow has no game camera transform.")) + 7
block = source[start:source.index("    constData.jitterOffsetX", start)]
assert "memcpy(constData.projectionMatrix" in block

cpp = r"""
#include <algorithm>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>

struct XMVECTOR { float x, y, z, w; };
struct XMMATRIX { XMVECTOR r[4]; };
static_assert(sizeof(XMMATRIX) == 16 * sizeof(float));
XMVECTOR XMVectorSetZ(XMVECTOR v, float z) { v.z = z; return v; }
bool XMScalarNearEqual(float x, float y, float epsilon) { return std::abs(x - y) <= epsilon; }
bool finiteBits(float x) { return (std::bit_cast<uint32_t>(x) & 0x7fffffffu) < 0x7f800000u; }
// Use the same scalar operation order for the reference and dispatch under -ffast-math.
[[gnu::noinline]] XMMATRIX XMMatrixPerspectiveFovLH(float fov, float aspect, float n, float f)
{
    // DirectXMath's finite LH formula cannot accept an infinite plane, including reversed Z.
    assert(finiteBits(n) && finiteBits(f) && n > 0 && f > 0 && n != f);
    const float h = std::cos(fov / 2) / std::sin(fov / 2);
    const float range = f / (f - n);
    return {{{h / aspect, 0, 0, 0}, {0, h, 0, 0}, {0, 0, range, 1}, {0, 0, -n * range, 0}}};
}
struct Config {
    struct { bool value{}; bool value_or_default() const { return value; } } FGXeFGDepthInverted;
    static Config* Instance() { static Config c; return &c; }
};
struct Camera {
    float _cameraNear[1], _cameraFar[1], _cameraVFov[1], _cameraAspectRatio[1];
    bool _infiniteDepth;
    unsigned warnings = 0;
    struct Result { float projectionMatrix[16]; };
    Result dispatch() {
        const int fIndex = 0;
        Result constData{};
#define LOG_WARN(...) ++warnings
@PROJECTION@
#undef LOG_WARN
        return constData;
    }
};

int main()
{
    constexpr float inf = std::numeric_limits<float>::infinity();
    for (int i = 0; i < 65536; ++i) {
        const bool invert = i & 1;
        Config::Instance()->FGXeFGDepthInverted.value = invert;
        const float n = (1 + ((i >> 1) % 256)) / 128.f;
        const float f = n + 70.f + (i % 1024);
        const float aspect = 0.5f + ((i >> 9) % 128) / 32.f;
        const float fov = 0.3f + ((i * 137) % 128) / 64.f;
        const auto ref = XMMatrixPerspectiveFovLH(fov, aspect, invert ? f : n, invert ? n : f);
        Camera regular{{n}, {f}, {fov}, {aspect}, false};
        const auto finite = regular.dispatch();
        assert(std::memcmp(finite.projectionMatrix, ref.r, sizeof(ref)) == 0 && !regular.warnings);

        for (int mode = 0; mode < 3; ++mode) {
            // Flag plus finite proxy, explicit far, or both. Dispatching twice must not flip the camera.
            Camera cam{{n}, {mode == 0 ? n + 1.f : inf}, {fov}, {aspect}, mode != 1};
            const auto result = cam.dispatch();
            const auto second = cam.dispatch();
            assert(!cam.warnings && !std::memcmp(&result, &second, sizeof(result)));
            assert(cam._cameraNear[0] == n && cam._cameraFar[0] == (mode == 0 ? n + 1.f : inf));
            const auto& m = result.projectionMatrix;
            for (float x : m) assert(finiteBits(x));
            for (int j = 0; j < 16; ++j)
                if (j != 10 && j != 14) assert(m[j] == finite.projectionMatrix[j]);
            assert(m[10] == (invert ? 0.f : 1.f) && m[14] == (invert ? n : -n));
            const auto depth = [&](float z) { return (z * m[10] + m[14]) / z; };
            assert(std::abs(depth(n) - (invert ? 1.f : 0.f)) < 1.e-6f);
            assert(std::abs(depth(n * 2) - 0.5f) < 1.e-6f);
            assert(std::abs(depth(1.e9f) - (invert ? 0.f : 1.f)) < 1.e-6f);
        }
    }

    Config::Instance()->FGXeFGDepthInverted.value = false;
    Camera equal{{1.f}, {1.f}, {1.f}, {1.f}, false};
    const auto result = equal.dispatch();
    const auto ref = XMMatrixPerspectiveFovLH(1.f, 1.f, 1.f, 2.f);
    assert(!std::memcmp(result.projectionMatrix, ref.r, sizeof(ref)));
    for (float bad : {0.f, -1.f, -inf, inf, std::numeric_limits<float>::quiet_NaN()}) {
        Camera invalid{{bad}, {inf}, {1.f}, {1.f}, false};
        const auto rejected = invalid.dispatch();
        assert(invalid.warnings == 1);
        for (float x : rejected.projectionMatrix) assert(x == 0.f);
    }
    std::puts("XeFG projection: 65536 finite controls, 196608 infinite cases x 2 dispatches, both Z orders passed");
}
"""
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / "projection"
    for fp in ("-fno-fast-math", "-ffast-math"):
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", fp, "-x", "c++", "-", "-o", str(exe)],
                       input=cpp.replace("@PROJECTION@", block), text=True, check=True)
        subprocess.run([str(exe)], check=True, cwd=folder)
