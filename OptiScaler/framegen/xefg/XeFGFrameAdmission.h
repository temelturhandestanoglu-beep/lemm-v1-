#pragma once
#include <array>
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
#include <limits>

namespace xefg
{
struct FrameKey
{
    std::uint64_t epoch=0, sourceSerial=0;
    unsigned ringIndex=0;
    std::uint32_t sdkId=0;
    bool operator==(const FrameKey&) const = default;
};
struct ProjectionInput
{
    double nearPlane=0, farPlane=0, fov=0, aspect=0;
    bool reversed=false, infinite=false;
};
using Projection=std::array<float,16>;
inline bool Finite(double x) { return (std::bit_cast<std::uint64_t>(x)&0x7ff0000000000000ULL)!=0x7ff0000000000000ULL; }
inline bool Finite(float x) { return (std::bit_cast<std::uint32_t>(x)&0x7f800000u)!=0x7f800000u; }
inline bool BuildLhProjection(const ProjectionInput& in, Projection& out)
{
    if(!Finite(in.nearPlane)||!Finite(in.fov)||!Finite(in.aspect)||in.nearPlane<=0||in.aspect<=0||
       in.fov<=0||in.fov>=3.14159265358979323846) return false;
    const double n=in.nearPlane,f=in.farPlane;
    if(!in.infinite&&(!Finite(f)||f<=n||f-n<=std::numeric_limits<double>::epsilon()*std::max(f,n))) return false;
    const double y=1/std::tan(in.fov/2);
    const double a=in.infinite?(in.reversed?0:1):(in.reversed?-n/(f-n):f/(f-n));
    const double b=in.infinite?(in.reversed?n:-n):(in.reversed?n*(f/(f-n)):-n*(f/(f-n)));
    const std::array<double,16> values{y/in.aspect,0,0,0,0,y,0,0,0,0,a,1,0,0,b,0};
    Projection result{};
    for(unsigned i=0;i<16;++i) {
        if(!Finite(values[i])||std::abs(values[i])>std::numeric_limits<float>::max()) return false;
        result[i]=static_cast<float>(values[i]);if(!Finite(result[i])) return false;
    }
    out=result;return true;
}
inline bool ValidResourceInput(int index,unsigned count,bool resource,bool extent,bool transient,bool list)
{ return index>=0&&unsigned(index)<count&&resource&&extent&&(!transient||list); }
// The old workaround is valid only when an actual command list can record both barriers.
// Tag failure still restores the original incoming state. Current SDK emits neither barrier.
template<class Barrier,class Tag>
bool TagResourceWithState(bool oldSdk,bool hasList,bool copySource,Barrier barrier,Tag tag)
{
    const bool transition=oldSdk&&copySource;
    if(transition&&!hasList) return false;
    if(transition) barrier(true);
    const bool result=tag(transition);
    if(transition) barrier(false);
    return result;
}
template<class Backbuffer,class Constants,class PresentId>
bool CommitPresentTags(Backbuffer backbuffer,Constants constants,PresentId presentId)
{ return backbuffer()&&constants()&&presentId(); }
struct Extent { std::uint64_t width=0; unsigned height=0; bool operator==(const Extent&) const = default; };
struct ColorRect
{
    unsigned left=0, top=0, width=0, height=0;
    bool Matches(std::uint64_t w, unsigned h) const { return width && height && width == w && height == h; }
};
enum ResourceBits : unsigned { None=0, Depth=1, Motion=2, Hudless=4, UI=8 };
// The caller's declaration stays immutable once this source/type reaches the SDK.
// Long-lived UntilPresent variants share one lifetime class; transient declarations
// also bind the original command list. An accepted copy never changes this identity.
struct ResourceIdentity
{
    std::uintptr_t resource=0, commandList=0;
    std::uint64_t width=0;
    unsigned height=0, left=0, top=0, state=0, lifetime=0;
    bool operator==(const ResourceIdentity&) const = default;
};
inline unsigned ResourceIndex(unsigned bit) { return std::countr_zero(bit); }
struct SlotAdmission
{
    FrameKey key{};
    unsigned staged=0,tagged=0;
    bool poisoned=false,attempted=false,reversed=false,infinite=false,explicitSdkId=false;
    bool uiPremultiplied = true; // Encoding of the selected UI declaration.
    Extent depth{},motion{};
    std::array<ResourceIdentity,4> declarations {};
};
inline bool MandatoryReady(const FrameKey& key,const SlotAdmission& slot,std::uint64_t current,unsigned count)
{
    return key.epoch&&key.sourceSerial&&key==slot.key&&key.ringIndex==key.sourceSerial%count&&
        key.sourceSerial<=current&&current-key.sourceSerial<count&&!slot.poisoned&&
        (slot.tagged&(Depth|Motion))==(Depth|Motion)&&slot.depth.width&&slot.depth.height&&slot.depth==slot.motion;
}
inline bool PresentMatches(const FrameKey& ticket,const FrameKey& prepared,std::uintptr_t source,
                           std::uintptr_t expected,bool preparationSucceeded,std::int32_t originalResult)
{ return preparationSucceeded&&source&&source==expected&&ticket.epoch&&ticket==prepared&&originalResult==0; }
} // namespace xefg
