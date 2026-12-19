// Run from the repository root. WARP executes the exact embedded D3D12 latch DXBC through D3D11.
// The second test feeds its UAV to the embedded FrameWarpCompose shader without a CPU matrix round-trip.
// No input hooks, game, monitor or hardware adapter. Readbacks here are for verification only.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>
#include "LemmyGuardDxbc.h"

#pragma comment(lib, "d3d11.lib")

namespace
{
using Microsoft::WRL::ComPtr;
using Float4 = std::array<float, 4>;
using Matrix = std::array<Float4, 4>;
struct Motion
{
    int32_t x, y;
};
struct Input
{
    Motion live, pad {};
};
constexpr UINT W = 131, H = 83; // partial thread groups on both axes
constexpr float Step = 1.f / 1024;
struct Params
{
    UINT width = W, height = H;
    float invW = 1.f / W, invH = 1.f / H;
    UINT depthW = W, depthH = H;
    float pad[2] {};
    float uiThreshold = .05f, cutoff = 0, dither = 0;
    UINT expand = 0, edge = 1, showStatic = 0, inverted = 0, fakeFrame = 0;
    float tanX = .875f, tanY = .625f, invTanX = 1.f / tanX, invTanY = 1.f / tanY;
    Float4 right { 1, 0, 0, 0 }, up { 0, 1, 0, 0 }, forward { 0, 0, 1, 0 };
    Float4 calibration { 1, 0, 0, 1 };
    float pixelAngle = Step, maxYaw = .125f, maxPitch = .125f;
    UINT late = 0;
    Motion delta {}, start {};
};
static_assert(sizeof(Params) == 176 && sizeof(Input) == 16 && sizeof(Matrix) == 64);
static_assert(offsetof(Params, calibration) == 128 && offsetof(Params, pixelAngle) == 144 &&
              offsetof(Params, late) == 156 && offsetof(Params, delta) == 160 && offsetof(Params, start) == 168);

[[noreturn]] void Fail(const char* what, HRESULT hr = E_FAIL)
{
    std::fprintf(stderr, "FAIL FrameWarp216 %s (0x%08lx)\n", what, static_cast<unsigned long>(hr));
    std::exit(1);
}
#define CHECK_API(expr)                                                                                                \
    do                                                                                                                 \
    {                                                                                                                  \
        const HRESULT hr_ = (expr);                                                                                    \
        if (FAILED(hr_))                                                                                               \
            Fail(#expr, hr_);                                                                                          \
    } while (false)

// Independent exponential map using K and K^2, without normalization or subtraction near 1.
Matrix Golden(Motion delta, double yaw, double pitch)
{
    const double a = std::hypot(yaw, pitch);
    if (!a)
        return { Float4 { 1, 0, 0, 0 }, Float4 { 0, 1, 0, 0 }, Float4 { 0, 0, 1, 0 }, Float4 {} };
    const double s = std::sin(a) / a, half = std::sin(.5 * a) / a, t = 2 * half * half;
    return { Float4 { float(1 - yaw * yaw * t), float(-yaw * pitch * t), float(-yaw * s), 0 },
             Float4 { float(-yaw * pitch * t), float(1 - pitch * pitch * t), float(-pitch * s), 0 },
             Float4 { float(yaw * s), float(pitch * s), float(std::cos(a)), 0 },
             Float4 { float(delta.x), float(delta.y), 0, 0 } };
}

struct Device
{
    ComPtr<ID3D11Device> gpu;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11ComputeShader> latch;
    ComPtr<ID3D11Buffer> params, input, rows, read;
    ComPtr<ID3D11UnorderedAccessView> latched;
    unsigned cases = 0, resets = 0;
    double worst = 0;

    ComPtr<ID3D11Buffer> Buffer(UINT bytes, UINT bind, UINT stride = 0)
    {
        D3D11_BUFFER_DESC d {};
        d.ByteWidth = bytes;
        d.BindFlags = bind;
        d.Usage = bind ? D3D11_USAGE_DEFAULT : D3D11_USAGE_STAGING;
        d.CPUAccessFlags = bind ? 0 : D3D11_CPU_ACCESS_READ;
        d.MiscFlags = stride ? D3D11_RESOURCE_MISC_BUFFER_STRUCTURED : 0;
        d.StructureByteStride = stride;
        ComPtr<ID3D11Buffer> result;
        CHECK_API(gpu->CreateBuffer(&d, nullptr, &result));
        return result;
    }

    Device()
    {
        const D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
        CHECK_API(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, &level, 1, D3D11_SDK_VERSION, &gpu,
                                    nullptr, &ctx));
        CHECK_API(
            gpu->CreateComputeShader(LemmyGuardDxbc::FrameWarp, sizeof(LemmyGuardDxbc::FrameWarp), nullptr, &latch));
        params = Buffer(sizeof(Params), D3D11_BIND_CONSTANT_BUFFER);
        input = Buffer(sizeof(Input), D3D11_BIND_CONSTANT_BUFFER);
        rows = Buffer(sizeof(Matrix), D3D11_BIND_UNORDERED_ACCESS, sizeof(Float4));
        read = Buffer(sizeof(Matrix), 0);
        D3D11_UNORDERED_ACCESS_VIEW_DESC view {};
        view.ViewDimension = D3D11_UAV_DIMENSION_BUFFER;
        view.Buffer.NumElements = 4;
        CHECK_API(gpu->CreateUnorderedAccessView(rows.Get(), &view, &latched));
    }

    void Dispatch(const Params& p, Motion live)
    {
        const Input sample { live };
        Matrix poison {};
        for (auto& row : poison)
            row.fill(-77.f);
        ctx->UpdateSubresource(rows.Get(), 0, nullptr, &poison, 0, 0);
        ctx->UpdateSubresource(params.Get(), 0, nullptr, &p, 0, 0);
        ctx->UpdateSubresource(input.Get(), 0, nullptr, &sample, 0, 0);
        ID3D11Buffer* cb[] = { params.Get(), input.Get() };
        ctx->CSSetConstantBuffers(0, 2, cb);
        ctx->CSSetShader(latch.Get(), nullptr, 0);
        ctx->CSSetUnorderedAccessViews(3, 1, latched.GetAddressOf(), nullptr);
        ctx->Dispatch(1, 1, 1);
        ID3D11UnorderedAccessView* none = nullptr;
        ctx->CSSetUnorderedAccessViews(3, 1, &none, nullptr);
    }

    void Verify(const char* name, const Params& p, Motion live = {}, Motion delta = {}, double yaw = 0,
                double pitch = 0)
    {
        const Matrix expected = Golden(delta, yaw, pitch);
        Dispatch(p, live);
        ctx->CopyResource(read.Get(), rows.Get());
        D3D11_MAPPED_SUBRESOURCE m {};
        CHECK_API(ctx->Map(read.Get(), 0, D3D11_MAP_READ, 0, &m));
        Matrix actual;
        std::memcpy(&actual, m.pData, sizeof(actual));
        ctx->Unmap(read.Get(), 0);
        const bool reset = yaw == 0 && pitch == 0;
        ++cases;
        resets += reset;
        for (unsigned i = 0; i < 4; ++i)
            for (unsigned j = 0; j < 4; ++j)
            {
                const double err = std::abs(double(actual[i][j]) - expected[i][j]);
                if (!std::isfinite(err) || err > (reset || i == 3 || j == 3 ? 0. : 3e-6))
                {
                    std::fprintf(stderr, "case=%s element=%u,%u got=%.9g expected=%.9g\n", name, i, j, actual[i][j],
                                 expected[i][j]);
                    std::fprintf(stderr, "scale=%g bounds=%g,%g calibration=%g,%g,%g,%g\n", p.pixelAngle, p.maxYaw,
                                 p.maxPitch, p.calibration[0], p.calibration[1], p.calibration[2], p.calibration[3]);
                    Fail("matrix or consumed delta");
                }
                worst = std::max(worst, err);
            }
    }
};

void MatrixCases(Device& d)
{
    Params p;
    d.Verify("zero", p, { 1, 9 });
    for (Motion v :
         { Motion { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 17, -46 }, { -27, 65 }, { 128, 128 }, { -128, 128 } })
    {
        p.delta = v;
        d.Verify("direct", p, { 9000, 9000 }, v, v.x * Step, v.y * Step);
    }
    p.delta = { 48, -32 };
    p.calibration = { -.5f, .25f, -.25f, -1.f };
    d.Verify("coupled", p, {}, p.delta, -32 * Step, 20 * Step);
    p.calibration = { 1, 1, 2, 2 };
    p.delta = { 11, -11 };
    d.Verify("cancelled", p);
    p = {};
    p.late = 1;
    p.delta = { -30000, 30000 };
    p.start = { 123, -73 };
    d.Verify("newer sample", p, { 139, -113 }, { 16, -40 }, 16 * Step, -40 * Step);
    d.Verify("stationary", p, p.start);
    p.start = { INT32_MAX - 2, INT32_MIN + 3 };
    d.Verify("signed wrap", p, { INT32_MIN + 4, INT32_MAX - 4 }, { 7, -8 }, 7 * Step, -8 * Step);
    p.start = { 0, 0 };
    d.Verify("unrepresentable abs", p, { INT32_MIN, 1 });
    for (Motion v : { Motion { 129, 0 }, { 0, -129 }, { -129, 1 }, { 1, 129 } })
    {
        p = {};
        p.delta = v;
        d.Verify("angle veto", p);
    }
    p = {};
    p.pixelAngle = 1.f / 131072;
    p.delta = { 8192, -8192 };
    d.Verify("count limit", p, {}, p.delta, .0625, -.0625);
    for (Motion v : { Motion { 8193, 0 }, { 0, -8193 }, { -8193, 1 }, { 0, 8193 } })
    {
        p.delta = v;
        d.Verify("count veto", p);
    }
    p = {};
    p.delta = { 11, 23 };
    for (float bad : { 0.f, -Step, std::numeric_limits<float>::quiet_NaN(), std::numeric_limits<float>::infinity() })
    {
        auto q = p;
        q.pixelAngle = bad;
        d.Verify("invalid pixel scale", q);
        q = p;
        q.maxPitch = bad;
        d.Verify("invalid pitch limit", q);
        q = p;
        q.maxYaw = bad;
        d.Verify("invalid yaw limit", q);
        if (!std::isfinite(bad))
            for (unsigned i = 0; i < 4; ++i)
            {
                q = p;
                q.calibration[i] = bad;
                d.Verify("nonfinite calibration", q);
            }
    }
    for (int i = -128; i <= 128; ++i)
    {
        p.delta = { i, 91 - i / 4 };
        d.Verify("diagonal sweep", p, {}, p.delta, i * Step, p.delta.y * Step);
    }
    std::printf("PASS FrameWarp216 D3D11 WARP embedded latch: %u matrices, %u exact identities, max abs error %.9g\n",
                d.cases, d.resets, d.worst);
}

using Image = std::vector<Float4>;
struct Scene
{
    Device& d;
    ComPtr<ID3D11ComputeShader> compose;
    ComPtr<ID3D11Texture2D> original, target, read;
    ComPtr<ID3D11ShaderResourceView> game, present, mask;
    ComPtr<ID3D11UnorderedAccessView> output;
    ComPtr<ID3D11SamplerState> sampler;
    Image world, shown;

