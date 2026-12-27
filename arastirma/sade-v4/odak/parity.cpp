// One vec4 each for x, p, q and the result. Run only on the software Vulkan device.
#include <vulkan/vulkan.hpp>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

int main(int argc, char **argv) try {
    if (argc != 4) throw std::runtime_error("parity shader.spv input.bin output.bin");
    std::ifstream spv(argv[1], std::ios::binary | std::ios::ate);
    std::ifstream input(argv[2], std::ios::binary | std::ios::ate);
    const std::streamsize size = input.tellg(), bytes = spv.tellg();
    if (size <= 0 || size % 64 || bytes <= 0 || bytes % 4) throw std::runtime_error("Input size");
    std::vector<uint32_t> code(bytes / 4);
    if (!spv.seekg(0).read(reinterpret_cast<char *>(code.data()), bytes)) throw std::runtime_error("SPIR-V");

    vk::ApplicationInfo app("parity", 0, nullptr, 0, VK_API_VERSION_1_3);
    auto instance = vk::createInstanceUnique({{}, &app});
    auto devices = instance->enumeratePhysicalDevices();
    auto cpu = std::find_if(devices.begin(), devices.end(), [](auto d) {
        return d.getProperties().deviceType == vk::PhysicalDeviceType::eCpu;
    });
    if (cpu == devices.end()) throw std::runtime_error("No Vulkan CPU driver");
    auto props = cpu->getProperties();
    const auto groups = (size / 64 + 63) / 64;
    if (size > props.limits.maxStorageBufferRange || groups > props.limits.maxComputeWorkGroupCount[0])
        throw std::runtime_error("Device limit");
    auto queues = cpu->getQueueFamilyProperties();
    uint32_t family = 0;
    while (!(queues.at(family).queueFlags & vk::QueueFlagBits::eCompute)) ++family;
    float priority = 1;
    vk::DeviceQueueCreateInfo queueInfo({}, family, 1, &priority);
    vk::PhysicalDeviceVulkan13Features features;
    features.maintenance4 = true; // LocalSizeId for SPIR-V 1.6.
    vk::DeviceCreateInfo deviceInfo({}, queueInfo);
    deviceInfo.pNext = &features;
    auto device = cpu->createDeviceUnique(deviceInfo);
    auto queue = device->getQueue(family, 0);

    vk::UniqueDeviceMemory memory;
    auto buffer = device->createBufferUnique({{}, vk::DeviceSize(size), vk::BufferUsageFlagBits::eStorageBuffer});
    auto req = device->getBufferMemoryRequirements(*buffer);
    auto mem = cpu->getMemoryProperties();
    auto flags = vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent;
    uint32_t index = 0;
    while (index < mem.memoryTypeCount &&
           (!(req.memoryTypeBits & (1u << index)) || (mem.memoryTypes[index].propertyFlags & flags) != flags))
        ++index;
    if (index == mem.memoryTypeCount) throw std::runtime_error("No coherent memory");
    memory = device->allocateMemoryUnique({req.size, index});
    device->bindBufferMemory(*buffer, *memory, 0);
    auto data = static_cast<char *>(device->mapMemory(*memory, 0, size));
    if (!input.seekg(0).read(data, size)) throw std::runtime_error("Input read");

    constexpr auto storage = vk::DescriptorType::eStorageBuffer;
    vk::DescriptorSetLayoutBinding binding(0, storage, 1, vk::ShaderStageFlagBits::eCompute);
    auto setLayout = device->createDescriptorSetLayoutUnique({{}, binding});
    auto layout = device->createPipelineLayoutUnique({{}, *setLayout});
    vk::DescriptorPoolSize poolSize(storage, 1);
    auto pool = device->createDescriptorPoolUnique({{}, 1, poolSize});
    auto set = device->allocateDescriptorSets({*pool, *setLayout}).at(0);
    vk::DescriptorBufferInfo info(*buffer, 0, size);
    device->updateDescriptorSets(vk::WriteDescriptorSet(set, 0, 0, 1, storage, nullptr, &info), {});
    auto shader = device->createShaderModuleUnique({{}, size_t(bytes), code.data()});
    vk::PipelineShaderStageCreateInfo stage({}, vk::ShaderStageFlagBits::eCompute, *shader, "main");
    auto pipeline = device->createComputePipelineUnique({}, {{}, stage, *layout}).value;
    auto commands = device->createCommandPoolUnique({{}, family});
    auto cb = device->allocateCommandBuffers({*commands, vk::CommandBufferLevel::ePrimary, 1}).at(0);
    cb.begin({vk::CommandBufferUsageFlagBits::eOneTimeSubmit});
    cb.bindPipeline(vk::PipelineBindPoint::eCompute, *pipeline);
    cb.bindDescriptorSets(vk::PipelineBindPoint::eCompute, *layout, 0, set, {});
    cb.dispatch(uint32_t(groups), 1, 1);
    vk::MemoryBarrier barrier(vk::AccessFlagBits::eShaderWrite, vk::AccessFlagBits::eHostRead);
    cb.pipelineBarrier(vk::PipelineStageFlagBits::eComputeShader, vk::PipelineStageFlagBits::eHost, {}, barrier, {}, {});
    cb.end();
    queue.submit(vk::SubmitInfo({}, {}, cb));
    queue.waitIdle();
    std::ofstream output(argv[3], std::ios::binary);
    if (!output.write(data, size).flush()) throw std::runtime_error("Output write");
    device->unmapMemory(*memory);
    std::cout << props.deviceName.data() << '\n';
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
