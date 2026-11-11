#pragma once
// CC_SMALL_FP8_EXPERIMENTAL's and CC_SILVER_AARDWOLD_OPTIMIZED's weights on Windows: mochi's
// linux/build/experimental_weights.py `apply`, in C++, so the runtime makes them itself (no installer step). The small model's pack (dlssnr-small.bin, NRMODEL1) with the changed
// entries XOR mochi's difference (dlssnr-amd/experimental/dlssnr-small-experimental.delta, NRXDIFF1), checked against
// the SHA-256 mochi published for the result (dlssnr-small-experimental.sha256). The package carries none of the
// model: the weights are made from the user's own small model file.
//
// Difference file (little-endian): "NRXDIFF1", u32 count, then per entry u32 name length, the name (UTF-8, as in the
// pack), u64 size, the bytes (fitted XOR small). Pack: "NRMODEL1", u32 count, u32 (unused here), then per entry u32
// name length, the name, u64 offset, u64 size.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>

namespace nr::experimental {

// SHA-256 (FIPS 180-4).
struct Sha256 {
    uint32_t h[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au, 0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
    uint8_t buf[64]{};
    uint64_t total = 0;
    size_t fill = 0;
    static uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
    void block(const uint8_t* p) {
        static const uint32_t k[64] = {
            0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
            0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
            0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
            0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
            0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
            0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
            0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
            0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
        uint32_t w[64];
        for (int i = 0; i < 16; ++i)
            w[i] = uint32_t(p[4 * i]) << 24 | uint32_t(p[4 * i + 1]) << 16 | uint32_t(p[4 * i + 2]) << 8 | p[4 * i + 3];
        for (int i = 16; i < 64; ++i) {
            const uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (int i = 0; i < 64; ++i) {
            const uint32_t t1 = hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + k[i] + w[i];
            const uint32_t t2 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
            hh = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    void update(const uint8_t* p, size_t n) {
        total += n;
        if (fill) {
            const size_t take = std::min(n, size_t(64) - fill);
            std::memcpy(buf + fill, p, take); fill += take; p += take; n -= take;
            if (fill < 64) return;
            block(buf); fill = 0;
        }
        for (; n >= 64; p += 64, n -= 64) block(p);
        std::memcpy(buf, p, n); fill = n;
    }
    std::string hex() {
        const uint64_t bits = total * 8;
        const uint8_t one = 0x80, zero = 0;
        update(&one, 1);
        while (fill != 56) update(&zero, 1);
        uint8_t len[8];
        for (int i = 0; i < 8; ++i) len[i] = uint8_t(bits >> (56 - 8 * i));
        update(len, 8);
        char s[65];
        for (int i = 0; i < 8; ++i) std::snprintf(s + 8 * i, 9, "%08x", h[i]);
        return std::string(s, 64);
    }
};
inline std::string sha256_hex(const uint8_t* p, size_t n) { Sha256 s; s.update(p, n); return s.hex(); }

// The pack with the difference applied; "" when it worked, else why not (the pack is then unusable). mochi's
// experimental_weights.py `apply`, also for CC_SILVER_AARDWOLD_OPTIMIZED (dlssnr-amd/optimized/dlssnr-optimized.delta,
// on the 310.8 model's dlssnr.bin): an entry the pack does not have is ADDED - "performance/<name>", the Performance
// levels' own copy of <name> - its bytes XOR the pack's entry named by the rest after the first "/", as the pack was
// before this difference. The result then has the added entries after the pack's own, index and data (the pack's own
// entries move by the added index lines), byte for byte as mochi's script writes it.
inline std::string apply(std::vector<uint8_t>& pack, const std::vector<uint8_t>& delta) {
    auto u32 = [](const std::vector<uint8_t>& b, size_t at) { uint32_t v; std::memcpy(&v, b.data() + at, 4); return v; };
    auto u64 = [](const std::vector<uint8_t>& b, size_t at) { uint64_t v; std::memcpy(&v, b.data() + at, 8); return v; };
    auto put32 = [](std::vector<uint8_t>& b, uint32_t v) { const size_t at = b.size(); b.resize(at + 4); std::memcpy(b.data() + at, &v, 4); };
    auto put64 = [](std::vector<uint8_t>& b, uint64_t v) { const size_t at = b.size(); b.resize(at + 8); std::memcpy(b.data() + at, &v, 8); };
    if (pack.size() < 16 || std::memcmp(pack.data(), "NRMODEL1", 8) != 0) return "the model file is not a model pack";
    struct Entry { std::string name; uint64_t off, size; };
    std::vector<Entry> own;   // the pack's index, in its order
    std::map<std::string, std::pair<uint64_t, uint64_t>> index;
    const uint32_t count_pack = u32(pack, 8);
    size_t index_end = 16;
    for (uint32_t i = 0; i < count_pack; ++i) {
        if (index_end + 4 > pack.size()) return "the model file's index is cut short";
        const uint32_t n = u32(pack, index_end);
        if (index_end + 4 + n + 16 > pack.size()) return "the model file's index is cut short";
        Entry e{std::string(reinterpret_cast<const char*>(pack.data() + index_end + 4), n),
                u64(pack, index_end + 4 + n), u64(pack, index_end + 4 + n + 8)};
        if (e.off > pack.size() || e.size > pack.size() - e.off) return e.name + " lies outside the model file";
        index[e.name] = {e.off, e.size};
        own.push_back(std::move(e));
        index_end += 4 + size_t(n) + 16;
    }
    if (delta.size() < 12 || std::memcmp(delta.data(), "NRXDIFF1", 8) != 0) return "the difference file is not one";
    struct Change { std::string name; uint64_t size; size_t at; };
    std::vector<Change> changes;
    {
        const uint32_t count = u32(delta, 8);
        size_t at = 12;
        for (uint32_t i = 0; i < count; ++i) {
            if (at + 4 > delta.size()) return "the difference file is cut short";
            const uint32_t n = u32(delta, at);
            if (at + 4 + n + 8 > delta.size()) return "the difference file is cut short";
            Change c{std::string(reinterpret_cast<const char*>(delta.data() + at + 4), n), u64(delta, at + 4 + n), 0};
            at += 4 + size_t(n) + 8;
            if (c.size > delta.size() - at) return "the difference file is cut short";
            c.at = at;
            at += size_t(c.size);
            changes.push_back(std::move(c));
        }
        if (at != delta.size()) return "the difference file has bytes left over";
    }
    // The added entries first, from the pack as it was; then the pack's own entries changed in place.
    std::vector<std::pair<std::string, std::vector<uint8_t>>> added;
    for (const Change& c : changes) {
        if (index.count(c.name)) continue;
        const size_t slash = c.name.find('/');
        const std::string base = slash == std::string::npos ? std::string() : c.name.substr(slash + 1);
        const auto it = index.find(base);
        bool twice = false;
        for (const auto& a : added) twice = twice || a.first == c.name;
        if (it == index.end() || it->second.second != c.size || twice)
            return c.name + ": an added entry without " + base + " of that size in the model file";
        std::vector<uint8_t> bytes(pack.begin() + ptrdiff_t(it->second.first),
                                   pack.begin() + ptrdiff_t(it->second.first + c.size));
        for (uint64_t k = 0; k < c.size; ++k) bytes[size_t(k)] ^= delta[c.at + size_t(k)];
        added.emplace_back(c.name, std::move(bytes));
    }
    for (const Change& c : changes) {
        const auto it = index.find(c.name);
        if (it == index.end()) continue;
        if (it->second.second != c.size) return c.name + " is not in the model file with that size";
        uint8_t* dst = pack.data() + it->second.first;
        const uint8_t* src = delta.data() + c.at;
        for (uint64_t k = 0; k < c.size; ++k) dst[k] ^= src[k];
    }
    if (added.empty()) return {};
    uint64_t grow = 0;
    for (const auto& a : added) grow += 4 + a.first.size() + 16;
    std::vector<uint8_t> out(pack.begin(), pack.begin() + 16);
    const uint32_t count_out = count_pack + uint32_t(added.size());
    std::memcpy(out.data() + 8, &count_out, 4);
    for (const Entry& e : own) {
        put32(out, uint32_t(e.name.size()));
        out.insert(out.end(), e.name.begin(), e.name.end());
        put64(out, e.off + grow);
        put64(out, e.size);
    }
    uint64_t end = pack.size() + grow;
    for (const auto& a : added) {
        put32(out, uint32_t(a.first.size()));
        out.insert(out.end(), a.first.begin(), a.first.end());
        put64(out, end);
        put64(out, a.second.size());
        end += a.second.size();
    }
    out.insert(out.end(), pack.begin() + ptrdiff_t(index_end), pack.end());
    for (const auto& a : added) out.insert(out.end(), a.second.begin(), a.second.end());
    pack.swap(out);
    return {};
}

// The first word of a sha256sum line ("<hex>  <name>"), lower case.
inline std::string expected_hash(const std::vector<uint8_t>& text) {
    std::string s;
    for (uint8_t c : text) {
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n') { if (!s.empty()) break; continue; }
        s += char(c >= 'A' && c <= 'F' ? c - 'A' + 'a' : c);
    }
    return s;
}

}  // namespace nr::experimental
