#include "session.h"
#include <iostream>
using namespace lnr;

int main(int argc, char **argv) try {
    require(argc == 2, "provide trained weights");
    Header h{0x31524e4c, 7, 5, 0, 2, 14, {0, 0}, 0, 1, {0, 0}};
    Session one(argv[1], 2, true), chunks(argv[1], 2, true);
    std::vector<Pixel> input(h.pixels(), {.3f, .2f, .1f, .5f, 0, .5f, 0});
    std::vector<std::vector<RGB>> expected;
    auto at = [&](int t) {
        h.id = t;
        h.time = t / 60.f;
        input[5][2] = .1f + .002f * (t % 16);
    };
    for (int t = 0; t < 128; t++) {
        at(t);
        one.process(h, input);
        expected.push_back(one.y);
    }
    auto process = [&](int begin, int end) {
        for (int t = begin; t < end; t++) {
            at(t);
            chunks.process(h, input);
            require(chunks.y == expected[t], "session state or chunk mismatch");
            one.reset();
            one.process(h, std::vector<Pixel>(h.pixels(), Pixel{}));
        }
    };
    process(0, 17);
    bool rejected = false;
    try {
        chunks.reload("missing-invalid.lnm");
    } catch (const std::exception &) {
        rejected = true;
    }
    require(rejected, "invalid reload");
    process(17, 28);
    rejected = false;
    try {
        chunks.process(h, {});
    } catch (const std::exception &) {
        rejected = true;
    }
    require(rejected, "empty frame accepted");
    process(28, 128);
    for (int t = 0; t < 100; t++) {
        Session fresh(argv[1], 2, true);
        chunks.reset();
        at(t);
        fresh.process(h, input);
        chunks.process(h, input);
        require(fresh.y == chunks.y, "stale state");
        chunks.reload(argv[1]);
    }
    std::cout << "128 frames, 3 chunks, 100 sessions, 2 negative controls OK\n";
    return 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 1;
}
