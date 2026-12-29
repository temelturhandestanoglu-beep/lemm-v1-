#pragma once
#include <d3d12.h>
#include <cstdint>
#include <mutex>
#include <vector>
#include "../submission/CommandListProxy.h"

namespace DlssNr::AmdBridge
{

class AwaitingListTracker
{
    mutable std::mutex mutex_;
    struct Ticket
    {
        ID3D12GraphicsCommandList* list;
        std::uint64_t generation;
    };
    std::vector<Ticket> lists_;
    std::uint64_t generation_ = 0;
    static constexpr size_t kMaxAwaitingLists = 16;

  public:
    static bool ContainsTargetList(UINT n, ID3D12CommandList* const* c, ID3D12GraphicsCommandList* target)
    {
        if (!c || !target)
            return false;
        for (UINT i = 0; i < n; ++i)
        {
            if (!c[i])
                continue;
            if (c[i] == reinterpret_cast<ID3D12CommandList*>(target))
                return true;
            DlssNr::Submission::ILogicalCommandList* logical = nullptr;
            if (SUCCEEDED(c[i]->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),
                                               reinterpret_cast<void**>(&logical))) &&
                logical)
            {
                ID3D12CommandList* native = logical->UnsplitNativeList();
                const bool match = (native == reinterpret_cast<ID3D12CommandList*>(target));
                logical->Release();
                if (match)
                    return true;
            }
        }
        return false;
    }

    void Add(ID3D12GraphicsCommandList* cmd)
    {
        if (!cmd)
            return;
        std::lock_guard lock(mutex_);
        for (auto& existing : lists_)
            if (existing.list == cmd)
            {
                existing.generation = ++generation_;
                return;
            }
        if (lists_.size() >= kMaxAwaitingLists)
            lists_.erase(lists_.begin());
        lists_.push_back({ cmd, ++generation_ });
    }

    ID3D12GraphicsCommandList* MatchAndRemove(UINT n, ID3D12CommandList* const* c)
    {
        // Only compare addresses. QueryInterface, UnsplitNativeList and Release on the
        // submitted batch can re-enter Add/Clear, including reuse of the same address.
        Ticket pending[kMaxAwaitingLists];
        size_t count = 0;
        {
            std::lock_guard lock(mutex_);
            if (lists_.empty())
                return nullptr;
            for (const auto& ticket : lists_)
                pending[count++] = ticket;
        }
        size_t hits = 0;
        for (size_t i = 0; i < count; ++i)
            if (ContainsTargetList(n, c, pending[i].list))
                pending[hits++] = pending[i];
        if (!hits)
            return nullptr;

        ID3D12GraphicsCommandList* matched = nullptr;
        std::lock_guard lock(mutex_);
        for (size_t i = 0; i < hits; ++i)
        {
            for (auto it = lists_.begin(); it != lists_.end(); ++it)
            {
                if (it->list != pending[i].list || it->generation != pending[i].generation)
                    continue;
                matched = it->list;
                lists_.erase(it);
                break;
            }
        }
        return matched;
    }

    size_t Count() const
    {
        std::lock_guard lock(mutex_);
        return lists_.size();
    }

    bool Contains(ID3D12GraphicsCommandList* cmd) const
    {
        std::lock_guard lock(mutex_);
        for (const auto& existing : lists_)
            if (existing.list == cmd)
                return true;
        return false;
    }

    void Clear()
    {
        std::lock_guard lock(mutex_);
        lists_.clear();
    }
};

} // namespace DlssNr::AmdBridge
