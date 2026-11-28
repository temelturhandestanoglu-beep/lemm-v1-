#!/usr/bin/env python3
"""Exercise actual Image and 0.1.0 ProductRuntime construction/cleanup ownership.

Production fields and cleanup bodies are preserved exactly. Deterministic API-unit
composition resources and stage lifetimes expose partial initialization, ordering
and retry errors; this test does not execute GPU work or recording methods.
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
COMPOSITION = "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiComposition110.hpp"
NRVK = "third_party/mochizuki/windows/src/core/nrvk.hpp"

HARNESS = r'''
#include <vulkan/vulkan.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <set>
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
int base_live=0, stage_live=0, w2_live=0, fast_live=0, stack_live=0, context_live=0;
int composition_fault_ordinal=0, next_composition_id=1000;
unsigned interleaved_preparations=0, expected_slots=0, expected_preset=0;
std::string composition_fault;
std::map<std::string,int> composition_calls;
std::map<uintptr_t,std::string> composition_live;
std::map<uintptr_t,uintptr_t> composition_bound;
std::set<uintptr_t> mapped;
std::vector<std::string> composition_events, lifetime_events;
bool poison=false, export_first=true;
std::map<uintptr_t, std::string> live;
std::map<uintptr_t, uintptr_t> bound;
std::vector<std::string> events, violations;
template<class H> uintptr_t id(H h) { return reinterpret_cast<uintptr_t>(h); }
void device_check(VkDevice d) { if (id(d)!=1) violations.push_back("wrong-device"); }
bool fail() { return ++calls == fail_at; }
void inject(const char* point) {
    const int ordinal=++composition_calls[point];
    if (composition_fault==point && ordinal==composition_fault_ordinal) throw Injected(point,43);
}
template<class H> H composition_acquire(const std::string& label) {
    H h=reinterpret_cast<H>(uintptr_t(next_composition_id++));
    composition_live[id(h)]=label;
    composition_events.push_back("create-"+label);
    return h;
}
void composition_release(uintptr_t h, const char* kind) {
    const auto it=composition_live.find(h);
    if (it==composition_live.end() || !it->second.ends_with(std::string(":")+kind)) {
        violations.push_back("invalid-composition-release"); return;
    }
    composition_events.push_back("release-"+it->second);
    lifetime_events.push_back("release-"+it->second);
    composition_live.erase(it);
}
void witness_create(const char* name, int& count) { inject(name); ++count; lifetime_events.push_back(std::string("create-")+name); }
void witness_release(const char* name, int& count) { --count; lifetime_events.push_back(std::string("release-")+name); }
template<class H> H acquire(const char* kind) {
    H h=reinterpret_cast<H>(uintptr_t(next_id++));
    live[id(h)]=kind;
    events.push_back(std::string("create-")+kind+":"+std::to_string(id(h)));
    return h;
}
template<class H> void release(H h, const char* kind) {
    events.push_back(std::string("release-")+kind+":"+std::to_string(id(h)));
    lifetime_events.push_back(std::string("release-")+kind+":"+std::to_string(id(h)));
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
    device_check(d); if (!h) return;
    if (id(h)>=1000) { composition_release(id(h),"image"); composition_bound.erase(id(h)); }
    else { release(h,"image"); bound.erase(id(h)); }
}
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice d, VkDeviceMemory h, const VkAllocationCallbacks*) {
    device_check(d); if (!h) return;
    if (id(h)>=1000) {
        for (const auto& [resource,memory] : composition_bound)
            if (memory==id(h) && composition_live.count(resource)) violations.push_back("composition-memory-before-resource");
        if (mapped.count(id(h))) violations.push_back("free-mapped-memory");
        composition_release(id(h),"memory"); return;
    }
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

VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceMemoryProperties(VkPhysicalDevice physical, VkPhysicalDeviceMemoryProperties* p) {
    if (id(physical)!=3) violations.push_back("wrong-physical");
    *p={}; p->memoryTypeCount=1; p->memoryTypes[0].propertyFlags=VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyImageView(VkDevice d, VkImageView h, const VkAllocationCallbacks*) {
    device_check(d); if (h) composition_release(id(h),"view");
}
VKAPI_ATTR void VKAPI_CALL vkDestroySampler(VkDevice d, VkSampler h, const VkAllocationCallbacks*) {
    device_check(d); if (h) composition_release(id(h),"sampler");
}
VKAPI_ATTR void VKAPI_CALL vkDestroyBuffer(VkDevice d, VkBuffer h, const VkAllocationCallbacks*) {
    device_check(d); if (!h) return;
    if (composition_bound.count(id(h)) && mapped.count(composition_bound.at(id(h)))) violations.push_back("destroy-mapped-buffer");
    composition_release(id(h),"buffer"); composition_bound.erase(id(h));
}
VKAPI_ATTR void VKAPI_CALL vkUnmapMemory(VkDevice d, VkDeviceMemory h) {
    device_check(d); if (!mapped.erase(id(h))) violations.push_back("invalid-unmap");
    composition_events.push_back("unmap-"+composition_live.at(id(h)));
}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipelineCache(VkDevice, VkPipelineCache, const VkAllocationCallbacks*) { violations.push_back("unexpected-pipeline-cache"); }
VKAPI_ATTR void VKAPI_CALL vkDestroyDevice(VkDevice, const VkAllocationCallbacks*) { violations.push_back("destroyed-host-device"); }
VKAPI_ATTR void VKAPI_CALL vkDestroyInstance(VkInstance, const VkAllocationCallbacks*) { violations.push_back("destroyed-host-instance"); }
namespace nr {
namespace binary { void forget(VkDevice) { violations.push_back("forgot-host-device"); } }
namespace gpu { using Ticket=std::shared_ptr<int>; struct Uses {}; }
struct ColourFrame { VkImage image{}; };
struct HostDevice {
    VkDevice device;
    int arch=4; VkInstance instance=reinterpret_cast<VkInstance>(2);
    VkPhysicalDevice physical=reinterpret_cast<VkPhysicalDevice>(3);
    VkQueue queue=reinterpret_cast<VkQueue>(4); uint32_t queue_family=7;
    void* queue_lock=nullptr; void* queue_unlock=nullptr; bool pipeline_robustness=false;
};
struct RuntimeConfig { std::string root="fixture"; uint32_t width=1920,height=1080; VkFormat colour_format=VK_FORMAT_R16G16B16A16_SFLOAT; };
struct TemporalConfig {};
struct ControlMaskConfig {};
struct Runtime {
    Runtime(const HostDevice&, const RuntimeConfig&, const ControlMaskConfig&, const TemporalConfig&) { witness_create("base",base_live); }
    ~Runtime() {
        if (stage_live || w2_live || fast_live || stack_live || context_live) violations.push_back("base-destroyed-before-members");
        witness_release("base",base_live);
    }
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
    Stage(const HostDevice&, const StageConfig&) { witness_create("reno",stage_live); }
    ~Stage() { witness_release("reno",stage_live); }
    void prepare_interleaved(uint32_t slots, uint32_t preset) {
        inject("interleaved-prepare");
        ++interleaved_preparations;
        if (slots!=expected_slots || preset!=expected_preset) violations.push_back("wrong-interleaved-resources");
        lifetime_events.push_back("prepare-interleaved");
    }
    bool exports_first() const { return export_first; }
};
}
namespace wilsjo2 {
struct FlowState {};
struct Stage {
    Stage(const HostDevice&, const std::string&) { witness_create("w2",w2_live); }
    ~Stage() { witness_release("w2",w2_live); }
};
}}
namespace nrvk {
@BUFFER@
struct Context {
    int arch=0; VkInstance instance{}; VkPhysicalDevice physical{}; VkDevice device{};
    VkQueue queue{}; uint32_t family=0; bool adopted=false;
    void* queue_lock=nullptr; void* queue_unlock=nullptr; bool pipeline_robustness=false;
    VkPhysicalDeviceMemoryProperties mem{}; VkPipelineCache pipeline_cache{};
    int images=0, buffers=0;
    Context() { ++context_live; }
    ~Context() {
        if (device || instance) violations.push_back("composition-context-not-destroyed");
        --context_live; lifetime_events.push_back("release-context");
    }
    void set_arch(int a) { arch=a; }
    @CONTEXT_IMAGE@
    // This is an API-unit boundary, not a replacement ProductRuntime: a returned
    // image owns its complete view/sampler/memory bundle; failed calls return none.
    Image image(uint32_t w, uint32_t h, VkFormat f, bool sampled) {
        ++images; inject("composition-image");
        const std::string label="image-"+std::to_string(images);
        Image result; result.w=w; result.h=h; result.format=f;
        result.handle=composition_acquire<VkImage>(label+":image");
        result.memory=composition_acquire<VkDeviceMemory>(label+":memory");
        result.view=composition_acquire<VkImageView>(label+":view");
        if (sampled) result.sampler=composition_acquire<VkSampler>(label+":sampler");
        composition_bound[id(result.handle)]=id(result.memory); return result;
    }
    void transition(Image& image, VkImageLayout layout) { inject("transition"); image.layout=layout; }
    Buffer buffer(VkDeviceSize bytes, bool host_visible) {
        ++buffers; inject("meter-buffer");
        if (bytes!=16 || !host_visible) violations.push_back("bad-meter-buffer");
        const std::string label="meter-"+std::to_string(buffers);
        Buffer result; result.bytes=bytes;
        result.handle=composition_acquire<VkBuffer>(label+":buffer");
        result.memory=composition_acquire<VkDeviceMemory>(label+":memory");
        result.mapped=reinterpret_cast<void*>(1); mapped.insert(id(result.memory));
        composition_bound[id(result.handle)]=id(result.memory); return result;
    }
    @DESTROY_IMAGE@
    @DESTROY_BUFFER@
    @DESTROY_CONTEXT@
};
}
namespace mochi110 {
struct Fast {
    Fast(nrvk::Context&, const std::string&, uint32_t, uint32_t) { witness_create("fast",fast_live); }
    ~Fast() { witness_release("fast",fast_live); }
};
struct Passes {
    Passes(nrvk::Context&, const std::string&, uint32_t, uint32_t, uint32_t, bool) { witness_create("stack",stack_live); }
    ~Passes() { witness_release("stack",stack_live); }
};
}
struct NetworkKey {
    bool renodx=true,firstPass=true,linear=false,cascade=false;
    uint32_t width=1920,height=1080,renoWidth=1920,renoHeight=1080,sourceEncoding=0,maxPasses=1;
    float linearNits=0;
    VkFormat format=VK_FORMAT_R16G16B16A16_SFLOAT;
    uint32_t renoInterleavedPasses=0,renoInterleavedPreset=0;
};
@IMAGE@
@PRODUCT_RUNTIME@
void print_strings(const std::vector<std::string>& values) {
    std::printf("["); bool first=true;
    for (const auto& v : values) { std::printf("%s\"%s\"",first?"":",",v.c_str()); first=false; }
    std::printf("]");
}
void make_product(const nr::HostDevice& host, const nr::RuntimeConfig& config,
                  const nr::TemporalConfig& temporal, const NetworkKey& key, Vulkan& vk, int variant) {
    const auto prepared_before=interleaved_preparations;
    ProductRuntime product(host,config,temporal,key,vk);
    if ((variant==7 || variant==8) && interleaved_preparations!=prepared_before+1)
        throw std::runtime_error("selected Interleaved resources were not prepared before publication");
    if (variant==6) {
        auto active=std::make_unique<ProductRuntime::Surface>();
        active->image=product.composition.image(4,4,config.colour_format,true); active->owned=true;
        product.surfaces.push_back(std::move(active));
        auto retired=std::make_unique<ProductRuntime::Surface>();
        retired->image=product.composition.image(4,4,config.colour_format,true); retired->owned=true;
        product.retired.push_back({std::move(retired),{}});
    }
}
int main(int argc, char** argv) {
    if (argc!=8) return 2;
    const std::string mode=argv[1]; fail_at=std::stoi(argv[2]); poison=std::stoi(argv[3])!=0;
    memory_type_at=std::stoi(argv[4]); const int variant=std::stoi(argv[5]);
    composition_fault=argv[6]; composition_fault_ordinal=std::stoi(argv[7]);
    bool threw=false, image_zero=true, retry_ok=false;
    int exception_tag=0; std::string failure;
    Vulkan vk; nr::HostDevice host{vk.device}; nr::RuntimeConfig config; nr::TemporalConfig temporal;
    NetworkKey key; key.renodx=variant!=1 && variant!=4 && variant!=5;
    key.maxPasses=(variant==4 || variant==5)?3:1; key.cascade=variant==5;
    key.firstPass=variant!=2; export_first=variant!=3;
    key.renoInterleavedPasses=expected_slots=variant==7?3:variant==8?8:0;
    key.renoInterleavedPreset=expected_preset=variant==7?1:variant==8?2:0;
    Image owner;
    try {
        if (mode=="product") { make_product(host,config,temporal,key,vk,variant); }
        else owner.Create(vk,VK_FORMAT_R32_SFLOAT,1,1);
    } catch (const Injected& e) { threw=true; exception_tag=e.tag; failure=e.what(); }
      catch (const std::exception& e) { threw=true; exception_tag=-1; failure=e.what(); }
    if (mode=="image") {
        owner.Release(vk.device); image_zero=!owner.image && !owner.memory;
        owner.Release(vk.device);
    }
    const auto first_events=events, first_violations=violations;
    const auto first_composition_events=composition_events, first_lifetime_events=lifetime_events;
    const size_t first_composition_live=composition_live.size();
    const int first_witness_live=base_live+stage_live+w2_live+fast_live+stack_live+context_live;
    const auto first_live=live;
    const int first_calls=calls;
    fail_at=0; memory_type_at=0; composition_fault.clear();
    // Retained leaked handles are intentionally never removed by the test.
    try {
        if (mode=="product") { make_product(host,config,temporal,key,vk,variant); }
        else { owner.Create(vk,VK_FORMAT_R32_SFLOAT,1,1); owner.Release(vk.device); owner.Release(vk.device); }
        retry_ok=live.empty() && composition_live.empty() && mapped.empty() && violations.empty() &&
            base_live==0 && stage_live==0 && w2_live==0 && fast_live==0 && stack_live==0 && context_live==0;
    } catch (...) {}
    std::printf("{\"threw\":%s,\"exception_tag\":%d,\"failure\":\"%s\",\"first_calls\":%d,"
        "\"first_live\":%zu,\"final_live\":%zu,\"image_zero\":%s,\"base_live\":%d,\"stage_live\":%d,\"retry_ok\":%s,\"first_events\":",
        threw?"true":"false",exception_tag,failure.c_str(),first_calls,first_live.size(),live.size(),
        image_zero?"true":"false",base_live,stage_live,retry_ok?"true":"false");
    print_strings(first_events);
    std::printf(",\"composition_first_live\":%zu,\"composition_final_live\":%zu,\"first_witness_live\":%d,\"first_composition_events\":",
                first_composition_live,composition_live.size(),first_witness_live);
    print_strings(first_composition_events);
    std::printf(",\"first_lifetime_events\":"); print_strings(first_lifetime_events);
    std::printf(",\"violations\":"); print_strings(violations);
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
    paths = [SOURCE, COMPOSITION, NRVK, "tests/test_nr_product_runtime_cleanup231.py",
             "tests/test_renodx_allocation23.py", "external/vulkan/include/vulkan/vulkan_core.h",
             "external/vulkan/include/vulkan/vk_platform.h"]
    inputs = {name: (repo / name).read_bytes() for name in paths}
    generated, extractions = HARNESS.encode(), []
    selections = [(b"@IMAGE@", SOURCE, b"struct Image\n{"),
                  (b"@BUFFER@", NRVK, b"struct Buffer {"),
                  (b"@CONTEXT_IMAGE@", NRVK, b"    struct Image {\n        VkImage handle{};"),
                  (b"@DESTROY_IMAGE@", NRVK, b"    void destroy(Image& im)"),
                  (b"@DESTROY_BUFFER@", NRVK, b"    void destroy(Buffer& b)"),
                  (b"@DESTROY_CONTEXT@", NRVK, b"    void destroy() {\n        if (pipeline_cache)")]
    for token, path, marker in selections:
        source = inputs[path]
        start, end = span(source, marker)
        exact = source[start:end]
        extractions.append(dict(source=path, byte_start=start, byte_end=end,
                                first_line=source[:start].count(b"\n") + 1, sha256=sha(exact)))
        if generated.count(token) != 1:
            raise ValueError("Ambiguous extraction token")
        generated = generated.replace(token, exact)
        if generated.count(exact) != 1:
            raise ValueError("Production body was not preserved")
    # Keep every real member declaration and the complete construction/destruction
    # prefix. Recording methods after ReleaseComposition are outside this CPU test.
    source = inputs[COMPOSITION]
    start, _ = span(source, b"struct ProductRuntime : nr::Runtime")
    _, end = span(source, b"    void ReleaseComposition()")
    exact = source[start:end]
    if source[end:].lstrip().splitlines()[0] != b"void release_feature(uint64_t feature) { warmedFeatures.erase(feature); nr::Runtime::release_feature(feature); }":
        raise ValueError("ProductRuntime cleanup extraction boundary changed; review required")
    if generated.count(b"@PRODUCT_RUNTIME@") != 1:
        raise ValueError("Ambiguous ProductRuntime extraction token")
    generated = generated.replace(b"@PRODUCT_RUNTIME@", exact + b"\n};")
    if generated.count(exact) != 1:
        raise ValueError("ProductRuntime fields/cleanup prefix changed")
    extractions.append(dict(source=COMPOSITION, byte_start=start, byte_end=end,
                            first_line=source[:start].count(b"\n") + 1, sha256=sha(exact),
                            scope="all actual fields, constructor, destructor and ReleaseComposition"))
    cpp, exe = out / "product_runtime_cleanup231.cpp", out / "product_runtime_cleanup231"
    cpp.write_bytes(generated)
    manifest = dict(schema="product-runtime-cleanup231-inputs-2", extractions=extractions,
                    inputs=[dict(path=name, sha256=sha(data)) for name, data in inputs.items()],
                    generated_sha256=sha(generated),
                    scope="Actual Image, ProductRuntime fields/constructor/destructor/ReleaseComposition and nrvk destroy methods; deterministic CPU ownership ledger",
                    boundaries=["Raw Vulkan image allocation, binding, release and memory-type failure",
                                "nrvk image/buffer API-unit allocations and transitions; independent resource bundles and failure points",
                                "Base Runtime, RenoDX, Wilsjo2, Fast and Passes are lightweight lifetime witnesses",
                                "Actual Context image/buffer types and image/buffer/context destroy bodies are extracted unchanged"],
                    not_covered=["GPU or driver execution", "Internal stage constructor rollback",
                                 "Internal nrvk image/buffer allocation rollback (separate allocation suites)",
                                 "ProductRuntime recording methods after ReleaseComposition", "Model quality or resolution"])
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
    # Hand-derived raw Vulkan ownership prefixes, independent of cleanup code.
    owned = {1: [], 2: ["image:1"], 3: ["image:1", "memory:2"],
             4: ["image:1", "memory:2"], 5: ["image:1", "memory:2", "image:3"],
             6: ["image:1", "memory:2", "image:3", "memory:4"]}
    exposure = ["image:1", "memory:2"]
    both = exposure + ["image:3", "memory:4"]
    cases = []

    def add(name, mode="product", fault=0, poison=0, memory_type=0, variant=0, tag=0,
            handles=(), images=(), meters=0, witnesses=(), point="", ordinal=0):
        cases.append(dict(name=name, mode=mode, fault=fault, poison=poison, memory_type=memory_type,
                          variant=variant, tag=tag, handles=list(handles), images=list(images), meters=meters,
                          witnesses=list(witnesses), point=point, ordinal=ordinal))

    for mode, maximum in [("image", 3), ("product", 6)]:
        for fault in range(1, maximum + 1):
            for poison in (0, 1):
                add(f"{mode}-fault-{fault}-poison-{poison}", mode=mode, fault=fault, poison=poison,
                    tag=41, handles=owned[fault], images=[1, 2] if mode == "product" else [],
                    meters=4 if mode == "product" and fault >= 4 else 0,
                    witnesses=["fast", "reno"] if mode == "product" else [])
        for ordinal in range(1, (2 if mode == "product" else 1) + 1):
            handles = ["image:1"] if ordinal == 1 else exposure + ["image:3"]
            add(f"{mode}-memory-type-{ordinal}", mode=mode, memory_type=ordinal, tag=42,
                handles=handles, images=[1, 2] if mode == "product" else [],
                meters=4 if mode == "product" and ordinal == 2 else 0,
                witnesses=["fast", "reno"] if mode == "product" else [])
    add("image-success", mode="image", handles=exposure)
    add("product-success", handles=both, images=[1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-no-renodx", variant=1, handles=both, images=[1, 2], meters=4, witnesses=["w2"])
    add("product-no-first", variant=2, handles=exposure, images=[1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-cannot-export", variant=3, handles=exposure, images=[1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-wilsjo2-passes", variant=4, handles=both, images=[1, 2], meters=4, witnesses=["stack", "w2"])
    add("product-wilsjo2-cascade", variant=5, handles=both, images=[1, 2], meters=4, witnesses=["stack", "w2"])
    add("product-active-and-retired-surfaces", variant=6, handles=both, images=[3, 4, 1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-interleaved-3-preset-1", variant=7, handles=both, images=[1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-interleaved-8-preset-2", variant=8, handles=both, images=[1, 2], meters=4, witnesses=["fast", "reno"])
    add("product-interleaved-prepare-failure", variant=7, point="interleaved-prepare", ordinal=1,
        tag=43, images=[1, 2], witnesses=["reno"])
    for ordinal in (1, 2):
        add(f"composition-image-{ordinal}", point="composition-image", ordinal=ordinal, tag=43,
            images=list(range(1, ordinal)))
        add(f"composition-transition-{ordinal}", point="transition", ordinal=ordinal, tag=43, images=[1, 2])
    for ordinal in range(1, 5):
        add(f"composition-meter-{ordinal}", point="meter-buffer", ordinal=ordinal, tag=43,
            handles=exposure, images=[1, 2], meters=ordinal - 1, witnesses=["fast", "reno"])
    for point, variant, witnesses in [("reno", 0, []), ("fast", 0, ["reno"]),
                                      ("w2", 1, []), ("stack", 4, ["w2"])]:
        add(f"composition-stage-{point}", point=point, ordinal=1, variant=variant, tag=43,
            images=[1, 2], witnesses=witnesses)
    for ordinal, images in [(3, [1, 2]), (4, [3, 1, 2])]:
        add(f"composition-surface-{ordinal}", point="composition-image", ordinal=ordinal, variant=6,
            tag=43, handles=both, images=images, meters=4, witnesses=["fast", "reno"])
    # Wilsjo2 follows the same common allocation tail; verify its stage/Passes
    # lifetimes survive failures there too, not only successful construction.
    add("wilsjo2-exposure-poison", variant=4, fault=2, poison=1, tag=41, handles=owned[2],
        images=[1, 2], witnesses=["stack", "w2"])
    add("wilsjo2-meter-4", variant=4, point="meter-buffer", ordinal=4, tag=43,
        handles=exposure, images=[1, 2], meters=3, witnesses=["stack", "w2"])
    add("wilsjo2-first-poison", variant=5, fault=5, poison=1, tag=41, handles=owned[5],
        images=[1, 2], meters=4, witnesses=["stack", "w2"])
    results = []
    for case in cases:
        run = subprocess.run([str(exe), case["mode"], str(case["fault"]), str(case["poison"]),
                              str(case["memory_type"]), str(case["variant"]), case["point"], str(case["ordinal"])],
                             capture_output=True, text=True, timeout=10)
        errors = []
        try:
            observed = json.loads(run.stdout)
        except ValueError:
            observed = {}; errors.append("No JSON receipt: " + run.stdout + run.stderr)
        expected = dict(threw=bool(case["tag"]), exception_tag=case["tag"], first_live=0, final_live=0,
                        image_zero=True, base_live=0, stage_live=0, retry_ok=True, violations=[],
                        composition_first_live=0, composition_final_live=0, first_witness_live=0)
        for key, want in expected.items():
            if observed.get(key) != want:
                errors.append(f"{key}: wanted {want!r}, got {observed.get(key)!r}")
        raw_releases = ["release-" + handle for handle in case["handles"]]
        composition_releases = [f"release-image-{n}:{kind}" for n in case["images"]
                                for kind in ["sampler", "view", "image", "memory"]]
        composition_releases += [f"release-meter-{n}:{kind}" for n in range(1, case["meters"] + 1)
                                 for kind in ["buffer", "memory"]]
        lifetime_releases = ["release-" + name for name in case["witnesses"]] + composition_releases + raw_releases
        if case["mode"] == "product":
            lifetime_releases += ["release-context", "release-base"]
        for key, want in [("first_events", raw_releases), ("first_composition_events", composition_releases),
                          ("first_lifetime_events", lifetime_releases)]:
            got = [event for event in observed.get(key, []) if event.startswith("release-")]
            if got != want:
                errors.append(f"{key} release order: wanted {want!r}, got {got!r}")
        if run.returncode:
            errors.append(f"exit {run.returncode}")
        results.append(dict(case=case["name"], passed=not errors, observed=observed, expected=expected,
                            expected_releases=raw_releases, expected_composition_releases=composition_releases,
                            expected_lifetime_releases=lifetime_releases, errors=errors))
        print(("PASS " if not errors else "FAIL ") + case["name"])
        for error in errors:
            print("  " + error)
    receipt = dict(schema="product-runtime-cleanup231-results-2", generated_sha256=sha(generated),
                   executable_sha256=sha(exe.read_bytes()), cases=results,
                   passed=sum(row["passed"] for row in results), total=len(results))
    (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{receipt['passed']}/{receipt['total']} runtime cleanup cases passed")
    return 0 if receipt["passed"] == receipt["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
