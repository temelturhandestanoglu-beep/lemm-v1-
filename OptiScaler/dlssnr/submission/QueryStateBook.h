#pragma once
#include <d3d12.h>
#include <cstdio>
#include <functional>
#include <unordered_set>

namespace DlssNr::Submission
{
// Every non-timestamp BeginQuery/EndQuery pair stays on one native command list.
// Statistics results can drive application decisions too; ending/restarting a
// query at a cut would replace its result. Completed queries and one-shot
// timestamp EndQuery calls permit a later cut without changing the recording.
class QueryStateBook
{
    struct Key
    {
        ID3D12QueryHeap* heap;
        D3D12_QUERY_TYPE type;
        UINT index;

        bool operator==(const Key& other) const
        {
            return heap == other.heap && type == other.type && index == other.index;
        }
    };

    struct Hash
    {
        size_t operator()(const Key& key) const
        {
            const size_t h = std::hash<ID3D12QueryHeap*> {}(key.heap);
            return h ^ (static_cast<size_t>(key.type) << 16) ^ static_cast<size_t>(key.index);
        }
    };

    std::unordered_set<Key, Hash> open;

    static bool Statistics(D3D12_QUERY_TYPE type)
    {
        return type == D3D12_QUERY_TYPE_PIPELINE_STATISTICS || type == D3D12_QUERY_TYPE_PIPELINE_STATISTICS1 ||
               (type >= D3D12_QUERY_TYPE_SO_STATISTICS_STREAM0 && type <= D3D12_QUERY_TYPE_SO_STATISTICS_STREAM3);
    }

    static const char* Name(D3D12_QUERY_TYPE type)
    {
        switch (type)
        {
        case D3D12_QUERY_TYPE_OCCLUSION:
            return "OCCLUSION";
        case D3D12_QUERY_TYPE_BINARY_OCCLUSION:
            return "BINARY_OCCLUSION";
        case D3D12_QUERY_TYPE_PIPELINE_STATISTICS:
            return "PIPELINE_STATISTICS";
        case D3D12_QUERY_TYPE_PIPELINE_STATISTICS1:
            return "PIPELINE_STATISTICS1";
        default:
            return Statistics(type) ? "SO_STATISTICS" : "OTHER";
        }
    }

  public:
    void Reset() { open.clear(); }

    bool Begin(ID3D12QueryHeap* heap, D3D12_QUERY_TYPE type, UINT index)
    {
        if (type == D3D12_QUERY_TYPE_TIMESTAMP)
            return false;
        return open.insert({ heap, type, index }).second;
    }

    bool End(ID3D12QueryHeap* heap, D3D12_QUERY_TYPE type, UINT index)
    {
        if (type == D3D12_QUERY_TYPE_TIMESTAMP)
            return true;
        return open.erase({ heap, type, index }) == 1;
    }

    bool CanSplit() const
    {
        return open.empty();
    }

    // "open_query(OCCLUSION index 3, 2 open)": the first query that refuses the cut.
    void Describe(char* out, size_t size) const
    {
        for (const Key& key : open)
        {
            std::snprintf(out, size, "open_query(%s index %u, %zu open)", Name(key.type), key.index,
                          open.size());
            return;
        }
        std::snprintf(out, size, "open_query");
    }
};
} // namespace DlssNr::Submission
