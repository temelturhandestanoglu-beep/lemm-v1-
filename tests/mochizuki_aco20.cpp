// Full production ACO file selection/import/cache flow, with the Vulkan driver boundary substituted.
#include "mochizuki_pal20_fixtures.hpp"
#include "third_party/mochizuki/windows/src/core/nrvk.hpp"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompilerFallback.h"
#include "mochizuki_kindof_actual.hpp"
#include "mochizuki_vit_graph_actual.hpp"
#include <barrier>
#include <filesystem>
#include <thread>

using namespace pal_fixture;
namespace fs = std::filesystem;
namespace {
template<class T> T handle(uintptr_t x) { return reinterpret_cast<T>(x); }
VkDevice device = handle<VkDevice>(1);
Bytes shell_seen, imported_blob;
unsigned captures = 0, imports = 0, host_push_bytes = 8;
Bytes pushed;
VkResult import_error = VK_SUCCESS;
bool fail_import_once = false;
VkResult global_key_error = VK_SUCCESS;
bool global_key_available = true, global_key_bad_alloc = false;
uint32_t global_key_size = 4;
uint8_t global_key_generation = 0x21, global_key_poison = 0xa5;
unsigned global_key_queries = 0;

unsigned push_base(VkDevice dev) { return dev == handle<VkDevice>(79) ? 3 : 1; }
VKAPI_ATTR VkResult VKAPI_CALL pipeline_key(VkDevice dev, const VkPipelineCreateInfoKHR* ci,
                                           VkPipelineBinaryKeyKHR* key) {
    ++global_key_queries;
    expect(ci == nullptr && key && key->sType == VK_STRUCTURE_TYPE_PIPELINE_BINARY_KEY_KHR && !key->pNext,
           "global pipeline key must be queried with null create-info and a valid output structure");
    if (global_key_bad_alloc) throw std::bad_alloc();
    if (global_key_error != VK_SUCCESS) return global_key_error;
    key->keySize = global_key_size;
    std::memset(key->key, global_key_poison, sizeof key->key);
    for (uint32_t i = 0; i < std::min(global_key_size, uint32_t(sizeof key->key)); ++i)
        key->key[i] = uint8_t(global_key_generation ^ (i ? i : push_base(dev)));
    return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL make_binaries(VkDevice, const VkPipelineBinaryCreateInfoKHR* ci,
                                            const VkAllocationCallbacks*, VkPipelineBinaryHandlesInfoKHR* out) {
    if (ci->pKeysAndDataInfo) {
        ++imports;
        if (import_error != VK_SUCCESS) {
            const auto error = import_error;
            if (fail_import_once) { import_error = VK_SUCCESS; fail_import_once = false; }
            return error;
        }
        const auto& b = ci->pKeysAndDataInfo->pPipelineBinaryData[0];
        auto* first = static_cast<const uint8_t*>(b.pData);
        imported_blob.assign(first, first + b.dataSize);
    }
    out->pipelineBinaryCount = 1;
    if (out->pPipelineBinaries) out->pPipelineBinaries[0] = handle<VkPipelineBinaryKHR>(10);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL destroy_binary(VkDevice, VkPipelineBinaryKHR, const VkAllocationCallbacks*) {}
VKAPI_ATTR VkResult VKAPI_CALL binary_data(VkDevice dev, const VkPipelineBinaryDataInfoKHR*,
                                          VkPipelineBinaryKeyKHR* key, size_t* size, void* data) {
    const auto bytes = fixture_elf(dev==handle<VkDevice>(78) ? 0x48 : 0x4e, push_base(dev), false, host_push_bytes / 4);
    key->keySize = 8; std::memset(key->key, 0x51, sizeof key->key);
    if (data) { expect(*size >= bytes.size(), "driver fixture buffer undersized"); std::memcpy(data, bytes.data(), bytes.size()); }
    *size = bytes.size(); return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL release_data(VkDevice, const VkReleaseCapturedPipelineDataInfoKHR*,
                                           const VkAllocationCallbacks*) { return VK_SUCCESS; }

void write_file(const fs::path& path, const void* p, size_t bytes) {
    fs::create_directories(path.parent_path());
    std::ofstream f(path, std::ios::binary); f.write(static_cast<const char*>(p), std::streamsize(bytes));
    expect(bool(f), "fixture write failed");
}
void write_file(const fs::path& path, const Bytes& b) { write_file(path, b.data(), b.size()); }
std::vector<uint32_t> spirv(bool reference = false) {
    std::vector<uint32_t> w{0x07230203, 0x00010600, 0, 2, 0, (6u << 16) | 16u, 1, 17, 64, 1, 1};
    if (reference) {
        const char tag[] = "nr-aco-record 123456789abcdef0";
        const size_t words = (sizeof tag + 3) / 4;
        const size_t at = w.size(); w.resize(at + 1 + words, 0);
        w[at] = (uint32_t(words + 1) << 16) | 330u;
        std::memcpy(w.data() + at + 1, tag, sizeof tag);
    }
    return w;
}
void configure(const fs::path& root) {
    fs::create_directories(root / "cache");
    auto& m = nr::binary::mode();
    { std::lock_guard<std::mutex> l(m.m); m.disabled = false; m.why.clear(); }
    nr::binary::configure((root / "bundle").string(), {(root / "generic").string()}, (root / "cache").string(), {});
    nr::binary::mark(device, 0x1234); import_error = VK_SUCCESS; fail_import_once = false;
    global_key_error = VK_SUCCESS; global_key_available = true; global_key_bad_alloc = false;
    global_key_size = 4; global_key_generation = 0x21; global_key_poison = 0xa5; global_key_queries = 0;
    shell_seen.clear(); imported_blob.clear(); captures = imports = 0; host_push_bytes = 8;
}
void put_record(const fs::path& root, uint64_t h, unsigned push_bytes = 8) {
    auto b = record_bytes(); write<uint64_t>(b, 8, h); write<uint32_t>(b, 48, push_bytes);
    write_file(root / "bundle/records" / nr::binary::keyname(h), b);
}
void dispatch(const fs::path& path, const std::vector<uint32_t>& w, VkDevice logical=device,
              uint32_t push_bytes=8, std::optional<uint32_t>* record_push_bytes=nullptr) {
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
    ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; ci.stage.pName = "main";
    VkPipeline out{};
    const VkResult result = nr::binary::create_or_default(logical, VK_NULL_HANDLE, ci, path.string(), w.data(),
                                                         w.size() * 4, &out, push_bytes, record_push_bytes);
    expect(result == VK_SUCCESS && out, "production ACO import did not return a pipeline");
}
}

extern "C" {
VKAPI_ATTR void VKAPI_CALL vkCmdPushConstants(VkCommandBuffer, VkPipelineLayout, VkShaderStageFlags,
    uint32_t offset, uint32_t size, const void* data) {
    expect(offset == 0, "unexpected push offset");
    auto* p = static_cast<const uint8_t*>(data);
    pushed.assign(p, p + size);
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorSetLayout(VkDevice, const VkDescriptorSetLayoutCreateInfo*,
    const VkAllocationCallbacks*, VkDescriptorSetLayout* out) { *out = handle<VkDescriptorSetLayout>(40); return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkCreatePipelineLayout(VkDevice, const VkPipelineLayoutCreateInfo*,
    const VkAllocationCallbacks*, VkPipelineLayout* out) { *out = handle<VkPipelineLayout>(41); return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorPool(VkDevice, const VkDescriptorPoolCreateInfo*,
    const VkAllocationCallbacks*, VkDescriptorPool* out) { *out = handle<VkDescriptorPool>(42); return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateDescriptorSets(VkDevice, const VkDescriptorSetAllocateInfo*,
    VkDescriptorSet* out) { *out = handle<VkDescriptorSet>(43); return VK_SUCCESS; }
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorSetLayout(VkDevice, VkDescriptorSetLayout, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipelineLayout(VkDevice, VkPipelineLayout, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorPool(VkDevice, VkDescriptorPool, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkUpdateDescriptorSets(VkDevice, uint32_t, const VkWriteDescriptorSet*, uint32_t,
    const VkCopyDescriptorSet*) {}
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice, const char* name) {
    if (!std::strcmp(name, "vkGetPipelineKeyKHR"))
        return global_key_available ? reinterpret_cast<PFN_vkVoidFunction>(&pipeline_key) : nullptr;
    if (!std::strcmp(name, "vkCreatePipelineBinariesKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&make_binaries);
    if (!std::strcmp(name, "vkDestroyPipelineBinaryKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&destroy_binary);
    if (!std::strcmp(name, "vkGetPipelineBinaryDataKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&binary_data);
    if (!std::strcmp(name, "vkReleaseCapturedPipelineDataKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&release_data);
    return nullptr;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateShaderModule(VkDevice, const VkShaderModuleCreateInfo* ci,
                                                   const VkAllocationCallbacks*, VkShaderModule* out) {
    const auto* first = reinterpret_cast<const uint8_t*>(ci->pCode); shell_seen.assign(first, first + ci->codeSize);
    *out = handle<VkShaderModule>(20); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyShaderModule(VkDevice, VkShaderModule, const VkAllocationCallbacks*) {}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateComputePipelines(VkDevice, VkPipelineCache, uint32_t count,
    const VkComputePipelineCreateInfo* ci, const VkAllocationCallbacks*, VkPipeline* out) {
    expect(count == 1, "unexpected pipeline batch");
    if (ci->pNext && static_cast<const VkBaseInStructure*>(ci->pNext)->sType ==
                        VK_STRUCTURE_TYPE_PIPELINE_CREATE_FLAGS_2_CREATE_INFO_KHR) ++captures;
    *out = handle<VkPipeline>(30); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipeline(VkDevice, VkPipeline, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties2(VkPhysicalDevice phys, VkPhysicalDeviceProperties2* props) {
    props->properties.vendorID = 0x1002; props->properties.deviceID = phys==handle<VkPhysicalDevice>(78) ? 0x7590 : 0x7550;
    std::strcpy(props->properties.deviceName, "controlled AMD driver boundary");
    auto* driver = static_cast<VkPhysicalDeviceDriverProperties*>(props->pNext);
    driver->driverID = VK_DRIVER_ID_AMD_PROPRIETARY;
}
VKAPI_ATTR VkResult VKAPI_CALL vkEnumerateDeviceExtensionProperties(VkPhysicalDevice, const char*, uint32_t* count,
                                                                  VkExtensionProperties* out) {
    *count = 2;
    if (out) {
        std::strcpy(out[0].extensionName, VK_KHR_PIPELINE_BINARY_EXTENSION_NAME);
        std::strcpy(out[1].extensionName, VK_KHR_MAINTENANCE_5_EXTENSION_NAME);
    }
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceFeatures2(VkPhysicalDevice, VkPhysicalDeviceFeatures2* q) {
    auto* pb = static_cast<VkPhysicalDevicePipelineBinaryFeaturesKHR*>(q->pNext); pb->pipelineBinaries = VK_TRUE;
    static_cast<VkPhysicalDeviceMaintenance5FeaturesKHR*>(pb->pNext)->maintenance5 = VK_TRUE;
}
}

// Separate processes run this mode against one cache file; each writer also has two threads.
int cache_worker(const std::string& role, const fs::path& dir) {
    const auto file=(dir/"concurrent.nrb").string();
    auto write=[&](uint8_t tag) {
        VkPipelineBinaryKeyKHR key{VK_STRUCTURE_TYPE_PIPELINE_BINARY_KEY_KHR};
        key.keySize=1; key.key[0]=tag;
        nr::binary::save_cached(file,key,Bytes(32u*1024u+tag,tag));
    };
    if(role=="initial") { write(1); return 0; }
    if(role=="once") { write(4); return 0; }
    std::ofstream(dir/(role+".ready")).close();
    const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(20);
    while(!fs::exists(dir/"start")) {
        if(std::chrono::steady_clock::now()>deadline) return 2;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    if(role=="reader") {
        for(unsigned i=0;i<512;++i) {
            VkPipelineBinaryKeyKHR key{VK_STRUCTURE_TYPE_PIPELINE_BINARY_KEY_KHR};
            Bytes got;
            if(!nr::binary::load_cached(file,key,got) || key.keySize!=1 || key.key[0]<1 || key.key[0]>5 ||
               got!=Bytes(32u*1024u+key.key[0],key.key[0])) return 1;
        }
        return 0;
    }
    const uint8_t tag=role=="writer-a"?2:4;
    auto batch=[&](uint8_t value){for(unsigned i=0;i<96;++i)write(value);};
    std::thread other(batch,uint8_t(tag+1)); batch(tag); other.join();
    return 0;
}

int main(int argc, char** argv) {
    if(argc==4 && std::string(argv[1])=="--cache-worker")return cache_worker(argv[2],argv[3]);
    if (argc != 2) return 2;
    const fs::path root = argv[1]; fs::create_directories(root);
    unsigned passed = 0, failed = 0;
    auto run = [&](const char* name, auto test) {
        try { test(); ++passed; std::cout << "PASS " << name << '\n'; }
        catch (const std::exception& e) { ++failed; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
    };
    run("ordinary_record_import_and_cache_hit", [&] {
        const auto dir = root / "ordinary"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4));
        write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
        dispatch(dir / "bundle/shaders/g_probe.spv", w);
        expect(captures == 1 && imports == 1 && !imported_blob.empty(), "first call must capture, splice and import");
        dispatch(dir / "bundle/shaders/g_probe.spv", w);
        expect(captures == 1 && imports == 2, "same build must reuse its cached import");
        for (const auto& f : fs::directory_iterator(dir / "cache")) std::cout << "CACHE " << f.path().filename().string() << '\n';
    });
    run("global_key_separates_same_driver_logical_device_layouts", [&] {
        for (const bool has_template : {false, true}) {
            const auto dir = root / (has_template ? "global-key-template" : "global-key-no-template");
            configure(dir); const auto w = spirv(); const auto h = hash(w.data(), w.size() * 4);
            put_record(dir, h);
            if (has_template) write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
            const auto path = dir / "bundle/shaders/g_probe.spv";
            dispatch(path, w);
            const auto first = imported_blob;
            const auto alternate = handle<VkDevice>(79);
            nr::binary::mark(alternate, 0x1234); // same physical driver, different logical-device global key
            dispatch(path, w, alternate);
            auto selected = record_bytes(); write<uint64_t>(selected, 8, h);
            const auto expected = splice(fixture_elf(0x4e, 3, false, 2), Record::parse(selected), 8, {64, 1, 1});
            expect(captures == 2 && imports == 2 && imported_blob == expected && imported_blob != first,
                   "same-driver logical device reused the other XGL layout's PAL prologue");
            dispatch(path, w);
            expect(captures == 2 && imports == 3 && imported_blob == first,
                   "first global key lost its own warm binary");
            dispatch(path, w, alternate);
            expect(captures == 2 && imports == 4 && imported_blob == expected,
                   "second global key lost its own warm binary");
            nr::binary::forget(alternate);
        }
    });
    run("global_key_uses_length_and_valid_bytes_not_poison_tail", [&] {
        const auto dir = root / "global-key-bytes"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4));
        const auto path = dir / "bundle/shaders/g_probe.spv";
        global_key_size = 1;
        dispatch(path, w);
        global_key_poison ^= 0xff;
        dispatch(path, w);
        expect(captures == 1 && imports == 2, "poison beyond keySize entered the cache identity");
        global_key_size = 2;
        dispatch(path, w);
        expect(captures == 2 && imports == 3, "changed global key length reused an old binary");
        global_key_poison ^= 0xff;
        dispatch(path, w);
        expect(captures == 2 && imports == 4, "same valid key bytes did not reuse their binary");
        global_key_generation ^= 0x40;
        dispatch(path, w);
        expect(captures == 3 && imports == 5, "changed global key reused an old binary");
        global_key_size = VK_MAX_PIPELINE_BINARY_KEY_SIZE_KHR;
        dispatch(path, w); dispatch(path, w);
        expect(captures == 4 && imports == 7, "maximum-size valid global key was not cacheable");
        expect(global_key_queries == 7, "global key query was stale across changed device state");
    });
    run("unavailable_global_key_disables_disk_reads_and_writes", [&] {
        for (unsigned mode = 0; mode != 6; ++mode) {
            const auto dir = root / ("global-key-unavailable-" + std::to_string(mode));
            configure(dir); const auto w = spirv(); put_record(dir, hash(w.data(), w.size() * 4));
            const auto path = dir / "bundle/shaders/g_probe.spv";
            dispatch(path, w);
            std::map<fs::path, Bytes> saved;
            for (const auto& f : fs::directory_iterator(dir / "cache")) saved.emplace(f.path(), load(f.path().string()));
            expect(saved.size() == 1, "warm-cache fixture missing");
            if (mode == 0) global_key_available = false;
            if (mode == 1) global_key_error = VK_ERROR_UNKNOWN;
            if (mode == 2) global_key_size = 0;
            if (mode == 3) global_key_size = VK_MAX_PIPELINE_BINARY_KEY_SIZE_KHR + 1;
            if (mode == 4) global_key_error = VK_ERROR_INITIALIZATION_FAILED;
            if (mode == 5) global_key_error = VK_INCOMPLETE;
            dispatch(path, w); dispatch(path, w);
            expect(captures == 3 && imports == 3, "unverified global key read a disk cache entry");
            std::map<fs::path, Bytes> after;
            for (const auto& f : fs::directory_iterator(dir / "cache")) after.emplace(f.path(), load(f.path().string()));
            expect(after == saved, "unverified global key published or modified a disk cache entry");
            expect(nr::binary::disabled_why().empty(), "unavailable cache identity disabled ACO execution");
        }
    });
    run("global_key_query_fatal_failures_keep_host_classification", [&] {
        for (const bool has_template : {false, true}) {
            const auto dir = root / (has_template ? "global-key-fatal-template" : "global-key-fatal-no-template");
            configure(dir); const auto w = spirv(); put_record(dir, hash(w.data(), w.size() * 4));
            if (has_template) write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
            const auto path = dir / "bundle/shaders/g_probe.spv";
            dispatch(path, w);
            for (const auto result : {VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_DEVICE_LOST}) {
                global_key_error = result;
                bool caught = false;
                try { dispatch(path, w); }
                catch (const nr::binary::VkFailure& error) {
                    caught = true;
                    expect(error.result == result, "global key query changed the fatal VkResult");
                    const auto kind = result == VK_ERROR_DEVICE_LOST ? host_contract::NrError::DeviceLost
                                                                    : host_contract::NrError::OutOfMemory;
                    expect(host_contract::KindOf(error) == kind, "global key query lost host recovery classification");
                }
                expect(caught && captures == 1 && imports == 1,
                       "fatal global key query consumed cached data or attempted another capture");
            }
            global_key_error = VK_SUCCESS; global_key_bad_alloc = true;
            bool caught = false;
            try { dispatch(path, w); } catch (const std::bad_alloc&) { caught = true; }
            expect(caught && captures == 1 && imports == 1, "global key bad_alloc was swallowed or retried");
            expect(nr::binary::disabled_why().empty(), "fatal key query became a process-wide ACO compatibility verdict");
        }
    });
    run("global_key_is_refreshed_when_logical_device_handle_is_reused", [&] {
        const auto dir = root / "global-key-recreated-device"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4));
        const auto path = dir / "bundle/shaders/g_probe.spv";
        dispatch(path, w);
        nr::binary::forget(device);
        global_key_generation ^= 0x10;
        nr::binary::mark(device, 0x1234);
        dispatch(path, w); dispatch(path, w);
        expect(captures == 2 && imports == 3, "recreated logical device inherited the retired global key");
    });
    run("no_template_import_is_cached_without_changing_the_record", [&] {
        const auto dir = root / "no-template"; configure(dir); const auto w = spirv();
        const auto ref = hash(w.data(), w.size() * 4);
        put_record(dir, ref);
        const auto path = dir / "bundle/shaders/temporal_post_fp32h16_grade_accel.spv";
        dispatch(path, w);
        const auto accelerated = imported_blob;
        expect(captures == 1 && imports == 1 && !accelerated.empty(),
               "cold no-template call must capture, splice the selected record and import");
        expect(shell_seen.empty(), "no-template fallback invented a different carrier");
        dispatch(path, w);
        expect(captures == 1 && imports == 2 && imported_blob == accelerated,
               "warm no-template call recompiled instead of importing the same accelerated record");
        for (const auto& f : fs::directory_iterator(dir / "cache")) std::cout << "CACHE " << f.path().filename().string() << '\n';
    });
    run("no_template_cache_key_separates_shader_record_and_driver", [&] {
        const auto dir = root / "no-template-identity"; configure(dir); auto w = spirv();
        const auto path = dir / "bundle/shaders/g_probe.spv";
        auto ref = hash(w.data(), w.size() * 4); put_record(dir, ref);
        dispatch(path, w);
        nr::binary::mark(device, 0x1235);
        dispatch(path, w);
        expect(captures == 2 && imports == 2, "new driver reused a prior imported binary");
        dispatch(path, w);
        expect(captures == 2 && imports == 3, "same driver did not reuse its no-template cache");
        auto record = record_bytes(); write<uint64_t>(record, 8, ref);
        write<uint32_t>(record, 24, 1); // different valid VGPR allocation, same shader
        write_file(dir / "bundle/records" / nr::binary::keyname(ref), record);
        dispatch(path, w);
        expect(captures == 3 && imports == 4, "changed record reused its prior imported code");
        w[2] = 9; ref = hash(w.data(), w.size() * 4); put_record(dir, ref);
        dispatch(path, w);
        expect(captures == 4 && imports == 5, "changed shader reused its prior captured carrier");
        dispatch(path, w);
        expect(captures == 4 && imports == 6, "updated shader cache did not become reusable");
    });
    run("accelerated_temporal_alias_keeps_accelerated_code_and_dispatch", [&] {
        const auto dir = root / "temporal-accel"; configure(dir);
        auto accelerated = spirv(); accelerated[8] = 32;
        auto carrier = spirv(); carrier[2] = 17; // known native grade container, local size 64
        const auto h = hash(accelerated.data(), accelerated.size() * 4);
        auto record = record_bytes(); write<uint64_t>(record, 8, h);
        write<uint32_t>(record, 40, 32); write<uint32_t>(record, 48, 128);
        write<uint32_t>(record, 96, 0xbf800002u); // distinct inert accelerated body, never executed
        write<uint64_t>(record, 16, hash(record.data() + 96, 4));
        write_file(dir / "bundle/records" / nr::binary::keyname(h), record);
        write_file(dir / "generic/temporal/temporal_post_fp32_grade.spv", carrier.data(), carrier.size() * 4);
        { auto& m=nr::binary::mode(); std::lock_guard<std::mutex> l(m.m);
          m.aliases["temporal_post_fp32h16_grade.spv"]="temporal_post_fp32_grade.spv"; }
        host_push_bytes = 128;
        std::optional<uint32_t> record_push;
        const auto path = dir / "bundle/shaders/temporal_post_fp32h16_grade_accel.spv";
        dispatch(path, accelerated, device, 128, &record_push);
        const Bytes expected(reinterpret_cast<const uint8_t*>(carrier.data()),
                             reinterpret_cast<const uint8_t*>(carrier.data()) + carrier.size() * 4);
        expect(shell_seen == expected, "accelerated temporal shader reached the unsafe no-template compiler path");
        expect(captures == 1 && imports == 1 && record_push == 128,
               "accelerated pipeline changed its import or push-constant contract");
        const Elf elf(imported_blob); const auto& code = elf.data[elf.find(".text")];
        expect(code.size() >= 4 && read<uint32_t>(code, code.size() - 4) == 0xbf800002u,
               "carrier selection replaced the accelerated record with a non-accelerated shader");
        const auto meta = metadata(elf);
        const auto& dims = meta.at("amdpal.pipelines").items[0].at(".hardware_stages").at(".cs").at(".threadgroup_dimensions");
        expect(dims.items.size() == 3 && dims.items[0].number() == 32 &&
               dims.items[1].number() == 1 && dims.items[2].number() == 1,
               "carrier workgroup 64 replaced the accelerated shader's 32x1x1 dispatch");
        const auto first = imported_blob; shell_seen.clear();
        dispatch(path, accelerated, device, 128);
        expect(captures == 1 && imports == 2 && imported_blob == first,
               "accelerated pipeline did not reuse its own imported binary");
    });
    run("temporal_acceleration_alias_is_exact_and_preserves_explicit_sources", [&] {
        const auto dir = root / "temporal-alias-policy"; configure(dir);
        { auto& m=nr::binary::mode(); std::lock_guard<std::mutex> l(m.m);
          m.aliases["temporal_post_fp32h16_grade.spv"]="temporal_post_fp32_grade.spv";
          m.aliases["temporal_post_fp32hp_grade.spv"]="temporal_post_fp32_grade.spv"; }
        expect(nr::binary::alias_of("temporal_post_fp32h16_grade_accel.spv") == "temporal_post_fp32_grade.spv",
               "validated h16 temporal alias was not resolved");
        expect(nr::binary::alias_of("temporal_post_fp32hp_grade_accel.spv") == "temporal_post_fp32_grade_accel.spv",
               "opt-in hp acceleration did not resolve the exact native carrier");
        expect(nr::binary::alias_of("temporal_post_fp32_grade_accel.spv").empty(),
               "unaffected native acceleration route was changed");
        expect(nr::binary::alias_of("other_grade_accel.spv").empty(), "unvalidated shader got an inferred alias");
        { auto& m=nr::binary::mode(); std::lock_guard<std::mutex> l(m.m);
          m.aliases["temporal_post_fp32h16_grade_accel.spv"]="explicit-accelerated.spv";
          m.aliases["temporal_post_fp32hp_grade_accel.spv"]="explicit-hp.spv"; }
        expect(nr::binary::alias_of("temporal_post_fp32h16_grade_accel.spv") == "explicit-accelerated.spv",
               "configured accelerated alias lost priority");
        expect(nr::binary::alias_of("temporal_post_fp32hp_grade_accel.spv") == "explicit-hp.spv",
               "configured hp alias lost priority");
        nr::binary::Source local;
        local.aliases["temporal_post_fp32h16_grade.spv"]="selected-grade.spv";
        { nr::binary::SourceScope scope(&local);
          expect(nr::binary::alias_of("temporal_post_fp32h16_grade_accel.spv") == "selected-grade.spv",
                 "selected source used another model's global alias");
          expect(nr::binary::alias_of("temporal_post_fp32hp_grade_accel.spv") == "temporal_post_fp32_grade_accel.spv",
                 "selected hp source used another model's global override");
          local.aliases["temporal_post_fp32hp_grade_accel.spv"]="selected-hp.spv";
          expect(nr::binary::alias_of("temporal_post_fp32hp_grade_accel.spv") == "selected-hp.spv",
                 "selected hp source lost explicit alias priority"); }
        expect(nr::binary::alias_of("temporal_post_fp32h16_grade_accel.spv") == "explicit-accelerated.spv",
               "selected source leaked outside its scope");
        expect(nr::binary::alias_of("temporal_post_fp32hp_grade_accel.spv") == "explicit-hp.spv",
               "selected hp source leaked outside its scope");
    });
    run("record_reference_keeps_its_own_interface", [&] {
        const auto dir = root / "reference"; configure(dir); const auto w = spirv(true);
        put_record(dir, 0x123456789abcdef0ull);
        const fs::path own = dir / "bundle/shaders/g_probe.spv";
        write_file(own, w.data(), w.size() * 4);
        const auto generic = spirv(); write_file(dir / "generic/g_probe.spv", generic.data(), generic.size() * 4);
        dispatch(own, w);
        const Bytes expected(reinterpret_cast<const uint8_t*>(w.data()), reinterpret_cast<const uint8_t*>(w.data()) + w.size() * 4);
        expect(shell_seen == expected, "record reference must not substitute the generic shell's bindings");
        expect(captures == 1 && imports == 1, "referenced record must reach the real import path");
    });
    run("temporal_template_in_subfolder", [&] {
        const auto dir = root / "temporal"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4));
        write_file(dir / "generic/temporal/temporal_pre_fp32.spv", w.data(), w.size() * 4);
        dispatch(dir / "bundle/shaders/temporal_pre_fp32.spv", w);
        expect(!shell_seen.empty(), "temporal subfolder template must be selected");
    });
    run("owned_feature_chain_enables_aco_without_duplicates", [&] {
        const auto dir = root / "features"; configure(dir);
        VkPhysicalDeviceVulkan14Features v14{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_4_FEATURES};
        v14.dynamicRenderingLocalRead = VK_TRUE;
        VkPhysicalDevicePipelineBinaryFeaturesKHR pb{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PIPELINE_BINARY_FEATURES_KHR, &v14};
        VkDeviceCreateInfo ci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &pb};
        std::vector<const char*> ext; nr::binary::Features f;
        f.prepare(handle<VkPhysicalDevice>(2), ci, ext);
        expect(f.active && pb.pipelineBinaries && v14.maintenance5, "supported owned fields must be enabled");
        expect(ci.pNext == &pb && pb.pNext == &v14 && !v14.pNext, "existing promoted structures must not be duplicated");
        expect(v14.dynamicRenderingLocalRead, "unrelated app feature must remain intact");
    });
    run("cached_import_fatal_results_keep_host_classification", [&] {
        const auto dir = root / "oom"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4)); write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
        dispatch(dir / "bundle/shaders/g_probe.spv", w);
        for (const auto result : {VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_DEVICE_LOST}) {
            import_error = result;
            bool caught = false;
            try { dispatch(dir / "bundle/shaders/g_probe.spv", w); }
            catch (const nr::binary::VkFailure& error) {
                caught = true;
                expect(error.result == result, "fatal VkResult value changed");
                const auto kind = result == VK_ERROR_DEVICE_LOST ? host_contract::NrError::DeviceLost
                                                                : host_contract::NrError::OutOfMemory;
                expect(host_contract::KindOf(error) == kind, "host recovery classification lost the Vulkan result");
            }
            expect(caught, "fatal error lost its VkFailure type");
            expect(captures == 1, "fatal import must propagate without another compiler allocation");
            expect(nr::binary::disabled_why().empty(), "fatal result is not an ACO compatibility verdict");
        }
    });
    run("incompatible_cached_import_is_rebuilt", [&] {
        const auto dir = root / "cache-mismatch"; configure(dir); const auto w = spirv();
        put_record(dir, hash(w.data(), w.size() * 4)); write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
        dispatch(dir / "bundle/shaders/g_probe.spv", w);
        import_error = VK_ERROR_INCOMPATIBLE_SHADER_BINARY_EXT; fail_import_once = true;
        dispatch(dir / "bundle/shaders/g_probe.spv", w);
        expect(captures == 2 && imports == 3, "stale cache must be rebuilt once and imported");
    });
    run("malformed_spirv_reference_is_rejected_before_driver", [&] {
        const auto dir = root / "malformed"; configure(dir);
        auto w = spirv(true); w[5] = 0;
        put_record(dir, 0x123456789abcdef0ull);
        put_record(dir, hash(w.data(), w.size() * 4));
        write_file(dir / "bundle/shaders/g_probe.spv", w.data(), w.size() * 4);
        expect(nr::binary::record_reference(w.data(), w.size() * 4) == 0,
               "invalid instruction must not expose a later record reference");
        bool rejected_by_adapter = false;
        try { dispatch(dir / "bundle/shaders/g_probe.spv", w); }
        catch (const nr::binary::Error&) { rejected_by_adapter = true; }
        expect(rejected_by_adapter && !captures && !imports && shell_seen.empty(),
               "malformed instruction must not select a referenced record or reach the driver");
    });
    run("invalid_push_range_is_rejected_before_driver", [&] {
        for (const auto [host, record] : {std::pair{8u, 12u}, {6u, 4u}, {132u, 8u}}) {
            const auto dir = root / ("push-range-" + std::to_string(host));
            configure(dir); const auto w = spirv();
            put_record(dir, hash(w.data(), w.size() * 4), record);
            write_file(dir / "generic/g_probe.spv", w.data(), w.size() * 4);
            VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
            ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
            ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; ci.stage.pName = "main";
            VkPipeline out{}; std::optional<uint32_t> layout = 999;
            bool rejected = false;
            try {
                nr::binary::create_or_default(device, VK_NULL_HANDLE, ci,
                    (dir / "bundle/shaders/g_probe.spv").string(), w.data(), w.size() * 4,
                    &out, host, &layout);
            } catch (const nr::binary::Error&) { rejected = true; }
            expect(rejected && !out && !layout && !captures && !imports && shell_seen.empty(),
                   "invalid host/record push layout reached the driver or exposed metadata");
        }
    });
    run("selected_legacy_sources_do_not_alias_official_models", [&] {
        const auto dir = root / "paths"; configure(dir);
        nr::binary::Source legacy{(dir / "legacy104/aco/experimental").string(),
                                  {(dir / "legacy104/shaders").string()}, {{"decoder.spv", "original.spv"}}};
        { nr::binary::SourceScope selected(&legacy);
          expect(nr::binary::directory() == legacy.directory, "legacy records were aliased");
          expect(nr::binary::alias_of("decoder.spv") == "original.spv", "legacy templates were not selected");
          std::string another;
          std::thread other([&] { another = nr::binary::directory(); }); other.join();
          expect(another == (dir / "bundle").string(), "legacy source escaped into another build");
          { nr::binary::DriverCompilerScope native; expect(nr::binary::directory().empty(), "native policy lost precedence"); }
        }
        expect(nr::binary::directory() == (dir / "bundle").string(), "official source was not restored");
        std::map<std::string, std::string> cfg{{"NR_I4_WEIGHTS", "model.bin"}};
        { nr::BuildCfgScope scope(&cfg); expect(nr::binary::directory() == (dir / "bundle/int4").string(), "official int4 route changed"); }
    });
    run("whole_build_retry_unwinds_and_pins_native_compiler", [&] {
        const auto dir = root / "whole-retry"; configure(dir);
        const auto first = dir / "bundle/shaders/g_first.spv";
        const auto second = dir / "bundle/shaders/g_missing.spv";
        const auto later = dir / "bundle/shaders/g_later.spv";
        auto a = spirv(), b = a, c = a; b[2] = 2; c[2] = 3;
        for (const auto& [path, words] : {std::pair{first, a}, {second, b}, {later, c}})
            write_file(path, words.data(), words.size() * 4);
        put_record(dir, hash(a.data(), a.size() * 4));
        write_file(dir / "generic/g_first.spv", a.data(), a.size() * 4);
        nr::RuntimeConfig config;
        config.network = 1; config.layers = 0; config.width = 1920; config.height = 1080;
        config.colour_format = VK_FORMAT_R32G32B32A32_SFLOAT; config.accumulation = "fp32";
        config.motion_point = true;
        unsigned attempts = 0, reports = 0, live = 0;
        struct Graph {
            unsigned& live;
            nrvk::Context ctx;
            nrvk::Kernel first, second;
            explicit Graph(unsigned& count) : live(count) { ++live; }
            ~Graph() { first.destroy(); second.destroy(); --live; }
        };
        auto build = [&] {
            ++attempts;
            expect(live == 0, "failed graph survived into retry");
            expect(config.network == 1 && config.layers == 0 && config.width == 1920 &&
                   config.height == 1080 && config.colour_format == VK_FORMAT_R32G32B32A32_SFLOAT &&
                   config.accumulation == "fp32" && config.motion_point,
                   "compiler recovery changed a selected network setting");
            auto graph = std::make_unique<Graph>(live);
            graph->ctx.device = device;
            graph->ctx.aco_record_directory = nr::binary::directory();
            graph->first.create(graph->ctx, first.string(), {handle<VkBuffer>(50)}, 8);
            graph->second.create(graph->ctx, second.string(), {handle<VkBuffer>(50)}, 8);
            return graph;
        };
        auto graph = mzcompiler::BuildWithCompilerFallback(config, true, build, [] { return false; },
            [&](const char* error) { ++reports; expect(live == 0 && error && *error, "retry before unwind/without error"); });
        expect(graph && attempts == 2 && reports == 1 && live == 1 && captures == 1 && imports == 1,
               "missing second ACO record did not rebuild exactly once");
        expect(graph->ctx.aco_record_directory && graph->ctx.aco_record_directory->empty() &&
               nr::binary::directory() == (dir / "bundle").string() && nr::binary::disabled_why().empty(),
               "retry did not retain its private native compiler choice");
        nrvk::Kernel lazy;
        lazy.create(graph->ctx, later.string(), {handle<VkBuffer>(50)}, 8);
        expect(!lazy.shared->record_push_bytes && captures == 1 && imports == 1,
               "lazy native kernel fell back into ACO after constructor returned");
        lazy.destroy(); graph.reset(); expect(live == 0, "successful graph was leaked");
        nrvk::Context independent; independent.device = device;
        bool rejected = false;
        try { nrvk::Kernel k; k.create(independent, later.string(), {handle<VkBuffer>(50)}, 8); }
        catch (const nr::binary::Error&) { rejected = true; }
        expect(rejected, "native retry disabled ACO in another runtime");
    });
    run("compiler_retry_rejects_model_downgrade_and_shared_builds", [&] {
        for (unsigned variant = 0; variant < 12; ++variant) {
            nr::RuntimeConfig config; config.network = 0; config.layers = 0;
            bool active = true, cancelled = false;
            switch (variant) {
                case 0: config.network = -1; break;
                case 1: config.network = 2; break;
                case 2: config.network = 3; break;
                case 3: config.network = 4; break; // original Experimental, ACO only
                case 4: config.network = 5; break; // original INT4 mixed, ACO only
                case 5: config.layers = 1; break;
                case 6: config.deferred = true; break;
                case 7: config.plan_only = true; break;
                case 8: config.share = std::shared_ptr<const nr::RuntimeCore>(
                    reinterpret_cast<const nr::RuntimeCore*>(1), [](const nr::RuntimeCore*) {}); break;
                case 9: config.act_arena = std::shared_ptr<nr::ActArenaRef>(
                    reinterpret_cast<nr::ActArenaRef*>(1), [](nr::ActArenaRef*) {}); break;
                case 10: active = false; break;
                case 11: cancelled = true; break;
            }
            unsigned attempts = 0, reports = 0; bool caught = false;
            try {
                mzcompiler::BuildWithCompilerFallback(config, active,
                    [&]() -> int { ++attempts; throw nr::binary::Error("controlled incompatible record"); },
                    [&] { return cancelled; }, [&](const char*) { ++reports; });
            } catch (const nr::binary::Error&) { caught = true; }
            expect(caught && attempts == 1 && reports == 0, "incompatible selection was silently retried");
        }
    });
    run("compiler_retry_preserves_fatal_errors_and_is_bounded", [&] {
        const auto dir = root / "retry-errors"; configure(dir);
        nr::RuntimeConfig config; config.network = 0; config.layers = 0;
        for (const auto result : {VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_DEVICE_LOST}) {
            unsigned attempts = 0, reports = 0; bool caught = false;
            try {
                mzcompiler::BuildWithCompilerFallback(config, true,
                    [&]() -> int { ++attempts; nr::binary::check(result, "controlled runtime build"); return 0; },
                    [] { return false; }, [&](const char*) { ++reports; });
            } catch (const nr::binary::VkFailure& error) { caught = error.result == result; }
            expect(caught && attempts == 1 && reports == 0, "fatal build retried or changed its VkResult");
        }
        unsigned attempts = 0, reports = 0; bool caught = false;
        try {
            mzcompiler::BuildWithCompilerFallback(config, true,
                [&]() -> int { ++attempts; throw nr::binary::Error("both compilers fail"); },
                [] { return false; }, [&](const char*) { ++reports; });
        } catch (const nr::binary::Error&) { caught = true; }
        expect(caught && attempts == 2 && reports == 1 && !nr::binary::directory().empty(),
               "compiler retry repeated or leaked thread state after failure");
        attempts = reports = 0; caught = false;
        try {
            mzcompiler::BuildWithCompilerFallback(config, true,
                [&]() -> int { ++attempts; throw std::bad_alloc(); },
                [] { return false; }, [&](const char*) { ++reports; });
        } catch (const std::bad_alloc&) { caught = true; }
        expect(caught && attempts == 1 && reports == 0, "host allocation failure triggered compiler retry");
    });
    run("native_compiler_scope_is_thread_local_and_nested", [&] {
        const auto dir = root / "thread-scope"; configure(dir);
        const auto selected = nr::binary::directory();
        { nr::binary::DriverCompilerScope scope;
          expect(nr::binary::directory().empty(), "scope did not select driver compiler");
          { nr::binary::DriverCompilerScope nested(false);
            expect(nr::binary::directory().empty(), "nested scope erased outer selection"); }
          std::string other;
          std::thread reader([&] { other = nr::binary::directory(); }); reader.join();
          expect(other == selected, "native selection leaked to another build thread");
        }
        expect(nr::binary::directory() == selected, "scope did not restore previous compiler");
    });
    // Keep the shader path identical across record directories to exercise in-process pipeline reuse.
    const auto words = spirv();
    auto kernel = [&](const char* bundle, const char* shader, unsigned host, unsigned record,
                      bool rdna3, bool aco, bool shell) {
        const auto dir = root / bundle;
        configure(dir);
        const auto path = root / "shared-shaders" / shader;
        write_file(path, words.data(), words.size() * 4);
        if (aco) {
            put_record(dir, hash(words.data(), words.size() * 4), record);
            if (shell) write_file(dir / "generic" / shader, words.data(), words.size() * 4);
        } else {
            nr::binary::configure("", {}, "", {});
        }
        host_push_bytes = host;
        nrvk::Context ctx{};
        ctx.device = device; ctx.rdna3 = rdna3;
        nrvk::Kernel k;
        if (std::string(shader).starts_with("g_vitattn")) {
            k=create_vit_graph_kernel(ctx,path.parent_path().string(),host==48,std::string(shader)=="g_vitattn.spv");
            expect(k.spirv==path.string(),"production graph selected the wrong ViT shader");
            return k;
        }
        k.create(ctx, path.string(), {handle<VkBuffer>(50)}, host, {}, nr::ArenaPushOffset::Gemm);
        return k;
    };
    auto verify_push = [](const nrvk::Kernel& k, unsigned host, unsigned gap) {
        Bytes input(host);
        for (unsigned i = 0; i < host; ++i) input[i] = static_cast<uint8_t>(i + 1);
        Bytes expected = input;
        if (gap) {
            expected.erase(expected.begin() + gap, expected.begin() + gap + 8);
            expected.resize(host, 0);
        }
        pushed.clear();
        k.push_constants(handle<VkCommandBuffer>(55), host, input.data());
        expect(pushed == expected, "vkCmdPushConstants received wrong layout or tail");
    };
    run("full_fp8_record_overrides_rdna3_default", [&] {
        auto k = kernel("full", "g_gemm.spv", 92, 92, true, true, true);
        verify_push(k, 92, 0);
    });
    run("compact_record_moves_gemm_remap", [&] {
        auto k = kernel("compact", "g_gemm.spv", 92, 84, false, true, false);
        verify_push(k, 92, 80);
    });
    run("vit_tchain_trailing_fields_follow_record", [&] {
        auto k = kernel("vit", "g_vitattn.spv", 48, 40, false, true, true);
        verify_push(k, 48, 20);
    });
    run("alternate_vit_path_compact_tchain_abi", [&] {
        auto k = kernel("vit-alt-compact", "g_vitattnnobda.spv", 32, 24, false, true, false);
        verify_push(k, 32, 20);
    });
    run("alternate_vit_path_full_tchain_abi", [&] {
        auto k = kernel("vit-alt-full", "g_vitattnnobda.spv", 32, 32, true, true, false);
        verify_push(k, 32, 0);
    });
    run("alternative_native_rdna3_vit_keeps_driver_layout", [&] {
        auto k = kernel("native-vit-alt", "g_vitattnnobda.spv", 32, 0, true, false, false);
        verify_push(k, 32, 0);
    });
    run("native_rdna3_and_shell_only_keep_native_layout", [&] {
        auto k = kernel("native", "g_gemm.spv", 92, 0, true, false, false);
        verify_push(k, 92, 80);
        setenv("NR_ACO_NATIVE_KERNELS", "*", 1);
        auto shell = kernel("shell", "g_gemm.spv", 92, 92, true, true, true);
        unsetenv("NR_ACO_NATIVE_KERNELS");
        expect(!imports && !captures, "native shell was imported");
        verify_push(shell, 92, 80);
    });
    run("shared_pipeline_is_scoped_to_aco_record_directory", [&] {
        auto full = kernel("cache-full", "g_gemm.spv", 92, 92, false, true, true);
        auto compact = kernel("cache-compact", "g_gemm.spv", 92, 84, false, true, true);
        auto again = kernel("cache-compact", "g_gemm.spv", 92, 84, false, true, true);
        expect(full.shared != compact.shared && again.shared == compact.shared, "incorrect shared pipeline identity");
        verify_push(full, 92, 0);
        verify_push(again, 92, 80);
    });
    run("live_diagnostic_selection_isolated_from_import_cache", [&] {
        auto imported = kernel("diagnostic-toggle", "g_gemm.spv", 92, 92, true, true, true);
        setenv("NR_ACO_NATIVE_KERNELS", "g_gemm*", 1);
        auto diagnostic = kernel("diagnostic-toggle", "g_gemm.spv", 92, 92, true, true, true);
        auto diagnostic_again = kernel("diagnostic-toggle", "g_gemm.spv", 92, 92, true, true, true);
        unsetenv("NR_ACO_NATIVE_KERNELS");
        auto imported_again = kernel("diagnostic-toggle", "g_gemm.spv", 92, 92, true, true, true);
        expect(imported.shared != diagnostic.shared && imported_again.shared == imported.shared &&
               diagnostic_again.shared == diagnostic.shared, "diagnostic and imported pipeline selection collided");
        expect(imported.shared->record_push_bytes == 92 && !diagnostic.shared->record_push_bytes,
               "diagnostic and imported pipeline metadata collided");
        verify_push(imported_again, 92, 0);
        verify_push(diagnostic_again, 92, 80);
    });
    run("live_device_cache_identity_and_retirement", [&] {
        const auto dir=root/"live-devices"; configure(dir);const auto w=spirv();
        put_record(dir,hash(w.data(),w.size()*4));write_file(dir/"generic/g_probe.spv",w.data(),w.size()*4);
        const auto path=dir/"bundle/shaders/g_probe.spv";
        const auto a=handle<VkDevice>(1), b=handle<VkDevice>(78);
        auto prepare=[](uintptr_t physical){
            nr::binary::Features features;
            VkDeviceCreateInfo ci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
            std::vector<const char*> ext;
            features.prepare(handle<VkPhysicalDevice>(physical),ci,ext);
            expect(features.active,"fixture did not enable device");
            return features.driver_identity;
        };
        const uint64_t id_a=prepare(1);
        nr::binary::mark(a,id_a);dispatch(path,w,a);
        const Bytes blob_a=imported_blob;
        const uint64_t id_b=prepare(78);
        nr::binary::mark(b,id_b);dispatch(path,w,b);
        const Bytes blob_b=imported_blob;
        expect(id_a!=id_b && blob_a!=blob_b && captures==2,"adapters did not capture distinct containers");
        dispatch(path,w,a);
        expect(imported_blob==blob_a && captures==2,"first device looked up another adapter's disk binary");
        dispatch(path,w,b);
        expect(imported_blob==blob_b && captures==2,"second device lost its warm disk binary");
        import_error=VK_ERROR_INCOMPATIBLE_SHADER_BINARY_EXT;fail_import_once=true;
        dispatch(path,w,a);
        expect(imported_blob==blob_a && captures==3,"driver rejection did not recapture for the right device");
        dispatch(path,w,b);
        expect(imported_blob==blob_b && captures==3,"rebuilding the first adapter invalidated the second");
        nr::binary::forget(a);
        expect(!nr::binary::enabled(a) && nr::binary::identity(b)==id_b,"retirement crossed logical devices");
        // Both prepares finish before either registration; the retired handles now represent opposite adapters.
        nr::binary::forget(b);
        std::barrier prepared(2);
        auto register_device=[&](uintptr_t physical,VkDevice logical) {
            const auto id=prepare(physical);
            prepared.arrive_and_wait();
            nr::binary::mark(logical,id);
        };
        std::thread first(register_device,78,a),second(register_device,1,b);
        first.join();second.join();
        expect(nr::binary::identity(b)==id_a && nr::binary::identity(a)==id_b,"device creation lost its own feature identity");
        nr::binary::forget(b);nr::binary::forget(a);
    });
    std::cout << "RESULT " << passed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
