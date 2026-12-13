#include "../../../OptiScaler/dlssnr/amd/SceneSdr.h"
#include <cstdio>

int main()
{
    unsigned cases = 0, allowed = 0;
    for (unsigned bits = 0; bits < 128; ++bits)
        for (unsigned mode = 0; mode <= 4; ++mode)
            for (unsigned passes = 0; passes < 2; ++passes)
                for (unsigned method = 0; method < 5; ++method)
                {
                    LemmySdr::ScenePath path { bool(bits & 1),  bool(bits & 2),  bool(bits & 4),  bool(bits & 8),
                                               bool(bits & 16), bool(bits & 32), bool(bits & 64), mode,
                                               passes,          method };
                    const bool target = (bits & 31) == 17;
                    const bool canLag = (bits & 96) == 96 && (mode == 0 || mode >= 3) && !(passes && method == 4);
                    if (path.Allowed() != (target && !canLag))
                        return 1;
                    ++cases;
                    allowed += path.Allowed();
                }
    std::printf("PASS routes=%u allowed=%u\n", cases, allowed);
}
