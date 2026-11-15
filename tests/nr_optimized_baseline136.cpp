#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h"
#include "../third_party/mochizuki/windows/src/core/nr_ini_network.hpp"
#include <cassert>
#include <cstring>
int main(){
 auto a=lemmy::Parse({"[Network]","Model = CC_SILVER_AARDWOLD","Optimized = 1"});assert(a.optimizedWanted);a.oldAvailable=true;assert(a.Effective()==lemmy::kOld);
 auto b=lemmy::Parse({"[Network]","Optimized = 0"});assert(!b.optimizedWanted);
 assert(!lemmy::Parse({"[Other]","Optimized = 1"}).optimizedWanted);
 assert(nr::network_choice("CC_SILVER_AARDWOLD_OPTIMIZED")==nr::kSilverAardwoldOptimized);
 assert(std::strcmp(nr::network_codename(nr::kSilverAardwoldOptimized),"CC_SILVER_AARDWOLD_OPTIMIZED")==0);
}