    ComPtr<ID3D11Texture2D> Texture(UINT bind, const void* data = nullptr, bool depth = false)
    {
        D3D11_TEXTURE2D_DESC desc {};
        desc.Width = W;
        desc.Height = H;
        desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
        desc.Format = depth ? DXGI_FORMAT_R32_FLOAT : DXGI_FORMAT_R32G32B32A32_FLOAT;
        desc.BindFlags = bind;
        desc.Usage = bind ? D3D11_USAGE_DEFAULT : D3D11_USAGE_STAGING;
        desc.CPUAccessFlags = bind ? 0 : D3D11_CPU_ACCESS_READ;
        D3D11_SUBRESOURCE_DATA init {};
        init.pSysMem = data;
        init.SysMemPitch = W * (depth ? sizeof(float) : sizeof(Float4));
        ComPtr<ID3D11Texture2D> result;
        CHECK_API(d.gpu->CreateTexture2D(&desc, data ? &init : nullptr, &result));
        return result;
    }

    explicit Scene(Device& device) : d(device), world(W * H), shown(W * H)
    {
        CHECK_API(d.gpu->CreateComputeShader(LemmyGuardDxbc::FrameWarpCompose, sizeof(LemmyGuardDxbc::FrameWarpCompose),
                                             nullptr, &compose));
        std::vector<float> z(W * H);
        for (UINT y = 0; y < H; ++y)
            for (UINT x = 0; x < W; ++x)
            {
                const UINT i = y * W + x;
                // Sharp checkerboard plus two ramps encode both sampling axes.
                world[i] = { float(((x / 3) ^ (y / 4)) & 1), float(x) / W, float(y) / H, .75f };
                const bool ui = x >= 28 && x < 46 && y >= 29 && y < 50;
                shown[i] = ui ? Float4 { 1, 0, 1, .25f } : world[i];
                z[i] = x >= 67 && x < 79 && y >= 30 && y < 52 ? 1.f : 0.f;
            }
        auto hudless = Texture(D3D11_BIND_SHADER_RESOURCE, world.data());
        auto depth = Texture(D3D11_BIND_SHADER_RESOURCE, z.data(), true);
        original = Texture(D3D11_BIND_SHADER_RESOURCE, shown.data());
        target = Texture(D3D11_BIND_UNORDERED_ACCESS);
        read = Texture(0);
        CHECK_API(d.gpu->CreateShaderResourceView(hudless.Get(), nullptr, &game));
        CHECK_API(d.gpu->CreateShaderResourceView(original.Get(), nullptr, &present));
        CHECK_API(d.gpu->CreateShaderResourceView(depth.Get(), nullptr, &mask));
        CHECK_API(d.gpu->CreateUnorderedAccessView(target.Get(), nullptr, &output));
        D3D11_SAMPLER_DESC s {};
        s.Filter = D3D11_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        s.AddressU = s.AddressV = s.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        s.MaxAnisotropy = 1;
        s.ComparisonFunc = D3D11_COMPARISON_NEVER;
        s.MaxLOD = D3D11_FLOAT32_MAX;
        CHECK_API(d.gpu->CreateSamplerState(&s, &sampler));
    }

