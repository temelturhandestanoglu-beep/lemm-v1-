#include "../third_party/mochizuki/windows/src/core/nr_runtime.hpp"
#include "../third_party/mochizuki/windows/src/core/nrvk.hpp"
#include <cassert>

int main()
{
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
