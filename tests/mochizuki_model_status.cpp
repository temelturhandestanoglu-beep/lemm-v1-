#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <thread>
int main()
{
    DlssNr::MochizukiModel::Telemetry t;MochizukiNrInfo i{};t.CopyTo(i);assert(!i.model_generation);
    nr::identity::LoadedModel m;m.kind=MOCHIZUKI_NR_MODEL_SMALL;m.basePinned=true;m.baseBytes=3;
    m.baseSha="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
    t.Install(m,1920,1080,1280,720,2);t.CopyTo(i);
    const auto first=i.model_generation;assert(first&&i.active_model==1&&i.model_w==1280&&i.model_bytes==3);
    assert((i.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED)&&!std::strcmp(i.model_sha256,m.baseSha.c_str()));
    t.Memory(100,1000,200,44,1,0);t.Retry(55,1);t.CopyTo(i);
    assert(i.memory_usage_bytes==100&&i.memory_budget_bytes==1000&&i.memory_required_bytes==200&&i.memory_observed_tick==44&&i.memory_retry_tick==55&&i.memory_reason==1);
    t.Clear();t.CopyTo(i);assert(!i.model_generation&&!i.active_model&&!i.model_sha256[0]&&i.memory_budget_bytes==1000);
    m.kind=MOCHIZUKI_NR_MODEL_CLASSIC;m.basePinned=false;t.Install(m,640,480,640,480,1);t.CopyTo(i);
    assert(i.model_generation>first&&!(i.model_identity_flags&MOCHIZUKI_NR_MODEL_BASE_PINNED));
    DlssNr::MochizukiModel::FrameSettings settings{};settings.fastKey=55;settings.warmup=4;settings.passes=3;
    t.PrepareSettings(settings);t.CopyTo(i);const auto prepared=i.model_settings_generation;assert(prepared);
    t.SettingsChanged();t.CopyTo(i);assert(i.model_settings_generation==prepared); // pending controls do not relabel old work
    t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>prepared);
    auto current=i.model_settings_generation;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation==current);
    ++settings.fastKey;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.warmup;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.flags;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.passes;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.detailBits;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.colourBits;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    current=i.model_settings_generation;++settings.networkChoice;t.PrepareSettings(settings);t.CopyTo(i);assert(i.model_settings_generation>current);
    // Snapshot never combines the geometry of one install with another model.
    std::thread writer([&]{for(int n=0;n<10000;++n){m.kind=1;t.Install(m,100,100,50,50,1);m.kind=2;t.Install(m,200,200,100,100,2);}});
    for(int n=0;n<10000;++n){t.CopyTo(i);assert((i.active_model==1&&i.frame_w==100)||(i.active_model==2&&(i.frame_w==200||i.frame_w==640)));}
    writer.join();std::cout<<"PASS actual model publication, cleared lifetime, memory snapshot and concurrent coherent geometry\n";
}
