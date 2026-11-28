#!/usr/bin/env python3
"""Exercise canonical NGX motion offsets and unchanged R4 geometry in native routes."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


SOURCE = Path("third_party/mochizuki/windows/src/pe/nr_asi_main.cpp")


def section(source, start, end):
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


def body(source, signature):
    begin = source.index(signature)
    return source[begin:source.index("\n}", begin) + 2]


def native_bodies(source):
    declarations = []
    for name in ("Frame", "VkFrame", "CreateSizes"):
        declarations.append(re.search(rf"struct {name} \{{.*?\}};", source, re.S)[0])
    for signature in (
        "unsigned get_uint(",
        "bool get_float(",
        "CreateSizes create_sizes(",
        "void output_size(",
        "Rect guide_subrect(",
        "Rect vk_guide_subrect(",
        "bool read_frame_dims(const NVSDK_NGX_Parameter* p, VkFrame& f, const CreateSizes& create) {",
    ):
        declarations.append(body(source, signature))
    dx = section(
        source,
        "    const D3D12_RESOURCE_DESC cd = f.color->GetDesc(), od = f.output->GetDesc();",
        '    f.reset = get_uint(p, "Reset") != 0;',
    )
    declarations.append("void read_dx(const NVSDK_NGX_Parameter* p, const Tracked& t, Frame& f) {\n" + dx + "}")
    for name, frame, function in (
        ("read_wilsjo_dx", "Frame", "guide_subrect"),
        ("read_wilsjo_vk", "VkFrame", "vk_guide_subrect"),
    ):
        call = section(source, f"    w.motion_rect = {function}(", ";")
        declarations.append(f"""
Rect {name}(const NVSDK_NGX_Parameter* p, const {frame}& f) {{
    struct {{ Rect motion_rect; }} w;
    const bool low_res_mv = !f.flags_known || (f.flags & kFlagMvLowRes) != 0;
{call};
    return w.motion_rect;
}}""")
    return "\n\n".join(declarations).replace(
        "void read_dx(", "struct Tracked { CreateSizes create; };\nvoid read_dx("
    )


STUBS = r"""
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include <map>
#include <string>
#include <utility>

constexpr unsigned kFlagMvLowRes = 1u << 1;
constexpr int NVSDK_NGX_Result_Success = 1;
using VkImageLayout = int;
using VkImageUsageFlags = unsigned;
constexpr int VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL = 5, VK_IMAGE_LAYOUT_GENERAL = 1;
struct Rect { uint32_t x = 0, y = 0, width = 0, height = 0; };
struct D3D12_RESOURCE_DESC { uint64_t Width; uint32_t Height; };
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc;
    D3D12_RESOURCE_DESC GetDesc() const { return desc; }
};
struct NVSDK_NGX_Resource_VK {
    struct { struct { uint32_t Width, Height; } ImageViewInfo; } Resource;
};
struct NVSDK_NGX_Parameter {
    std::map<std::string, unsigned> u;
    std::map<std::string, int> i;
    int Get(const char* name, unsigned* out) const { return lookup(u, name, out); }
    int Get(const char* name, int* out) const { return lookup(i, name, out); }
    int Get(const char*, float*) const { return 0; }
    template<class T>
    static int lookup(const std::map<std::string, T>& values, const char* name, T* out) {
        auto it = values.find(name);
        if (it == values.end()) return 0;
        *out = it->second;
        return NVSDK_NGX_Result_Success;
    }
};
uint32_t mode = 1;
uint32_t output_rect_mode() { return mode; }
template<class... Args> void log(Args...) {}
"""


CASES = r"""
using Region = std::array<uint32_t, 4>;
using Dimensions = std::array<uint32_t, 2>;
using Entries = std::initializer_list<std::pair<const std::string, unsigned>>;
constexpr char enable_output[] = "DLSS.Enable.Output.Subrects";
constexpr char out_x[] = "DLSS.Output.Subrect.Base.X";
constexpr char out_y[] = "DLSS.Output.Subrect.Base.Y";
constexpr char mv_x[] = "DLSS.Input.MV.Subrect.Base.X";
constexpr char mv_y[] = "DLSS.Input.MV.Subrect.Base.Y";
constexpr char old_mv_x[] = "DLSS.Input.MV.SubrectBase.X";
constexpr char old_mv_y[] = "DLSS.Input.MV.SubrectBase.Y";
constexpr char sub_w[] = "DLSS.Render.Subrect.Dimensions.Width";
constexpr char sub_h[] = "DLSS.Render.Subrect.Dimensions.Height";

NVSDK_NGX_Parameter geometry(unsigned iw, unsigned ih, unsigned ow, unsigned oh, Entries extra = {}) {
    NVSDK_NGX_Parameter p{{{"Width", iw}, {"Height", ih}, {"OutWidth", ow}, {"OutHeight", oh}}, {}};
    p.u.insert(extra);
    return p;
}

