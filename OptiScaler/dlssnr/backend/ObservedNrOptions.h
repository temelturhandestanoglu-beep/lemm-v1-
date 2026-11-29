#pragma once
#include "LemmylevniControls.h"
#include <atomic>
#include <mutex>
#include <chrono>
#include <optional>
#include <string>

namespace DlssNr::LemmylevniControls
{
// A receipt for reads and complete committed documents. A concurrent write invalidates
// older reads. Missing data and lock contention never turn into default preferences.
class ObservedNrOptions
{
    std::atomic<uint64_t> epoch_{0};
    std::atomic<unsigned> writers_{0};
    mutable std::mutex mutex_;
    uint64_t publishedEpoch_=0;
    std::optional<Options> value_;
    std::optional<uint64_t> publishedGeneration_;
public:
    uint64_t BeginRead() const { return epoch_.load(); }
    bool Current(uint64_t epoch) const { return !writers_.load() && epoch==epoch_.load(); }
    void EndRead(uint64_t epoch, std::optional<Options> options, std::optional<uint64_t> generation={})
    {
        std::unique_lock lock(mutex_,std::try_to_lock);
        if (!lock || !Current(epoch)) return;
        value_=options;
        publishedEpoch_=epoch;
        publishedGeneration_=generation;
    }
    std::optional<Options> Read(std::optional<uint64_t> generation={}) const
    {
        std::unique_lock lock(mutex_,std::try_to_lock);
        if (!lock || !Current(publishedEpoch_) || (generation && publishedGeneration_ && generation!=publishedGeneration_)) return {};
        return value_;
    }
    struct Committed {
        uint64_t before, after;
        std::string document;
        Options options;
    };
    template<class Commit, class Parse> bool Write(Commit commit, Parse parse, std::optional<Committed>* receipt=nullptr)
    {
        const bool exclusive=writers_.fetch_add(1)==0;
        const auto start=epoch_.fetch_add(1)+1;
        struct End {
            std::atomic<unsigned>& writers;
            std::atomic<uint64_t>& epoch;
            ~End(){epoch.fetch_add(1);writers.fetch_sub(1);}
        };
        std::string doc;
        std::optional<Options> result;
        bool ok;
        {
            End end{writers_,epoch_};
            ok=commit(doc);
            if (ok && exclusive && epoch_.load()==start) result=parse(doc);
        }
        if (result) {
            EndRead(start+1,result);
            if (receipt && Current(start+1))
                receipt->emplace(Committed{start-1,start+1,std::move(doc),*result});
        }
        return ok;
    }
};
// Only the drawing thread may continue its own previously displayed document.
struct MenuReadout {
    std::shared_ptr<const MenuSettings> settings;
    std::shared_ptr<MenuWriteProof> proof;
    std::filesystem::path source;
    uint64_t generation{}, epoch{};
    std::chrono::steady_clock::time_point checked{};
};
inline MenuReadout& DisplayedMenu() {
    static thread_local MenuReadout view;
    return view;
}
enum class DragValidation { Waiting, Confirmed, Rejected };
DragValidation ValidateMenuDrag(const MenuReadout& origin,const std::shared_ptr<const MenuSettings>& current);
bool SaveMenuDrag(const MenuReadout& origin,const Options& requested);
} // namespace DlssNr::LemmylevniControls
