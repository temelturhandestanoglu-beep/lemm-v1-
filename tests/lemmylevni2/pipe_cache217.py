"""Exercise the actual warm-up cache with fault injection, then cold/warm on Mesa in CI."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
core = root / 'third_party/mochizuki/windows/src/core'
stage = (core / 'nr_renodx.cpp').read_text(encoding='utf-8-sig')
start = stage.index('    void load(Program&')
load = stage[start:stage.index('    } catch (...)', start)]
assert 'if (stop && !recordings && !stop->load(' in load
assert load.index('cache.open(') < load.index('cache.create(') < load.index('create(p.steps[k]') < load.index('cache.finish()')
assert 'vkCreateComputePipelines(device, state,' in load

common = r"""
#include "nr_renodx_cache217.hpp"
#include <cassert>
#include <algorithm>
using namespace nr::renodx::cache217;
static const fs::path file = fs::path("cache") / "Lemmylevni" / "RenoDX217" / "il.vkc";
"""

fake = common + r"""
static VkPhysicalDeviceProperties gpu{};
static std::vector<char> exported;
static unsigned opened=0, alive=0, disk=0, queries=0, reads=0;
static bool reject=false, noCache=false, shortData=false, oversized=false, missing=false;
using Blob = VkPipelineCacheHeaderVersionOne;
static void blob() {
    Blob h{};
    h.headerVersion=VK_PIPELINE_CACHE_HEADER_VERSION_ONE;
    h.headerSize=sizeof h;
    h.vendorID=gpu.vendorID;
    h.deviceID=gpu.deviceID;
    std::memcpy(h.pipelineCacheUUID,gpu.pipelineCacheUUID,VK_UUID_SIZE);
    exported.assign(4096,'y');
    std::memcpy(exported.data(),&h,sizeof h);
}
extern "C" {
void vkGetPhysicalDeviceProperties(VkPhysicalDevice,VkPhysicalDeviceProperties* props) {
    *props=gpu;
}
VkResult vkCreatePipelineCache(VkDevice,const VkPipelineCacheCreateInfo* ci,const VkAllocationCallbacks*,VkPipelineCache* output){
    ++opened;
    if(ci->initialDataSize) {
        ++disk;
        assert(ci->pInitialData);
        if(reject) return VK_ERROR_INITIALIZATION_FAILED;
    } else assert(!ci->pInitialData);
    if(noCache) return VK_ERROR_OUT_OF_HOST_MEMORY;
    ++alive;
    *output=(VkPipelineCache)(uintptr_t)9;
    return VK_SUCCESS;
}
void vkDestroyPipelineCache(VkDevice,VkPipelineCache handle,const VkAllocationCallbacks*) {
    assert(handle && alive==1);
    --alive;
}
VkResult vkGetPipelineCacheData(VkDevice,VkPipelineCache,size_t* n,void* output) {
    ++reads;
    if(!output) { *n=oversized ? maxBytes+1 : exported.size(); return VK_SUCCESS; }
    if(shortData) return VK_INCOMPLETE;
    assert(*n==exported.size());
    std::memcpy(output,exported.data(),*n);
    return VK_SUCCESS;
}
PFN_vkVoidFunction vkGetDeviceProcAddr(VkDevice,const char* name) {
    ++queries;
    if(missing) return nullptr;
#define API(fn) if(!std::strcmp(name,#fn))return reinterpret_cast<PFN_vkVoidFunction>(fn)
    API(vkCreatePipelineCache);
    API(vkGetPipelineCacheData);
    API(vkDestroyPipelineCache);
    return nullptr;
}
}
static std::vector<uint32_t> code{0x07230203,1,2,3,4};
static bool robust=false;
static uint32_t steps=123,push=96;
static void init(WarmCache& cache,const char* name="il") {
    cache.open((VkDevice)(uintptr_t)1,(VkPhysicalDevice)(uintptr_t)2,name,code,push,steps,robust);
}
static bool run(bool save=true, const char* name="il") {
    WarmCache cache;
    init(cache,name);
    bool used=false;
    VkPipeline out{};
    auto rc=cache.create([&](VkPipelineCache h){used=bool(h);return VK_SUCCESS;},out);
    assert(rc==VK_SUCCESS);
    if(save) cache.finish();
    return used;
}
static std::string read() {
    std::ifstream in(file,std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in),{});
}
static void put(const std::string& data) {
    std::ofstream out(file,std::ios::binary);
    out.write(data.data(),std::streamsize(data.size()));
    assert(out);
}
int main(){
    gpu.driverVersion=98;
    gpu.apiVersion=VK_API_VERSION_1_3;
    gpu.vendorID=0x1002;
    gpu.deviceID=1234;
    gpu.pipelineCacheUUID[3]=0xab;
    nr::set_log_sink([](const char*){});
    blob();
    unsetenv("LEMMY_217_RENODX_CACHE");
    assert(!run());
    setenv("LEMMY_217_RENODX_CACHE","1x",1);
    assert(!run());
    setenv("LEMMY_217_RENODX_CACHE","1",1);
    assert(!run(true,"../il") && queries==0 && !fs::exists("cache"));
    missing=true;
    assert(!run() && !opened);
    missing=false;
    assert(run(false) && !fs::exists(file) && !reads && !alive); // cancelled
    assert(run() && !disk && fs::exists(file));
    const auto clean=read();
    assert(clean.size()==sizeof(Header)+exported.size());
    assert(run() && disk==1 && !alive);
    auto misses=[&]{
        const auto before=disk;
        assert(run(false) && before==disk && !alive);
    };
    ++gpu.apiVersion; misses(); --gpu.apiVersion;
    ++gpu.driverVersion; misses(); --gpu.driverVersion;
    ++gpu.vendorID; misses(); --gpu.vendorID;
    ++gpu.deviceID; misses(); --gpu.deviceID;
    ++gpu.pipelineCacheUUID[3]; misses(); --gpu.pipelineCacheUUID[3];
    ++steps; misses(); --steps;
    ++push; misses(); --push;
    robust=true; misses(); robust=false;
    ++code.back(); misses(); --code.back();
    // Every single-byte corruption is rejected before Vulkan sees initial data.
    for(size_t i=0;i<clean.size();++i) {
        auto broken=clean;
        broken[i]^=1;
        put(broken);
        misses();
    }
    put(clean.substr(0,61)); misses();
    put(clean+'x'); misses();
    fs::resize_file(file,maxBytes+sizeof(Header)+1); misses();
    put(clean);
    assert(run() && disk==2 && read()==clean);
    auto old=opened;
    reject=true;
    assert(run() && opened==old+2 && !alive);
    reject=false;
    noCache=true;
    assert(!run() && !alive);
    noCache=false;
    shortData=true;
    assert(run() && read()==clean);
    shortData=false;
    oversized=true;
    old=reads;
    assert(run() && reads==old+1 && read()==clean);
    oversized=false;
    exported[0]^=1;
    assert(run() && read()==clean);
    blob();
    {
        WarmCache cache;
        init(cache);
        VkPipeline out{};
        unsigned calls=0;
        assert(cache.create([&](VkPipelineCache h){
            ++calls;
            return h ? VK_ERROR_INITIALIZATION_FAILED : VK_SUCCESS;
        },out)==VK_SUCCESS);
        assert(calls==2 && !alive);
    }
    {
        WarmCache cache;
        init(cache);
        VkPipeline out{};
        unsigned calls=0;
        assert(cache.create([&](VkPipelineCache){++calls;return VK_ERROR_DEVICE_LOST;},out)==VK_ERROR_DEVICE_LOST);
        assert(calls==1);
    }
    // A writer in progress or a read-only parent must not break a normally compiled stage.
    exported.back()='n';
    fs::create_directory(file.string()+".writing");
    assert(run() && read()==clean);
    fs::remove(file.string()+".writing");
    assert(run() && read()!=clean);
    std::ofstream("not_a_directory") << "test";
    setenv("XDG_CACHE_HOME",fs::absolute("not_a_directory").c_str(),1);
    assert(run() && !alive);
    printf("PASS RenoDX cache: opt-in, 8 mismatches, %zu corruptions, bounded IO, cancellation, refusal and fallback\n",clean.size());
}
"""

shader = """#version 450
layout(local_size_x=4) in;
layout(constant_id=0) const uint factor=17u;
layout(std430, binding=0) buffer Values { uint value[]; };
void main() { value[gl_GlobalInvocationID.x] *= factor; }
"""

real = common + r"""
int main(){
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion=VK_API_VERSION_1_1;
    VkInstanceCreateInfo instanceInfo{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    instanceInfo.pApplicationInfo=&app;
    VkInstance instance{};
    assert(vkCreateInstance(&instanceInfo,nullptr,&instance)==VK_SUCCESS);
    uint32_t count=0;
    assert(vkEnumeratePhysicalDevices(instance,&count,nullptr)==VK_SUCCESS && count);
    std::vector<VkPhysicalDevice> devices(count);
    assert(vkEnumeratePhysicalDevices(instance,&count,devices.data())==VK_SUCCESS);
    auto gpu=devices.front();
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,nullptr);
    std::vector<VkQueueFamilyProperties> families(count);
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,families.data());
    uint32_t family=0;
    while(family<count && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family;
    assert(family<count);
    float priority=1.f;
    VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    q.queueFamilyIndex=family;q.queueCount=1;q.pQueuePriorities=&priority;
    VkDeviceCreateInfo create{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    create.queueCreateInfoCount=1;create.pQueueCreateInfos=&q;
    VkDevice device{};
    assert(vkCreateDevice(gpu,&create,nullptr,&device)==VK_SUCCESS);
    VkDescriptorSetLayoutBinding binding{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
    VkDescriptorSetLayoutCreateInfo desc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    desc.bindingCount=1;desc.pBindings=&binding;
    VkDescriptorSetLayout descriptors{};
    assert(vkCreateDescriptorSetLayout(device,&desc,nullptr,&descriptors)==VK_SUCCESS);
    VkPipelineLayoutCreateInfo li{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    li.setLayoutCount=1;li.pSetLayouts=&descriptors;
    VkPipelineLayout layout{};
    assert(vkCreatePipelineLayout(device,&li,nullptr,&layout)==VK_SUCCESS);
    std::ifstream input("compute.spv",std::ios::binary|std::ios::ate);
    const size_t bytes=size_t(input.tellg());
    assert(bytes>20 && bytes%4==0 && bytes<=65536);
    input.seekg(0);
    std::vector<uint32_t> code(bytes/4);
    assert(input.read(reinterpret_cast<char*>(code.data()),std::streamsize(bytes)));
    VkShaderModuleCreateInfo si{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    si.codeSize=bytes;si.pCode=code.data();
    VkShaderModule module{};
    assert(vkCreateShaderModule(device,&si,nullptr,&module)==VK_SUCCESS);
    {
        WarmCache cache;
        cache.open(device,gpu,"il",code,0,3,false);
        for(uint32_t k=0;k<2;++k) {
            VkSpecializationMapEntry entry{0,0,4};
            VkSpecializationInfo spec{1,&entry,4,&k};
            VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
            ci.layout=layout;
            ci.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
            ci.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
            ci.stage.module=module;ci.stage.pName="main";ci.stage.pSpecializationInfo=&spec;
            VkPipeline output{};
            auto result=cache.create([&](VkPipelineCache h){
                assert(h);
                return vkCreateComputePipelines(device,h,1,&ci,nullptr,&output);
            },output);
            assert(result==VK_SUCCESS && output);
            vkDestroyPipeline(device,output,nullptr);
        }
        cache.finish();
    }
    vkDestroyShaderModule(device,module,nullptr);
    vkDestroyPipelineLayout(device,layout,nullptr);
    vkDestroyDescriptorSetLayout(device,descriptors,nullptr);
    vkDestroyDevice(device,nullptr);
    vkDestroyInstance(instance,nullptr);
}
"""

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    env = dict(os.environ, XDG_CACHE_HOME=str(work / 'cache'), LEMMY_217_RENODX_CACHE='1')
    def run(args, **kwargs):
        return subprocess.run(args, check=True, cwd=work, env=env, **kwargs)

    def compile_cpp(name, code, *extra):
        (work / (name + '.cpp')).write_text(code, encoding='utf-8')
        run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror',
             '-Wno-missing-field-initializers', '-I', os.environ.get('LEMMYLEVNI_VULKAN_HEADERS', '/usr/include'),
             '-I', str(core), name + '.cpp', '-o', name, *extra])

    compile_cpp('stub', fake, '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all')
    run(['./stub'])
    shutil.rmtree(work / 'cache')
    compile_cpp('driver', real, '-l:libvulkan.so.1')
    if not shutil.which('glslangValidator') and not os.environ.get('GITHUB_ACTIONS'):
        print('SKIP Vulkan driver run: glslangValidator unavailable')
    else:
        (work / 'compute.comp').write_text(shader)
        run(['glslangValidator', '-V', 'compute.comp', '-o', 'compute.spv'])
        def launch():
            r = run(['./driver'], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(r.stdout, end='')
            assert not re.search(r'Validation Error|SYNC-HAZARD|VUID-|\bERROR\b', r.stdout)
            return int(re.search(r'input_bytes=(\d+) result=0', r.stdout)[1])

        saved = work / 'cache' / 'Lemmylevni' / 'RenoDX217' / 'il.vkc'
        assert launch() == 0
        if saved.is_file():
            clean = saved.read_bytes()
            assert launch() == len(clean) - 64
            broken = bytearray(saved.read_bytes())
            broken[-1] ^= 1
            saved.write_bytes(broken)
            assert launch() == 0 and saved.is_file() and saved.read_bytes() != broken
            assert launch() > 0
            print('PASS Vulkan driver cache: two specializations, cold, warm, corrupt and restored, four processes')
        else:
            assert launch() == 0
            print('PASS Vulkan driver creation only: no reusable cache payload exported')
