#pragma once
#include "mochizuki_runtime/MochizukiSettingsMigration.h"
#include <memory>
#include <mutex>

namespace mochi::native {
// Only Initialize and a drained NotifyConfigChanged may replace this document.
// Readers own a const snapshot; neither a native UI publication nor a concurrent
// external editor can change the configuration of an already admitted callback.
class AcceptedConfig {
    mutable std::mutex mutex_;
    std::shared_ptr<const std::string> text_;
public:
    bool accept(const char* bytes, size_t size, std::string& error) {
        error.clear();
        if (!bytes || size == 0 || size > 16 * 1024 * 1024) {
            error = "The accepted native configuration is missing or exceeds the bounded document size.";
            return false;
        }
        auto next = std::make_shared<const std::string>(bytes, size);
        if (next->find('\0') != std::string::npos || !settings110::Validate(*next, error)) {
            if (error.empty()) error = "The accepted native configuration contains a NUL byte.";
            return false;
        }
        std::lock_guard<std::mutex> lock(mutex_);
        text_ = std::move(next);
        return true;
    }
    std::shared_ptr<const std::string> capture() const {
        std::lock_guard<std::mutex> lock(mutex_);
        return text_;
    }
};
} // namespace mochi::native
