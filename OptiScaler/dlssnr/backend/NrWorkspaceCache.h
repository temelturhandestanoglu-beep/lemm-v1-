#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <utility>
namespace DlssNr::Backend {
struct WorkspaceKey {
    std::uint64_t session=0,generation=0,modelEpoch=0,layout=0;
    std::uint32_t width=0,height=0,format=0,flags=0;
    bool operator==(const WorkspaceKey&) const=default;
};
// Only inactive GPU workspaces enter this cache. Entries are ordered oldest
// first. A successful take removes the workspace until its next proven drain.
template<class T,std::size_t Capacity> class NrWorkspaceCache {
    struct Entry {WorkspaceKey key; T value; std::uint64_t bytes;};
    std::array<std::optional<Entry>,Capacity> entries{};
    std::size_t count=0;
    std::uint64_t bytes=0,limit,evictions=0;
    void Erase(std::size_t i){
        bytes-=entries[i]->bytes;
        for(;i+1<count;++i)entries[i]=std::move(entries[i+1]);
        entries[--count].reset();
    }
public:
    explicit NrWorkspaceCache(std::uint64_t cap):limit(cap){}
    std::uint64_t Bytes()const{return bytes;}
    std::uint64_t Limit()const{return limit;}
    std::uint64_t Evictions()const{return evictions;}
    void Trim(std::uint64_t target){while(count && bytes>target){Erase(0);++evictions;}}
    std::optional<T> Take(const WorkspaceKey& key){
        for(std::size_t i=0;i<count;++i)if(entries[i]->key==key){
            auto value=std::move(entries[i]->value);Erase(i);return value;
        }
        return {};
    }
    template<class Drained> void Store(const WorkspaceKey& key,T value,std::uint64_t size,
                                      std::uint64_t headroom,Drained drained){
        const auto budget=std::min(limit,headroom);
        if(!size || size>budget || !drained())return;
        Take(key);
        Trim(budget-size);
        if(count==Capacity){Erase(0);++evictions;}
        entries[count++].emplace(Entry{key,std::move(value),size});bytes+=size;
    }
};
}
