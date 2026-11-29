#pragma once
#include <atomic>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <string>

namespace DlssNr::LemmylevniControls {
// A menu-only receipt. The route gate still invalidates on every original call.
struct MenuWriteProof {
    MenuWriteProof(uint64_t generation,const std::string& document) : initial(generation),original(document) {}
    const uint64_t initial;
    const std::string original;
    std::atomic<uint64_t> advances{0};
    std::atomic<bool> watcherClaimed{false};
    uint64_t Generation() const { return initial+advances.load(); }
};

class MenuWriteRevision {
    struct Offer {
        std::shared_ptr<MenuWriteProof> proof;
        std::filesystem::path source;
        std::string document;
        uint64_t startEpoch;
    };
    inline static std::atomic<std::shared_ptr<const Offer>> offered;
    inline static thread_local std::shared_ptr<MenuWriteProof> active;
    std::shared_ptr<MenuWriteProof> previous;
public:
    explicit MenuWriteRevision(std::shared_ptr<MenuWriteProof> proof) : previous(std::move(active)) { active=std::move(proof); }
    ~MenuWriteRevision() { active=std::move(previous); }
    MenuWriteRevision(const MenuWriteRevision&)=delete;

    static void OfferDocument(const std::shared_ptr<MenuWriteProof>& proof,const std::filesystem::path& source,
                              const std::string& document,uint64_t startEpoch) {
        offered.store(std::make_shared<const Offer>(Offer{proof,source,document,startEpoch}));
    }
    static std::shared_ptr<MenuWriteProof> ClaimWatcher(const std::filesystem::path& source,
            const std::string* original,const std::string& document,uint64_t readStart,uint64_t readEnd) {
        auto offer=offered.load();
        if(!original || !offer || source!=offer->source || readStart>readEnd ||
           readStart<offer->startEpoch-1 || readEnd<offer->startEpoch || readEnd>offer->startEpoch+1 ||
           document!=offer->document || *original!=offer->proof->original ||
           offer->proof->watcherClaimed.exchange(true))return {};
        return offer->proof;
    }
    static void Advanced(uint64_t before) noexcept {
        // Count actual successful CAS transitions. Concurrent deliveries can finish
        // out of order. Any unrelated advance leaves the computed revision behind.
        if(active && before!=UINT64_MAX && before>=active->initial)++active->advances;
    }
};
}

