#include "../third_party/mochizuki/windows/src/core/nr_frame_reuse.hpp"
#include "../third_party/mochizuki/windows/src/core/nrvk.hpp"
#include <cassert>

int main()
{
    using nr::frame_reuse::Stage;
    assert(Stage::supports(VK_FORMAT_R8G8B8A8_UNORM));
    assert(!Stage::supports(VK_FORMAT_D32_SFLOAT));
    assert(!Stage::supports(VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_R16G16B16A16_SFLOAT));

    nr::ColourFrame frame{};
    frame.width = 1920;
    frame.height = 1080;
    assert(frame.full_image());
    frame.image_width = 1920;
    frame.image_height = 1080;
    assert(frame.full_image());
    frame.image_width = 2560;
    assert(!frame.full_image());
    frame.image_width = 0;
    frame.image_height = 1440;
    assert(!frame.full_image());

    assert(frame.fits_image());
    frame.image_height = 720;
    assert(!frame.fits_image());

    nr::HostDevice host{};
    nrvk::Context context;
    std::string reason;
    assert(!context.set_arch(host.arch, &reason));
    for (auto arch : {nr::Arch::rdna2, nr::Arch::rdna3, nr::Arch::rdna4}) {
        host.arch = arch;
        assert(context.set_arch(host.arch, &reason));
        assert(context.arch == arch);
    }
}
