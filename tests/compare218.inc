// Built independently with the published engine, tested V3 and candidate. The fixture is identical in each executable.
#include "stage218.inc"
int main(int argc, char** argv)
try
{
    require(argc == 5, "net.spv shaders output rule");
    option("NR_RENODX_ROBUST", "1");
    option("NR_RDX_CD", "0");
    option("NR_RENODX_PROF", "0");
    option("NR_RDX_SDR_INPLACE", "1");
    Gpu gpu;
    gpu.open(false);
    Surrogate net(gpu, argv[1]);
    Tap tap(gpu);
    std::ofstream stream(argv[3], std::ios::binary);
    stream.exceptions(std::ios::failbit | std::ios::badbit);
    auto write = [&](const Image& image) {
        require(!image.empty(), "empty readback");
        stream.write(reinterpret_cast<const char*>(image.data()), image.size());
    };
    const Rule rule = std::string(argv[4]) == "Sade" ? V3 : std::string(argv[4]) == "Real" ? Real : Extrapolated;
    unsigned frames = 0;
    for (float strength : { 2.f, 3.f })
        for (const Setup& setup : { Setup { "base" }, Setup { "motion loss", true, true }, Setup { "graded", true, false, 1 },
                                    Setup { "light", false, false, 0, true }, Setup { "running", true, false, 0, false, 5 } })
        {
            const unsigned count = !setup.light && !setup.wall ? N : Length;
            const auto clip = play(gpu, net, tap, argv[2], std::vector<Choice>(count, { rule, strength }), 0, count, setup);
            for (unsigned i = 0; i < count; ++i)
            {
                Mode scene { "sade218", 0 };
                scene.intermittent = setup.dropouts;
                const bool pair = rule == V3 && scene.hasMotion(i);
                const bool restart = pair && (!i || resetFrame(i) || !scene.hasMotion(i - 1));
                const unsigned calls = (rule == Real || restart) ? 2 : 1;
                stream.put(char(calls));
                require(clip.inputs.at(i).size() == calls && clip.restarts.at(i).size() == calls, "wrong pass count");
                if (pair)
                    require(clip.version.at(i) == 3, "Sade did not actually run");
                stream.put(char(clip.version.at(i)));
                for (unsigned k = 0; k < calls; ++k)
                {
                    stream.put(clip.restarts[i][k] ? 1 : 0);
                    write(clip.inputs[i][k]);
                }
                write(clip.rgb.at(i));
                ++frames;
            }
        }
    stream.close();
    std::printf("%s: %u frames, actual RenoDX, deterministic network stand-in\n", argv[4], frames);
    return 0;
}
catch (const std::exception& e)
{
    std::fprintf(stderr, "%s\n", e.what());
    return 1;
}
