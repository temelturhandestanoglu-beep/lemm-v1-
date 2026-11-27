#pragma once
// Embedded hosts can bind configuration reads to the document accepted by the
// current owner epoch. An unavailable accepted document never falls back to a
// newly edited disk file. Standalone readers retain their ordinary FILE input.
#include "nr_path_u8.hpp"
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <string>

namespace nr::config_input {
enum class Result { unhandled, unavailable, ready };
using Reader = Result (*)(const std::string& path, std::string& text);
inline std::atomic<Reader> reader{nullptr};

class Input {
    FILE* file_ = nullptr;
    std::string text_;
    size_t cursor_ = 0;
    bool snapshot_ = false, available_ = false;
public:
    explicit Input(const std::string& path) {
#if defined(NR_EMBEDDED_OWNER) && NR_EMBEDDED_OWNER
        if (const auto callback = reader.load(std::memory_order_acquire)) {
            const auto result = callback(path, text_);
            if (result != Result::unhandled) {
                snapshot_ = true;
                available_ = result == Result::ready;
                if (!available_) text_.clear();
                return;
            }
            text_.clear();
        }
#endif
        file_ = nr::u8::fopen(path.c_str(), "r");
        available_ = file_ != nullptr;
    }
    ~Input() { if (file_) std::fclose(file_); }
    Input(const Input&) = delete;
    Input& operator=(const Input&) = delete;
    explicit operator bool() const noexcept { return available_; }
    // Same bounded chunks as fgets, including the newline and the final short
    // chunk. Existing parsers keep their 512/1024-byte line behavior.
    char* gets(char* buffer, int count) {
        if (!available_ || !buffer || count <= 0) return nullptr;
        if (!snapshot_) return std::fgets(buffer, count, file_);
        if (count == 1) { buffer[0] = '\0'; return buffer; }
        // The accepted document keeps its exact bytes for validation and
        // read_all(). Text-line parsers must still see its first section when
        // an editor saved a UTF-8 BOM; only their first read consumes it.
        if (!cursor_ && text_.compare(0, 3, "\xEF\xBB\xBF") == 0) cursor_ = 3;
        if (cursor_ == text_.size()) return nullptr;
        size_t bytes = std::min(size_t(count - 1), text_.size() - cursor_);
        const size_t newline = text_.find('\n', cursor_);
        if (newline != std::string::npos && newline - cursor_ < bytes) bytes = newline - cursor_ + 1;
        std::memcpy(buffer, text_.data() + cursor_, bytes);
        buffer[bytes] = '\0'; cursor_ += bytes;
        return buffer;
    }
    bool read_all(std::string& output) {
        output.clear();
        if (!available_) return false;
        if (snapshot_) {
            output.assign(text_.data() + cursor_, text_.size() - cursor_);
            cursor_ = text_.size();
            return true;
        }
        char buffer[4096];
        for (;;) {
            const size_t bytes = std::fread(buffer, 1, sizeof buffer, file_);
            output.append(buffer, bytes);
            if (bytes != sizeof buffer) {
                if (std::ferror(file_)) { output.clear(); return false; }
                return true;
            }
        }
    }
};
inline bool read(const std::string& path, std::string& text) {
    Input input(path);
    return input.read_all(text);
}
} // namespace nr::config_input
