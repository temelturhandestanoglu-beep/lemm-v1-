"""Run AMD input setters and actual sharpening policy slices in a CPU-only dispatch harness."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]) / 'OptiScaler'


def source(path):
    return (root / path).read_text(encoding='utf-8-sig')


def fragment(text, first, last, inclusive=False):
    a = text.index(first)
    b = text.index(last, a + len(first))
    return text[a:b + (len(last) if inclusive else 0)]


inputs = {
    'FfxApi_Dx12': ('dispatchDesc', 1),
    'FfxApiExe_Dx12': ('dispatchDesc', 1),
    'FfxApi_Vk': ('dispatchDesc', 1),
    'FSR2_Dx11': ('dispatchDescription', 1),
    'FSR2_Dx12': ('dispatchDescription', 5),
    'FSR2_Vk': ('dispatchDescription', 1),
    'FSR3_Dx12': ('pDispatchDescription', 2),
}
outputs = {
    'Dx11': {'FSR22': 'fsr2/FSR2Feature_Dx11', 'FSR31': 'fsr31/FSR31Feature_Dx11'},
    'Dx12': {'FFX': 'ffx/FFXFeature_Dx12', 'FSR22': 'fsr2/FSR2Feature_Dx12',
             'FSR21': 'fsr2_212/FSR2Feature_Dx12_212', 'FSR_RR': 'fsr31/FSR31Feature_Dx12'},
    'Vk': {'FFX': 'ffx/FFXFeature_Vk', 'FSR22': 'fsr2/FSR2Feature_Vk', 'FSR21': 'fsr2_212/FSR2Feature_Vk_212'},
}

code = r'''
#include <bit>
#include <cmath>
#include <cstdint>
#include <compare>
#include <cstdio>
#include <optional>
#if __has_include("inputs/FsrSharpness.h")
#include "inputs/FsrSharpness.h"
#endif
constexpr int NVSDK_NGX_Parameter_Sharpness = 1, NVSDK_NGX_Result_Success = 0;
struct NVSDK_NGX_Parameter {
    float stored = -1.f;
    void Set(int, float v) { stored = v; }
    int Get(int, float* p) const { *p = stored; return NVSDK_NGX_Result_Success; }
};
struct Dispatch { bool enableSharpening; float sharpness; };
template<class T> struct Option { T v{}; T value_or_default() const { return v; } };
struct Config {
    Option<bool> OverrideSharpness, RcasEnabled, MotionSharpnessEnabled, FsrDebugView, Fsr4EnableDebugView;
    Option<float> Sharpness, MotionSharpness;
    static Config* Instance() { static Config c; return &c; }
};
''' + fragment(source('OptiTypes.h'), 'enum class Upscaler\n', '\n};', True) + '''
''' + fragment(source('OptiTypes.cpp'), 'bool IsFsr(Upscaler', '\n}', True) + r'''
struct feature_version { int x, y, z; auto operator<=>(const feature_version&) const = default; };
feature_version version;
feature_version Version() { return version; }
struct IFeature { float GetSharpness(const NVSDK_NGX_Parameter*); };
''' + fragment(source('upscalers/IFeature.cpp'), 'float IFeature::GetSharpness(', '\n}', True) + r'''
struct Sample : IFeature {
    struct Rcas { bool ready; bool IsInit() const { return ready; } } rc;
    Rcas* RCAS = &rc;
    Upscaler type = Upscaler::FFX;
    Upscaler GetUpscalerType() const { return type; }
    bool useUpscalerEnlarger = false;
    Sample* Enlarger = nullptr;
    float _sharpness = 0;
    std::optional<float> _actualSharpness;
    NVSDK_NGX_Parameter input;
    struct Result { bool external; float level; Dispatch builtin; };
    using Output = Dispatch(Sample::*)();
'''

calls = []
for api, paths in outputs.items():
    text = source(f'upscalers/IFeature_{api}.cpp')
    select = fragment(text, 'if (Config::Instance()->OverrideSharpness.value_or_default())',
                      'if (!RCAS->IsInit())\n        useRcas = false;', True)
    save = fragment(text, '_actualSharpness = _sharpness;', 'if (useRcas)', True)
    disable = fragment(text, 'InParameters->Set(NVSDK_NGX_Parameter_Sharpness,', '_sharpness = 0.0f;', True)
    level = fragment(text, 'rcasConstants.Sharpness =', ';', True)
    restore = fragment(text, '_sharpness = _actualSharpness.', '_actualSharpness.reset();', True)
    code += f'''
    Result route{api}(Output output) {{
        auto* InParameters = &input;
        {select}
        {save} {{
            {disable}
        }}
        Dispatch inner = (this->*output)();
        struct {{ float Sharpness = 0; }} rcasConstants;
        if (useRcas) {{
            {level}
            {restore}
        }}
        return {{useRcas, rcasConstants.Sharpness, inner}};
    }}
'''
    for kind, path in paths.items():
        text = source(f'upscalers/{path}.cpp')
        if path == 'fsr31/FSR31Feature_Dx12':
            body = fragment(text, '    // Sharpening\n', '    // Get reset flag')
            body = ('auto& cfg = *Config::Instance(); auto& upscalerDesc = params; '
                    '[[maybe_unused]] auto& inParams = input;\n' + body)
            debug = 'cfg.Fsr4EnableDebugView.v'
        elif path == 'ffx/FFXFeature_Dx12':
            body = fragment(text, 'params.enableSharpening =', 'LOG_DEBUG("Jitter Offset:')
            debug = 'true'
        else:
            body = fragment(text, 'params.enableSharpening =', 'params.sharpness = _sharpness;', True)
            debug = 'false'
        code += f'Dispatch out{api}_{kind}() {{ Dispatch params{{}};\n{body}\nreturn params; }}\n'
        calls.append(f'if (api == Api::{api}) {{ s.type = Upscaler::{kind}; dispatch(); '
                     f'check("{path}", s.route{api}(&Sample::out{api}_{kind}), {debug}); }}')

code += r'''
};
enum class Api { Dx11, Dx12, Vk };
using Setter = void(*)(const Dispatch*, NVSDK_NGX_Parameter*);
struct Row { const char* name; Api api; Setter set; };
const Row rows[] = {
'''
for name, (var, count) in inputs.items():
    text = source(f'inputs/{name}.cpp')
    setters = re.findall(r'^    params->Set\(NVSDK_NGX_Parameter_Sharpness,\s*[^;]+;', text, re.M)
    if 'FsrInput::Sharpness' in text and '#include "FsrSharpness.h"' not in text:
        raise AssertionError(f'{name} missing sharpness helper include')
    if len(setters) != count:
        raise AssertionError(f'{name} expected {count} setters, found {len(setters)}')
    for idx, stmt in enumerate(setters):
        code += (f'{{"{name}#{idx+1}", Api::{name.split("_")[-1]}, '
                 f'[](const Dispatch* {var}, NVSDK_NGX_Parameter* params) {{ {stmt} }} }},\n')

code += r'''
};
// Compare representations even when the second build assumes finite math.
bool same(float a, float b) {
    return std::bit_cast<uint32_t>(a) == std::bit_cast<uint32_t>(b);
}
int main() {
#if __has_include("inputs/FsrSharpness.h")
    struct Probe { bool read = false; operator float() { read = true; return 1.f; } };
    struct Disabled { bool enableSharpening = false; mutable Probe sharpness; } disabled;
    if (FsrInput::Sharpness(disabled) != 0.f || disabled.sharpness.read) return 1;
#endif
    Config& cfg = *Config::Instance();
    Sample s;
    unsigned checks = 0, invalid = 0, duplicate = 0, other = 0;
    struct Strength { float input, expected; };
    constexpr Strength levels[] = {{.5f, .5f}, {0.f, 0.f}, {.01f, .01f}, {.75f, .75f}, {1.f, 1.f},
                                   {3.f, 1.f}, {-2.f, 0.f}, {NAN, 0.f}, {INFINITY, 0.f}, {-INFINITY, 0.f}};
    for (const auto& [name, api, set] : rows) {
        for (unsigned i = 0; i < 1024 * 160; i++) {
            // All flag combinations for 10 sentinel values and 150 strengths inside (0, 1].
            const unsigned l = i / 1024;
            const float step = (float(l) - 9.f) / 150.f;
            const auto level = l < 10 ? levels[l] : Strength{step, step};
            const Dispatch desc{bool(i & 1), level.input};
            cfg.OverrideSharpness.v = i & 2;
            cfg.Sharpness.v = (i & 4) ? .4f : 0.f;
            cfg.RcasEnabled.v = i & 8;
            cfg.MotionSharpnessEnabled.v = i & 16;
            cfg.MotionSharpness.v = (i & 32) ? .3f : 0.f;
            cfg.FsrDebugView.v = i & 64;
            cfg.Fsr4EnableDebugView.v = i & 128;
            s.rc.ready = !(i & 256);
            version = (i & 512) ? feature_version{4,0,1} : feature_version{4,0,2};
            const float game = desc.enableSharpening ? level.expected : 0.f;
            const float wanted = cfg.OverrideSharpness.v ? cfg.Sharpness.v : game;
            const bool external = s.rc.ready && ((cfg.RcasEnabled.v && wanted > 0) ||
                                  (cfg.MotionSharpnessEnabled.v && cfg.MotionSharpness.v > 0));
            auto check = [&](const char* path, Sample::Result got, bool debugCapable) {
                ++checks;
                float inner = external ? 0.f : wanted;
                const bool debug = debugCapable && cfg.FsrDebugView.v && version >= feature_version{4,0,2};
                if (!inner && debug) inner = .01f;
                if (got.external && got.builtin.enableSharpening && !debug && ++duplicate == 1)
                    fprintf(stderr, "%s %s duplicate RCAS at case %u\n", name, path, i);
                if ((got.external != external || !same(got.level, external ? wanted : 0.f) ||
                     got.builtin.enableSharpening != (inner > 0.f) || !same(got.builtin.sharpness, inner)) && ++other == 1)
                    fprintf(stderr, "%s %s case %u got %g expected %g\n", name, path, i, got.builtin.sharpness, inner);
            };
            // Reuse the same parameter table even across on/off transitions and external RCAS resets.
            auto dispatch = [&] {
                set(&desc, &s.input);
                if (!same(s.input.stored, game) && ++invalid == 1)
                    fprintf(stderr, "%s case %u enabled=%d value=%g stored=%g expected=%g\n",
                            name, i, desc.enableSharpening, desc.sharpness, s.input.stored, game);
            };
''' + '\n'.join(calls) + r'''
        }
    }
    printf("AMD inputs=12 outputs=9 checks=%u invalid_inputs=%u duplicate=%u mismatches=%u\n",
           checks, invalid, duplicate, other);
    // Two FSR stages borrow the same game settings. Only the last may sharpen.
    // Keep the original routing if the enlarger was unavailable or is a different family.
    unsigned pairs = 0, broken = 0, doubled = 0;
    auto dual = [&](const char* api, auto route, Sample::Output ffx, Sample::Output fsr22,
                    Upscaler alternate, Sample::Output altOutput) {
        Sample first, last;
        version = {4,1,2};
        cfg = {};
        for (unsigned i = 0; i < 1024; ++i) {
            first.type = (i & 1) ? alternate : Upscaler::FFX;
            Sample::Output output = (i & 1) ? altOutput : ffx;
            last.type = (i & 2) ? Upscaler::FSR22 : Upscaler::FFX;
            first.useUpscalerEnlarger = !(i & 4);
            first.Enlarger = first.useUpscalerEnlarger ? &last : nullptr;
            cfg.OverrideSharpness.v = i & 8;
            cfg.Sharpness.v = .4f;
            cfg.RcasEnabled.v = i & 16;
            cfg.MotionSharpnessEnabled.v = i & 32;
            cfg.MotionSharpness.v = .2f;
            first.rc.ready = !(i & 64);
            last.rc.ready = !(i & 128);
            if (i & 256) last.type = Upscaler::XeSS;
            if (i & 512) first.type = Upscaler::DLSS;
            first.input.stored = .5f;
            auto a = (first.*route)(output);
            ++pairs;
            if ((i & (4|256|512)) != 0) {
                first.useUpscalerEnlarger = false;
                first.input.stored = .5f;
                auto ref = (first.*route)(output);
                broken += a.external != ref.external || a.level != ref.level ||
                          a.builtin.enableSharpening != ref.builtin.enableSharpening ||
                          a.builtin.sharpness != ref.builtin.sharpness;
                continue;
            }
            last.input = first.input;
            auto b = (last.*route)((i & 2) ? fsr22 : ffx);
            const float want = cfg.OverrideSharpness.v ? .4f : .5f;
            bool ext = last.rc.ready && (cfg.RcasEnabled.v || cfg.MotionSharpnessEnabled.v);
            if ((a.external || a.builtin.enableSharpening) && (b.external || b.builtin.enableSharpening)
                && ++doubled == 1) fprintf(stderr, "%s split sharpened both stages at case %u\n", api, i);
            broken += a.external || a.builtin.enableSharpening || a.builtin.sharpness != 0 ||
                      first._actualSharpness != want || first.input.stored != .5f || b.external != ext ||
                      b.level != (ext ? want : 0.f) || b.builtin.enableSharpening == ext ||
                      b.builtin.sharpness != (ext ? 0.f : want);
        }
    };
    dual("DX12", &Sample::routeDx12, &Sample::outDx12_FFX, &Sample::outDx12_FSR22,
         Upscaler::FSR_RR, &Sample::outDx12_FSR_RR);
    dual("Vulkan", &Sample::routeVk, &Sample::outVk_FFX, &Sample::outVk_FSR22,
         Upscaler::FSR22, &Sample::outVk_FSR22);
    printf("Split and fallback checks=%u double_stage=%u mismatches=%u\n", pairs, doubled, broken);
    // DX11 1x2, DX12 9x4 and Vulkan 2x3.
    return invalid || duplicate || other || checks != 44 * 1024 * 160 || broken || doubled || pairs != 2048;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    exe = str(Path(tmp) / 'sharp22')
    for flags in (['-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie'],
                  ['-O3', '-ffast-math']):
        print('sharp22', *flags, flush=True)
        subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', *flags, '-I', str(root), '-x', 'c++', '-', '-o', exe],
                       input=code, text=True, check=True)
        subprocess.run([exe], check=True, timeout=90)
