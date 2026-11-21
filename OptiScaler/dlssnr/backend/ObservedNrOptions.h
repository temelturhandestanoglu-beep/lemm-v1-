#pragma once
#include "LemmylevniControls.h"
#include <atomic>
#include <mutex>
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
public:
    uint64_t BeginRead() const { return epoch_.load(); }
    void EndRead(uint64_t epoch, std::optional<Options> options)
    {
        std::unique_lock lock(mutex_,std::try_to_lock);
        if (!lock || epoch!=epoch_.load() || writers_.load()) return;
        value_=options;
        publishedEpoch_=epoch;
    }
    std::optional<Options> Read() const
    {
        std::unique_lock lock(mutex_,std::try_to_lock);
        if (!lock || writers_.load() || publishedEpoch_!=epoch_.load()) return {};
        return value_;
    }
    template<class Commit, class Parse> bool Write(Commit commit, Parse parse)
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
        if (result) EndRead(start+1,result);
        return ok;
    }
};
} // namespace DlssNr::LemmylevniControls
