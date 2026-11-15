int main(){
 static XeFG_Dx12 fg;static Swap chain;State::Instance().currentFG=&fg;State::Instance().currentFGSwapchain=&chain;
 auto reset=[&]{fg.serial=0;fg.contextGeneration=1;fg.starts=fg.presents=0;fg.tagged.clear();fg.highWatermark=0;fg.ownerKnown=true;fg.failResource=false;*Config::Instance()=Config{};};
 auto constants=[] {sl::Constants c;c.depthInverted=c.motionVectorsJittered=c.motionVectorsDilated=c.orthographicProjection=c.reset=sl::Boolean::eFalse;
  c.mvecScale={0.5f,-1.0f};c.jitterOffset={0.25f,-0.25f};c.cameraNear=0.1f;c.cameraFar=1000;c.cameraFOV=1.0f;c.cameraAspectRatio=16.0f/9.0f;return c;};
 auto present=[&](Sl_Inputs& input){fg.Mutex.lock(2);const bool ok=input.modernPresent(&fg);fg.Mutex.unlockThis(2);return ok;};
 ID3D12Resource depth,motion,hud;motion.desc.Format=DXGI_FORMAT_R16G16_FLOAT;hud.desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;hud.desc.Width=1920;hud.desc.Height=1080;
 sl::Resource d{},m{},h{};d.native=&depth;m.native=&motion;h.native=&hud;
 sl::ResourceTag td{},tm{},th{},back{};td.type=sl::kBufferTypeDepth;td.resource=&d;tm.type=sl::kBufferTypeMotionVectors;tm.resource=&m;th.type=sl::kBufferTypeHUDLessColor;th.resource=&h;back.type=sl::kBufferTypeBackbuffer;
 td.lifecycle=tm.lifecycle=th.lifecycle=sl::eValidUntilPresent;
 td.extent=tm.extent=sl::Extent{17,13,1600,900};th.extent=back.extent=sl::Extent{0,0,1920,1080};
 auto feed=[&](Sl_Inputs& input,uint32_t token){auto c=constants();assert(input.modernConstants(c,token,0));assert(input.modernResource(td,nullptr,token,0));assert(input.modernResource(tm,nullptr,token,0));};
 unsigned atlasAccepted=0, sizeViolations=0;
 for(bool now:{false,true})for(bool ui:{false,true})for(bool sameSize:{false,true}){
  reset();Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);
  auto output=back;output.extent={80,120,1600,880};
  auto color=th;color.extent={7,9,sameSize?1600u:1599u,880};
  color.type=ui?sl::kBufferTypeUIColorAndAlpha:sl::kBufferTypeHUDLessColor;
  ID3D12GraphicsCommandList list;auto id=reinterpret_cast<uintptr_t>(&list);
  if(now){color.lifecycle=sl::eOnlyValidNow;slxefg::Recordings().Open(id);}
  assert(input.modernResource(output,nullptr,100,0));
  bool received=input.modernResource(color,now?&list:nullptr,100,0);
  if(now){slxefg::Recordings().Close(id);auto batch=slxefg::Recordings().Before(21,{id});slxefg::Recordings().After(batch);}
  input.modernMarkPresent(100);bool ok=received&&present(input);
  if(now)slxefg::Recordings().Release(id);
  bool forwarded=false;for(const auto& resource:fg.tagged)if(resource.type==(ui?FG_ResourceType::UIColor:FG_ResourceType::HudlessColor))
    forwarded=resource.left==9 && resource.top==7 && resource.width==1600 && resource.height==880;
  if(sameSize && ok && forwarded && fg.rectLeft==120 && fg.rectTop==80)++atlasAccepted;
  if(!sameSize && ok)++sizeViolations;
 }
 std::cout<<"SL_explicit_output_independent_offsets="<<atlasAccepted<<"/4 mismatched_sizes_admitted="<<sizeViolations<<std::endl;
 assert(atlasAccepted==4 && sizeViolations==0);
 reset();{
 Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);assert(fg.starts==1 && fg.serial==1);assert(fg.tagged.empty());
 assert(input.modernResource(back,nullptr,100,0));assert(input.modernResource(th,nullptr,100,0));input.modernMarkPresent(100);assert(fg.serial==1);assert(present(input));
 assert(fg.tagged.size()==3 && fg.bound->sdkId==100 && fg.bound->sourceSerial==1);assert(fg.scaleX==800 && fg.scaleY==-900 && fg.constantsIndex==1);
 assert(fg.tagged[0].left==13 && fg.tagged[0].top==17 && fg.tagged[1].left==13);
 auto native=fg.tagged[2];assert(native.nativeGameHudless && native.nativeHudlessFrame==1 && native.nativeHudlessSource==77 && native.nativeHudlessGeneration==1);
 assert(!present(input));assert(!input.modernResource(th,nullptr,100,0));
 feed(input,102);assert(!input.modernResource(th,nullptr,101,0));assert(!input.modernResource(th,nullptr,102,1));input.modernMarkPresent(102);assert(present(input));
 assert(depth.refs>1);}
 assert(depth.refs==1 && motion.refs==1 && hud.refs==1);
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);assert(!present(input));input.modernMarkPresent(100);assert(!present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);++chain.generation;assert(!present(input));assert(!input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==0);
 assert(!input.modernConstants(constants(),99,0));assert(!input.modernConstants(constants(),100,0));feed(input,102);input.modernMarkPresent(102);assert(present(input));
 ++fg.contextGeneration;fg.highWatermark=0;feed(input,1);input.modernMarkPresent(1);assert(present(input));--chain.generation;}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);++chain.nativeIdentity;assert(!present(input));--chain.nativeIdentity;}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);fg.ownerKnown=false;assert(!present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);sl::ResourceTag clear=td;clear.resource=nullptr;assert(input.modernResource(clear,nullptr,100,0));assert(!present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);input.modernClear(100,0);assert(!present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);auto c=constants();c.depthInverted=sl::Boolean::eInvalid;Config::Instance()->FGXeFGDepthInverted.explicitValue=false;assert(!input.modernConstants(c,100,0));Config::Instance()->FGXeFGDepthInverted.explicitValue=true;assert(input.modernConstants(c,100,0));assert(input._modern->payload[1].constants->depthInverted==sl::Boolean::eFalse);}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);Config::Instance()->FGUseMutexForSwapchain.value=false;assert(!input.modernConstants(constants(),100,0));assert(!present(input));assert(fg.starts==0 && fg.tagged.empty());}
 reset();{Sl_Inputs input;assert(!present(input));assert(input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==1);assert(present(input));feed(input,100);input.modernMarkPresent(100);assert(present(input));assert(input.legacyResources==1);}
 reset();{Sl_Inputs input;assert(!present(input));fg.highWatermark=100;assert(!input.modernConstants(constants(),100,0));assert(!input.modernConstants(constants(),0,0));assert(!present(input));feed(input,102);input.modernMarkPresent(102);assert(present(input));}
 reset();{
 Sl_Inputs input;input.selectModernViewport(0,true);td.lifecycle=tm.lifecycle=sl::eOnlyValidNow;ID3D12GraphicsCommandList list;auto id=reinterpret_cast<uintptr_t>(&list);slxefg::Recordings().Open(id);
 assert(input.modernResource(td,&list,100,0));assert(input.modernResource(tm,&list,100,0));assert(fg.tagged.size()==2);assert(!input.modernResource(td,&list,100,0));assert(fg.tagged.size()==2);assert(input.modernConstants(constants(),100,0));
 slxefg::Recordings().Close(id);auto stamp=slxefg::Recordings().Before(21,{id});slxefg::Recordings().After(stamp);input.modernMarkPresent(100);assert(present(input));
 assert(fg.tagged.size()==2 && fg.starts==1);slxefg::Recordings().Release(id);
 }
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);ID3D12GraphicsCommandList list;assert(!input.modernResource(td,&list,100,0));assert(fg.tagged.empty());}
 for(int failure=0;failure<4;++failure){reset();Sl_Inputs input;input.selectModernViewport(0,true);ID3D12GraphicsCommandList list;auto id=reinterpret_cast<uintptr_t>(&list);slxefg::Recordings().Open(id);
 assert(input.modernResource(td,&list,100,0));assert(input.modernResource(tm,&list,100,0));assert(input.modernConstants(constants(),100,0));
 slxefg::Recordings().Close(id);
 if(failure==1)slxefg::Recordings().Open(id);
 if(failure==2){auto stamp=slxefg::Recordings().Before(22,{id});slxefg::Recordings().After(stamp);}
 if(failure==3){auto clear=td;clear.resource=nullptr;assert(!input.modernResource(clear,nullptr,100,0));assert(!input.modernResource(td,&list,100,0));}
 input.modernMarkPresent(100);assert(!present(input));assert(fg.presents==0);slxefg::Recordings().Release(id);
 }
 td.lifecycle=tm.lifecycle=sl::eValidUntilPresent;
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);assert(input.modernConstants(constants(),100,0));assert(input.modernConstants(constants(),102,0));assert(!input.modernResource(td,nullptr,std::nullopt,0));feed(input,102);input.modernMarkPresent(102);assert(present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);fg.Mutex.lock(2);assert(input.modernPresent(&fg));
  // Model original Present/Present1 while the real transaction still owns FG.
  assert(depth.refs>1 && motion.refs>1);assert(!input.modernResource(td,nullptr,102,0));assert(depth.refs>1 && fg.starts==1);fg.Mutex.unlockThis(2);assert(depth.refs>1);}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);auto invalid=back;invalid.extent={};assert(input.modernResource(invalid,nullptr,100,0));assert(!present(input));}
 td.lifecycle=tm.lifecycle=sl::eValidUntilPresent;
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);auto subrect=back;subrect.extent={17,13,1600,900};assert(input.modernResource(subrect,nullptr,100,0));input.modernMarkPresent(100);assert(present(input));assert(fg.rectLeft==13&&fg.rectTop==17&&fg.rectWidth==1600);
 feed(input,102);input.modernMarkPresent(102);assert(present(input));assert(fg.rectLeft==0&&fg.rectTop==0&&fg.rectWidth==1920);}
 reset();{Sl_Inputs input;Config::Instance()->FGUseMutexForSwapchain.value=false;
 assert(input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==1);assert(input.modernPresent(&fg));assert(fg.Mutex.getOwner()==0);
 assert(!input.modernConstants(constants(),100,0));assert(!input.modernResource(tm,nullptr,std::nullopt,0));assert(!input.modernPresent(&fg));assert(input.legacyResources==1 && fg.starts==0 && fg.tagged.empty());}
 reset();{Sl_Inputs input;fg.Mutex.lock(9);assert(!input.modernConstants(constants(),100,0));fg.Mutex.unlockThis(9);
 assert(!input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==0);feed(input,102);input.modernMarkPresent(102);assert(present(input));assert(!input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==0);}
 reset();{Sl_Inputs input;std::mutex mutex;std::condition_variable condition;bool entered=false,finish=false;
 legacyCallback=[&]{std::unique_lock lock(mutex);entered=true;condition.notify_one();condition.wait(lock,[&]{return finish;});fg.highWatermark=100;};
 std::thread producer([&]{assert(input.modernResource(td,nullptr,std::nullopt,0));});
 {std::unique_lock lock(mutex);condition.wait(lock,[&]{return entered;});}
 assert(!input.modernConstants(constants(),100,0));assert(fg.starts==0);
 {std::lock_guard lock(mutex);finish=true;}condition.notify_one();producer.join();legacyCallback={};
 assert(!input.modernConstants(constants(),100,0));assert(!input.modernResource(td,nullptr,std::nullopt,0));assert(input.legacyResources==1);
 feed(input,102);input.modernMarkPresent(102);assert(present(input));}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);ID3D12GraphicsCommandList list;auto id=reinterpret_cast<uintptr_t>(&list);slxefg::Recordings().Open(id);
 auto volatileHud=th;volatileHud.lifecycle=sl::eOnlyValidNow;auto volatileUi=volatileHud;volatileUi.type=sl::kBufferTypeUIColorAndAlpha;
 assert(input.modernResource(volatileHud,&list,100,0));assert(input.modernResource(volatileUi,&list,100,0));assert(fg.tagged.size()==2 && fg.tagged[0].validity==FG_ResourceValidity::ValidNow && fg.tagged[1].validity==FG_ResourceValidity::ValidNow);
 slxefg::Recordings().Close(id);auto batch=slxefg::Recordings().Before(21,{id});slxefg::Recordings().After(batch);input.modernMarkPresent(100);assert(present(input));assert(fg.tagged.size()==4);slxefg::Recordings().Release(id);}
 for(int reason=0;reason<3;++reason){reset();Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);ID3D12GraphicsCommandList list;auto id=reinterpret_cast<uintptr_t>(&list);slxefg::Recordings().Open(id);
 auto tag=th;tag.lifecycle=sl::eOnlyValidNow;if(reason>0)tag.type=sl::kBufferTypeUIColorAndAlpha;
 State::Instance().fgHudlessCompare=reason==0;Config::Instance()->FGDrawUIOverFG.value=reason==1;XeFGProxy::uiEntryPoint=reason!=2;
 assert(!input.modernResource(tag,&list,100,0));assert(fg.tagged.empty());input.modernMarkPresent(100);assert(!present(input));
 State::Instance().fgHudlessCompare=false;Config::Instance()->FGDrawUIOverFG.value=false;XeFGProxy::uiEntryPoint=true;slxefg::Recordings().Release(id);}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);assert(input.modernResource(th,nullptr,100,0));chain.format=DXGI_FORMAT_R10G10B10A2_UNORM;input.modernMarkPresent(100);assert(present(input));assert(!fg.tagged.back().nativeGameHudless);chain.format=DXGI_FORMAT_R8G8B8A8_UNORM;}
 std::cout<<"PASS actual adapter bodies: deferred/ONLY_NOW sinks, constants-before/after tags, offsets, local HUD proof, epoch/null/ownership/PCL and legacy promotion\n";
}
