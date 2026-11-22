#!/usr/bin/env python3
"""Run actual runtime Image and ProductRuntime bodies against an ownership ledger.

Regression: failed ProductRuntime construction leaked its exposure/first images;
failed Vulkan output handles also must never become owned. CPU fault injection
proves cleanup and retry only, not Vulkan driver execution or model quality.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_renodx_allocation23 import span

SOURCE = "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"

HARNESS = r'''
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
using UINT = unsigned;
struct Injected : std::runtime_error {
    int tag;
    Injected(const char* message, int value) : std::runtime_error(message), tag(value) {}
};
int fail_at=0, calls=0, memory_type_at=0, memory_type_calls=0, next_id=1;
int base_live=0, stage_live=0;
bool poison=false, export_first=true;
std::map<uintptr_t, std::string> live;
std::map<uintptr_t, uintptr_t> bound;
std::vector<std::string> events, violations;
template<class H> uintptr_t id(H h) { return reinterpret_cast<uintptr_t>(h); }
void device_check(VkDevice d) { if (id(d)!=1) violations.push_back("wrong-device"); }
bool fail() { return ++calls == fail_at; }
template<class H> H acquire(const char* kind) {
    H h=reinterpret_cast<H>(uintptr_t(next_id++));
    live[id(h)]=kind;
    events.push_back(std::string("create-")+kind+":"+std::to_string(id(h)));
    return h;
}
template<class H> void release(H h, const char* kind) {
    events.push_back(std::string("release-")+kind+":"+std::to_string(id(h)));
    if (!live.count(id(h)) || live.at(id(h))!=kind) violations.push_back("invalid-release");
    else live.erase(id(h));
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateImage(VkDevice d, const VkImageCreateInfo* ci,
    const VkAllocationCallbacks*, VkImage* h) {
    device_check(d);
    if (ci->imageType!=VK_IMAGE_TYPE_2D || ci->mipLevels!=1 || ci->arrayLayers!=1 ||
        ci->samples!=VK_SAMPLE_COUNT_1_BIT || ci->tiling!=VK_IMAGE_TILING_OPTIMAL ||
        ci->initialLayout!=VK_IMAGE_LAYOUT_UNDEFINED || !ci->extent.width || !ci->extent.height)
        violations.push_back("bad-image-request");
    if (fail()) { if (poison) *h=reinterpret_cast<VkImage>(0xfee1); return VK_ERROR_OUT_OF_DEVICE_MEMORY; }
    *h=acquire<VkImage>("image"); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkGetImageMemoryRequirements(VkDevice d, VkImage h, VkMemoryRequirements* req) {
    device_check(d); if (!live.count(id(h))) violations.push_back("requirements-invalid-image");
    *req={4096,256,1};
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateMemory(VkDevice d, const VkMemoryAllocateInfo* ai,
    const VkAllocationCallbacks*, VkDeviceMemory* h) {
    device_check(d); if (ai->allocationSize!=4096 || ai->memoryTypeIndex!=0) violations.push_back("bad-allocation-request");
    if (fail()) { if (poison) *h=reinterpret_cast<VkDeviceMemory>(0xfee2); return VK_ERROR_OUT_OF_DEVICE_MEMORY; }
    *h=acquire<VkDeviceMemory>("memory"); return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkBindImageMemory(VkDevice d, VkImage h, VkDeviceMemory memory, VkDeviceSize offset) {
    device_check(d);
    if (!live.count(id(h)) || !live.count(id(memory)) || offset) violations.push_back("bad-bind");
    if (fail()) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    bound[id(h)]=id(memory); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyImage(VkDevice d, VkImage h, const VkAllocationCallbacks*) {
    device_check(d); release(h,"image"); bound.erase(id(h));
}
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice d, VkDeviceMemory h, const VkAllocationCallbacks*) {
    device_check(d);
    for (const auto& [image, memory] : bound)
        if (memory==id(h) && live.count(image)) violations.push_back("memory-before-image");
    release(h,"memory");
}
void VkCheck(VkResult result, const char* message) { if (result!=VK_SUCCESS) throw Injected(message,41); }
struct Vulkan {
    VkDevice device=reinterpret_cast<VkDevice>(1);
    uint32_t MemoryType(uint32_t bits, VkMemoryPropertyFlags flags) const {
        if (bits!=1 || flags!=VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT) violations.push_back("bad-memory-type");
        if (++memory_type_calls==memory_type_at) throw Injected("no memory type",42);
        return 0;
    }
};
constexpr VkImageUsageFlags kImageUsage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT |
    VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_SAMPLED_BIT;
namespace nr {
struct HostDevice { VkDevice device; };
struct RuntimeConfig { std::string root; };
struct TemporalConfig {};
struct ControlMaskConfig {};
struct Runtime {
    Runtime(const HostDevice&, const RuntimeConfig&, const ControlMaskConfig&, const TemporalConfig&) { ++base_live; }
    ~Runtime() { --base_live; }
};
namespace renodx {
struct StageConfig {
    std::string shaders;
    uint32_t width=0,height=0,nr_width=0,nr_height=0;
    VkFormat frame_format{},first_format{};
    bool hdr_flag=false;
    struct { uint32_t source_encoding=0; float linear_unit_nits=0; } settings;
};
struct Stage {
    Stage(const HostDevice&, const StageConfig&) { ++stage_live; }
    ~Stage() { --stage_live; }
    bool exports_first() const { return export_first; }
};
}}
struct NetworkKey {
    bool renodx=true,firstPass=true,linear=false;
    uint32_t width=1920,height=1080,renoWidth=1920,renoHeight=1080,sourceEncoding=0;
    float linearNits=0;
    VkFormat format=VK_FORMAT_R16G16B16A16_SFLOAT;
};
@IMAGE@
@PRODUCT_RUNTIME@
void print_strings(const std::vector<std::string>& values) {
    std::printf("["); bool first=true;
    for (const auto& v : values) { std::printf("%s\"%s\"",first?"":",",v.c_str()); first=false; }
    std::printf("]");
}
int main(int argc, char** argv) {
    if (argc!=6) return 2;
    const std::string mode=argv[1]; fail_at=std::stoi(argv[2]); poison=std::stoi(argv[3])!=0;
    memory_type_at=std::stoi(argv[4]); const int variant=std::stoi(argv[5]);
    bool threw=false, image_zero=true, retry_ok=false;
    int exception_tag=0; std::string failure;
    Vulkan vk; nr::HostDevice host{vk.device}; nr::RuntimeConfig config; nr::TemporalConfig temporal;
    NetworkKey key; key.renodx=variant!=1; key.firstPass=variant!=2; export_first=variant!=3;
    Image owner;
    try {
        if (mode=="product") { ProductRuntime product(host,config,temporal,key,vk); }
        else owner.Create(vk,VK_FORMAT_R32_SFLOAT,1,1);
    } catch (const Injected& e) { threw=true; exception_tag=e.tag; failure=e.what(); }
      catch (const std::exception& e) { threw=true; exception_tag=-1; failure=e.what(); }
    if (mode=="image") {
        owner.Release(vk.device); image_zero=!owner.image && !owner.memory;
        owner.Release(vk.device);
    }
    const auto first_events=events, first_violations=violations;
    const auto first_live=live;
    const int first_calls=calls;
    fail_at=0; memory_type_at=0;
    // Retained leaked handles are intentionally never removed by the test.
    try {
        if (mode=="product") { ProductRuntime product(host,config,temporal,key,vk); }
        else { owner.Create(vk,VK_FORMAT_R32_SFLOAT,1,1); owner.Release(vk.device); owner.Release(vk.device); }
        retry_ok=live.empty() && violations.empty() && base_live==0 && stage_live==0;
    } catch (...) {}
    std::printf("{\"threw\":%s,\"exception_tag\":%d,\"failure\":\"%s\",\"first_calls\":%d,"
        "\"first_live\":%zu,\"final_live\":%zu,\"image_zero\":%s,\"base_live\":%d,\"stage_live\":%d,\"retry_ok\":%s,\"first_events\":",
        threw?"true":"false",exception_tag,failure.c_str(),first_calls,first_live.size(),live.size(),
        image_zero?"true":"false",base_live,stage_live,retry_ok?"true":"false");
    print_strings(first_events); std::printf(",\"violations\":"); print_strings(violations);
    std::printf("}\n"); return 0;
}
'''


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = [SOURCE, "tests/test_nr_product_runtime_cleanup231.py", "tests/test_renodx_allocation23.py",
             "external/vulkan/include/vulkan/vulkan_core.h", "external/vulkan/include/vulkan/vk_platform.h"]
    inputs = {name: (repo / name).read_bytes() for name in paths}
    generated, source, extractions = HARNESS.encode(), inputs[SOURCE], []
    for token, marker in [(b"@IMAGE@", b"struct Image\n{"),
                          (b"@PRODUCT_RUNTIME@", b"struct ProductRuntime : nr::Runtime")]:
        start, end = span(source, marker)
        body = source[start:end]
        extractions.append(dict(source=SOURCE, byte_start=start, byte_end=end,
                                first_line=source[:start].count(b"\n") + 1, sha256=sha(body)))
        if generated.count(token) != 1:
            raise ValueError("Ambiguous extraction token")
        generated = generated.replace(token, body)
        if generated.count(body) != 1:
            raise ValueError("Production body was not preserved")
    cpp, exe = out / "product_runtime_cleanup231.cpp", out / "product_runtime_cleanup231"
    cpp.write_bytes(generated)
    manifest = dict(schema="product-runtime-cleanup231-inputs-1", extractions=extractions,
                    inputs=[dict(path=name, sha256=sha(data)) for name, data in inputs.items()],
                    generated_sha256=sha(generated),
                    scope="Actual Image and ProductRuntime bodies; deterministic CPU object ledger",
                    boundaries=["Vulkan allocation, binding, release and memory-type failure",
                                "Base Runtime and RenoDX Stage are lightweight lifetime witnesses"],
                    not_covered=["GPU or driver execution", "Stage constructor rollback", "Model quality or resolution"])
    (out / "input-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    command = [os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
               "-Wno-unused-parameter", "-Wno-missing-field-initializers", "-I" + str(repo / "external/vulkan/include"),
               str(cpp), "-o", str(exe)]
    (out / "compile.json").write_text(json.dumps(command, indent=2) + "\n")
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stdout + build.stderr)
        return 2
    # Hand-derived owned prefixes, independent of the production cleanup code.
    owned = {1: [], 2: ["image:1"], 3: ["image:1", "memory:2"],
             4: ["image:1", "memory:2"], 5: ["image:1", "memory:2", "image:3"],
             6: ["image:1", "memory:2", "image:3", "memory:4"]}
    cases = []
    for mode, maximum in [("image", 3), ("product", 6)]:
        for fault in range(1, maximum + 1):
            for poison in (0, 1):
                cases.append((f"{mode}-fault-{fault}-poison-{poison}", mode, fault, poison, 0, 0,
                              41, owned[fault]))
        for ordinal in range(1, (2 if mode == "product" else 1) + 1):
            handles = ["image:1"] if ordinal == 1 else ["image:1", "memory:2", "image:3"]
            cases.append((f"{mode}-memory-type-{ordinal}", mode, 0, 0, ordinal, 0, 42, handles))
    cases += [("image-success", "image", 0, 0, 0, 0, 0, ["image:1", "memory:2"]),
              ("product-success", "product", 0, 0, 0, 0, 0, ["image:1", "memory:2", "image:3", "memory:4"]),
              ("product-no-renodx", "product", 0, 0, 0, 1, 0, []),
              ("product-no-first", "product", 0, 0, 0, 2, 0, ["image:1", "memory:2"]),
              ("product-cannot-export", "product", 0, 0, 0, 3, 0, ["image:1", "memory:2"])]
    results = []
    for name, mode, fault, poison, memory_type, variant, tag, handles in cases:
        run = subprocess.run([str(exe), mode, str(fault), str(poison), str(memory_type), str(variant)],
                             capture_output=True, text=True, timeout=10)
        errors = []
        try:
            observed = json.loads(run.stdout)
        except ValueError:
            observed = {}; errors.append("No JSON receipt")
        expected = dict(threw=bool(tag), exception_tag=tag, first_live=0, final_live=0,
                        image_zero=True, base_live=0, stage_live=0, retry_ok=True, violations=[])
        for key, want in expected.items():
            if observed.get(key) != want:
                errors.append(f"{key}: wanted {want!r}, got {observed.get(key)!r}")
        released = [event for event in observed.get("first_events", []) if event.startswith("release-")]
        want_released = ["release-" + handle for handle in handles]
        if released != want_released:
            errors.append(f"release order: wanted {want_released!r}, got {released!r}")
        if run.returncode:
            errors.append(f"exit {run.returncode}")
        results.append(dict(case=name, passed=not errors, observed=observed,
                            expected=expected, expected_releases=want_released, errors=errors))
        print(("PASS " if not errors else "FAIL ") + name)
        for error in errors:
            print("  " + error)
    receipt = dict(schema="product-runtime-cleanup231-results-1", generated_sha256=sha(generated),
                   executable_sha256=sha(exe.read_bytes()), cases=results,
                   passed=sum(row["passed"] for row in results), total=len(results))
    (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{receipt['passed']}/{receipt['total']} runtime cleanup cases passed")
    return 0 if receipt["passed"] == receipt["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
