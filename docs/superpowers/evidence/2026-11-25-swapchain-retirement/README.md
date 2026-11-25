# Refused swapchain retirement

`IFGFeature_Dx12::CreateSwapchain` and `CreateSwapchain1` previously ignored a failed `ReleaseSwapchain` result and entered native creation anyway. This is observable when retirement is deferred by an owner lease, native presentation or incomplete teardown.

The existing production-function COM boundary harness now covers rejected retirement for both factory methods. Before the correction, 2 of 28 checks failed: each call returned a newly created chain despite the rejection. After the two early returns, all 28 checks pass. The old chain, COM reference count and generation remain unchanged; native creation is not called. Successful replacement and preserved-chain resize remain covered.

The existing XeFG lifecycle-failure harness also passes after the shared base-class change. Its extracted functions exercise controlled native/SDK outcomes; neither test executes a Windows DXGI driver or a physical GPU. These development receipts precede the final committed build identity; final CI is the authoritative full-workflow receipt.
