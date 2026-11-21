{
            ScopedSkipParentWrapping skipParentWrapping {};
            result = o_CreateSwapChainForHwnd(realFactory, pDevice, hWnd, &localDesc,
                                              pFullscreenDesc != nullptr ? &localFullscreenDesc : nullptr,
                                              pRestrictToOutput, ppSwapChain);
            if (SUCCEEDED(result) && *ppSwapChain != nullptr)
                BindDanielNativeResult(*ppSwapChain, pDevice);
        }