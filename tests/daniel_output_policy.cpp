#include "../OptiScaler/dlssnr/amd/DanielOutputPolicy.h"
#include "../OptiScaler/dlssnr/amd/NrColourGuardState.h"
#include <cstdlib>
#include <iostream>
#include <limits>
#include <stdexcept>
using namespace AmdPreSr::DanielOutput;
static unsigned checks=0;
static void Require(bool ok, const char* why) { ++checks;if (!ok) { std::cerr << why << '\n'; std::exit(1); } }
int main()
{
    NrFrameReceipt r{};r.cookie=5;r.contextGeneration=2;r.listIdentity=10;r.queueIdentity=20;
    r.ReturnedDispatch(0);r.sourceSubstituted=r.copyRecorded=true;
    const auto id=Identity(r,30,3,4,10,20);
    Require(id.Valid(30),"fresh exact current output rejected");
    Require(!Identity(r,30,3,5,10,20).Valid(30),"replayed output accepted");
    Require(!Identity(r,30,3,6,10,20).Valid(30),"older output accepted");
    Require(!Identity(r,30,3,4,11,20).Valid(30),"foreign recording accepted");
    Require(!Identity(r,30,3,4,10,21).Valid(30),"foreign queue accepted");
    Require(!Identity(r,0,3,4,10,20).Valid(0),"missing owner accepted");
    Require(!Identity(r,30,0,4,10,20).Valid(30),"missing source epoch accepted");
    for (int missing=0; missing<4; ++missing) {
        auto invalid=r;
        if(missing==0)invalid.apiAccepted=false;
        if(missing==1)invalid.sourceSubstituted=false;
        if(missing==2)invalid.copyRecorded=false;
        if(missing==3)invalid.mustDiscard=true;
        Require(!Identity(invalid,30,3,4,10,20).Valid(30),"incomplete or discarded output accepted");
    }
    Continuity c;c.Commit(id,100,true);auto next=id;++next.frame;
    Require(c.CanBlend(next,110,true,false),"adjacent submitted public output rejected");
    Require(!c.CanBlend(next,110,false,false),"invalid guides accepted");
    Require(!c.CanBlend(next,110,true,true),"reset ignored");
    Require(!c.CanBlend(next,99,true,false),"clock reversal accepted");
    Require(!c.CanBlend(next,350,true,false),"stale history accepted");
    Require(!c.CanBlend(id,110,true,false),"same image replay accepted");
    auto skipped=next;++skipped.frame;Require(!c.CanBlend(skipped,110,true,false),"skipped image history accepted");
    for(int field=0;field<4;++field){auto foreign=next;
        if(field==0)++foreign.context;if(field==1)++foreign.contextGeneration;
        if(field==2)++foreign.modelGeneration;if(field==3)++foreign.settingsGeneration;
        Require(!c.CanBlend(foreign,110,true,false),"foreign history epoch accepted");}
    c.Commit(id,100,false);Require(!c.CanBlend(next,110,true,false),"unsubmitted image advanced history");
    c.Commit({},100,true);Require(!c.CanBlend(next,110,true,false),"invalid identity advanced history");
    struct Owner {int discarded=0;void DiscardRecorded(int*){++discarded;}} owner;
    int list=0;
    {UnsubmittedRecording<Owner,int> guard{&owner,&list};}
    Require(owner.discarded==1,"unsubmitted scope retained recording");
    {UnsubmittedRecording<Owner,int> guard{&owner,&list};guard.escaped=true;}
    Require(owner.discarded==1,"submitted recording discarded");
    try {UnsubmittedRecording<Owner,int> guard{&owner,&list};throw std::runtime_error("before Execute");}catch(const std::exception&){}
    Require(owner.discarded==2,"pre-submit exception retained recording");
    try {UnsubmittedRecording<Owner,int> guard{&owner,&list};guard.escaped=true;throw std::runtime_error("partial Execute");}catch(const std::exception&){}
    Require(owner.discarded==2,"uncertain submission discarded");
    {UnsubmittedRecording<Owner,int> guard{&owner,&list};guard.escaped=true;guard.escaped=false;}
    Require(owner.discarded==3,"proven no-forwarding refusal retained recording");
    using namespace AmdPreSr::NrColourGuard;
    GateInput gate;gate.neural=gate.requested=gate.identityValid=true;
    gate.publicOutput=gate.publicOutputAdmitted=true;
    Require(!gate.modelRecorded&&!gate.modelAdmitted,"transport setup invented model evidence");
    Require(Classify(gate)==Gate::PublicOutputEligible,"public image could not use requested colour guard");
    gate.publicOutputAdmitted=false;Require(Classify(gate)==Gate::WaitingForPublicOutput,"unadmitted image colour corrected");
    gate.publicOutputAdmitted=true;gate.identityValid=false;
    Require(Classify(gate)==Gate::WaitingForPublicOutput,"foreign colour identity accepted");
    gate.identityValid=true;gate.supported=false;Require(Classify(gate)==Gate::Unsupported,"unsupported transport corrected");
    gate.supported=true;gate.publicOutput=false;Require(Classify(gate)==Gate::WaitingForModel,"Mochizuki proof bypassed");
    gate.publicOutput=true;gate.requested=false;Require(Classify(gate)==Gate::Off,"disabled colour guard enabled");
    std::cout << "PASS " << checks << " public-output identity/continuity/lifetime/colour controls; no model inference measured\n";
}
