#include "ring.h"
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <memory>
namespace fs = std::filesystem;

static void openNew(ofstream &file, const fs::path &path) {
    auto parent = fs::canonical(path.parent_path().empty() ? "." : path.parent_path());
    auto relative = parent.lexically_relative(fs::canonical(fs::current_path()));
    check(!relative.empty() && *relative.begin() != ".." && !fs::exists(path) && !fs::is_symlink(path),
          "Output must be a new regular file under the current directory");
    file.open(path, ios::binary);
    check(file.good(), "Cannot create output");
}

static void report(const Device &d, bool half, double initMs, double allocMs, double wallMs,
                   int64_t heapStart, const vector<Timing> &data) {
    auto &p = d.props;
    auto type = p.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU              ? "CPU"
                : p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU   ? "discrete"
                : p.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ? "integrated"
                                                                         : "other";
    int64_t peak = heapStart;
    for (auto &t : data)
        peak = max(peak, t.heap);
    cout << setprecision(10) << "{\"device\":" << quoted(p.deviceName) << ",\"type\":" << quoted(type)
         << ",\"driver\":" << p.driverVersion << ",\"api\":" << p.apiVersion
         << ",\"precision\":" << quoted(half ? "fp16" : "fp32") << ",\"init_ms\":" << initMs
         << ",\"compile_ms\":" << d.compileMs << ",\"slot_alloc_ms\":" << allocMs
         << ",\"wall_ms\":" << wallMs << ",\"peak_alloc_bytes\":" << d.peak
         << ",\"live_alloc_bytes\":" << d.allocated << ",\"heap_start\":" << heapStart
         << ",\"heap_peak\":" << peak << ",\"heap_end\":" << d.heapUsage() << ",\"frames\":[";
    for (auto &t : data) {
        if (&t != &data.front())
            cout << ',';
        cout << "{\"id\":" << t.frame.id << ",\"w\":" << t.frame.w << ",\"h\":" << t.frame.h
             << ",\"duplicate\":" << t.duplicate << ",\"reset\":" << t.reset << ",\"read_ms\":" << t.read
             << ",\"prep_ms\":" << t.prep << ",\"submit_ms\":" << t.submit << ",\"wait_ms\":" << t.wait
             << ",\"write_ms\":" << t.write << ",\"upload_ms\":" << t.upload
             << ",\"model_ms\":" << t.model << ",\"post_ms\":" << t.post
             << ",\"readback_ms\":" << t.readback << ",\"total_ms\":" << t.gpu
             << ",\"heap_bytes\":" << t.heap << "}";
    }
    cout << "]}\n";
}

static int number(const char *arg, int lo, int hi) {
    size_t len = 0;
    int v = stoi(arg, &len);
    check(len == strlen(arg) && v >= lo && v <= hi, "Invalid numeric option");
    return v;
}

int main(int argc, char **argv) try {
    check(argc >= 6 && argc <= 8, "usage: lnrvk MODEL INPUT OUTPUT MODE DEBUG [fp16|fp32] [repeat]");
    int mode = number(argv[4], 0, 2), debug = number(argv[5], 0, 2);
    string precision = argc >= 7 ? argv[6] : "fp32";
    check(precision == "fp16" || precision == "fp32", "Expected fp16 or fp32");
    bool half = precision == "fp16";
    int repeats = argc >= 8 ? number(argv[7], 1, 1000000) : 1;
    auto start = Clock::now();
    auto weights = lnr::load(argv[1]);
    ifstream input(argv[2], ios::binary);
    check(input.good(), "Missing input");
    ofstream out;
    Device d;
    d.init(half);
    double initMs = elapsed(start) - d.compileMs;
    auto heapStart = d.heapUsage();
    vector<Timing> timings;
    start = Clock::now();
    double allocMs = 0;
    {
        Buffer model;
        model.init(d, sizeof(weights), true);
        memcpy(model.mapped, weights.data(), sizeof(weights));
        unique_ptr<Ring> ring;
        vector<float> raw;
        Header prev{};
        for (int pass = 0; pass < repeats; pass++) {
            input.clear();
            input.seekg(0);
            bool first = true;
            while (input.peek() != EOF) {
                auto disk = Clock::now();
                Header h{};
                input.read(reinterpret_cast<char *>(&h), sizeof(h));
                check(input.good(), "Truncated header");
                raw.resize(h.pixels() * 7);
                input.read(reinterpret_cast<char *>(raw.data()), raw.size() * sizeof(float));
                check(input.good(), "Truncated pixels");
                double readMs = elapsed(disk);
                if (!first && h.scene == prev.scene && h.id == prev.id) {
                    ring->duplicate(h, raw.data(), readMs);
                    continue;
                }
                if (!ring || h.w != prev.w || h.h != prev.h) {
                    if (ring) {
                        ring->finish();
                        ring.reset();
                    }
                    auto alloc = Clock::now();
                    ring = make_unique<Ring>(d, out, timings, debug);
                    ring->init(h.pixels(), model);
                    allocMs += elapsed(alloc);
                }
                if (!pass && first && debug != 2)
                    openNew(out, argv[3]);
                ring->submit(h, prev, raw.data(), mode, readMs, first);
                prev = h;
                first = false;
            }
            check(!first && input.eof() && !input.bad(), "Empty file or read error");
        }
        ring->finish();
    }
    if (debug != 2) {
        out.close();
        check(out.good(), "Final output write failed");
    }
    report(d, half, initMs, allocMs, elapsed(start), heapStart, timings);
    return 0;
} catch (const exception &e) {
    cerr << "lnrvk: " << e.what() << '\n';
    return 1;
}
