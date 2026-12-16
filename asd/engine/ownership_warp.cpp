// Cooperative application-only PSO handoff. The application announces exact
// keys before preparation and takes a result at first use. No foreign handles.
#define ENGINE_SCENE_FIXTURE
#include "pipeline_warp.cpp"
#include "ownership.h"
#include <optional>

namespace {
using EngineLab::Decision;
using EngineLab::Source;

// For this closed fixture, a recipe ID specifies every fixed field of
// Lab::graphics/compute including the exact target format and sample count.
// Each live Lab pins its device, root, and immutable shader blobs. Pointer
// identity never escapes this process or the lifetime of that generation.
struct Key {
    unsigned build,generation;
    ID3D12Device1* device;
    ID3D12RootSignature* root;
    ID3DBlob* vertex;
    ID3DBlob* effect;
    Recipe recipe;
    bool operator==(const Key&) const = default;
};
Key key(const Lab& lab,unsigned i,unsigned generation) {
    const Recipe r{i};
    return {1,generation,lab.d.Get(),lab.root.Get(),r.compute()?nullptr:lab.vs.Get(),
            (r.compute()?lab.cs:lab.ps)[r.effect()].Get(),r};
}
using Table=EngineLab::Ownership<Key,State,Count>;
using Keys=std::array<Key,Count>;

struct Sample {
    Stats engine,helper,front;
    unsigned skippedReady=0,skippedPending=0,canceled=0,late=0;
    unsigned total() const { return engine.creates+helper.creates+front.creates; }
    void print(const char* mode,unsigned overlap) const {
        std::printf("OWNERSHIP mode=%s overlap=%u engine=%u helper=%u direct=%u total=%u "
                    "ready_skips=%u pending_skips=%u canceled=%u late=%u pixels=%u values=%u\n",
                    mode,overlap,engine.creates,helper.creates,front.creates,total(),
                    skippedReady,skippedPending,canceled,late,front.pixels,front.values);
    }
};

Sample run(unsigned overlap,bool coordinated,unsigned generation,bool edge=false) {
    Lab lab;
    check(lab.allocator->Reset());
    check(lab.list->Reset(lab.allocator.Get(),nullptr));
    Keys keys{};
    for(unsigned i=0;i<Count;++i) keys[i]=key(lab,i,generation);
    Table table(keys);
    Sample out;
    // Permute to include graphics, compute and format siblings in both paths.
    constexpr unsigned order[]={0,8,4,9,5,1,2,3,6,10,7,11};
    const unsigned ready=(overlap+1)/2;
    std::array<State,Count> engine{},helper{},live{};
    std::array<std::optional<Table::Ticket>,Count> tickets{};
    auto make=[&](const Key& k,Stats& counter) {
        require(k==key(lab,k.recipe.id,generation),"catalog changed");
        return lab.make(k.recipe,counter);
    };
    auto completeEngine=[&](unsigned id){
        if(!coordinated) engine[id]=make(keys[id],out.engine);
        else require(table.complete(*tickets[id],[&](const Key& k){return make(k,out.engine);}),
                     "engine publication");
    };
    for(unsigned n=0;n<overlap;++n) {
        const auto id=order[n];
        if(coordinated) {
            tickets[id]=table.claim(keys[id],Source::Engine);
            require(tickets[id]->granted(),"engine reservation");
        }
        if(n<ready) completeEngine(id);
    }
    // Controlled cancellation before the engine starts one scheduled job.
    if(edge) {
        const auto id=order[overlap];
        auto old=table.claim(keys[id],Source::Engine);
        require(table.claim(keys[id],Source::Helper).decision()==Decision::EnginePending &&
                table.cancel(old),"cancel scheduled engine job");
        ++out.canceled;
        tickets[id]=old;
    }
    for(unsigned id=0;id<Count;++id) {
        if(!coordinated) {
            helper[id]=make(keys[id],out.helper);
            continue;
        }
        auto ticket=table.claim(keys[id],Source::Helper);
        if(ticket.decision()==Decision::EngineReady) { ++out.skippedReady; continue; }
        if(ticket.decision()==Decision::EnginePending) { ++out.skippedPending; continue; }
        require(ticket.granted(),"unexpected helper state");
        if(edge && id==order[overlap])
            require(!table.complete(*tickets[id],[&](const Key& k){return make(k,out.engine);}),
                    "canceled owner stole helper lease");
        if(edge && id==10) {
            // Force demand during an uninterruptible builder. Controlled
            // interleaving without simulating time or stalling the renderer.
            bool published=table.complete(ticket,[&](const Key& k){
                auto stale=make(k,out.helper);
                require(!table.take(k),"unfinished state handed out");
                live[id]=make(k,out.front);
                return stale;
            });
            require(!published && !table.take(keys[id]),"late state won");
            ++out.late;
        } else {
            require(table.complete(ticket,[&](const Key& k){return make(k,out.helper);}),
                    "helper publication");
        }
    }
    for(unsigned n=ready;n<overlap;++n) completeEngine(order[n]);
    for(unsigned id=0;id<Count;++id) {
        if(!coordinated) live[id]=engine[id]?engine[id]:helper[id];
        else if(!live[id]) live[id]=table.take(keys[id]);
        require(bool(live[id]),"missing first use");
        lab.issue(Recipe{id},live[id]);
    }
    lab.submit();
    table.retire();
    lab.verify(out.front,(1u<<Count)-1u,true);
    require(out.front.pixels==8*W*H && out.front.values==4,"bad output");
    require(out.engine.creates==overlap &&
            out.helper.creates==(coordinated?Count-overlap:Count) &&
            out.front.creates==unsigned(edge) &&
            out.skippedReady==(coordinated?ready:0) &&
            out.skippedPending==(coordinated?overlap-ready:0),"wrong ownership counts");
    out.print(edge?"canceled_late":coordinated?"cooperative":"independent",overlap);
    return out;
}
} // namespace

int main() try {
    unsigned independent=0,cooperative=0,generation=0;
    for(unsigned overlap:{0u,7u,12u}) {
        independent+=run(overlap,false,++generation).total();
        cooperative+=run(overlap,true,++generation).total();
    }
    auto forced=run(7,true,++generation,true);
    require(independent==55 && cooperative==36 && forced.total()==13 &&
            forced.canceled==1 && forced.late==1,"incorrect trial");
    std::puts("OWNERSHIP PASS WARP comparisons=3 independent=55 cooperative=36 avoided=19 "
              "forced_late_extra=1 pixels=1792 values=28 game=0 hardware=0");
    return 0;
} catch(const std::exception& e) {
    std::printf("OWNERSHIP FAIL %s\n",e.what());
    return 1;
}
