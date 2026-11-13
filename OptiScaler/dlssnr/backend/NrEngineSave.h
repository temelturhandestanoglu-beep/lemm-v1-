#pragma once
#include <string>
namespace DlssNr::Backend::Profiles
{
// Reuses the existing Windows staging writer. The whole INI, including the
// backend and its ownership flag, is published together only after a flush.
template<class Ops> bool CommitWhole(Ops& ops, const std::string& text)
{
    if (!ops.Lock()) return false;
    struct Unlock { Ops& ops; ~Unlock() { ops.Unlock(); } } unlock {ops};
    std::string previous;
    bool missing = false;
    if (!ops.Read(previous, missing)) return false;
    if (!missing && previous == text) return true;
    if (!ops.Stage(text)) { ops.Discard(); return false; }
    if (!ops.Publish()) { ops.Discard(); return false; }
    return true;
}
// Snapshot the real INI before any mutation. A failed explicit save must not
// contaminate a later automatic XeFG publication. Config preferences remain
// available for retry; only the shared serialization document is restored.
template<class Ini> class IniTransaction
{
    Ini& ini_;
    std::string previous_;
    bool valid_, published_ = false;
public:
    explicit IniTransaction(Ini& ini) : ini_(ini), valid_(ini.Save(previous_) >= 0) {}
    IniTransaction(const IniTransaction&) = delete;
    ~IniTransaction()
    {
        if (valid_ && !published_) { ini_.Reset(); ini_.LoadData(previous_); }
    }
    bool Valid() const { return valid_; }
    template<class Ops> bool Publish(Ops& ops)
    {
        if (!valid_) return false;
        std::string next;
        if (ini_.Save(next) < 0) return false;
        return published_ = CommitWhole(ops, next);
    }
};

}
