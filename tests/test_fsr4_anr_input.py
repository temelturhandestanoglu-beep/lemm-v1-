#!/usr/bin/env python3
"""Exercise real DX12 common-FSR FG input bodies using official SDK 2.4 / FG4.0.2 descriptors."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
from test_custom_fg_runtime import block


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 headers=root/'external/fsr-sdk-2.4.0-fg-input';manifest=json.loads((headers/'SOURCE.json').read_text())
 for name,record in manifest['files'].items():
  if hashlib.sha256((headers/name).read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Official header hash mismatch: '+name)
 text=(root/'OptiScaler/inputs/FG/FfxApi_Dx12_FG.cpp').read_text();proxy=(root/'OptiScaler/proxies/FfxApi_Proxy.h').read_text();router=(root/'OptiScaler/inputs/FfxApi_Dx12.cpp').read_text()
 sections={'CREATE_NEW':block(text,'    else if (desc->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_NEW_DX12)'),'CREATE_HWND':block(text,'    else if (desc->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_FOR_HWND_DX12)'),'QUERY':block(text[text.index('ffxReturnCode_t ffxQuery_Dx12FG('):],'    if (desc->type == FFX_API_QUERY_DESC_TYPE_FRAMEGENERATION_GPU_MEMORY_USAGE)'),'CREATE_SC':block(text,'    else if (desc->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_WRAP_DX12)'),'DESTROY':block(text,'ffxReturnCode_t ffxDestroyContext_Dx12FG('),'CONFIGURE':block(text[text.index('#endif',text.index('ffxReturnCode_t ffxConfigure_Dx12FG(')):],'    if (desc->type == FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION)'),'CREATE':block(text[text.index('ffxReturnCode_t ffxCreateContext_Dx12FG('):],'    if (desc->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION)'), 'LEGACY':block(text,'    else if (desc->type == FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE)'), 'V2':block(text,'    else if (desc->type == FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE_V2)'), 'FRAME':block(text,'void CheckForFrame('),'INDEX':block(text,'int IndexForFrameId('),'TYPE':block(proxy,'    static FFXStructType GetType('),'ROUTER':block(router[router.index('ffxReturnCode_t ffxDispatch_Dx12('):],'    if (type == FFXStructType::SwapchainDX12 || type == FFXStructType::FG)')}
 sections['RETAIN_SC']=block(text,'static bool RetainInputSwapchain(')
 sections['OWNER_REGISTRY']=text[text.index('// Each FFX swapchain context'):text.index('static bool RetainInputSwapchain(')]
 sections['INDIRECT']=block(proxy,'    static FFXStructType GetIndirectType(')
 sections['CONFIGURE_ROUTER']=block(router[router.index('ffxReturnCode_t ffxConfigure_Dx12('):],'    if (type == FFXStructType::SwapchainDX12 || type == FFXStructType::FG)')
 sections['QUERY_ROUTER']=block(router[router.index('ffxReturnCode_t ffxQuery_Dx12('):],'    if (type == FFXStructType::SwapchainDX12 || type == FFXStructType::FG)')
 sections['CREATE_CAPTURE']=router[router.index('    const bool isFgType ='):router.index('    bool upscaleContext =',router.index('    const bool isFgType ='))]
 sections['GAME_DENOISER']=block(router,'static FfxModule* GameDenoiserFor(')
 outer_cfg=block(router,'ffxReturnCode_t ffxConfigure_Dx12(');outer_query=block(router,'ffxReturnCode_t ffxQuery_Dx12(');outer_dispatch=block(router,'ffxReturnCode_t ffxDispatch_Dx12(')
 sections['CONFIGURE_OUTER_PREFIX']=outer_cfg[outer_cfg.index('{')+1:outer_cfg.index('    if (desc->type == FFX_API_CONFIGURE_DESC_TYPE_UPSCALE_KEYVALUE)')]
 sections['CONFIGURE_OUTER_SUFFIX']=outer_cfg[outer_cfg.rfind('    if (Config::Instance()->EnableHotSwapping.value_or_default())'):outer_cfg.rfind('}')]
 sections['QUERY_OUTER_PREFIX']=outer_query[outer_query.index('{')+1:outer_query.index('    if (desc->type == FFX_API_QUERY_DESC_TYPE_GET_VERSIONS &&')]
 sections['QUERY_OUTER_SUFFIX']=outer_query[outer_query.index('    // Need to redirect base queries to real FfxApi'):outer_query.rfind('}')]
 sections['DISPATCH_OUTER_PREFIX']=outer_dispatch[outer_dispatch.index('{')+1:outer_dispatch.index('    // Skip OptiScaler stuff')]
 sections['DISPATCH_OUTER_SUFFIX']=outer_dispatch[outer_dispatch.index('    // Skip OptiScaler stuff'):outer_dispatch.index('    if (context == nullptr || !_initParams.contains(*context))')]
 query=block(text,'ffxReturnCode_t ffxQuery_Dx12FG(')
 sections['QUERY_PREFIX']=query[query.index('#endif')+len('#endif'):query.index('    if (desc->type == FFX_API_QUERY_DESC_TYPE_FRAMEGENERATION_GPU_MEMORY_USAGE)',query.index('#endif'))]
 sections['QUERY_TAIL']=query[query.rfind('    return '):query.rfind('}')]
 cfg=block(text,'ffxReturnCode_t ffxConfigure_Dx12FG(');disp=block(text,'ffxReturnCode_t ffxDispatch_Dx12FG(')
 sections['CONFIGURE_PREFIX']=cfg[cfg.index('#endif')+len('#endif'):cfg.index('    if (desc->type == FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION)',cfg.index('#endif'))]
 sections['DISPATCH_PREFIX']=disp[disp.index('#endif')+len('#endif'):disp.index('    if (desc->type == FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION)',disp.index('#endif'))]
 sections['DISPATCH_TAIL']=disp[disp.rfind('    return '):disp.rfind('}')]
 sections['CONFIGURE_TAIL']=cfg[cfg.rfind('    return '):cfg.rfind('}')]
 sections['OWN']=block(text,'bool IsFfxInputContext(')
 sections['VALIDATE']=block(text,'static ffxReturnCode_t ValidateInputContext(')
 sections['RESET']=block(text,'static void ResetFrameGenerationInput(')
 sections['DESTROY_OUTER']=block(router,'ffxReturnCode_t ffxDestroyContext_Dx12(')
 sections['ABI']=block(text,'struct ffxDispatchDescFrameGenerationPrepareV2').replace('struct ffxDispatchDescFrameGenerationPrepareV2','struct ProductionPrepareV2')+';'
 unit=Path(__file__).with_name('fsr4_anr_input.cpp.in').read_text()
 for k,v in sections.items():unit=unit.replace('// @'+k+'@',v)
 source=out/'fsr4.cpp';source.write_text(unit);binary=out/'fsr4';headers=root/'external/fsr-sdk-2.4.0-fg-input'
 cmd=['c++','-std=c++20','-g','-O1','-Wno-deprecated-declarations','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(root),'-I'+str(headers/'api/include'),'-I'+str(headers/'framegeneration/include'),str(source),'-o',str(binary)]
 r=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
 if r.returncode:print(r.stderr);return r.returncode
 records=[]
 abi_source=out/'resource-abi.cpp';abi_source.write_text('#define __declspec(x)\n#include <ffx_api_types.h>\n#include <cstddef>\n#include <iostream>\nint main(){std::cout<<sizeof(FfxApiResource)<<" "<<sizeof(FfxApiResourceDescription)<<" "<<offsetof(FfxApiResource,resource)<<" "<<offsetof(FfxApiResource,description)<<" "<<offsetof(FfxApiResource,state);}')
 resource_abi={}
 for key,include in [('production_legacy',root/'external/FidelityFX-SDK/ffx-api/include/ffx_api'),('official_fg402',headers/'api/include')]:
  exe=out/('resource-abi-'+key);build=subprocess.run(['c++','-std=c++20','-I'+str(include),str(abi_source),'-o',str(exe)],capture_output=True,text=True)
  if build.returncode:print(build.stderr);return build.returncode
  result=subprocess.run([str(exe)],capture_output=True,text=True,check=True);resource_abi[key]=result.stdout
 records.append({'case':'nested-resource-abi','exit_code':int(resource_abi['production_legacy']!=resource_abi['official_fg402']),'output':str(resource_abi)})
 for case in ['frame-zero','frame-zero-restart','frame-zero-recreate','ownership-static-teardown','ownership-explicit-teardown','ownership-new','ownership-hwnd','ownership-wrap','ownership-overlap','ownership-release-retry','ownership-external-wrapper','ownership-factory-failure','version-before-backend','backend-before-version','legacy-create','legacy-camera-meter','v2-camera-meter','v2-reset-resource-scale','v2-paused','abi-layout','overlap-destroy','overlap-dispatch','overlap-configure','swapchain-overlap-destroy','swapchain-release-failure','foreign-dispatch','foreign-configure','create-missing-backend','foreign-destroy','owned-unknown-dispatch','repeated-overlap','stale-query','query-without-context','swapchain-new-failure','swapchain-hwnd-failure','swapchain-new-overlap','swapchain-hwnd-overlap','tracked-upscaler-destroy','tracked-upscaler-hot-swap','native-denoiser-destroy','capture-configure','capture-query','capture-dispatch','capture-stale-configure','capture-stale-query','capture-stale-dispatch','capture-foreign-passthrough','capture-unknown-configure','capture-unknown-query','capture-unknown-dispatch','capture-denoiser-configure','capture-denoiser-query','capture-denoiser-dispatch','capture-stale-denoiser-query','capture-native-denoiser-null-query']:
  r=subprocess.run([str(binary),case],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'});records.append({'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(case,r.returncode,(r.stdout+r.stderr).strip())
 (out/'results.json').write_text(json.dumps({'cases':records,'production_source_sha256':hashlib.sha256(text.encode()).hexdigest(),'token_header_sha256':hashlib.sha256((root/'OptiScaler/inputs/FG/FGInputContextTokens.h').read_bytes()).hexdigest(),'production_sha256':{k:hashlib.sha256(v.encode()).hexdigest()for k,v in sections.items()},'official_headers_sha256':{str(f.relative_to(headers)):hashlib.sha256(f.read_bytes()).hexdigest()for f in headers.rglob('*.h')},'compile_command':cmd,'gpu_executed':False,'windows_executed':False,'resource_abi':resource_abi,'boundaries':['native GPU/resource/context sink for ANR DLSSG output','DX12 device','resource-state translation']},indent=2)+'\n');return int(any(x['exit_code']for x in records))
if __name__=='__main__':raise SystemExit(main())
