// Dispatch the production Trust entry point with its R8 rejection mask and u1 byte-address counter.
#include "f5_vulkan_dispatch.h"

int main(int argc, char** argv) {
    need(argc == 6 || argc == 7, "expected shader.spv width height scene.in mask.r8 [counters.bin]");
    unsigned width = std::stoul(argv[2]), height = std::stoul(argv[3]);
    Run run;
    for (int i = 0; i < 2; ++i) run.image(width, height, VK_FORMAT_R16G16B16A16_SFLOAT, 8);
    for (int i = 0; i < 4; ++i) run.image(width, height, VK_FORMAT_R32_SFLOAT, 4);
    run.image(width, height, VK_FORMAT_R8_UNORM, 1); // t6 previous mask
    run.image(1, 1, VK_FORMAT_R32_UINT, 4);          // t7 current cut
    run.image(width, height, VK_FORMAT_R8_UNORM, 1); // u0 output
    run.buffers.push_back(run.buffer(80, VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
    run.buffers.push_back(run.buffer(argc == 7 ? 8 : 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT));

    std::ifstream input(argv[4], std::ios::binary);
    auto read = [&](const Buf& buffer) {
        need(bool(input.read(static_cast<char*>(buffer.data), buffer.bytes)), "truncated Trust input");
    };
    read(run.buffers[0]);
    for (unsigned i = 0; i < 8; ++i) read(run.images[i].transfer);
    need(input.peek() == EOF, "unexpected data after t7");

    run.setup(argv[1], "Trust", &run.buffers[1]);
    run.execute((width + 7) / 8, (height + 7) / 8);
    std::ofstream output(argv[5], std::ios::binary);
    need(bool(output.write(static_cast<const char*>(run.images[8].transfer.data), size_t(width)*height)),
         "failed to save R8 mask");
    if (argc == 7) {
        std::ofstream counters(argv[6], std::ios::binary);
        const auto& buffer = run.buffers[1];
        need(bool(counters.write(static_cast<const char*>(buffer.data), buffer.bytes)), "failed to save counters");
    }
}
