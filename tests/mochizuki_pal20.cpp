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
    run("gfx11_tgid_with_tg_size_fails_closed", [] {
        for (uint32_t tgid = 1; tgid <= 7; ++tgid) {
            auto bytes = record_bytes(true, 0x41);
            write(bytes, 28, read<uint32_t>(bytes, 28) | (tgid << 7) | (1u << 10));
            const auto record = Record::parse(bytes);
            rejected([&] { (void)splice(fixture_elf(0x41, 1), record, 8); }, "gfx11 SGPR layout not implemented");
        }
    });
    run("gfx12_tgid_with_tg_size_remains_supported", [] {
        for (uint32_t tgid = 1; tgid <= 7; ++tgid) {
            auto bytes = record_bytes();
            write(bytes, 28, read<uint32_t>(bytes, 28) | (tgid << 7) | (1u << 10));
            Elf result(splice(fixture_elf(0x4e, 1), Record::parse(bytes), 8));
            expect(contains_word(result.data[result.find(".text")], 0xbfc70000u), "legacy gfx12 path changed");
        }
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
