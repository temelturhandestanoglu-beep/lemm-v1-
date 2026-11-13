#pragma once
#include <mutex>
#include <optional>
namespace Lemmylevni::Diagnostics {
// Present never waits for the watcher. A missed publication leaves the previous
// coherent sample; the independent atomic heartbeat still advances each Present.
template<class T> class TrySnapshot {
    mutable std::mutex mutex_;
    std::optional<T> value_;
public:
    bool Publish(const T& value){
        std::unique_lock lock(mutex_,std::try_to_lock);
        if(!lock.owns_lock())return false;
        value_=value;return true;
    }
    std::optional<T> Read() const {std::lock_guard lock(mutex_);return value_;}
};
}
