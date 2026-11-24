#pragma once
// Exercise the production PAL parser/splice on synthetic code objects. No GPU code executes.
#include "third_party/mochizuki/windows/src/core/nr_pal_binary.hpp"
#include <functional>
#include <iostream>

using namespace nr::pal;

namespace pal_fixture {
void expect(bool ok, const char* text) { if (!ok) throw std::runtime_error(text); }
Value object(std::initializer_list<std::pair<std::string, Value>> fields) {
    Value v; v.kind = Value::Map; v.fields = fields; return v;
}
Value text(const char* s) { Value v; v.kind = Value::String; v.s = s; return v; }
Value list(std::initializer_list<Value> values) { Value v; v.kind = Value::Array; v.items = values; return v; }

Bytes record_bytes(bool version2 = false, uint32_t machine = 0x4e, uint32_t scratch = 0,
                   bool scratch_flag = false, bool inline_push = false) {
    // Two user SGPRs: set 0 and either the push pointer or inline push dword 0.
    const size_t entries = inline_push ? 1 : 0;
    Bytes b(96 + 8 * entries + 4, 0);
    std::memcpy(b.data(), version2 ? "NRPAL002" : "NRPAL001", 8);
    write<uint64_t>(b, 8, 0x123456789abcdef0ull);
    write<uint32_t>(b, 24, 0);
    write<uint32_t>(b, 28, 4u | (scratch_flag ? 1u : 0u));
    write<uint32_t>(b, 36, 4);
    write<uint32_t>(b, 40, 64);
    write<uint32_t>(b, 48, 8);
    write<uint32_t>(b, 52, 2);
    write<int32_t>(b, 56, 0);
    write<int32_t>(b, 60, inline_push ? -1 : 1);
    write<int32_t>(b, 64, -1);
    write<uint32_t>(b, 68, uint32_t(entries));
    write<uint32_t>(b, 72, 4);
    if (version2) { write<uint32_t>(b, 76, machine); write<uint32_t>(b, 80, scratch); }
    if (inline_push) { write<int32_t>(b, 96, 1); write<int32_t>(b, 100, 0); }
    write<uint32_t>(b, 96 + 8 * entries, 0xbf810000u); // inert fixture body, never executed
    write<uint64_t>(b, 16, hash(b.data() + 96 + 8 * entries, 4));
    return b;
}

Bytes fixture_elf(uint32_t machine, unsigned push_base, bool illegal_map = false, unsigned push_dwords = 2) {
    const unsigned descriptor = push_base + push_dwords;
    Value map; map.kind = Value::Array; map.items.assign(32, Value(0xffffffffu));
    map.items[0] = Value(0x10000000u);
    map.items[1] = Value(descriptor);
    map.items[2] = Value(illegal_map ? 1 : push_base);
    Value cs = object({{".wavefront_size", Value(32)}, {".entry_point_symbol", text("_amdgpu_cs_main")},
                       {".threadgroup_dimensions", array({64, 1, 1})}, {".user_data_reg_map", map}});
    Value pipeline = object({{".user_data_limit", Value(descriptor + 1)}, {".api", text("Vulkan")},
                             {".type", text("Cs")}, {".hardware_stages", object({{".cs", cs}})},
                             {".compute_registers", object({})}});
    Value meta = object({{"amdpal.version", array({3, 6})}, {"amdpal.pipelines", list({pipeline})}});
    Bytes desc; encode(desc, meta);
    Bytes note; word(note, 7); word(note, uint32_t(desc.size())); word(note, 32);
    note.insert(note.end(), {'A', 'M', 'D', 'G', 'P', 'U', 0, 0});
    note.insert(note.end(), desc.begin(), desc.end()); while (note.size() % 4) note.push_back(0);

    Bytes names{0};
    std::vector<uint32_t> noff{0};
    for (const char* n : {".shstrtab", ".text", ".note", ".symtab", ".strtab"}) {
        noff.push_back(uint32_t(names.size()));
        names.insert(names.end(), n, n + std::strlen(n) + 1);
    }
    Bytes strings{0};
    const char symbol[] = "_amdgpu_cs_main";
    strings.insert(strings.end(), symbol, symbol + sizeof symbol);
    Bytes symbols(48, 0);
    write<uint32_t>(symbols, 24, 1); symbols[28] = 0x12;
    write<uint16_t>(symbols, 30, 2); write<uint64_t>(symbols, 40, 4);
    Bytes body; word(body, 0xbf810000u);
    std::vector<Bytes> data{{}, names, body, note, symbols, strings};
    std::vector<Section> sections(6);
    for (size_t i = 1; i < sections.size(); ++i) {
        sections[i].name = noff[i]; sections[i].align = 1;
    }
    sections[1].type = sections[5].type = 3;
    sections[2].type = 1; sections[2].flags = 6; sections[2].align = 256;
    sections[3].type = 7; sections[3].align = 4;
    sections[4].type = 2; sections[4].link = 5; sections[4].entsize = 24; sections[4].align = 8;
    Bytes out(64, 0);
    std::memcpy(out.data(), "\x7f" "ELF", 4); out[4] = 2; out[5] = 1; out[6] = 1; out[7] = 65;
    write<uint16_t>(out, 16, 1); write<uint16_t>(out, 18, 224); write<uint32_t>(out, 20, 1);
    write<uint32_t>(out, 48, machine); write<uint16_t>(out, 52, 64);
    write<uint16_t>(out, 58, 64); write<uint16_t>(out, 60, 6); write<uint16_t>(out, 62, 1);
    for (size_t i = 1; i < sections.size(); ++i) {
        out.resize((out.size() + sections[i].align - 1) & ~(sections[i].align - 1));
        sections[i].offset = out.size(); sections[i].size = data[i].size();
        out.insert(out.end(), data[i].begin(), data[i].end());
    }
    out.resize((out.size() + 7) & ~size_t(7)); write<uint64_t>(out, 40, out.size());
    for (const auto& s : sections) { size_t at = out.size(); out.resize(at + 64); write(out, at, s); }
    return out;
}

Value metadata(const Elf& e) {
    const Bytes& note = e.data[e.find(".note")];
    const size_t at = 12 + ((read<uint32_t>(note, 0) + 3u) & ~3u);
    return unpack(Bytes(note.begin() + at, note.begin() + at + read<uint32_t>(note, 4)));
}
bool contains_word(const Bytes& code, uint32_t want) {
    for (size_t i = 0; i + 4 <= code.size(); i += 4) if (read<uint32_t>(code, i) == want) return true;
    return false;
}
void rejected(const std::function<void()>& f, const char* label) {
    try { f(); } catch (const std::runtime_error&) { return; }
    throw std::runtime_error(std::string("accepted invalid fixture: ") + label);
}
}