int failures = 0;
template<size_t N>
void check(const char* name, const char* route, const char* field, std::array<uint32_t, N> got,
           std::array<uint32_t, N> expected) {
    const bool pass = got == expected;
    std::printf("%s %s/%s/%s actual=", pass ? "PASS" : "FAIL", name, route, field);
    for (auto v : got) std::printf("%u,", v);
    std::printf(" expected=");
    for (auto v : expected) std::printf("%u,", v);
    std::printf("\n");
    failures += !pass;
}

void test(const char* name, const NVSDK_NGX_Parameter* init, const NVSDK_NGX_Parameter& eval,
          Dimensions render, Region output, uint32_t rect_mode = 1, bool low = true,
          const Region* motion = nullptr, const Region* wilsjo = nullptr) {
    mode = rect_mode;
    const Tracked tracked{create_sizes(init)};
    ID3D12Resource color{{1640, 940}}, target{{2048, 1152}}, vectors{{2100, 1200}};
    NVSDK_NGX_Resource_VK vk_color{{{1640, 940}}}, vk_target{{{2048, 1152}}}, vk_vectors{{{2100, 1200}}};
    Frame dx;
    VkFrame vk;
    dx.color = &color; dx.output = &target; dx.motion = &vectors;
    vk.color = &vk_color; vk.output = &vk_target; vk.motion = &vk_vectors;
    dx.flags_known = vk.flags_known = true;
    dx.flags = vk.flags = low ? kFlagMvLowRes : 0;
    read_dx(&eval, tracked, dx);
    read_frame_dims(&eval, vk, tracked.create);
    auto bounds = [](Rect rect) -> Region { return {rect.x, rect.y, rect.width, rect.height}; };
    auto check_route = [&](const char* path, const auto& frame) {
        check(name, path, "render", Dimensions{frame.render_w, frame.render_h}, render);
        check(name, path, "output", Region{frame.out_x, frame.out_y, frame.out_w, frame.out_h}, output);
        if (motion) check(name, path, "motion", bounds(frame.motion_rect), *motion);
    };
    check_route("d3d12", dx);
    check_route("vulkan", vk);
    if (wilsjo) {
        check(name, "d3d12", "wilsjo_motion", bounds(read_wilsjo_dx(&eval, dx)), *wilsjo);
        check(name, "vulkan", "wilsjo_motion", bounds(read_wilsjo_vk(&eval, vk)), *wilsjo);
    }
}

