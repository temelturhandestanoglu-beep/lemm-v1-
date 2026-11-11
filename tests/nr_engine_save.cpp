#include "../OptiScaler/dlssnr/backend/NrEngineSave.h"
#include "LemmylevniSettingsWin.h"
#include <SimpleIni.h>
#include <cassert>
#include <iostream>
void reset(){assert(fake::handles==0&&fake::locked==0);fake::files={{"OptiScaler.ini","[DlssNr]\nNrBackend=mochizuki\nMochiPresentWithoutUpscaler=true\n[Inputs]\nEnabled=true\n"}};fake::badRead=fake::badFlush=fake::badPublish=fake::timeout=fake::abandoned=false;fake::publishCalls=fake::failPublishCall=0;fake::destructiveReplace=false;fake::bytesBeforeFailure=-1;fake::maxChunk=3;}
bool save(const std::string& text){lemmy::store::WindowsOps ops("OptiScaler.ini");return DlssNr::Backend::Profiles::CommitWhole(ops,text);}
int main(){
 const std::string next="[DlssNr]\nNrBackend=mochizuki\nMochiPresentWithoutUpscaler=true\nMochiEnabled=false\n[Inputs]\nEnabled=false\n";
 reset();const auto original=fake::files["OptiScaler.ini"];
 for(int failure=0;failure<5;++failure){reset();fake::badRead=failure==0;fake::bytesBeforeFailure=failure==1?18:-1;fake::badFlush=failure==2;fake::badPublish=failure==3;fake::timeout=failure==4;
  assert(!save(next));assert(fake::files["OptiScaler.ini"]==original);assert(fake::files.size()==1&&fake::handles==0&&fake::locked==0);
 }
 reset();assert(save(next));assert(fake::files["OptiScaler.ini"]==next&&fake::files.size()==1);const auto publications=fake::publishCalls;assert(save(next));assert(fake::publishCalls==publications);
 reset();fake::files.clear();assert(save(next));assert(fake::files["OptiScaler.ini"]==next&&fake::files.size()==1);
 reset();fake::abandoned=true;assert(save(next));assert(fake::handles==0&&fake::locked==0);
 // A failed full save must not leak a pending engine into a later automatic XeFG save.
 reset(); CSimpleIniA ini; assert(ini.LoadData(original)>=0);
 { DlssNr::Backend::Profiles::IniTransaction transaction(ini); assert(transaction.Valid());
   ini.SetValue("DlssNr","NrBackend","mochizuki"); ini.SetValue("Inputs","Enabled","false");
   ini.SetValue("DlssNr","MochiPresentWithoutUpscaler","false");
   fake::badFlush=true; lemmy::store::WindowsOps ops("OptiScaler.ini"); assert(!transaction.Publish(ops)); }
 assert(std::string(ini.GetValue("DlssNr","NrBackend"))=="mochizuki");
 assert(std::string(ini.GetValue("DlssNr","MochiPresentWithoutUpscaler"))=="true");
 assert(std::string(ini.GetValue("Inputs","Enabled"))=="true");
 fake::badFlush=false;
 { DlssNr::Backend::Profiles::IniTransaction transaction(ini); assert(transaction.Valid());
   ini.SetValue("XeFG","HighResMV","true"); lemmy::store::WindowsOps ops("OptiScaler.ini"); assert(transaction.Publish(ops)); }
 CSimpleIniA disk; assert(disk.LoadData(fake::files["OptiScaler.ini"])>=0);
 assert(std::string(disk.GetValue("DlssNr","NrBackend"))=="mochizuki");
 assert(std::string(disk.GetValue("DlssNr","MochiPresentWithoutUpscaler"))=="true");
 assert(std::string(disk.GetValue("Inputs","Enabled"))=="true");
 assert(std::string(disk.GetValue("XeFG","HighResMV"))=="true");
 std::cout<<"Atomic engine INI: 5 failure points preserve original pair; short writes, repeat, new file, abandoned lock PASS (Win32 API fixture)\n";
}