    Image Run(const Params& p, Motion live)
    {
        d.Dispatch(p, live);
        auto* c = d.ctx.Get();
        c->CopyResource(target.Get(), original.Get());
        c->CSSetShader(compose.Get(), nullptr, 0);
        ID3D11ShaderResourceView* sources[] = { game.Get(), present.Get(), nullptr, nullptr, mask.Get() };
        c->CSSetShaderResources(0, 5, sources);
        c->CSSetSamplers(1, 1, sampler.GetAddressOf());
        ID3D11UnorderedAccessView* views[] = { output.Get(), nullptr, nullptr, d.latched.Get() };
        c->CSSetUnorderedAccessViews(0, 4, views, nullptr);
        c->Dispatch((W + 15) / 16, (H + 15) / 16, 1);
        c->ClearState();
        c->CopyResource(read.Get(), target.Get());
        D3D11_MAPPED_SUBRESOURCE mapped {};
        CHECK_API(c->Map(read.Get(), 0, D3D11_MAP_READ, 0, &mapped));
        Image out(W * H);
        for (UINT y = 0; y < H; ++y)
            std::memcpy(out.data() + y * W, static_cast<const BYTE*>(mapped.pData) + y * mapped.RowPitch,
                        W * sizeof(Float4));
        c->Unmap(read.Get(), 0);
        return out;
    }
};

// A CPU projection checks full, attenuated and rejected displacements. Only interpolation is tolerant:
// D3D11 sampling may snap a subpixel coordinate to 1/256 texel. The UI, depth veto and alpha must be exact.
void PixelCases(Device& d)
{
    Scene scene(d);
    Params p;
    p.late = 1;
    p.start = { 12, -10 };
    p.delta = { 9000, 9000 }; // stale direct path is deliberately unusable
    for (Motion live : { p.start, Motion { 12, -9999 }, Motion { 141, -10 } })
        if (scene.Run(p, live) != scene.shown)
            Fail("zero or rejected rotation changed the framebuffer");
    unsigned ui = 0, depth = 0, sourceMask = 0, projected = 0, attenuated = 0;
    double maxError = 0;
    for (Motion v : { Motion { 32, 0 }, { -32, 0 }, { 0, 24 }, { 0, -24 }, { 23, 19 }, { -19, -13 } })
    {
        const auto out = scene.Run(p, { p.start.x + v.x, p.start.y + v.y });
        const auto m = Golden(v, v.x * Step, v.y * Step);
        for (UINT y = 0; y < H; ++y)
            for (UINT x = 0; x < W; ++x)
            {
                const UINT index = y * W + x;
                const auto& got = out[index];
                const auto& original = scene.shown[index];
                if (got[3] != original[3])
                    Fail("alpha changed");
                if (scene.world[index] != original || (x >= 67 && x < 79 && y >= 30 && y < 52))
                {
                    if (got != original)
                        Fail("HUD or destination mask moved");
                    if (scene.world[index] != original)
                        ++ui;
                    else
                        ++depth;
                    continue;
                }

                const double u = (x + .5) / W, t = (y + .5) / H;
                const double rx = (2 * u - 1) * p.tanX, ry = (1 - 2 * t) * p.tanY;
                auto ray = [&](UINT k) { return rx * m[0][k] + ry * m[1][k] + m[2][k]; };
                const double f = std::clamp(std::min({ u, t, 1 - u, 1 - t }) / .08, 0., 1.);
                const double weight = f * f * (3 - 2 * f);
                const double sx = x + weight * ((.5 + .5 * ray(0) / ray(2) / p.tanX) * W - .5 - x);
                const double sy = y + weight * ((.5 - .5 * ray(1) / ray(2) / p.tanY) * H - .5 - y);
                // The 12x22 binary cutout overlaps the bilinear source footprint in this open interval.
                const double overlap = std::min({ sx - 66., 79. - sx, sy - 29., 52. - sy });
                if (overlap > .01)
                {
                    if (got != original)
                        Fail("source mask bled into the world");
                    ++sourceMask;
                    continue;
                }
                if (overlap >= -.01 && got == original)
                    continue; // source can snap to either side of the mask
                if (sx < 0 || sy < 0 || sx > W - 1 || sy > H - 1)
                {
                    if (got != original)
                        Fail("out-of-frame sample");
                    continue;
                }
                const UINT ix = UINT(sx), iy = UINT(sy);
                const double fx = sx - ix, fy = sy - iy;
                for (unsigned k = 0; k < 3; ++k)
                {
                    auto at = [&](UINT i, UINT j)
                    { return scene.world[std::min(j, H - 1) * W + std::min(i, W - 1)][k]; };
                    const double expected = (1 - fy) * ((1 - fx) * at(ix, iy) + fx * at(ix + 1, iy)) +
                                            fy * ((1 - fx) * at(ix, iy + 1) + fx * at(ix + 1, iy + 1));
                    const double err = std::abs(got[k] - expected) * (k == 1 ? W : k == 2 ? H : 1);
                    if (!std::isfinite(err) || err > .01)
                    {
                        std::fprintf(stderr, "delta=%d,%d pixel=%u,%u src=%g,%g channel=%u expected=%g got=%g\n", v.x,
                                     v.y, x, y, sx, sy, k, expected, got[k]);
                        Fail("projected checker or coordinate ramp");
                    }
                    maxError = std::max(maxError, err);
                }
                ++projected;
                if (f < 1)
                    ++attenuated;
            }
    }
    if (!ui || !depth || !sourceMask || !attenuated || projected < 40000)
        Fail("insufficient scene coverage");
    std::printf("PASS FrameWarp216 D3D11 WARP compose %ux%u: 3 exact bypass frames, 6 rotations, "
                "HUD=%u depth=%u source-mask=%u projected=%u edge=%u max checker/ramp error=%.7g\n",
                W, H, ui, depth, sourceMask, projected, attenuated, maxError);
}
} // namespace

int main()
{
    Device d;
    MatrixCases(d);
    PixelCases(d);
}
