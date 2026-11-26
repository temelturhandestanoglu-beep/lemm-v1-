int main()
{
    using namespace FrameLifecycle;
    using namespace FrameLifecycle::Dx12;
    IUnknown native, alias, foreign;
    const auto nativeId=Identity(&native), owner=std::uintptr_t(0x103);
    assert(RegisterOwner(&native,owner,2));
    assert(Owners().AddAlias(reinterpret_cast<std::uintptr_t>(&alias),nativeId));
    const auto initial=Owners().Snapshot(nativeId);
    assert(initial && initial->provider==2 && initial->generation==1);
    assert(!RegisterOwner(&native,owner+1,2));
    assert(!RegisterOwner(&native,owner,3));
    {
        PresentScope outer(&alias,owner);
        assert(outer);
        PresentScope recursive(&native,owner);
        assert(!recursive); // public recursion has no native continuation grant
        std::atomic<bool> otherThreadEntered=false;
        std::thread other([&]{PresentScope race(&native,owner);otherThreadEntered=static_cast<bool>(race);});
        other.join();assert(!otherThreadEntered);
        MaintenanceScope publicResize(&native,owner,true);
        assert(!publicResize); // boolean alone is not a continuation proof
        {
            NativeForwardScope forward(&native);
            PresentScope delegated(&alias,owner);
            assert(delegated);
            MaintenanceScope callbackResize(&native,owner,true);
            assert(callbackResize);
            assert(!Frame(&native,7,7));
            PresentScope nestedDuringResize(&native,owner);
            assert(!nestedDuringResize);
            assert(callbackResize.Renew());
            assert(Owners().Snapshot(nativeId)->generation==2);
            {
                ResizeForwardScope resizeForward(&native);
                MaintenanceScope innerResize(&alias,owner);
                assert(innerResize && innerResize.Renew());
                assert(Owners().Snapshot(nativeId)->generation==2); // one native resize transaction
            }
            std::thread denied([&]{MaintenanceScope race(&native,owner,true);assert(!race);});
            denied.join();
            assert(!Owners().Remove(nativeId,owner));
        }
        assert(Frame(&native,8,8)->swapchainGeneration==2);
        PresentScope noLeakedGrant(&native,owner);
        assert(!noLeakedGrant);
        assert(RegisterOwner(&foreign,owner+1,2));
        NativeForwardScope wrongForward(&foreign);
        PresentScope wrongKeyBorrow(&native,owner);
        assert(!wrongKeyBorrow);
    }
    {
        MaintenanceScope resize(&native,owner);
        assert(resize);
        assert(!Owners().Remove(nativeId,owner));
        PresentScope blocked(&native,owner);assert(!blocked);
        {NativeForwardScope explicitIndexAdvance(&native,true);
         PresentScope maintenancePresent(&alias,owner);
         assert(maintenancePresent && maintenancePresent.MaintenanceContinuation());}
        assert(resize.Renew()); // format-only success invalidates exactly as size change
        assert(resize.Renew());
        assert(Owners().Snapshot(nativeId)->generation==3);
    }
    {MaintenanceScope failedResize(&native,owner);assert(failedResize);}
    assert(Owners().Snapshot(nativeId)->generation==3); // failed native call did not renew
    Owners().RemoveAlias(reinterpret_cast<std::uintptr_t>(&alias),nativeId);
    assert(!Owners().Snapshot(reinterpret_cast<std::uintptr_t>(&alias)));
    assert(Owners().Snapshot(nativeId)->session==initial->session);
    assert(Owners().Remove(nativeId,owner));
    assert(!Owners().Snapshot(reinterpret_cast<std::uintptr_t>(&alias)));
    assert(RegisterOwner(&native,owner,2));
    const auto replacement=Owners().Snapshot(nativeId);
    assert(replacement->session!=initial->session && replacement->generation==1);
    assert(Owners().Remove(nativeId,owner));assert(Owners().Remove(Identity(&foreign),owner+1));
    assert(OwnerScopes::current==nullptr);
    std::atomic<bool> flagSet=false,flagRelease=false;
    std::thread recursionFlag([&]{NativeResizeFlags::_skipResize=true;NativeResizeFlags::_skipResize1=true;
        flagSet=true;while(!flagRelease.load())std::this_thread::yield();
        assert(NativeResizeFlags::_skipResize && NativeResizeFlags::_skipResize1);});
    while(!flagSet.load())std::this_thread::yield();
    assert(!NativeResizeFlags::_skipResize && !NativeResizeFlags::_skipResize1);
    flagRelease=true;recursionFlag.join();
    std::puts("PASS exact native owner, explicit forwarding, cross-thread exclusion, atomic resize upgrade, generation renewal and address reuse");
}
