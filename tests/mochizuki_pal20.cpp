#include "mochizuki_pal20_fixtures.hpp"
using namespace pal_fixture;

int main() {
    int failed = 0, passed = 0;
    auto run = [&](const char* name, auto test) {
        try { test(); ++passed; std::cout << "PASS " << name << '\n'; }
        catch (const std::exception& e) { ++failed; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
    };
    run("legacy_v1_plain_layout", [] {
        const auto r = Record::parse(record_bytes());
        Elf e(splice(fixture_elf(0x4e, 1), r, 8));
        const auto meta = metadata(e);
        const auto& p = meta.at("amdpal.pipelines").items.at(0);
        const auto& cs = p.at(".hardware_stages").at(".cs");
        expect(cs.at(".user_data_reg_map").items.at(1).number() == 3, "descriptor must stay at entry 3");
        expect(contains_word(e.data[e.find(".text")], 0x80018460u), "plain push pointer must add four bytes");
        expect(contains_word(e.data[e.find(".text")], 0xbfc70000u), "gfx12 wait must stay gfx12");
    });
    run("extended_layout_push_pointer", [] {
        Elf e(splice(fixture_elf(0x4e, 3), Record::parse(record_bytes()), 8));
        const auto meta = metadata(e);
        const auto& cs = meta.at("amdpal.pipelines").items.at(0).at(".hardware_stages").at(".cs");
        expect(cs.at(".user_data_reg_map").items.at(1).number() == 5, "extended descriptor must be entry 5");
        expect(contains_word(e.data[e.find(".text")], 0x80018c60u), "extended push pointer must add twelve bytes");
    });
    run("extended_layout_inline_push", [] {
        Elf e(splice(fixture_elf(0x48, 3), Record::parse(record_bytes(false, 0x4e, 0, false, true)), 8));
        const auto meta = metadata(e);
        const auto& cs = meta.at("amdpal.pipelines").items.at(0).at(".hardware_stages").at(".cs");
        expect(cs.at(".user_data_reg_map").items.at(2).number() == 3, "inline dword must map after reserved entries");
    });
    run("v2_gfx11_scratch_and_wait", [] {
        Elf e(splice(fixture_elf(0x46, 1), Record::parse(record_bytes(true, 0x41, 1024, true)), 8));
        const auto meta = metadata(e);
        const auto& cs = meta.at("amdpal.pipelines").items.at(0).at(".hardware_stages").at(".cs");
        expect(cs.at(".scratch_memory_size").number() == 1024, "scratch bytes must survive splice");
        expect(cs.at(".scratch_en").raw == Bytes{0xc3}, "scratch enable must survive splice");
        expect(contains_word(e.data[e.find(".text")], 0xbf89fc07u), "gfx11 must use classic lgkm wait");
        expect(!contains_word(e.data[e.find(".text")], 0xbfc70000u), "gfx12 wait is invalid on gfx11");
        expect(contains_word(e.data[e.find(".text")], 0xbee10063u), "gfx11 address high word must stay full width");
    });
    run("reject_cross_generation_code", [] {
        rejected([] { (void)splice(fixture_elf(0x41, 1), Record::parse(record_bytes()), 8); }, "legacy gfx12 into gfx11");
        rejected([] { (void)splice(fixture_elf(0x4e, 1), Record::parse(record_bytes(true, 0x41)), 8); }, "gfx11 into gfx12");
    });
    run("reject_missing_scratch_size", [] { rejected([] { (void)Record::parse(record_bytes(true, 0x41, 0, true)); }, "scratch size zero"); });
    run("legacy_v1_rejects_scratch_without_size_contract", [] {
        rejected([] { (void)Record::parse(record_bytes(false, 0x4e, 0, true)); }, "legacy scratch bit");
    });
    run("gfx11_system_sgpr_layout_all_masks_and_argument_overlaps", [] {
        // AMD RDNA3 ISA 3.5.3.4 Table 11: user data, enabled X/Y/Z IDs,
        // then the entire TG_SIZE word. Interpret the actual emitted scalar
        // moves, including the user-argument moves that can overlap the inputs.
        unsigned cases = 0; bool up = false, down = false, same = false;
        for (unsigned count : {0u, 1u, 8u, 14u, 15u, 18u, 25u})
        for (bool pointer : {false, true}) for (bool grid : {false, true})
        for (unsigned mask = 0; mask != 8; ++mask) for (bool size : {false, true}) {
            Record r; r.mach = 0x41; r.set0 = 0; r.push = pointer ? 1 : -1;
            unsigned used = 1 + unsigned(pointer);
            for (unsigned i = 0; i < count; ++i) r.inlines.emplace_back(int(used++), int(i));
            r.grid = grid ? int(used) : -1; used += grid ? 3 : 0;
            r.user = used; r.rsrc2 = (used << 1) | (mask << 7) | (unsigned(size) << 10);
            const Arguments args(r);
            up |= r.user > args.user; down |= r.user < args.user; same |= r.user == args.user;
            std::array<uint32_t, 128> registers{};
            for (unsigned i = 0; i < registers.size(); ++i) registers[i] = 0xa5000000u | i;
            const unsigned ids = unsigned((mask & 1) != 0) + unsigned((mask & 2) != 0) + unsigned((mask & 4) != 0);
            const uint32_t size_word = 0xd5a73be1u ^ mask; // retain first-wave/wave-id/append/size bits together
            if (size) registers[args.user + ids] = size_word;
            const auto incoming = registers;
            const Bytes program = prologue(r, 33, 0x41, 1);
            for (size_t pc = 0; pc < program.size(); pc += 4) {
                const uint32_t word = read<uint32_t>(program, pc);
                if ((word & 0xff80ff00u) == 0xbe800000u) {
                    const unsigned destination = (word >> 16) & 127u, source = word & 255u;
                    expect(source < registers.size(), "fixture saw unsupported scalar operand");
                    registers[destination] = registers[source];
                } else if ((word & 0xffc00000u) == 0xf4000000u) {
                    registers[(word >> 6) & 127u] = 0xb6000000u | read<uint32_t>(program, pc + 4);
                    pc += 4;
                }
            }
            expect(registers[r.set0] == incoming[1], "descriptor argument was overwritten");
            for (unsigned i = 0; i < ids; ++i)
                expect(registers[r.user + i] == incoming[args.user + i], "TGID SGPR lost its original input");
            if (size) expect(registers[r.user + ids] == size_word, "TG_SIZE word was copied from/to the wrong SGPR");
            ++cases;
        }
        expect(cases == 448 && up && down && same, "argument overlap matrix is incomplete");
    });
    run("gfx12_tgid_with_tg_size_remains_supported", [] {
        for (uint32_t tgid = 1; tgid <= 7; ++tgid) {
            auto bytes = record_bytes();
            write(bytes, 28, read<uint32_t>(bytes, 28) | (tgid << 7) | (1u << 10));
            Elf result(splice(fixture_elf(0x4e, 1), Record::parse(bytes), 8));
            expect(contains_word(result.data[result.find(".text")], 0xbfc70000u), "legacy gfx12 path changed");
        }
    });
    run("official_v010_catalog_all_records_parse_and_splice", [] {
        // Actual pinned machine-code records, synthetic driver containers. This
        // checks the adapter's supported inputs, not execution on a GPU.
        const auto folder = std::filesystem::path(__FILE__).parent_path().parent_path() /
            "third_party/mochizuki/windows/data/aco";
        unsigned total = 0, gfx11 = 0, gfx12 = 0, combined = 0;
        for (const auto& entry : std::filesystem::recursive_directory_iterator(folder)) {
            if (entry.path().extension() != ".nrp") continue;
            const auto r = Record::parse(load(entry.path().string()));
            const uint32_t mach = r.mach ? r.mach : 0x4e;
            if (is_gfx11(mach)) {
                ++gfx11;
                if ((r.rsrc2 & (7u << 7)) && (r.rsrc2 & (1u << 10))) ++combined;
            } else ++gfx12;
            for (unsigned push_base : {1u, 3u}) {
                Elf result(splice(fixture_elf(mach, push_base, false, r.push_bytes / 4),
                                  r, r.push_bytes, {r.wg, 1, 1}));
                const auto& code = result.data[result.find(".text")];
                expect(code.size() >= r.code.size() &&
                       std::equal(r.code.begin(), r.code.end(), code.end() - r.code.size()),
                       "splice changed the pinned network machine code");
            }
            ++total;
        }
        expect(total == 433 && gfx11 == 199 && gfx12 == 234 && combined == 40,
               "pinned v0.1.0 record catalog changed or was not tested completely");
    });
    run("reject_reserved_user_data_overlap", [] {
        rejected([] { (void)splice(fixture_elf(0x4e, 3, true), Record::parse(record_bytes()), 8); }, "reserved metadata mapping");
    });
    run("reject_bad_checksum_and_truncation", [] {
        auto b = record_bytes(); b.back() ^= 1; rejected([&] { (void)Record::parse(b); }, "checksum");
        b.resize(95); rejected([&] { (void)Record::parse(b); }, "truncation");
    });
    std::cout << "RESULT " << passed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
