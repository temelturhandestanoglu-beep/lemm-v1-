#pragma once

#include "GuideReadLease.h"

namespace AmdPresentExperimental
{
// 1.1.7.3: bind one guide read lease to the outer FG Present call. A nested or
// foreign call cannot release this lease while the owning SDK call is still
// preparing/submitting its reads. After it returns, same-queue ordering protects
// those GPU reads. Kept apart from GuideReadLease.h, whose bytes are a shared
// dependency pinned by earlier contract tests.
class FinalImageGuideReadScope
{
    inline static thread_local FinalImageGuideReadScope* current = nullptr;
    FinalImageGuideReadScope* previous;
    GuideReadLease lease;
    bool enabled;
  public:
    explicit FinalImageGuideReadScope(bool enable) : previous(current), enabled(enable && previous == nullptr)
    {
        current = this;
    }
    FinalImageGuideReadScope(const FinalImageGuideReadScope&) = delete;
    FinalImageGuideReadScope& operator=(const FinalImageGuideReadScope&) = delete;
    ~FinalImageGuideReadScope()
    {
        lease.Release();
        current = previous;
    }
    static GuideReadLease* Current() { return current && current->enabled ? &current->lease : nullptr; }
};
} // namespace AmdPresentExperimental
