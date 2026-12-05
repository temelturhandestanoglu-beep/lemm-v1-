// The copy adapter copies only a same-size, same-format, single-sample, single-mip image.
#include "common.h"
#include "dlssnr/daniel010/carrier/DanielNrCopyPolicy.h"
using namespace LemmyFfxCopy;
int main()
{
    const Shape a { 2560, 1440, 10, 1, 1, 1 };
    CHECK(Admit(a, a, 2560, 1440, 2560, 1440) == Admission::Copy);
    CHECK(Admit(a, a, 1280, 720, 1280, 720) == Admission::Copy);
    CHECK(Admit(a, a, 1280, 720, 2560, 1440) == Admission::Scaling);
    CHECK(Admit(a, { 2560, 1440, 28, 1, 1, 1 }, 2560, 1440, 2560, 1440) == Admission::DifferentFormat);
    CHECK(Admit(a, a, 2561, 1440, 2561, 1440) == Admission::InvalidShape);
    CHECK(Admit({ 2560, 1440, 10, 2, 1, 1 }, a, 2560, 1440, 2560, 1440) == Admission::InvalidShape);
    CHECK(Admit({ 2560, 1440, 10, 1, 1, 4 }, a, 2560, 1440, 2560, 1440) == Admission::InvalidShape);
    CHECK(Admit(a, a, 0, 1440, 0, 1440) == Admission::InvalidShape);
    PASS("carrier_copy_policy");
}
