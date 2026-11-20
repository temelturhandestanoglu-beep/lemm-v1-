// Full production ACO file selection/import/cache flow, with the Vulkan driver boundary substituted.
#include "mochizuki_pal20_fixtures.hpp"
#include "third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp"
#include "mochizuki_kindof_actual.hpp"
#include <filesystem>

using namespace pal_fixture;
namespace fs = std::filesystem;
namespace {
template<class T> T handle(uintptr_t x) { return reinterpret_cast<T>(x); }
VkDevice device = handle<VkDevice>(1);
Bytes shell_seen, imported_blob;
unsigned captures = 0, imports = 0;
VkResult import_error = VK_SUCCESS;
bool fail_import_once = false;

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
VKAPI_ATTR VkResult VKAPI_CALL binary_data(VkDevice, const VkPipelineBinaryDataInfoKHR*,
                                          VkPipelineBinaryKeyKHR* key, size_t* size, void* data) {
    const auto bytes = fixture_elf(0x4e, 1);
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
    { std::lock_guard<std::mutex> l(m.m); m.disabled = false; m.why.clear(); m.identity = 0x1234; }
    nr::binary::configure((root / "bundle").string(), {(root / "generic").string()}, (root / "cache").string(), {});
    nr::binary::mark(device); import_error = VK_SUCCESS; fail_import_once = false;
    shell_seen.clear(); imported_blob.clear(); captures = imports = 0;
}
void put_record(const fs::path& root, uint64_t h) {
    auto b = record_bytes(); write<uint64_t>(b, 8, h);
    write_file(root / "bundle/records" / nr::binary::keyname(h), b);
}
void dispatch(const fs::path& path, const std::vector<uint32_t>& w) {
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
    ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; ci.stage.pName = "main";
    VkPipeline out{};
    const VkResult result = nr::binary::create_or_default(device, VK_NULL_HANDLE, ci, path.string(), w.data(),
                                                         w.size() * 4, &out, 8);
    expect(result == VK_SUCCESS && out, "production ACO import did not return a pipeline");
}
}

extern "C" {
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice, const char* name) {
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
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties2(VkPhysicalDevice, VkPhysicalDeviceProperties2* props) {
    props->properties.vendorID = 0x1002; props->properties.deviceID = 0x7550;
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

int main(int argc, char** argv) {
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
    run("local_experimental_and_optimized_paths_survive", [&] {
        const auto dir = root / "paths"; configure(dir);
        std::map<std::string, std::string> cfg{{"NR_EXPERIMENTAL", "1"}};
        { nr::BuildCfgScope scope(&cfg); expect(nr::binary::directory() == (dir / "bundle/experimental").string(), "experimental route changed"); }
        cfg = {{"NR_OPTIMIZED", "1"}};
        { nr::BuildCfgScope scope(&cfg); expect(nr::binary::directory() == (dir / "bundle/optimized").string(), "optimized route changed"); }
        cfg = {{"NR_I4_WEIGHTS", "model.bin"}};
        { nr::BuildCfgScope scope(&cfg); expect(nr::binary::directory() == (dir / "bundle/int4").string(), "int4 route changed"); }
    });
    std::cout << "RESULT " << passed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
