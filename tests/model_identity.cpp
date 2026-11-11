#include "../OptiScaler/telemetry/ModelIdentity.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <limits>
using namespace Lemmylevni::Telemetry;

static MochizukiNrInfo Info()
{
    MochizukiNrInfo i{};
    i.struct_size=sizeof i; i.active_model=MOCHIZUKI_NR_MODEL_SMALL;
    i.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED|MOCHIZUKI_NR_MODEL_BASE_PINNED;
    i.model_generation=12; i.model_bytes=123;
    std::strcpy(i.model_sha256,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    i.frame_w=1920;i.frame_h=1080;i.model_w=1280;i.model_h=720;i.max_passes=3;
    return i;
}
int main()
{
    auto i=Info(); const auto valid=ModelIdentity::FromInfo(i);
    assert(valid.Resolved()&&valid.Verified()&&valid.kind==MOCHIZUKI_NR_MODEL_SMALL);
    assert(valid.generation==12&&valid.baseBytes==123&&valid.frameWidth==1920&&valid.modelWidth==1280);
    i.struct_size=392; assert(!ModelIdentity::FromInfo(i).Resolved()); // old runtime, poisoned extension
    i=Info();i.struct_size=offsetof(MochizukiNrInfo,auxiliary_sha256)+3;
    assert(!ModelIdentity::FromInfo(i).Verified()); // whole-field ABI boundary
    i=Info();i.model_sha256[20]='z';assert(!ModelIdentity::FromInfo(i).Verified());
    i=Info();i.model_sha256[64]='x';assert(!ModelIdentity::FromInfo(i).Verified());
    i=Info();i.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;
    assert(ModelIdentity::FromInfo(i).Resolved()&&!ModelIdentity::FromInfo(i).Verified());
    i=Info();i.model_identity_flags|=0x80000000u;assert(!ModelIdentity::FromInfo(i).Verified());
    i=Info();i.model_generation=0;assert(!ModelIdentity::FromInfo(i).Resolved());
    i=Info();i.active_model=99;assert(!ModelIdentity::FromInfo(i).Resolved());
    i=Info();i.active_model=MOCHIZUKI_NR_MODEL_INT4;
    assert(!ModelIdentity::FromInfo(i).Verified()); // INT4 includes base and auxiliary weights
    i.model_identity_flags|=MOCHIZUKI_NR_MODEL_AUX_PINNED;i.auxiliary_bytes=456;
    std::strcpy(i.auxiliary_sha256,i.model_sha256);assert(ModelIdentity::FromInfo(i).Verified());
    i=Info();i.failed=1;assert(!ModelIdentity::FromInfo(i).Resolved());
    i=Info();i.model_bytes=0;assert(!ModelIdentity::FromInfo(i).Verified());
    i=Info();i.model_generation++;assert(!(ModelIdentity::FromInfo(i)==valid));
    i=Info();i.model_w++;assert(!(ModelIdentity::FromInfo(i)==valid));
    i=Info();i.fast_settings_key=123;assert(!(ModelIdentity::FromInfo(i)==valid));
    i=Info();i.fast_requested_passes=3;assert(!(ModelIdentity::FromInfo(i)==valid));
    i=Info();i.fast_real_passes=1;assert(!(ModelIdentity::FromInfo(i)==valid));
    std::cout<<"PASS active model identity: legacy ABI, complete fields, exact SHA-256, fallback identity, INT4 pair, failed session, generation and extent\n";
}
