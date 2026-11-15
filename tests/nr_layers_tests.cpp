#include "../OptiScaler/dlssnr/amd/NrLayersCore.h"
#include <cassert>
#include <limits>
using namespace Lemmylevni::NrLayers;
int main(){
 Stamp current{1,2,3,4,1920,1080,28,true};auto layer=current;
 assert(Matches(current,layer));layer.frame++;assert(!Matches(current,layer));
 layer=current;layer.device++;assert(!Matches(current,layer));layer=current;layer.width--;assert(!Matches(current,layer));
 layer=current;layer.native=false;assert(!Matches(current,layer));layer=current;layer.owner=0;assert(!Matches(current,layer));
 layer=current;layer.generation++;assert(!Matches(current,layer));
 // HUD text/reticle present only in composited input stays original.
 assert(Compose(.9f,.2f,.4f,true)==.9f);
 // Foreground geometry (including a weapon) exists in both inputs: NR remains.
 assert(Compose(.3f,.3f,.4f,true)==.4f);
 // Without a proven layer, leave the existing NR result untouched.
 assert(Compose(.9f,.2f,.4f,false)==.4f);
 assert(Compose(.9f,.2f,std::numeric_limits<float>::quiet_NaN(),true)==.9f);
}
