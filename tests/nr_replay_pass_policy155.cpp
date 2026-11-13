#include "../OptiScaler/dlssnr/capture/NrCaptureRead.h"
#include <cassert>
#include <iostream>
int main() {
    using namespace Lemmylevni::NrCapture;
    assert(ReplayPassesMatch(3, 3, false));
    assert(!ReplayPassesMatch(3, 1, false));
    assert(ReplayPassesMatch(3, 1, true));
    assert(ReplayPassesMatch(1, 3, true));
    assert(!ReplayPassesMatch(0, 1, true));
    assert(!ReplayPassesMatch(1, 0, true));
    assert(!ReplayPassesMatch(1, 9, true));
    std::cout << "PASS replay pass-count policy: strict default, explicit bounded Interleaved comparison\n";
}
