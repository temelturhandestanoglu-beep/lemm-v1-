#include "../OptiScaler/dlssnr/backend/LegacyFrameColor.h"
#include <cassert>
#include <iostream>
using namespace DlssNr::LegacyFrame;
int main(){SwapchainColor a,b;assert(!a.Matches(800,600,Format::Rgba8));
a.Created(800,600,Format::Rgba8,101);assert(a.source.identity==101&&a.source.generation==1);assert(a.Matches(800,600,Format::Rgba8));assert(!b.Matches(800,600,Format::Rgba8));
a.Set(false);assert(a.source.identity==101&&a.source.generation==2);assert(!a.Matches(800,600,Format::Rgba8));a.Resized(1024,768,Format::Rgba8);assert(a.source.identity==101&&a.source.generation==3);assert(!a.Matches(1024,768,Format::Rgba8));
a.Set(true);assert(a.Matches(1024,768,Format::Rgba8));assert(!a.Matches(800,600,Format::Rgba8));
a.Resized(1024,768,Format::Unsupported);assert(!a.Matches(1024,768,Format::Unsupported));
b.Created(800,600,Format::Bgra8,202);assert(b.source.identity==202&&b.source.generation==1);assert(b.Matches(800,600,Format::Bgra8));
std::cout<<"per-swapchain SDR provenance: PASS\n";}
