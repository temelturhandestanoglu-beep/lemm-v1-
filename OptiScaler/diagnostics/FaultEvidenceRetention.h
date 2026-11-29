#pragma once
#include <algorithm>
#include <cstddef>
#include <utility>
#include <vector>

namespace Lemmylevni::Diagnostics::FaultEvidence::Maintenance
{
enum class Eligibility { Keep, Unknown, Terminated };
enum class Advance { More, End, Error };

// The caller already holds the first directory entry. Inspect at most 256 entries.
// A partial scan can still prove that a candidate has at least 16 newer terminated peers.
template<class Candidate,class Inspect,class Next,class Remove>
bool RetainRecent(Inspect inspect,Next next,Remove remove)
{
    std::vector<Candidate> dead;
    bool complete=true;
    for(unsigned i=0;i<256;++i){
        Candidate candidate{};
        const auto eligibility=inspect(candidate);
        if(eligibility==Eligibility::Terminated) dead.push_back(std::move(candidate));
        if(eligibility==Eligibility::Unknown) complete=false;
        const auto status=next();
        if(status==Advance::End) break;
        if(status==Advance::Error || i==255){complete=false;break;}
    }
    const auto newer=[](const Candidate& a,const Candidate& b){
        return a.birth!=b.birth?a.birth>b.birth:a.capture>b.capture;
    };
    std::sort(dead.begin(),dead.end(),newer);
    for(std::size_t i=16;i<dead.size();++i){
        // Ties at the boundary do not establish 16 strictly newer captures.
        if(!newer(dead[15],dead[i]) || !remove(dead[i])) complete=false;
    }
    return complete;
}
}