int main() {
    auto reversed = geometry(1920, 1080, 1280, 720);
    auto normal = geometry(1280, 720, 1920, 1080);
    NVSDK_NGX_Parameter empty;
    // Preserve R4's native geometry inference. Host IFeature owns its live ExtendedLimits decision.
    test("create_supersampling_sizes_preserved", &reversed, empty, {1920, 1080}, {0, 0, 1280, 720}, 0);
    test("declared_eval_sizes_preserved", &normal, reversed, {1920, 1080}, {0, 0, 1280, 720});
    test("dynamic_with_eval_output", &normal, geometry(960, 540, 1920, 1080), {960, 540}, {0, 0, 1920, 1080});
    test("dynamic_without_eval_output", &normal, NVSDK_NGX_Parameter{{{"Width", 960}, {"Height", 540}}, {}},
         {960, 540}, {0, 0, 2048, 1152});
    test("incomplete_eval_render", &normal, NVSDK_NGX_Parameter{{{"Width", 960}}, {}},
         {960, 720}, {0, 0, 2048, 1152});
    test("incomplete_eval_without_create", nullptr, NVSDK_NGX_Parameter{{{"Width", 960}, {"OutHeight", 1000}}, {}},
         {960, 940}, {0, 0, 2048, 1000});
    test("explicit_render_subrect", &normal, geometry(960, 540, 1920, 1080, {{sub_w, 1111}, {sub_h, 666}}),
         {1111, 666}, {0, 0, 1920, 1080});
    test("incomplete_render_subrect", &normal, geometry(960, 540, 1920, 1080, {{sub_w, 1111}}),
         {960, 540}, {0, 0, 1920, 1080});
    test("auto_known_create", &normal, geometry(960, 540, 1600, 900), {960, 540}, {0, 0, 1920, 1080}, 0);
    test("auto_unknown_create", nullptr, geometry(960, 540, 1600, 900), {960, 540}, {0, 0, 1600, 900}, 0);
    test("resource_output", &normal, normal, {1280, 720}, {0, 0, 2048, 1152}, 2);
    auto partial = geometry(1280, 720, 1920, 0);
    test("partial_create_output_auto_fallback", &partial, empty, {1280, 720}, {0, 0, 2048, 1152}, 0);
    auto opted_in = normal, opted_out = normal;
    opted_in.i[enable_output] = 1;
    opted_out.i[enable_output] = 0;
    auto output_subrect = geometry(1280, 720, 1920, 1080, {{out_x, 200}, {out_y, 100}});
    test("output_origin_flag_zero", &opted_out, output_subrect, {1280, 720}, {200, 100, 1848, 1052});
    test("output_origin_flag_absent", &normal, output_subrect, {1280, 720}, {200, 100, 1848, 1052});
    test("output_origin_flag_one", &opted_in, output_subrect, {1280, 720}, {200, 100, 1848, 1052});
    test("output_origin_resource_mode", &normal, output_subrect, {1280, 720}, {200, 100, 1848, 1052}, 2);
    test("output_origin_unknown_create", nullptr, output_subrect, {1280, 720}, {200, 100, 1848, 1052});
    test("output_origin_out_of_bounds", &opted_in,
         geometry(1280, 720, 1920, 1080, {{out_x, 2048}, {out_y, 100}}),
         {1280, 720}, {0, 0, 1920, 1080});
    const Region displaced{11, 7, 1280, 720}, at_origin{0, 0, 1280, 720};
    test("correct_motion_key_wins", &normal,
         geometry(1280, 720, 1920, 1080, {{mv_x, 11}, {mv_y, 7}, {old_mv_x, 33}, {old_mv_y, 44},
                                         {sub_w, 1280}, {sub_h, 720}}),
         {1280, 720}, {0, 0, 1920, 1080}, 1, true, &displaced, &displaced);
    test("old_motion_key_ignored", &normal,
         geometry(1280, 720, 1920, 1080, {{old_mv_x, 33}, {old_mv_y, 44}, {sub_w, 1280}, {sub_h, 720}}),
         {1280, 720}, {0, 0, 1920, 1080}, 1, true, &at_origin, &at_origin);
    test("canonical_zero_overrides_old_motion_key", &normal,
         geometry(1280, 720, 1920, 1080, {{mv_x, 0}, {mv_y, 0}, {old_mv_x, 33}, {old_mv_y, 44},
                                         {sub_w, 1280}, {sub_h, 720}}),
         {1280, 720}, {0, 0, 1920, 1080}, 1, true, &at_origin, &at_origin);
    const Region clipped{2000, 1100, 100, 100}, bounded{2100, 1200, 0, 0};
    test("display_motion_subrect_clips", &normal, geometry(1280, 720, 1920, 1080, {{mv_x, 2000}, {mv_y, 1100}}),
         {1280, 720}, {0, 0, 1920, 1080}, 1, false, &clipped, &clipped);
    const unsigned largest = std::numeric_limits<unsigned>::max();
    test("display_motion_subrect_sum_cannot_wrap", &normal,
         geometry(1280, 720, 1920, 1080, {{mv_x, largest}, {mv_y, largest}}),
         {1280, 720}, {0, 0, 1920, 1080}, 1, false, &bounded, &bounded);
    return failures != 0;
}
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--cxx", default="c++")
    args = parser.parse_args()
    raw_source = (args.repo / SOURCE).read_bytes()
    production = native_bodies(raw_source.decode("utf-8"))
    with tempfile.TemporaryDirectory(prefix="mochi-hotfix-geometry-") as temp:
        out = args.out or Path(temp)
        out.mkdir(parents=True, exist_ok=True)
        fixture = out / "geometry.cpp"
        fixture.write_text("\n".join((STUBS, production, CASES)), encoding="utf-8")
        executable = out / "geometry"
        command = [
            args.cxx, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=undefined", "-fno-sanitize-recover=all", str(fixture), "-o", str(executable),
        ]
        compile_result = subprocess.run(command, capture_output=True, text=True, check=False)
        (out / "compile.log").write_text(compile_result.stdout + compile_result.stderr, encoding="utf-8")
        if compile_result.returncode:
            print(compile_result.stdout + compile_result.stderr, end="")
            return compile_result.returncode
        run = subprocess.run([str(executable.resolve())], capture_output=True, text=True, check=False)
        (out / "cases.log").write_text(run.stdout + run.stderr, encoding="utf-8")
        lines = run.stdout.splitlines()
        receipt = {
            "source": str(SOURCE),
            "source_sha256": hashlib.sha256(raw_source).hexdigest(),
            "extracted_bodies_sha256": hashlib.sha256(production.encode("utf-8")).hexdigest(),
            "test_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "compile_command": command,
            "compile_exit": compile_result.returncode,
            "runtime_exit": run.returncode,
            "windows_executed": False,
            "gpu_executed": False,
            "passed": sum(line.startswith("PASS ") for line in lines),
            "failed": sum(line.startswith("FAIL ") for line in lines),
            "failed_assertions": [line for line in lines if line.startswith("FAIL ")],
        }
        (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(run.stdout + run.stderr, end="")
        print(f"{receipt['passed']} passed, {receipt['failed']} failed")
        return run.returncode or (0 if receipt["passed"] and not receipt["failed"] else 1)


if __name__ == "__main__":
    raise SystemExit(main())
