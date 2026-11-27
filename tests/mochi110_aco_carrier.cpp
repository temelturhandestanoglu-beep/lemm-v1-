// Actual upstream accelerated ACO records in controlled PAL containers.
// No driver, Windows process or GPU code executes in this test.
#include "mochizuki_pal20_fixtures.hpp"

using namespace pal_fixture;

int main(int argc, char** argv) {
    if (argc != 7) return 2;
    try {
        const auto record = Record::parse(load(argv[1]));
        const auto ordinary = Record::parse(load(argv[2]));
        const auto expected_hash = std::stoull(argv[3], nullptr, 16);
        const std::array<uint32_t, 3> local{uint32_t(std::stoul(argv[4])),
                                          uint32_t(std::stoul(argv[5])), uint32_t(std::stoul(argv[6]))};
        expect(record.spv_hash == expected_hash, "accelerated record does not belong to the selected SPIR-V");
        expect(record.push_bytes == 128 && ordinary.push_bytes == 128, "temporal push ABI changed");
        expect(record.code != ordinary.code, "fixture did not distinguish accelerated from ordinary machine code");
        for (unsigned push_base : {1u, 3u}) {
            // The driver carrier advertises 64x1x1; splice must retain the
            // original selected shader's 32x1x1 (or 64x1x1), not that carrier.
            Elf elf(splice(fixture_elf(record.mach ? record.mach : 0x4e, push_base, false, 32),
                           record, 128, local));
            const auto& code = elf.data[elf.find(".text")];
            expect(code.size() >= record.code.size() &&
                   std::equal(record.code.begin(), record.code.end(), code.end() - record.code.size()),
                   "splice changed the accelerated machine code, including its image-store instructions");
            const auto meta = metadata(elf);
            const auto& pipeline = meta.at("amdpal.pipelines").items[0];
            const auto& cs = pipeline.at(".hardware_stages").at(".cs");
            const auto& dims = cs.at(".threadgroup_dimensions");
            expect(dims.items.size() == 3, "missing dispatch dimensions");
            for (size_t i = 0; i != 3; ++i)
                expect(dims.items[i].number() == local[i], "driver carrier changed dispatch dimensions");
            expect(cs.at(".vgpr_count").number() == ((record.rsrc1 & 63) + 1) * 8,
                   "accelerated VGPR requirement was lost");
            expect(pipeline.at(".internal_pipeline_hash").items[1].number() == expected_hash,
                   "PAL import was labelled as a different shader");
        }
        std::cout << "PASS " << argv[3] << " push=128 layouts=2 code_bytes=" << record.code.size()
                  << " local=" << local[0] << ',' << local[1] << ',' << local[2] << '\n';
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL " << e.what() << '\n';
        return 1;
    }
}
