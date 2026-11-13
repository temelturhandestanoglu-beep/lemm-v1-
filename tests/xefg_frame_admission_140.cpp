#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include <cassert>
#include <cstring>
#include <limits>
#include <vector>
using namespace xefg;
int main()
{
    for(bool reversed:{false,true}) for(bool infinite:{false,true}) {
        ProjectionInput in{.nearPlane=.1,.farPlane=1000,.fov=1.1,.aspect=16.0/9,.reversed=reversed,.infinite=infinite};
        Projection a{},b{};assert(BuildLhProjection(in,a));assert(BuildLhProjection(in,b));
        assert(std::memcmp(a.data(),b.data(),sizeof(a))==0);
        auto z=[&](double depth){return a[10]+a[14]/depth;};
        assert(std::abs(z(.1)-(reversed?1:0))<1e-6);
        assert(std::abs(z(infinite?1e12:1000)-(reversed?0:1))<1e-6);
        assert(reversed?z(1)>z(10):z(1)<z(10));
        for(float f:a) assert(Finite(f));
        in.nearPlane=0;assert(!BuildLhProjection(in,b));
    }
    Projection out{};ProjectionInput in{.nearPlane=.1,.farPlane=1000,.fov=1,.aspect=1};
    auto bad=in;bad.farPlane=bad.nearPlane;assert(!BuildLhProjection(bad,out));
    bad=in;bad.farPlane=std::nextafter(bad.nearPlane,1.);assert(!BuildLhProjection(bad,out));
    for(double n:{0.,-1.,std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::infinity()}) {
        bad=in;bad.nearPlane=n;assert(!BuildLhProjection(bad,out));
    }
    for(double f:{0.,3.141592653589793, std::numeric_limits<double>::quiet_NaN()}) {
        bad=in;bad.fov=f;assert(!BuildLhProjection(bad,out));
    }
    bad=in;bad.aspect=0;assert(!BuildLhProjection(bad,out));
    bad=in;bad.aspect=1e-300;assert(!BuildLhProjection(bad,out));
    assert(ValidResourceInput(1,4,true,true,false,false)); // UntilPresent + null list
    assert(!ValidResourceInput(4,4,true,true,true,true));
    assert(!ValidResourceInput(1,4,true,true,true,false));
    std::vector<int> calls;
    auto barrier=[&](bool forward){calls.push_back(forward?1:3);};
    auto tag=[&](bool transitioned){calls.push_back(2);assert(!transitioned);return true;};
    assert(TagResourceWithState(false,false,true,barrier,tag));assert((calls==std::vector<int>{2}));
    calls.clear();assert(!TagResourceWithState(true,true,true,barrier,[&](bool transitioned){assert(transitioned);calls.push_back(2);return false;}));
    assert((calls==std::vector<int>{1,2,3}));
    calls.clear();assert(!TagResourceWithState(true,false,true,barrier,tag));assert(calls.empty());
    for(int fail:{0,1,2,3}) {
        calls.clear();auto call=[&](int i){calls.push_back(i);return i!=fail;};
        assert(CommitPresentTags([&]{return call(1);},[&]{return call(2);},[&]{return call(3);})==(fail==0));
        assert(calls.size()==unsigned(fail?fail:3));
    }
    FrameKey k{1,5,1,9};SlotAdmission s;s.key=k;s.staged=Depth|Motion;s.tagged=Depth|Motion;
    s.depth={1920,1080};s.motion=s.depth;
    assert(MandatoryReady(k,s,5,4));
    auto other=k;other.ringIndex=2;assert(!MandatoryReady(other,s,5,4));
    s.motion.width=1280;assert(!MandatoryReady(k,s,5,4));s.motion=s.depth;
    s.poisoned=true;assert(!MandatoryReady(k,s,5,4));s.poisoned=false;
    assert(!MandatoryReady(k,s,9,4));s.key.epoch=2;assert(!MandatoryReady(k,s,5,4));s.key=k;
    assert(PresentMatches(k,k,5,5,true,0));
    assert(!PresentMatches(k,k,5,6,true,0));
    assert(!PresentMatches(k,k,5,5,false,0));
    assert(!PresentMatches(k,k,5,5,true,1)); // OCCLUDED is not S_OK
    assert(!PresentMatches(k,k,5,5,true,-1));
    other.epoch=3;assert(!PresentMatches(k,other,5,5,true,0));
}
