int main()
{
    ID3D12Resource depth{1}, motion{2}, texture{3};
    ID3D12GraphicsCommandList list;
    unsigned checks=0, failures=0, missingTags=0, wrongTags=0, badFrames=0;
    for (bool upscaler : {false,true})
    for (bool cropped : {false,true})
    for (bool overrideSize : {false,true})
    for (bool fullTag : {false,true})
    for (auto type : {FG_ResourceType::HudlessColor,FG_ResourceType::UIColor})
    for (auto lifetime : {FG_ResourceValidity::UntilPresent,FG_ResourceValidity::ValidNow})
    {
        auto& cfg=*Config::Instance();
        cfg={};
        State::Instance().activeFgInput=upscaler ? FGInput::Upscaler : FGInput::Other;
        XeFG_Dx12 f;
        auto key=f.Begin(1,&depth,&motion);
        auto index=key.ringIndex;
        f._interpolationWidth[index]=cropped ? 1600 : 1920;
        f._interpolationHeight[index]=cropped ? 900 : 1080;
        if (overrideSize)
        {
            cfg.FGRectWidth=1440;
            cfg.FGRectHeight=800;
            cfg.FGRectTop=67;
            cfg.FGRectLeft=101;
        }
        const unsigned expectedW=upscaler ? 1920u : overrideSize ? 1440u : f._interpolationWidth[index];
        const unsigned expectedH=upscaler ? 1080u : overrideSize ? 800u : f._interpolationHeight[index];
        Dx12Resource r{};
        r.resource=&texture;
        r.type=type;
        r.validity=lifetime;
        r.width=fullTag ? 1920 : (overrideSize ? 1440 : 1600);
        r.height=fullTag ? 1080 : (overrideSize ? 800 : 900);
        r.left=fullTag ? 0 : 7;
        r.top=fullTag ? 0 : 11;
        r.cmdList=lifetime==FG_ResourceValidity::ValidNow ? &list : nullptr;
        const bool compatible=r.width==expectedW && r.height==expectedH;
        const int before=XeFGProxy::calls;
        bool accepted=f.SetResource(&r);
        bool prepared=f.Dispatch(key);
        const bool tagged=XeFGProxy::calls!=before;
        ++checks;
        missingTags+=compatible && !tagged;
        wrongTags+=!compatible && tagged;
        badFrames+=!prepared;
        failures+=accepted!=compatible || tagged!=compatible || !prepared;
    }
    unsigned alphaFailures=0, drawFailures=0, alphaCases=0, drawCases=0;
    for (bool initializedPremult : {false,true})
    for (bool declaredPremult : {false,true})
    for (bool contextKnown : {false,true})
    for (bool manual : {false,true})
    for (auto lifetime : {FG_ResourceValidity::UntilPresent,FG_ResourceValidity::UntilPresentFromDispatch,
                          FG_ResourceValidity::ValidNow})
    {
        auto& cfg=*Config::Instance();
        cfg={};
        cfg.FGUIPremultipliedAlpha.value=declaredPremult;
        cfg.FGDrawUIOverFG.value=manual;
        State::Instance().activeFgInput=FGInput::Other;
        XeFG_Dx12 f;
        auto key=f.Begin(1,&depth,&motion);
        f._slInputFlagsKnown=contextKnown;
        f._slInputFlags=initializedPremult ? 0 : XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;
        Dx12Resource ui{};
        ui.type=FG_ResourceType::UIColor;
        ui.resource=&texture;
        ui.width=1920;ui.height=1080;ui.validity=lifetime;
        ui.cmdList=lifetime==FG_ResourceValidity::ValidNow ? &list : nullptr;
        const int before=XeFGProxy::calls;
        bool accepted=f.SetResource(&ui);
        bool prepared=f.Present(key);
        const bool tagged=XeFGProxy::calls!=before;
        bool shouldTag=contextKnown && initializedPremult==declaredPremult;
        ++alphaCases;
        alphaFailures+=!prepared || !accepted || tagged!=shouldTag;
    }
    unsigned resizeFailures=0, resizeCases=0;
    for(bool upscaler:{false,true})for(bool cropped:{false,true})
    {
        *Config::Instance()={};
        State::Instance().activeFgInput=upscaler ? FGInput::Upscaler : FGInput::Other;
        auto& display=State::Instance().currentSwapchainDesc.BufferDesc;
        display.Width=1280;display.Height=720;
        XeFG_Dx12 f;
        f._swapChain=State::Instance().currentFGSwapchain=&texture;
        auto key=f.Begin(1,&depth,&motion);
        f._interpolationWidth[1]=cropped?960:0;f._interpolationHeight[1]=cropped?540:0;
        for(bool stale:{false,true})
        {
            Dx12Resource ui{};
            ui.type=FG_ResourceType::UIColor;ui.resource=&texture;ui.validity=FG_ResourceValidity::UntilPresent;
            ui.width=stale?1920:(!upscaler&&cropped?960:1280);
            ui.height=stale?1080:(!upscaler&&cropped?540:720);
            ++resizeCases;
            resizeFailures+=f.SetResource(&ui)==stale;
        }
        if(!f.Present(key)) ++resizeFailures;
        display={};
        State::Instance().currentFGSwapchain=nullptr;
    }
    std::printf("resized_colors=%u failures=%u\n",resizeCases,resizeFailures);
    failures+=resizeFailures;
    unsigned changedFailures=0, changedCases=0;
    unsigned channelChecks=0, mismatchedChannels=0;
    double channelError=0.0;
    for (bool sourcePremult : {false,true})
    for (bool initPremult : {false,true})
    for (bool flipAfterDeclaration : {false,true})
    for (auto lifetime : {FG_ResourceValidity::UntilPresent,FG_ResourceValidity::UntilPresentFromDispatch,
                          FG_ResourceValidity::ValidNow})
    {
        auto& cfg=*Config::Instance();
        cfg={};cfg.FGDrawUIOverFG.value=true;cfg.FGUIPremultipliedAlpha.value=sourcePremult;
        XeFG_Dx12 f;
        f._slInputFlags=initPremult?0:XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;
        auto key=f.Begin(1,&depth,&motion);
        Dx12Resource ui{};
        ui.type=FG_ResourceType::UIColor;ui.resource=&texture;ui.width=1920;ui.height=1080;
        ui.validity=lifetime;ui.cmdList=lifetime==FG_ResourceValidity::ValidNow?&list:nullptr;
        auto beforeTag=XeFGProxy::calls, beforeDraw=uiDraws;
        bool ok=f.SetResource(&ui);
        if(flipAfterDeclaration) cfg.FGUIPremultipliedAlpha.value=!sourcePremult;
        ok=ok && f.Present(key);
        // CPU reference for the two verified RenderUI shader equations. The
        // production Present branch above selected drawnPremult for this frame.
        for (double alpha : {0.125, 0.45, 0.75, 1.0})
        for (double color : {0.1, 0.45, 0.85})
        for (double background : {0.0, 0.2, 0.8})
        {
            const double encoded = sourcePremult ? alpha * color : color;
            const double observed = (drawnPremult ? encoded : alpha * encoded) + (1-alpha)*background;
            const double expected = alpha*color + (1-alpha)*background;
            const double error = std::abs(std::clamp(observed,0.0,1.0)-std::clamp(expected,0.0,1.0));
            channelError += error * 255;
            mismatchedChannels += error > 1e-6;
            ++channelChecks;
        }
        ++changedCases;
        changedFailures+=!ok||uiDraws!=beforeDraw+1||drawnPremult!=sourcePremult||
            (XeFGProxy::calls!=beforeTag)!=(initPremult==sourcePremult);
    }
    std::printf("manual_CPU_reference_channels=%u mismatches=%u MAE_255=%.4f\n",
                channelChecks,mismatchedChannels,channelError/channelChecks);
    failures+=mismatchedChannels!=0;
    std::printf("source_alpha_cases=%u mismatches=%u\n",changedCases,changedFailures);
    failures+=changedFailures;
    for (bool full : {false,true})
    for (bool manual : {false,true})
    for (auto lifetime : {FG_ResourceValidity::UntilPresent,FG_ResourceValidity::UntilPresentFromDispatch,
                          FG_ResourceValidity::ValidNow})
    {
        auto& cfg=*Config::Instance();
        cfg={};
        cfg.FGRectLeft=121;cfg.FGRectTop=73;
        cfg.FGDrawUIOverFG.value=manual;
        State::Instance().activeFgInput=FGInput::Other;
        XeFG_Dx12 f;
        auto key=f.Begin(1,&depth,&motion);
        f._interpolationWidth[1]=1500;f._interpolationHeight[1]=800;
        Dx12Resource ui{};
        ui.type=FG_ResourceType::UIColor;ui.resource=&texture;ui.validity=lifetime;
        ui.width=full?1920:1500;ui.height=full?1080:800;
        ui.left=full?0:14;ui.top=full?0:23;
        ui.cmdList=lifetime==FG_ResourceValidity::ValidNow ? &list : nullptr;
        int beforeDraw=uiDraws, beforeTag=XeFGProxy::calls;
        bool accepted=f.SetResource(&ui);
        bool prepared=f.Present(key);
        bool tag=XeFGProxy::calls!=beforeTag;
        bool draw=uiDraws!=beforeDraw;
        bool placed=!draw || (lastRecording==(key.ringIndex+1)%4 && lastResourcesSlot==lastRecording &&
            lastRegion.left==ui.left && lastRegion.top==ui.top &&
            lastRegion.width==ui.width && lastRegion.height==ui.height &&
            lastRegion.targetLeft==(full?0u:121u) && lastRegion.targetTop==(full?0u:73u));
        ++drawCases;
        drawFailures+=!prepared || accepted!=(!full||manual) || draw!=manual || tag==full || !placed;
    }
    std::printf("alpha_cases=%u mismatches=%u manual_region_cases=%u mismatches=%u\n",
                alphaCases,alphaFailures,drawCases,drawFailures);
    failures+=alphaFailures+drawFailures;
    std::printf("color_region_cases=%u compatible_missing=%u incompatible_tagged=%u refused_frames=%u failures=%u\n",
                checks,missingTags,wrongTags,badFrames,failures);
    return failures!=0;
}
