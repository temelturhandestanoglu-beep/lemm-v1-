#pragma once
#include <atomic>
#include <cstdint>

// Timing-only research build. No DX12 object, bytecode, pointers to user data
// or stack addresses enter the journal. Each base Present stream owns a cursor.
// All qualifying completions are global to this process, not a single device.
namespace LemmyHitch::Spans {
enum class Api : unsigned char { Gfx, Compute, Stream, Alloc };
struct Event {
    uint64_t start, end;
    unsigned tid;
    Api api;
    bool success;
};
struct Counts {
    uint64_t n{},us{},slow{},lost{},stale{},failed{},gfx{},compute{},stream{},alloc{};
    uint64_t localPso{},localAlloc{},workerPso{},workerAlloc{},buckets[8]{};
};

template<unsigned N> class Journal {
    static_assert(N && (N&(N-1))==0 && std::atomic<uint64_t>::is_always_lock_free);
    struct Slot {
        std::atomic_flag taken=ATOMIC_FLAG_INIT;
        uint64_t owner{};
        Event event{};
    };
    Slot slots[N]{};
    std::atomic<uint64_t> issued{0};
public:
    uint64_t head() const noexcept { return issued.load(std::memory_order_acquire); }
    void push(Event e) noexcept {
        if(e.end<e.start || e.end-e.start<250) return;
        auto ticket=issued.fetch_add(1,std::memory_order_relaxed)+1;
        auto& cell=slots[ticket&(N-1)];
        // A writer never waits on a rendering thread, nor vice versa. Readers
        // see a lost ticket when a slot is busy, overwritten or not ready.
        if(cell.taken.test_and_set(std::memory_order_acquire)) return;
        if(cell.owner<ticket) {
            cell.event=e;
            cell.owner=ticket;
        }
        cell.taken.clear(std::memory_order_release);
    }
    template<typename F>
    void drain(uint64_t& from,uint64_t stop,uint64_t& lost,F receive) noexcept {
        if(stop-from>N) {
            lost+=stop-from-N;
            from=stop-N;
        }
        while(from!=stop) {
            ++from;
            auto& cell=slots[from&(N-1)];
            if(cell.taken.test_and_set(std::memory_order_acquire)) { ++lost; continue; }
            const auto copy=cell.event;
            const bool valid=cell.owner==from;
            cell.taken.clear(std::memory_order_release);
            if(valid) receive(copy);
            else ++lost;
        }
    }
};

struct Tracker {
    const void* chain=nullptr;
    unsigned owner=0,fps=0;
    uint64_t previous=0,cursor=0;
    Counts pending{},done{};
    template<unsigned N>
    bool advance(Journal<N>& log,const void* source,uint64_t now,unsigned tid,unsigned target) noexcept {
        const auto stop=log.head();
        if(!source || !tid || target<10 || target>500 || source!=chain || owner!=tid ||
           target!=fps || previous>=now) {
            cursor=stop;
            previous=now;
            chain=source;
            owner=tid;
            fps=target;
            pending={};
            return false;
        }
        const auto interval=now-previous;
        const bool late=interval>1500000u/fps;
        auto& s=pending;
        bool localP=false,localA=false,workerP=false,workerA=false;
        log.drain(cursor,stop,s.lost,[&](Event e) noexcept {
            // A crossing call belongs to its completion window only. Reject
            // publication races on either side instead of moving a hitch.
            if(e.end<=previous || e.end>now) { ++s.stale; return; }
            if(!e.success) { ++s.failed; return; }
            switch(e.api) {
            case Api::Gfx: ++s.gfx; break;
            case Api::Compute: ++s.compute; break;
            case Api::Stream: ++s.stream; break;
            case Api::Alloc: ++s.alloc; break;
            }
            if(e.api==Api::Alloc) (e.tid==tid?localA:workerA)=true;
            else (e.tid==tid?localP:workerP)=true;
        });
        previous=now;
        ++s.n;
        s.us+=interval;
        ++s.buckets[4*unsigned(late)+2*unsigned(localA||workerA)+unsigned(localP||workerP)];
        if(late) {
            ++s.slow;
            s.localPso+=localP;
            s.localAlloc+=localA;
            s.workerPso+=workerP;
            s.workerAlloc+=workerA;
        }
        if(s.n<512 && s.us<10000000) return false;
        done=s;
        pending={};
        return true;
    }
};

inline constinit std::atomic<unsigned> generation{0}; // even when inactive
inline constinit Journal<1024> events{};
inline thread_local Tracker base{};
} // namespace LemmyHitch::Spans

#include <cstdio>
namespace LemmyHitch::Spans {
template<class Sink> inline void report(const Counts& s,unsigned tid,unsigned fps,Sink emit) {
    // The format is also consumed by asd/measure/span_review.py.
    const auto& b=s.buckets;
    char out[1024];
    auto u=[](uint64_t value){return static_cast<unsigned long long>(value);};
    const int length=std::snprintf(out,sizeof(out),
        "LemmySpan v=1 tid=%u fps=%u n=%llu us=%llu slow=%llu lost=%llu stale=%llu failed=%llu "
        "gfx=%llu compute=%llu stream=%llu alloc=%llu localPso=%llu localAlloc=%llu "
        "workerPso=%llu workerAlloc=%llu buckets=%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu",
        tid,fps,u(s.n),u(s.us),u(s.slow),u(s.lost),u(s.stale),u(s.failed),u(s.gfx),u(s.compute),
        u(s.stream),u(s.alloc),u(s.localPso),u(s.localAlloc),u(s.workerPso),u(s.workerAlloc),
        u(b[0]),u(b[1]),u(b[2]),u(b[3]),u(b[4]),u(b[5]),u(b[6]),u(b[7]));
    if(length>0 && static_cast<unsigned>(length)<sizeof(out)) emit(out);
}
} // namespace LemmyHitch::Spans
