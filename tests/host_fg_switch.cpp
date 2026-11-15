#include <cassert>
#include <iostream>
#include <string>
#include <vector>
#include <framegen/HostFgSwitch.h>
using namespace HostFgSwitch;
int main()
{
    Mailbox box;
    Selection old{1,3,0,""}, next{1,2,5,"ANR"};
    assert(!box.Queue(old,next)); // Native/old helper cannot request a live transition.
    assert(!box.Observe(100,1));
    assert(box.Queue(old,old)&&!box.Take());
    assert(box.Queue(old,next)&&box.Queue(old,old));
    assert(!box.Take()&&box.GetStatus()==Status::Idle);
    assert(box.Queue(old,next));
    auto stale=box.Observe(100,2);assert(stale&&stale->before==old&&!box.Take());
    assert(box.Queue(old,next));
    stale=box.Observe(200,2);assert(stale&&!box.Take());
    assert(box.Queue(old,next));auto ticket=box.Take();assert(ticket&&ticket->owner==200);
    assert(!box.Queue(old,next)); // A second menu callback cannot race a running transaction.
    box.Finish(*ticket,Status::Applied);assert(box.GetStatus()==Status::Applied);
    assert(box.Queue(next,old));auto reverse=box.Take();assert(reverse&&reverse->serial>ticket->serial);
    box.Finish(*ticket,Status::Failed);assert(box.GetStatus()==Status::Applying); // Old completion cannot overwrite it.
    box.Finish(*reverse,Status::RolledBack);
    for(int failure=0;failure<7;++failure)
    {
        std::vector<std::string> calls;
        auto step=[&](const char* name,bool ok){calls.emplace_back(name);return ok;};
        const auto result=Transition([&]{return step("prepare",failure!=1);},
            [&]{return step("retire",failure!=2);},[&]{return step("candidate",failure==0);},
            [&]{return step("cleanup",failure!=5);},[&]{return step("rollback",failure==3);},
            [&]{return step("plain",failure!=6);});
        if(failure==0){assert(result==Status::Applied&&calls.size()==3);}
        if(failure==1){assert(result==Status::Kept&&calls.size()==1);}
        if(failure==2){assert(result==Status::Kept&&calls.size()==2);}
        if(failure==3){assert(result==Status::RolledBack&&calls.back()=="rollback");}
        if(failure==4){assert(result==Status::Passthrough&&calls.back()=="plain");}
        if(failure==5){assert(result==Status::Failed&&calls.back()=="cleanup");}
        if(failure==6){assert(result==Status::Failed&&calls.back()=="plain");}
    }
    std::cout<<"host request identity, stale completion and bounded transition outcomes: passed\n";
}
