// Game labels select test fixtures only. No game was run to produce these observations.
// Each row is an independently specified policy expectation, not a quality label.
#include <menu/GameAdviceTrial.h>
#include <cassert>
#include <iostream>
#include <array>
#include <map>
#include <string_view>
using namespace GameAdvice;
enum class Signal { Host9, HostGi, Off, AbsentDepth, Pre, Post, Padded, Hdr, Linear, NoTiming, Slow,
                    Foveated, Fallback, Locked, UnknownAPI, AlternativeGPU, Current, Real };
struct Row { std::string_view group; Signal signal; Stop stop; Field expected = Field::None; };
using enum Signal;
constexpr Row rows[] = {
    {"CoD2",Host9,Stop::None},{"CoD2",Foveated,Stop::Guides},
    {"WaW",Host9,Stop::None},{"WaW",Off,Stop::Waiting},
    {"AC IV",HostGi,Stop::None},{"AC IV",Current,Stop::None},
    {"Black Flag Resynced",AbsentDepth,Stop::Guides},{"Black Flag Resynced",Pre,Stop::None,Field::Power},
    {"Cronos",Padded,Stop::Dimensions},{"Cronos",Slow,Stop::None},{"Cronos",Pre,Stop::None,Field::Power},
    {"Witcher 3",Post,Stop::None,Field::Power},{"Witcher 3",Padded,Stop::Dimensions},
    {"RE Engine",Linear,Stop::Colour},{"RE Engine",Hdr,Stop::None,Field::Power},
    {"RE Engine",Fallback,Stop::Network},{"RE Engine",Locked,Stop::None},
    {"Unknown",UnknownAPI,Stop::Route},{"Unknown",NoTiming,Stop::None},{"Unknown",AlternativeGPU,Stop::Network},
    {"Unknown",Pre,Stop::None,Field::Power},{"Unknown",Real,Stop::None,Field::Pass},
};
struct ResultRow { Field decision, compatible; };
ResultRow simulate(Row row, bool redact)
{
    View v {};
    v.generation=v.model.epoch=13;
    v.model.frames=120; v.model.optimized=1; v.model.pass=7;
    v.valid=v.modelKnown=true;
    auto& f=v.frame;
    f.path=Path::Before; f.realDepth=f.motion=true;
    f.width=1705; f.height=960;
    Conditions c {};
    c.upscaler=1; c.api=c.origin=2;
    c.renderW=f.width; c.renderH=f.height; c.outputW=2560; c.outputH=1440;
    c.focus=c.runtime=true; c.device=1; c.vram=16ull<<30;
    c.input=c.output=Colour::SDR;
    Choice a {};
    a.on=a.silver=a.aco=a.temporal=true;
    a.mode=a.passes=1; a.power=3; a.amount=1;
    Timing cost{16,19,5625,0,LemmyBench222::Source::Xe};
    unsigned locks=0;
    switch(row.signal)
    {
    case Host9: case HostGi: case Off: case Foveated:
        c.host=c.bridge=true; c.upscaler=0; c.api=1; c.origin=row.signal==HostGi?102:101;
        f.path=Path::Present; f.stream=45; f.realDepth=false; f.foveated=row.signal==Foveated;
        f.width=c.renderW=c.outputW; f.height=c.renderH=c.outputH;
        a.on=row.signal!=Off; cost={}; break; // no game input clock on host
    case AbsentDepth: f.realDepth=false; break;
    case Post: f.path=Path::After; f.width=c.outputW; f.height=c.outputH; c.api=c.origin=1; break;
    case Padded: c.renderW=1708; break;
    case Linear: c.output=Colour::Linear; break;
    case Hdr: c.output=c.input=Colour::HDR; break;
    case Fallback: v.model.optimized=0; break;
    case AlternativeGPU: v.model.architecture=2; v.model.optimized=0; break;
    case Locked: locks=Bit(Field::Power); break;
    case NoTiming: cost={}; break;
    case Slow: cost.gaps=4; break;
    case Current: a.power=2; break;
    case UnknownAPI: c.origin=0; break;
    case Real: a.mode=0; a.power=2; v.model.pass=1; break;
    case Pre: break;
    }
    Series series;
    bool stable=false;
    for(unsigned i=1;i<=3;++i)
    {
        f.Confirm(Result(true,true,false,i,i,i,0));
        v.stamp=v.model.when=200*i;
        stable=series.Observe(v,v.stamp,0);
    }
    auto scene=Describe(v,c,redact ? 0 : std::hash<std::string_view>{}(row.group));
    auto stop=Check(v,scene.conditions,a,600,stable);
    assert(stop==row.stop);
    const auto proposal=Suggest(stop,a,locks,cost);
    assert(proposal.field==row.expected);
    const Edit e=a.Sade()?Edit{Field::Power,2.f}:Edit{Field::Pass,1.f};
    return {proposal.field,stop==Stop::None && Allowed(a,locks,e) ? e.field : Field::None};
}
int main()
{
    // Hold out complete games. The only learned baseline memorizes recommendations by title.
    // No thresholds or title exclusions are fitted to the signals.
    struct Count { unsigned hit=0, falseOffer=0, missed=0, kept=0; };
    std::array<Count,4> totals {};
    constexpr std::string_view groups[]={"Unknown","CoD2","WaW","AC IV","Black Flag Resynced","Cronos","Witcher 3","RE Engine"};
    unsigned tested=0;
    for(auto game:groups)
    {
        std::map<std::string_view, Field> table;
        for(auto train:rows)
            if(train.group!=game) table[train.group]=train.expected;
        unsigned offers=0, kept=0;
        for(auto row:rows)
        {
            if(row.group!=game) continue;
            const auto it=table.find(row.group);
            const auto memorized=it==table.end() ? Field::None : it->second;
            auto actual=simulate(row,false);
            assert(simulate(row,true).decision==actual.decision);
            const auto all=std::array{memorized, row.signal==Real ? Field::Pass : Field::Power, actual.compatible, actual.decision};
            for(unsigned i=0;i<all.size();++i)
            {
                auto& n=totals[i];
                if(all[i]==Field::None) row.expected==Field::None ? ++n.kept : ++n.missed;
                else all[i]==row.expected ? ++n.hit : ++n.falseOffer;
            }
            actual.decision==Field::None ? ++kept : ++offers;
            ++tested;
        }
        std::cout<<game<<" comparisons="<<offers<<" keep="<<kept<<"\n";
    }
    for(auto n:totals)
        std::cout<<"offers="<<n.hit<<" false="<<n.falseOffer<<" missed="<<n.missed<<" kept="<<n.kept<<"\n";
    assert(tested==std::size(rows) && totals[3].hit && totals[3].kept && !totals[3].falseOffer && !totals[3].missed);
    std::cout<<"PASS "<<tested<<" synthetic scenarios, name masking and whole-game holdout\n";
}
