// CPU test of the production graph's constants, native plan and PAL loader.
// The record IDs below are the SPIR-V keys pinned by tools/rdna4_219.tsv.
#define NR_NO_MAIN 1
#define NR_INT4 1
#define NR_TCHAIN_TILES 1
#include <limits>
#include "nr_graph.cpp"
#include "nr_native_plan.hpp"

static int failed = 0;
static void check(bool ok, const std::string& name) {
    if (!ok) { ++failed; std::cerr << "FAIL " << name << '\n'; }
}

static void test_routes(const std::string& records) {
    nr::binary::configure(records, {}, {}, {});
    struct Route { const char *name, *id; };
    const Route routes[] = {
        {"fswin32p", "9794976ea029ec09"}, {"fswin32nhp", "0675721461bdc3b1"},
        {"fswin32rv", "f449d1a1fd608774"}, {"fswin32nhrv", "5f12cdb80a896923"}
    };
    for (const auto& r : routes) {
        const auto row = nr::pal::Record::parse(nr::pal::load(records + "/" + r.id + ".nrp"));
        const auto layout = sizeof(PushFSwin) + (tchain_kern(r.name) ? 4 : 0);
        check(row.spv_hash == std::stoull(r.id, nullptr, 16), r.name);
        check(layout == row.push_bytes && row.push_bytes == 84, std::string(r.name) +
              " layout=" + std::to_string(layout) + " record=" + std::to_string(row.push_bytes));
    }
}

static void test_post(const std::string& records) {
    const auto bytes = nr::pal::load(records + "/807f412df9a30567.nrp");
    const auto row = nr::pal::Record::parse(bytes);
    check(row.code.size() == row.exec + 20 + 2048, "post table retained after code end");
    const auto offset = bytes.size() - row.code.size();
    auto corrupt = [&](size_t pos, const char* message) {
        auto copy = bytes;
        copy.at(pos) ^= 1;
        // A valid outer checksum must not hide a change to the bias table or code-end words.
        nr::pal::write(copy, 16, nr::pal::hash(copy.data() + offset, row.code.size()));
        try {
            nr::pal::Record::parse(copy);
            check(false, message);
        } catch (const std::runtime_error& e) {
            check(std::string(e.what()) == message, e.what());
        }
    };
    corrupt(bytes.size() - 1, "unexpected post bias table");
    corrupt(offset + row.exec, "constant data unsupported");
}

static void test_plans() {
    using M = nr::NetworkModel;
    const auto silver = nr::make_native_plan(1920, 1080, M::SilverAardwold);
    const auto small = nr::make_native_plan(1920, 1080, M::SmallFp8);
    // b6de8325 full plan output, including all per-layer shapes and offsets.
    check(silver.width == 1920 && silver.height == 1088 &&
          nr::pal::hash(silver.text.data(), silver.text.size()) == 0xa02aa1764d39e4b6ull, "standard Silver");
    check(small.width == 1920 && small.height == 1152 &&
          nr::pal::hash(small.text.data(), small.text.size()) == 0x7f5f690dbd224772ull, "standard Small");
    const auto fitted = nr::make_native_plan(1920, 1080, M::SilverAardwold, true);
    check(fitted.width == 1920 && fitted.height == 1152 && fitted.model == silver.model, "optimized Silver");
    check(nr::make_native_plan(1080, 1920, M::SilverAardwold, true).width == 1152, "portrait alignment");
}

static void test_head_mask() {
    std::vector<float> bias(4 * 4096, 1.0f);
    bias[4096 + 4095] = 1.57f;
    bias[3 * 4096] = std::numeric_limits<float>::quiet_NaN();
    check(nohi_head_mask(bias, {1.f, 1.f, -1.f, 1.f}, 4) == 5, "head mask");
    check(nohi_head_mask(bias, {1.f, 1.f, 1.f}, 4) == 0, "truncated scales");
    check(nohi_head_mask(bias, {1.f}, 1) == 0, "mismatched bias");
}

static void test_inventory(const std::string& records) {
    int count = 0, tables = 0;
    for (const auto& entry : std::filesystem::directory_iterator(records)) {
        if (entry.path().extension() != ".nrp") continue;
        const auto row = nr::pal::Record::parse(nr::pal::load(entry.path().string()));
        check(row.spv_hash == std::stoull(entry.path().stem().string(), nullptr, 16), entry.path().string());
        ++count;
        if (row.code.size() == row.exec + 20 + 2048) ++tables;
    }
    check(count == 88 && tables == 12, "88 PAL records with 12 post tables");
}

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    test_plans();
    test_head_mask();
    test_routes(argv[1]);
    try { test_post(argv[1]); }
    catch (const std::runtime_error& e) { check(false, std::string("Small post: ") + e.what()); }
    if (failed) return 1;
    test_inventory(argv[1]);
    if (failed) return 1;
    std::cout << "PASS Mochizuki 2.1.19 plans, C32 routed push layouts and PAL post data\n";
}
