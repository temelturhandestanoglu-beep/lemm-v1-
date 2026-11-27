#include <cassert>
#include <iostream>
#include "settings-win-stubs/windows.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
using namespace DlssNr::LemmylevniControls;
int main(){
 const std::string file="/fixture/dlssnr-amd.ini";
 fake::files.clear();auto o=Read();assert(o.warmup==0&&!o.fast.on);
 fake::files[file]="; keep\r\n[Other]\r\nx=keep\r\n[Network]\r\nFastPasses=1 ; saved\r\nFastMethod=3\r\nFastEditStrength=1\r\nResetWarmup=6\r\n";
 o=Read();assert(o.fast.on&&o.fast.method==nr::lemmy_fast::kEditStrength&&!nr::lemmy_fast::active(o.fast)&&o.warmup==6);
 o.fast.edit_strength=2.75f;o.fast.passes=8;o.model=2;assert(Write(o));auto back=Read();assert(back.fast.edit_strength==2.75f&&back.fast.passes==8&&back.model==2&&back.warmup==6);
 assert(fake::files[file].find("[Other]\r\nx=keep\r\n")!=std::string::npos);
 auto original=fake::files[file];fake::bytesBeforeFailure=10;o.model=0;assert(!Write(o));assert(fake::files[file]==original);
 fake::bytesBeforeFailure=-1;fake::badPublish=true;assert(!Write(o));assert(fake::files[file]==original);fake::badPublish=false;
 fake::files[file]="[Network]\nFast Passes=0\n";auto before=Read();auto edit=before;edit.fast.halo_guard=1;
 fake::files[file]="[Network]\nFast Passes=1\n";assert(WriteChanges(edit,before));assert(Read().fast.on&&Read().fast.halo_guard==1);
 // Method4 publishes neutral legacy wire strength and saved preference in one transaction.
 auto detail=Read();detail.fast.on=true;detail.fast.method=4;detail.fast.passes=7;detail.fast.detail_strength=.35f;
 const auto prior=fake::files[file];fake::badPublish=true;assert(!Write(detail));assert(fake::files[file]==prior);fake::badPublish=false;
 assert(Write(detail));auto restored=Read();assert(restored.fast.method==4&&restored.fast.passes==7&&restored.fast.detail_strength==.35f);
 assert(fake::files[file].find("Fast Strength= 1.000")!=std::string::npos||fake::files[file].find("Fast Strength = 1.000")!=std::string::npos);
 auto legacy=restored;legacy.fast.method=0;assert(WriteChanges(legacy,restored));assert(Read().fast.passes==7&&Read().fast.method==0);
 assert(fake::handles==0&&fake::locked==0);assert(fake::files.size()==1);
 std::cout<<"Production host Read/Write: defaults, shared parser, complete saves, failed-write preservation and changed-field merge passed against Win32 API fixture\n";
}
