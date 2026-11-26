#include "dx9_exchange.h"
#include <iostream>
#include <string>
using namespace dx9wire;
using namespace Fixture;

int main(int argc, char** argv)
{
    std::string test = argv[1];
    Exchange exchange;
    const FrameLifecycle::FrameIdentity identity{824, 181, 205, 4, 1};
    LifecycleFrame request{{4, 47}, FrameKey::From(identity), 1075};
    LifecycleAck reply{};
    reply.key = request.key;
    reply.ack.result = Result::Presented;
    reply.ack.frame = 47;
    reply.ack.generation = 4;
    reply.ack.header.kind = Kind::LifecycleFrame;
    reply.ack.header.bytes = sizeof(reply)-sizeof(Header);
    // One header, seven body pieces, then six ACK pieces. Each output byte must arrive exactly once.
    const bool slow = test.starts_with("partial") || test == "hang" || test == "death";
    perPart = slow ? 7 : 0;
    reply.completedAt = slow ? 1090 : 1000;
    if (test == "session") ++reply.key.session;
    if (test == "generation") ++reply.key.generation;
    if (test == "viewport") ++reply.key.viewport;
    if (test == "present") ++reply.key.present;
    if (test == "render") ++reply.key.render;
    if (test == "duplicate") --reply.ack.frame;
    if (test == "early") reply.completedAt = 999;
    if (test == "future") reply.completedAt = 1001;
    if (test == "201") finalAt = reply.completedAt = 1201;
    if (test == "late-transport") {reply.completedAt=1074; finalAt=1090;}
    if (test == "startup-slow") finalAt=reply.completedAt=1450;
    if (test == "74" || test == "76" || test == "199"){
        reply.completedAt = 1000+std::stoul(test);
        finalAt=reply.completedAt;
    }
    input.resize(sizeof(reply));
    std::memcpy(input.data(), &reply, sizeof(reply));
    if (slow) pauseAt = test=="partial-write" ? 3 : 10;
    death = test == "death"; hang = test=="hang";
    const uint64_t soft=test=="startup-slow"?31000:1075, hard=test=="startup-slow"?31000:1200;
    if (!exchange.Begin(&Fixture::pipe,&Fixture::peer,Kind::LifecycleFrame,&request,sizeof(request),1000,soft,hard)) return 1;
    if (slow){
        WaitPark();
        if(exchange.Poll(1075)!=Exchange::State::Pending || now!=1075 || !exchange.discarded ||
            exchange.Begin(&Fixture::pipe,&Fixture::peer,Kind::LifecycleFrame,&request,sizeof(request),1075,1150,1275) ||
            killCount || cancelCount) return 2;
        now=1090;
        if(exchange.Poll(1165)!=Exchange::State::Pending || now !=1090) return 3;
        Wake();
    }else worker.join();
    const auto result=exchange.Poll(1250);
    bool valid=test=="exact" || test=="partial-read" || test=="partial-write" ||
               test=="74" || test=="76" || test=="199" || test=="startup-slow" || test=="late-transport";
    if((result==Exchange::State::Ready)!=valid) return 4;
    if(valid && (exchange.active || !(reply.key.Identity()==identity) ||
                 exchange.discarded!=(slow || reply.completedAt>soft || test=="late-transport"))) return 5;
    if(killCount!=unsigned(!valid && !death) || (slow && cancelCount!=unsigned(hang || death)))return 6;
    if(valid && (output.size()!=sizeof(Header)+sizeof(request) ||
                 std::memcmp(output.data()+sizeof(Header),&request,sizeof(request)) || cursor!=sizeof(reply)))return 7;
    std::cout<<"PASS "<<test<<"\n";
}
