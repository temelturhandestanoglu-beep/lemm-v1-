// One independent D3D12 scene per process, only this application's 12 immutable
// recipes. Neither OS caches nor engine settings are read or modified by us.
#define ENGINE_SCENE_FIXTURE
#include "pipeline_warp.cpp"
#include "first.h"
#include <atomic>
#include <thread>
#include <algorithm>
#include <cstdint>

using U64 = unsigned long long;
static U64 ns(Clock::time_point a, Clock::time_point b) {
    return static_cast<U64>(std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count());
}
static U64 cycles(bool process) {
    ULONG64 value{};
    require(process ? QueryProcessCycleTime(GetCurrentProcess(), &value)
                    : QueryThreadCycleTime(GetCurrentThread(), &value), "cycle counter");
    return value;
}

// Produce the same CPU height map and its full mip pyramid in every arm.
// This models a loading job, not an extra job a mod would ask a game to do.
struct Terrain {
    unsigned side;
    std::vector<uint32_t> image;
    explicit Terrain(unsigned n) : side(n), image(2*n*n) {}
    uint32_t generate() {
        if (!side) return 0;
        uint32_t seed = 9070;
        for (unsigned i=0; i<side*side; ++i) {
            seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
            image[i] = seed >> 16;
        }
        unsigned base = 0;
        for (unsigned width=side; width>1; width/=2) {
            const unsigned next = base + width*width;
            for (unsigned y=0; y<width; y+=2) for (unsigned x=0; x<width; x+=2) {
                const auto p = base + y*width + x;
                image[next+(y/2)*(width/2)+x/2] =
                    (image[p]+image[p+1]+image[p+width]+image[p+width+1]+2)/4;
            }
            base = next;
        }
        return image[base];
    }
};

static std::vector<unsigned> decode(const std::string& s) {
    std::vector<unsigned> ids;
    if (s == "-") return ids;
    unsigned seen = 0;
    for (char c : s) {
        const auto i = std::string("0123456789ab").find(c);
        require(i < Count && !(seen & (1u<<i)), "unknown or repeated fixture ID");
        ids.push_back(static_cast<unsigned>(i));
        seen |= 1u << i;
    }
    return ids;
}
struct Background {
    Stats stats;
    unsigned issued = 0;
    U64 cycles = 0;
    bool failed = false;
};

int main(int argc, char** argv) try {
    require(argc == 5, "mode, side, ranked IDs and demand IDs required");
    const std::string mode = argv[1];
    const auto side = static_cast<unsigned>(std::stoul(argv[2]));
    const auto plan = decode(argv[3]);
    const auto route = decode(argv[4]);
    require(side == 0 || side == 256 || side == 1024, "size");
    require(route.size()==6, "unexpected route");
    require(mode=="direct" || mode=="early" || mode=="normal" || mode=="all1" || mode=="all4", "mode");
    const bool limited = mode=="early" || mode=="normal";
    const unsigned limit = !side || mode=="direct" ? 0u :
        (std::min)(limited ? 6u : Count, static_cast<unsigned>(plan.size()));
    const auto workers = (std::min)(limit, mode=="all4" ? 4u : 1u);

    Lab lab;
    Terrain terrain(side);
    check(lab.allocator->Reset());
    check(lab.list->Reset(lab.allocator.Get(),nullptr));
    EngineLab::First<State,Count> pending;
    std::atomic<unsigned> cursor{0}, inside{0}, peak{0};
    std::array<Background,4> bg{};
    std::array<State,6> live{};
    std::array<std::jthread,4> threads{};
    Stats front;
    unsigned mask=0, prepared=0, duplicate=0, graphics=0;
    U64 demand=0, worst=0, first=0, firstFromStart=0;
    const auto before = cycles(true);
    const auto begin = Clock::now();
    for (unsigned j=0; j<workers; ++j) threads[j] = std::jthread([&,j] {
        try {
            auto& item = bg[j];
            require(SetThreadPriority(GetCurrentThread(),mode=="normal" ? THREAD_PRIORITY_NORMAL :
                    THREAD_PRIORITY_BELOW_NORMAL)!=FALSE,"priority");
            const auto t = cycles(false);
            for (;;) {
                const unsigned ix = cursor.fetch_add(1);
                if (ix >= limit) break;
                if (!pending.prepare(plan[ix],[&](unsigned id) {
                    auto concurrent = ++inside;
                    auto high = peak.load();
                    while (high < concurrent && !peak.compare_exchange_weak(high,concurrent)) {}
                    auto result = lab.make(Recipe{id},item.stats);
                    item.issued |= 1u << id;
                    --inside;
                    return result;
                })) break;
            }
            item.cycles = cycles(false) - t;
        } catch (...) { bg[j].failed = true; }
    });

    const auto startedLoad = Clock::now();
    const auto mip = terrain.generate();
    pending.close(); // no new background jobs admitted after this point
    const auto loaded = Clock::now();
    for (unsigned k=0; k<route.size(); ++k) {
        const auto id = route[k];
        const auto t = Clock::now();
        auto ready = pending.take(id);
        if (ready) ++prepared;
        else ready = lab.make(Recipe{id},front);
        const auto now = Clock::now();
        const auto dt = ns(t,now);
        if (!k) { first=dt; firstFromStart=ns(begin,now); }
        demand += dt;
        worst = (std::max)(worst,dt);
        mask |= 1u << id;
        graphics += id < 8;
        live[k] = std::move(ready);
        lab.issue(Recipe{id},live[k]);
    }
    const auto recorded = Clock::now();
    const auto processCycles = cycles(true)-before;
    lab.submit();
    const auto submitted = Clock::now();
    // No join on the first-use path. Measure cleanup only after submission.
    U64 workerCycles=0;
    unsigned created=0, issued=0;
    for (unsigned j=0; j<workers; ++j) {
        threads[j].join();
        require(!bg[j].failed,"worker error");
        created += bg[j].stats.creates;
        require(!(issued & bg[j].issued),"duplicate producer");
        issued |= bg[j].issued;
        workerCycles += bg[j].cycles;
    }
    const auto retired = Clock::now();
    require(prepared<=created && created<=limit && front.creates+prepared==6 &&
            !inside && peak.load()<=workers, "work accounting");
    for (auto id : route) duplicate += (issued >> id) & 1u;
    require(duplicate >= prepared,"hit without creation");
    duplicate -= prepared;
    lab.verify(front,mask,true);
    require(front.pixels==graphics*W*H && front.values==6-graphics,"readback coverage");
    std::printf("SCENE workers=%u limit=%u created=%u hits=%u direct=%u peak=%u race=%u "
                "load_ns=%llu entry_ns=%llu first_ns=%llu first_total_ns=%llu demand_ns=%llu "
                "worst_ns=%llu record_ns=%llu submit_ns=%llu cleanup_ns=%llu worker_cycles=%llu process_cycles=%llu "
                "pixels=%u values=%u mip=%u seen=%u issued=%u\n",
                workers,limit,created,prepared,front.creates,peak.load(),duplicate,
                ns(startedLoad,loaded),ns(begin,loaded),first,firstFromStart,demand,worst,
                ns(begin,recorded),ns(begin,submitted),ns(submitted,retired),workerCycles,processCycles,
                front.pixels,front.values,mip,mask,issued);
    return 0;
} catch (const std::exception& e) {
    std::printf("SCENE FAIL %s\n",e.what());
    return 1;
}
