// Exercise production Kernel::create -> ACO selection -> PAL splice/import using
// the release's actual SPIR-V and records. Only the Vulkan driver is substituted;
// this does not execute a Windows driver, GPU commands or image reconstruction.
#include "mochizuki_pal20_fixtures.hpp"
#include "third_party/mochizuki/windows/src/core/nrvk.hpp"
#include <filesystem>

using namespace pal_fixture;
namespace fs = std::filesystem;
namespace {
template<class T> T handle(uintptr_t value) { return reinterpret_cast<T>(value); }
const auto device = handle<VkDevice>(1);
const auto original_layout = handle<VkPipelineLayout>(41);
std::vector<VkDescriptorSetLayoutBinding> layout_bindings;
std::map<VkShaderModule, Bytes> shader_modules;
std::map<uint32_t, VkDescriptorType> descriptor_writes;
Bytes captured_shader, imported_blob;
unsigned captures = 0, imports = 0, capture_layout_checks = 0, import_layout_checks = 0;
unsigned pipeline_layout_creations = 0;
uintptr_t next_module = 100;
uint32_t push_bytes_seen = 0;

bool cooperative_matrix(const Bytes& bytes) {
    expect(bytes.size() >= 20 && bytes.size() % 4 == 0, "invalid SPIR-V size");
    for (size_t p = 20; p < bytes.size();) {
        const auto instruction = read<uint32_t>(bytes, p);
        const auto words = instruction >> 16, opcode = instruction & 65535;
        expect(words && size_t(words) * 4 <= bytes.size() - p, "invalid SPIR-V instruction");
        if (opcode == 17 && words == 2 && read<uint32_t>(bytes, p + 4) == 6022) return true;
        p += size_t(words) * 4;
    }
    return false;
}

VKAPI_ATTR VkResult VKAPI_CALL pipeline_key(VkDevice, const VkPipelineCreateInfoKHR* ci,
                                           VkPipelineBinaryKeyKHR* key) {
    expect(!ci, "expected a logical-device global key query");
    key->keySize = 4;
    std::memset(key->key, 0x21, 4);
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL make_binaries(VkDevice, const VkPipelineBinaryCreateInfoKHR* ci,
                                            const VkAllocationCallbacks*, VkPipelineBinaryHandlesInfoKHR* out) {
    if (ci->pKeysAndDataInfo) {
        ++imports;
        const auto& data = ci->pKeysAndDataInfo->pPipelineBinaryData[0];
        const auto* bytes = static_cast<const uint8_t*>(data.pData);
        imported_blob.assign(bytes, bytes + data.dataSize);
    }
    out->pipelineBinaryCount = 1;
    if (out->pPipelineBinaries) out->pPipelineBinaries[0] = handle<VkPipelineBinaryKHR>(10);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL destroy_binary(VkDevice, VkPipelineBinaryKHR, const VkAllocationCallbacks*) {}
VKAPI_ATTR VkResult VKAPI_CALL binary_data(VkDevice, const VkPipelineBinaryDataInfoKHR*,
                                          VkPipelineBinaryKeyKHR* key, size_t* size, void* data) {
    // Full original push range plus set-0 base. This controlled carrier uses a
    // 64x1x1 dispatch, so the real record must replace it with 32x1x1.
    const auto bytes = fixture_elf(0x4e, 3, false, 32);
    key->keySize = 8;
    std::memset(key->key, 0x51, 8);
    if (data) {
        expect(*size >= bytes.size(), "undersized capture buffer");
        std::memcpy(data, bytes.data(), bytes.size());
    }
    *size = bytes.size();
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL release_data(VkDevice, const VkReleaseCapturedPipelineDataInfoKHR*,
                                           const VkAllocationCallbacks*) { return VK_SUCCESS; }

std::map<std::string, std::string> aliases(const fs::path& path) {
    std::ifstream stream(path);
    expect(bool(stream), "missing release alias table");
    std::map<std::string, std::string> result;
    for (std::string name, carrier; stream >> name >> carrier;) result[name] = carrier;
    return result;
}

void verify_import(const Record& record) {
    expect(!imported_blob.empty(), "no imported PAL binary");
    Elf elf(imported_blob);
    const auto& code = elf.data[elf.find(".text")];
    expect(code.size() >= record.code.size() &&
           std::equal(record.code.begin(), record.code.end(), code.end() - record.code.size()),
           "import changed the selected accelerated code");
    const auto meta = metadata(elf);
    const auto& pipeline = meta.at("amdpal.pipelines").items[0];
    const auto& cs = pipeline.at(".hardware_stages").at(".cs");
    const auto& dims = cs.at(".threadgroup_dimensions");
    expect(dims.items.size() == 3 && dims.items[0].number() == 32 &&
           dims.items[1].number() == 1 && dims.items[2].number() == 1,
           "carrier replaced the selected accelerated dispatch dimensions");
    expect(cs.at(".vgpr_count").number() == ((record.rsrc1 & 63) + 1) * 8,
           "accelerated VGPR requirement lost");
    expect(pipeline.at(".internal_pipeline_hash").items[1].number() == record.spv_hash,
           "import identifies the carrier instead of the selected network shader");
    // Compare with the actual production splice, including set-0/user-SGPR
    // remapping, rather than assuming per-binding mappings from shader names.
    expect(imported_blob == splice(fixture_elf(0x4e, 3, false, 32), record, 128, {32, 1, 1}),
           "Kernel import did not retain the original set-0/push ABI");
}

void exercise(const fs::path& assets, const fs::path& records_root, const fs::path& cache,
              bool hp, bool local_source) {
    const std::string name = hp ? "temporal_post_fp32hp_grade_accel.spv" :
                                  "temporal_post_fp32h16_grade_accel.spv";
    const auto shader_path = records_root / "shaders/temporal" / name;
    const auto source = load(shader_path.string());
    expect(cooperative_matrix(source), "release input did not contain cooperative matrix capability");
    const auto record = Record::parse(load((records_root / "records" /
        nr::binary::keyname(hash(source.data(), source.size()))).string()));
    expect(record.push_bytes == 128, "release record push ABI changed");
    expect(!fs::exists(cache), "test requires a fresh cache directory");
    fs::create_directories(cache);
    const auto mapping = aliases(records_root / "shell-aliases.txt");
    const std::string expected_name = "temporal_post_fp32_grade_accel.spv";
    expect(mapping.at(name) == expected_name, "the package alias does not name the pinned native carrier");
    auto global_mapping = mapping;
    if (local_source) global_mapping[name] = "temporal_post_fp32_grade.spv";
    std::vector<std::string> shells{(assets / "aco/shell").string(), (assets / "shaders").string(),
                                    (assets / "shaders/temporal").string()};
    auto& mode = nr::binary::mode();
    { std::lock_guard<std::mutex> lock(mode.m); mode.disabled = false; mode.why.clear(); }
    nr::binary::configure(records_root.string(), shells, cache.string(), global_mapping);
    nr::binary::mark(device, 0x1234);
    nrvk::Context context;
    context.device = device;
    context.pipeline_robustness = true;
    if (local_source) context.aco_source = nr::binary::Source{records_root.string(), shells, mapping};
    layout_bindings.clear(); shader_modules.clear(); descriptor_writes.clear();
    captured_shader.clear(); imported_blob.clear();
    captures = imports = capture_layout_checks = import_layout_checks = 0;
    pipeline_layout_creations = 0;
    push_bytes_seen = 0;
    std::vector<VkBuffer> buffers;
    for (uintptr_t i = 0; i < 6; ++i) buffers.push_back(handle<VkBuffer>(200 + i));
    std::vector<nrvk::Context::Image> images(hp ? 6 : 5);
    std::vector<nrvk::Context::Image*> image_ptrs;
    for (size_t i = 0; i < images.size(); ++i) {
        images[i].view = handle<VkImageView>(300 + i);
        images[i].layout = VK_IMAGE_LAYOUT_GENERAL;
        if (i >= 2 && i <= 4) images[i].sampler = handle<VkSampler>(400 + i);
        image_ptrs.push_back(&images[i]);
    }
    nrvk::Kernel kernel;
    kernel.create(context, shader_path.string(), buffers, 128, image_ptrs);
    expect(kernel.layout == original_layout && push_bytes_seen == 128,
           "Kernel did not keep its original pipeline layout and push range");
    expect(layout_bindings.size() == (hp ? 12u : 11u), "original descriptor count changed");
    for (uint32_t i = 0; i < layout_bindings.size(); ++i) {
        const auto expected = i < 6 ? VK_DESCRIPTOR_TYPE_STORAGE_BUFFER :
            i >= 8 && i <= 10 ? VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER : VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
        expect(layout_bindings[i].binding == i && layout_bindings[i].descriptorType == expected &&
               layout_bindings[i].descriptorCount == 1, "original descriptor binding ABI changed");
        expect(descriptor_writes.at(i) == expected, "bound descriptor does not match original layout");
    }
    expect(captures == 1 && imports == 1 && capture_layout_checks == 1 && import_layout_checks == 1 &&
           pipeline_layout_creations == 1,
           "cold call did not capture/import using the same original ci.layout");
    verify_import(record);
    const auto expected_carrier = load((assets / "shaders/temporal" / expected_name).string());
    // Both Windows and Linux shaders may declare CooperativeMatrixKHR. The
    // relevant distinction is the exact native carrier's compiled source,
    // not presence of that capability alone.
    const bool carrier_is_native = captured_shader == expected_carrier;
    std::cout << "OBSERVE " << records_root.lexically_relative(assets).generic_string() << '/' << name
              << " source_local=" << local_source << " expected_native_carrier=" << carrier_is_native
              << " captured_original_linux=" << (captured_shader == source)
              << " bindings=" << layout_bindings.size() << " original_layout=1 push=128 code_preserved=1\n";
    // Destroy the shared object, so the second call must use the disk import
    // path rather than returning the same in-memory Kernel pipeline.
    kernel.destroy();
    nrvk::Kernel warm;
    warm.create(context, shader_path.string(), buffers, 128, image_ptrs);
    expect(captures == 1 && imports == 2 && capture_layout_checks == 1 && import_layout_checks == 2 &&
           pipeline_layout_creations == 2,
           "warm cache did not retain original layout without another driver capture");
    verify_import(record);
    warm.destroy();
    expect(nr::binary::selected_source == nullptr, "context leaked its scoped alias selection");
    if (local_source) {
        std::lock_guard<std::mutex> lock(mode.m);
        expect(mode.aliases == global_mapping, "local carrier override changed process aliases");
    }
    expect(carrier_is_native, "cold ACO build did not use the pinned accelerated native carrier");
}
} // namespace

extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorSetLayout(VkDevice, const VkDescriptorSetLayoutCreateInfo* ci,
    const VkAllocationCallbacks*, VkDescriptorSetLayout* out) {
    layout_bindings.assign(ci->pBindings, ci->pBindings + ci->bindingCount);
    *out = handle<VkDescriptorSetLayout>(40); return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreatePipelineLayout(VkDevice, const VkPipelineLayoutCreateInfo* ci,
    const VkAllocationCallbacks*, VkPipelineLayout* out) {
    ++pipeline_layout_creations;
    expect(ci->setLayoutCount == 1 && ci->pSetLayouts[0] == handle<VkDescriptorSetLayout>(40),
           "pipeline layout lost its original descriptor set layout");
    expect(ci->pushConstantRangeCount == 1 && ci->pPushConstantRanges[0].offset == 0 &&
           ci->pPushConstantRanges[0].stageFlags == VK_SHADER_STAGE_COMPUTE_BIT,
           "pipeline layout lost its compute push range");
    push_bytes_seen = ci->pPushConstantRanges[0].size;
    *out = original_layout; return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorPool(VkDevice, const VkDescriptorPoolCreateInfo*,
    const VkAllocationCallbacks*, VkDescriptorPool* out) { *out = handle<VkDescriptorPool>(42); return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateDescriptorSets(VkDevice, const VkDescriptorSetAllocateInfo*,
    VkDescriptorSet* out) { *out = handle<VkDescriptorSet>(43); return VK_SUCCESS; }
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorSetLayout(VkDevice, VkDescriptorSetLayout, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipelineLayout(VkDevice, VkPipelineLayout, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorPool(VkDevice, VkDescriptorPool, const VkAllocationCallbacks*) {}
VKAPI_ATTR void VKAPI_CALL vkUpdateDescriptorSets(VkDevice, uint32_t count, const VkWriteDescriptorSet* writes,
    uint32_t, const VkCopyDescriptorSet*) {
    for (uint32_t i = 0; i < count; ++i) descriptor_writes[writes[i].dstBinding] = writes[i].descriptorType;
}
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice, const char* name) {
    if (!std::strcmp(name, "vkGetPipelineKeyKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&pipeline_key);
    if (!std::strcmp(name, "vkCreatePipelineBinariesKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&make_binaries);
    if (!std::strcmp(name, "vkDestroyPipelineBinaryKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&destroy_binary);
    if (!std::strcmp(name, "vkGetPipelineBinaryDataKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&binary_data);
    if (!std::strcmp(name, "vkReleaseCapturedPipelineDataKHR")) return reinterpret_cast<PFN_vkVoidFunction>(&release_data);
    return nullptr;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateShaderModule(VkDevice, const VkShaderModuleCreateInfo* ci,
    const VkAllocationCallbacks*, VkShaderModule* out) {
    *out = handle<VkShaderModule>(next_module++);
    const auto* data = reinterpret_cast<const uint8_t*>(ci->pCode);
    shader_modules[*out] = Bytes(data, data + ci->codeSize); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyShaderModule(VkDevice, VkShaderModule, const VkAllocationCallbacks*) {}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateComputePipelines(VkDevice, VkPipelineCache, uint32_t count,
    const VkComputePipelineCreateInfo* ci, const VkAllocationCallbacks*, VkPipeline* out) {
    expect(count == 1 && ci->layout == original_layout, "capture/import replaced original ci.layout");
    const auto* subgroup = static_cast<const VkPipelineShaderStageRequiredSubgroupSizeCreateInfo*>(ci->stage.pNext);
    expect(subgroup && subgroup->sType == VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO &&
           subgroup->requiredSubgroupSize == 32, "capture/import replaced the original subgroup-size request");
    bool capture = false, imported = false, robustness = false;
    for (const auto* p = static_cast<const VkBaseInStructure*>(ci->pNext); p; p = p->pNext) {
        if (p->sType == VK_STRUCTURE_TYPE_PIPELINE_CREATE_FLAGS_2_CREATE_INFO_KHR) capture = true;
        if (p->sType == VK_STRUCTURE_TYPE_PIPELINE_BINARY_INFO_KHR) imported = true;
        if (p->sType == VK_STRUCTURE_TYPE_PIPELINE_ROBUSTNESS_CREATE_INFO_EXT) robustness = true;
    }
    expect(robustness, "capture/import dropped original pipeline extension chain");
    if (capture) {
        ++captures; ++capture_layout_checks;
        captured_shader = shader_modules.at(ci->stage.module);
    } else if (imported) {
        ++import_layout_checks;
        expect(!ci->stage.module, "import did not use binary-only stage");
    } else throw std::runtime_error("unexpected direct driver compile");
    *out = handle<VkPipeline>(30); return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipeline(VkDevice, VkPipeline, const VkAllocationCallbacks*) {}
}

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    const fs::path assets = argv[1], output = argv[2];
    unsigned passed = 0, failed = 0;
    for (const bool int4 : {false, true}) {
        const auto records_root = assets / (int4 ? "aco/int4" : "aco");
        for (const bool hp : {false, true}) {
            for (const bool local_source : {false, true}) {
                const std::string name = std::string(int4 ? "int4" : "normal") +
                    (hp ? "_hp" : "_h16") + (local_source ? "_scoped" : "_default") + "_cold_and_warm";
                try {
                    exercise(assets, records_root, output / name, hp, local_source);
                    ++passed; std::cout << "PASS " << name << '\n';
                } catch (const std::exception& error) {
                    ++failed; std::cout << "FAIL " << name << ": " << error.what() << '\n';
                }
            }
        }
    }
    std::cout << "RESULT " << passed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
