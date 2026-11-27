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
    const auto bytes = fixture_elf(dev==handle<VkDevice>(78) ? 0x48 : 0x4e, 1, false, host_push_bytes / 4);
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
    shell_seen.clear(); imported_blob.clear(); captures = imports = 0; host_push_bytes = 8;
}
void put_record(const fs::path& root, uint64_t h, unsigned push_bytes = 8) {
    auto b = record_bytes(); write<uint64_t>(b, 8, h); write<uint32_t>(b, 48, push_bytes);
    write_file(root / "bundle/records" / nr::binary::keyname(h), b);
}
void dispatch(const fs::path& path, const std::vector<uint32_t>& w, VkDevice logical=device) {
    VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    ci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};
    ci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; ci.stage.pName = "main";
    VkPipeline out{};
    const VkResult result = nr::binary::create_or_default(logical, VK_NULL_HANDLE, ci, path.string(), w.data(),
                                                         w.size() * 4, &out, 8);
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
