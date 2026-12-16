#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <utility>

namespace EngineLab {
// A cooperative first-use handoff, not an external PSO cache. Each immutable
// application catalog is scoped to a particular live device and generation.
// The key must identify every state parameter and pinned shader unambiguously.
// Only successful owners call the builder. Builders receive the catalog's key.
// Keep this instance, its tickets' targets and dependencies alive until producers
// retire. A renderer retains the returned object through queue completion.
enum class Source { Engine, Helper };
enum class Decision {
    Granted, EnginePending, EngineReady, HelperPending, HelperReady, Closed, Unknown
};

template<class Key, class Object, std::size_t N> class Ownership {
    using Word=std::uint64_t;
    static_assert(std::atomic<Word>::is_always_lock_free);
    enum Phase : Word { Idle, EngineQueued, EngineBusy, EngineDone,
                        HelperQueued, HelperBusy, HelperDone, Taken };
    constexpr static Word Mask=7;
    struct Cell {
        std::atomic<Word> state{Idle};
        Object value{};
    };
    const std::array<Key,N> keys;
    std::array<Cell,N> cells{};
    std::atomic<bool> closing{false};

    std::size_t index(const Key& key) const {
        for(std::size_t i=0;i<N;++i) if(key==keys[i]) return i;
        return N;
    }
    static Decision reason(Word phase) noexcept {
        switch(phase & Mask) {
        case EngineQueued: case EngineBusy: return Decision::EnginePending;
        case EngineDone: return Decision::EngineReady;
        case HelperQueued: case HelperBusy: return Decision::HelperPending;
        case HelperDone: return Decision::HelperReady;
        default: return Decision::Closed;
        }
    }
public:
    class Ticket {
        friend class Ownership;
        const Ownership* home;
        std::size_t slot;
        Word reservation;
        Decision result;
        Ticket(Decision why,const Ownership* h=nullptr,std::size_t i=N,Word v=0)
            :home(h),slot(i),reservation(v),result(why) {}
    public:
        bool granted() const noexcept { return result==Decision::Granted; }
        Decision decision() const noexcept { return result; }
    };

    explicit Ownership(const std::array<Key,N>& catalog) : keys(catalog) {
        for(std::size_t i=0;i<N;++i)
            if(index(keys[i])!=i) throw std::invalid_argument("duplicate catalog key");
    }

    Ticket claim(const Key& key,Source origin) {
        const auto i=index(key);
        if(i==N) return Ticket(Decision::Unknown);
        if(closing.load()) return Ticket(Decision::Closed);
        auto& state=cells[i].state;
        auto old=state.load();
        if((old&Mask)!=Idle || old>=UINT64_MAX-Mask) return Ticket(reason(old));
        // A successful claim always changes the serial, including after a
        // cancellation or build failure. Delayed callbacks cannot steal it.
        const Word next=old+8+(origin==Source::Engine?EngineQueued:HelperQueued);
        if(!state.compare_exchange_strong(old,next)) return Ticket(reason(old));
        return Ticket(Decision::Granted,this,i,next);
    }

    bool cancel(const Ticket& t) noexcept {
        if(t.home!=this) return false;
        auto old=t.reservation;
        return cells[t.slot].state.compare_exchange_strong(old,t.reservation&~Mask);
    }

    template<class Builder> bool complete(const Ticket& t,Builder&& build) {
        if(t.home!=this || closing.load()) return false;
        auto& cell=cells[t.slot];
        Word old=t.reservation;
        const Word busy=old+1;
        if(!cell.state.compare_exchange_strong(old,busy)) return false;
        old=busy;
        try {
            if(!closing.load()) cell.value=build(keys[t.slot]);
            if(cell.value && cell.state.compare_exchange_strong(old,busy+1)) return true;
        } catch(...) {
            cell.value=Object{};
            cell.state.compare_exchange_strong(old,busy&~Mask);
            throw;
        }
        // A take during a build wins. If construction failed, leave the
        // original path open for a retry only while no demand has arrived.
        cell.value=Object{};
        old=busy;
        cell.state.compare_exchange_strong(old,busy&~Mask);
        return false;
    }

    // A single bounded lookup and exchange. No producer wait or spin.
    // Empty return always means use the application's original request path.
    Object take(const Key& key) {
        const auto i=index(key);
        if(i==N || closing.load()) return {};
        auto& cell=cells[i];
        const auto old=cell.state.exchange(Taken)&Mask;
        if(old==EngineDone || old==HelperDone) return std::move(cell.value);
        return {};
    }

    // Never recycle slots across a generation. Retired objects remain held
    // until all callers have exited and this catalog can be destroyed.
    void retire() noexcept {
        closing.store(true);
        for(auto& cell:cells) cell.state.exchange(Taken);
    }
};
} // namespace EngineLab
