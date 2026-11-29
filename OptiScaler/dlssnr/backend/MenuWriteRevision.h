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
    std::atomic<uint64_t> writerAdvances{0},watcherAfter{0};
    std::atomic<bool> watcherClaimed{false};
    uint64_t Generation() const { return initial+writerAdvances.load()+(watcherAfter.load()>initial?1:0); }
};

class MenuWriteRevision {
    struct Offer {
        std::shared_ptr<MenuWriteProof> proof;
        std::filesystem::path source;
        std::string document;
        uint64_t startEpoch;
    };
    inline static std::atomic<std::shared_ptr<const Offer>> offered;
    struct Capture { std::shared_ptr<MenuWriteProof> proof; bool watcher; };
    inline static thread_local Capture active{{},false};
    Capture previous;
    MenuWriteRevision(std::shared_ptr<MenuWriteProof> proof,bool watcher) : previous(std::move(active)) {
        active={std::move(proof),watcher};
    }
public:
    explicit MenuWriteRevision(std::shared_ptr<MenuWriteProof> proof) : MenuWriteRevision(std::move(proof),false) {}
    ~MenuWriteRevision() { active=std::move(previous); }
    MenuWriteRevision(const MenuWriteRevision&)=delete;

    static void OfferDocument(const std::shared_ptr<MenuWriteProof>& proof,const std::filesystem::path& source,
                              const std::string& document,uint64_t startEpoch) {
        offered.store(std::make_shared<const Offer>(Offer{proof,source,document,startEpoch}));
    }
    static MenuWriteRevision Watcher(const std::filesystem::path& source,
            const std::string* original,const std::string& document,uint64_t readStart,uint64_t readEnd) {
        auto offer=offered.load();
        if(!original || !offer || source!=offer->source || readStart>readEnd ||
           readStart<offer->startEpoch-1 || readEnd<offer->startEpoch || readEnd>offer->startEpoch+1 ||
           document!=offer->document || *original!=offer->proof->original ||
           offer->proof->watcherClaimed.exchange(true))return MenuWriteRevision(nullptr,true);
        return MenuWriteRevision(offer->proof,true);
    }
    static void Advanced(uint64_t before) noexcept {
        // Count actual successful CAS transitions. Concurrent deliveries can finish
        // out of order. Any unrelated advance leaves the computed revision behind.
        if(!active.proof || before==UINT64_MAX || before<active.proof->initial)return;
        if(active.watcher)active.proof->watcherAfter.store(before+1);
        else ++active.proof->writerAdvances;
    }
};
}

