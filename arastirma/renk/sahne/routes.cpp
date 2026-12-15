#include "../../../OptiScaler/dlssnr/amd/SceneSdr.h"
#include <cstdio>

int main()
{
    unsigned cases = 0, allowed = 0;
    for (unsigned bits = 0; bits < 64; ++bits)
        for (unsigned mode = 0; mode <= 4; ++mode)
            for (unsigned passes = 0; passes < 2; ++passes)
                for (unsigned method = 0; method < 5; ++method)
                {
                    // without upscaler, has upscaler, explicit Present, 8-bit SDR, terminal Present, Frame Reuse
                    LemmySdr::ScenePath path { bool(bits & 1),  bool(bits & 2),  bool(bits & 4), bool(bits & 8),
                                               bool(bits & 16), bool(bits & 32), mode,           passes,
                                               method };
                    const bool target = (bits & 15) == 9;
                    const bool canLag = (bits & 48) == 48 && (mode == 0 || mode >= 3) && !(passes && method == 4);
                    if (path.Allowed() != (target && !canLag))
                        return 1;
                    float tone = 0.75f, colour = 0.5f;
                    bool halo = true;
                    path.CheckReference(tone, colour, halo);
                    const bool skip = target && canLag;
                    if (tone != (skip ? 0.f : 0.75f) || colour != (skip ? 0.f : 0.5f) || halo == skip)
                        return 2;
                    ++cases;
                    allowed += path.Allowed();
                }
    std::printf("PASS routes=%u allowed=%u\n", cases, allowed);
}
