// Runs each production entry on real typed images; readbacks between stages
// permit independent validation of both the quarter grid and the final image.
#include "f5_vulkan_dispatch.h"
#include <filesystem>

int main(int argc, char** argv)
{
    if (argc != 6) return 2;
    const std::filesystem::path dir = argv[1];
    const unsigned w = std::stoul(argv[2]), h = std::stoul(argv[3]);
    const unsigned qw = (w+3)/4, qh = (h+3)/4;
    const float gain = std::stof(argv[4]);
    const std::string stage = argv[5];
    const bool box = stage == "Coefficients" || stage == "Mean";
    const bool prep = stage == "Prep";
    Run run;
    auto image = [&](unsigned width, unsigned height, VkFormat fmt, unsigned bytes, const char* input = nullptr) {
        run.image(width,height,fmt,bytes);
        if (input) {
            const auto& b = run.images.back().transfer;
            std::ifstream in(dir/input,std::ios::binary);
            need(bool(in.read(static_cast<char*>(b.data),b.bytes)), "input image is incomplete");
        }
    };
    auto half = VK_FORMAT_R16G16B16A16_SFLOAT, full = VK_FORMAT_R32G32B32A32_SFLOAT;
    if (box) image(qw,qh,full,16,stage=="Mean" ? "coeff" : "moments");
    else image(w,h,half,8,"source");
    image(w,h,half,8,"model");
    image(w,h,VK_FORMAT_R16G16_SFLOAT,4,stage=="Apply" ? "fine" : nullptr);
    image(qw,qh,full,16,stage=="Apply" ? "mean" : nullptr);
    while(run.images.size()<8) image(1,1,full,16);
    if (box || prep) image(qw,qh,full,16);
    else image(w,h,half,8);
    image(w,h,VK_FORMAT_R16G16_SFLOAT,4);
    struct {unsigned w,h,qw,qh; float gain;} constants{w,h,qw,qh,gain};
    run.buffers.push_back(run.buffer(32,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
    std::memcpy(run.buffers[0].data,&constants,sizeof(constants));
    run.setup((dir/(stage+".spv")).string(),stage.c_str());
    run.execute(((box?qw:w)+15)/16,((box?qh:h)+15)/16);
    auto save = [&](int idx, const char* file) {
        const auto& b = run.images[idx].transfer;
        std::ofstream out(dir/file,std::ios::binary);
        out.write(static_cast<const char*>(b.data),b.bytes);
        need(bool(out),"readback write");
    };
    save(8,prep?"moments":stage=="Coefficients"?"coeff":box?"mean":"output");
    if (prep) save(9,"fine");
}
