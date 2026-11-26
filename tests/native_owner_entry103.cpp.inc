int main(int argc,char** argv)
{
    try {
        Check(argc==2,"case required");std::string name=argv[1];
        Native n;WrappedIDXGISwapChain4 w{{},&n,&n,&n};
        const auto native=reinterpret_cast<std::uintptr_t>(&n);
        if(name!="unregistered")Check(bool(FrameLifecycle::Owners().Claim(native,1,2)),"creation claim");
        DXGI_PRESENT_PARAMETERS params;
        auto present=[&]{return name=="present1"?w.Present1Impl(0,0,&params):w.PresentImpl(0,0);};
        if(name=="unregistered")Check(present()==DXGI_ERROR_WAS_STILL_DRAWING && !n.calls,"unknown owner admitted");
        else if(name=="present" || name=="present1")Check(present()==S_OK && n.calls==1,"normal native present");
        else if(name=="retired") {w._retired=true;Check(present()==DXGI_ERROR_WAS_STILL_DRAWING && !n.calls,"retired native admitted");}
        else if(name=="public-recursion") {
            FrameLifecycle::Dx12::PresentScope outer(&n,1);Check(bool(outer),"outer owner");
            Check(present()==DXGI_ERROR_WAS_STILL_DRAWING && !n.calls,"public nested Present admitted");
        }
        else if(name=="delegated") {
            FrameLifecycle::Dx12::PresentScope outer(&n,1);Check(bool(outer),"outer owner");
            FrameLifecycle::Dx12::NativeForwardScope grant(&n);
            Check(present()==S_OK && n.calls==1,"exact original continuation refused");
        }
        else if(name=="maintenance-present") {
            FrameLifecycle::Dx12::MaintenanceScope mode(&n,1);Check(bool(mode),"mode owner");
            FrameLifecycle::Dx12::NativeForwardScope grant(&n,true);
            Check(present()==S_OK && n.calls==1,"explicit native buffer index advance refused");
            Check(DanielSwapchainInterop::retries==0,"maintenance native forward performed game preparation");
        }
        else if(name=="fullscreen-resize") {
            n.callback=[&]{Check(w.ResizeBuffers(2,1280,720,29,0)==S_OK,"mode callback resize refused");};
            Check(w.SetFullscreenState(true,nullptr)==S_OK && n.calls==2,"mode native calls");
            Check(FrameLifecycle::Owners().Snapshot(native)->generation==2,"mode callback generation");
        }
        else if(name=="recursive-native-callback") {
            n.callback=[&]{Check(w.Present1Impl(0,0,&params)==DXGI_ERROR_WAS_STILL_DRAWING,
                "same facade public reentry borrowed native forwarding");};
            Check(present()==S_OK && n.calls==1,"outer callback presentation");
        }
        else if(name=="concurrent" || name=="resize-during-present") {
            std::promise<void> entered,release;auto entry=entered.get_future();auto unblock=release.get_future();
            n.callback=[&]{entered.set_value();unblock.wait();};
            HRESULT first=E_FAIL;std::thread worker([&]{first=present();});entry.wait();
            WrappedIDXGISwapChain4 second{{},&n,&n,&n};
            const auto result=name=="concurrent"?second.Present1Impl(0,DXGI_PRESENT_DO_NOT_WAIT,&params):
                second.ResizeBuffers(2,1280,720,29,0);
            release.set_value();worker.join();
            Check(result==DXGI_ERROR_WAS_STILL_DRAWING && first==S_OK && n.calls==1,"concurrent facade reached native call");
            Check(FrameLifecycle::Owners().Snapshot(native)->generation==1,"rejected resize changed generation");
        }
        else if(name=="internal-resize" || name=="internal-resize1") {
            n.callback=[&]{const auto result=name=="internal-resize"?w.ResizeBuffers(2,1280,720,29,0):
                w.ResizeBuffers1(2,1280,720,29,0,nullptr,nullptr);Check(result==S_OK,"SDK internal resize refused");};
            Check(present()==S_OK && n.calls==2,"native continuation and resize count");
            Check(FrameLifecycle::Owners().Snapshot(native)->generation==2,"internal resize not renewed once");
        }
        else if(name=="format-only" || name=="failed-resize") {
            if(name=="failed-resize")n.result=E_FAIL;
            const auto result=w.ResizeBuffers1(2,1280,720,29,0,nullptr,nullptr);
            Check(result==n.result,"resize HRESULT changed");
            Check(FrameLifecycle::Owners().Snapshot(native)->generation==(name=="format-only"?2:1),"actual resize generation");
        }
        else if(name=="provider-latched") {
            State::Instance().activeFgOutput=FGOutput::DLSSG;
            Check(present()==S_OK && FrameLifecycle::Owners().Snapshot(native)->provider==2,"provider relabeled after creation");
        }
        else Check(false,"unknown case");
        Check(FrameLifecycle::Dx12::OwnerScopes::current==nullptr,"native thread-local scope leaked");
        Check(!FrameLifecycle::Owners().Snapshot(native) ||
              (!FrameLifecycle::Owners().Snapshot(native)->presenting && !FrameLifecycle::Owners().Snapshot(native)->maintenance),
              "registry lease leaked");
        if(name!="unregistered")Check(FrameLifecycle::Owners().Remove(native,1),"owner cleanup");
        std::cout<<"PASS "<<name<<'\n';return 0;
    }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
