// Simulated signals only. Keep names out of the decision function.
#include <menu/GameAdvice.h>
#include <cassert>
#include <iostream>
using namespace GameAdvice;
int main()
{
    View v {};
    v.valid = v.modelKnown = true;
    v.model.epoch = v.generation = 1;
    v.model.when = v.stamp = 2000;
    v.model.optimized = 1;
    v.model.frames = 100;
    v.model.pass = 7;
    auto& f = v.frame;
    f.width = 1705; f.height = 960; f.path = Path::Before;
    f.realDepth = f.motion = true;
    f.Confirm(Result(true, true, false, 101, 101, 101, 0));
    Conditions c {};
    c.api = c.origin = 2; c.upscaler = 1;
    c.renderW = f.width; c.renderH = f.height;
    c.outputW = 2560; c.outputH = 1440;
    c.output = Colour::SDR; c.input = Colour::HDR;
    c.device = 1; c.vram = 16ull << 30;
    c.focus = c.runtime = true;
    Choice a {};
    a.on = a.silver = a.aco = a.temporal = true;
    a.mode = 1; a.passes = 1; a.power = 3.f;
    auto gate = [&] {return Check(v, c, a, 2000, true);};
    assert(gate() == Stop::None);
    assert(Guide(f,c) == Motion::Engine);
    const auto original = c;
    const auto initial = v;
    const auto settings = a;
    assert(Check(v,c,a,3000,true) == Stop::Waiting);
    assert(Check(v,c,a,2000,false) == Stop::Waiting);
    assert(IdentifyColour(false,false,false,true,false) == Colour::Unknown); // RGB10 alone
    assert(IdentifyColour(true,true,false,false,false) == Colour::HDR);
    assert(IdentifyColour(true,false,true,false,false) == Colour::Linear);
    assert(IdentifyColour(true,false,false,true,false) == Colour::SDR);
    assert(IdentifyColour(false,false,false,false,true) == Colour::SDR);
    assert(IdentifyColour(true,false,false,false,true) == Colour::Unknown);
    v.model.optimized = 2; assert(gate()==Stop::Network);
    v.model.optimized = 0; assert(gate()==Stop::Network);
    v = initial;
    a.aco = false; assert(gate()==Stop::Network);
    a = settings;
    c.jittered = true; assert(gate()==Stop::Guides);
    c = original; c.refused = true; assert(gate()==Stop::Guides);
    c = original; c.output = Colour::Unknown; assert(gate()==Stop::Colour);
    c = original; c.output = Colour::HDR; assert(gate()==Stop::None);
    c.output = Colour::Linear; assert(gate()==Stop::Colour);
    c = original; c.renderW=1708; assert(gate()==Stop::Dimensions);
    c = original; c.focus=false; assert(gate()==Stop::Focus);
    c = original; c.device=0; assert(gate()==Stop::Hardware);
    c = original; c.software=true; assert(gate()==Stop::Hardware);
    c = original; c.api=0; assert(gate()==Stop::Route);
    c = original; f.foveated=true; assert(gate()==Stop::Guides);
    f.foveated=false; f.realDepth=false; assert(gate()==Stop::Guides);
    assert(DepthOf(f)==Depth::Unavailable);
    f.path=Path::Present; c.upscaler=0; c.renderW=c.outputW=f.width; c.renderH=c.outputH=f.height;
    assert(DepthOf(f)==Depth::Synthetic && Guide(f,c)==Motion::Optical);
    f.f5=true; assert(Guide(f,c)==Motion::F5 && gate()==Stop::None);
    f.motion=false; assert(gate()==Stop::Guides);
    v=initial; c=original; f.path=Path::After;
    assert(gate()==Stop::Dimensions);
    f.width=c.outputW; f.height=c.outputH; assert(gate()==Stop::None);
    f.barriers=DirectionUnknown; assert(gate()==Stop::Guides);
    v=initial;
    a.power=std::bit_cast<float>(0x7fc00000u); assert(gate()==Stop::Selection);
    std::cout<<"PASS route, colour, motion, age, active network and device gates\n";
}
