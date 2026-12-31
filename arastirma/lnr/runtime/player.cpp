#include "session.h"
#include <filesystem>
#include <iostream>
namespace fs = std::filesystem;
using namespace lnr;
int main(int argc, char **argv) try {
    require(argc >= 6 && argc <= 8, "lnrcpu MODEL INPUT OUTPUT MODE DEBUG [fp32] [repeat]");
    auto start = Clock::now();
    auto number = [](const char *arg, int hi) {
        size_t len = 0;
        int i = std::stoi(arg, &len);
        require(len == std::strlen(arg) && i >= 0 && i <= hi, "invalid argument");
        return i;
    };
    int debug = number(argv[5], 2), repeat = argc >= 8 ? number(argv[7], 1000000) : 1;
    require(repeat && (argc < 7 || std::string(argv[6]) == "fp32"), "precision or repeat");
    Session session(argv[1], number(argv[4], 2), debug == 1);
    std::ifstream in(argv[2], std::ios::binary);
    require(in.good(), "missing input");
    std::ofstream out;
    if (debug != 2) {
        fs::path file = fs::absolute(argv[3]);
        auto rel = fs::canonical(file.parent_path()).lexically_relative(fs::canonical("."));
        require(!rel.empty() && *rel.begin() != ".." && !fs::is_symlink(file) && !fs::exists(file),
                "expected new output below working directory");
        out.open(file, std::ios::binary);
        require(out.good(), "cannot open output");
    }
    std::cout << "{\"device\":\"CPU\",\"type\":\"CPU\",\"precision\":\"fp32\",\"compile_ms\":0,"
              << "\"init_ms\":" << elapsed(start) << ",\"frames\":[";
    std::vector<Pixel> x;
    size_t peak = 0, frames = 0;
    for (int r = 0; r < repeat; r++) {
        in.clear();
        in.seekg(0);
        session.reset();
        while (in.peek() != EOF) {
            Header h{};
            auto disk = Clock::now();
            in.read(reinterpret_cast<char *>(&h), sizeof(h));
            require(in.good(), "truncated frame header");
            x.resize(h.pixels());
            in.read(reinterpret_cast<char *>(x.data()), x.size() * sizeof(Pixel));
            require(in.good(), "truncated frame");
            auto read = elapsed(disk);
            auto t = Clock::now();
            session.process(h, x);
            double total = elapsed(t);
            peak = std::max(peak, session.bytes() + x.capacity() * sizeof(Pixel));
            t = Clock::now();
            if (debug != 2) {
                auto dump = [&](const auto &v) {
                    out.write(reinterpret_cast<const char *>(v.data()), v.size() * sizeof(RGB));
                    require(out.good(), "write failure");
                };
                dump(session.y);
                if (debug) {
                    dump(session.delta);
                    dump(session.aligned);
                    dump(session.confidence);
                    dump(session.correction());
                }
            }
            auto write = elapsed(t);
            if (frames++)
                std::cout << ',';
            std::cout << "{\"id\":" << h.id << ",\"w\":" << h.w << ",\"h\":" << h.h
                      << ",\"total_ms\":" << total << ",\"model_ms\":" << session.model_ms
                      << ",\"read_ms\":" << read << ",\"write_ms\":" << write
                      << ",\"duplicate\":" << session.duplicate << ",\"reset\":" << session.reset_frame
                      << "}";
        }
    }
    require(frames > 0 && !in.bad(), "empty or damaged input");
    if (debug != 2) {
        out.close();
        require(out.good(), "flush failure");
    }
    std::cout << "],\"peak_alloc_bytes\":" << peak << "}\n";
    return 0;
} catch (const std::exception &e) {
    std::cerr << "LNR: " << e.what() << "\n";
    return 1;
}
