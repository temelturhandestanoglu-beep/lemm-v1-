"""Compose one actual checker/host/menu TU. Only Windows services and closed fixture bytes are substituted."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from test_daniel_bootstrap import cpp_block, runtime_boundary

CASES=('actual_blocked_draw','actual_blocked_compat','unbound-menu','warm-compat','daniel-denied','win-id-open','win-id-info','win-id-zero','win-id-good','stable-denial','stable-missing','stable-valid','stable-bad-hash','unchanged-content','unchanged-compat','bad-content',
       *(f'{name}-{when}' for name in ('runtime','manifest','shader','weight') for when in ('during','after')))
def sha(data):return hashlib.sha256(data).hexdigest()

def production_tree(repo,out,revision):
    if not revision:return repo
    commit=subprocess.check_output(['git','rev-parse','--verify',revision+'^{commit}'],cwd=repo,text=True).strip()
    paths=['OptiScaler/Config.cpp','OptiScaler/DllNames.h','OptiScaler/hooks/LibraryLoad_Hooks.cpp',
           'OptiScaler/dlssnr','OptiScaler/diagnostics','OptiScaler/framegen/nvngx','OptiScaler/include/imgui',
           'third_party/mochizuki/windows/src/core','external/nlohmann/json.hpp']
    archive=out/'production.tar'
    subprocess.run(['git','archive','--format=tar','-o',str(archive),commit,*paths],cwd=repo,check=True)
    tree=out/'production-base'
    with tarfile.open(archive) as snapshot:
        snapshot.extractall(tree,filter='data')
    archive.unlink()
    (out/'production-base.json').write_text(json.dumps({'commit':commit,'paths':paths},indent=2)+'\n')
    return tree

def prepare(root,out,vendor=None,fixtures=None):
    fixtures=fixtures or root
    def source(file):return file.read_text()

    backend=root/'OptiScaler/dlssnr/backend'
    runtime=root/'OptiScaler/framegen/nvngx'
    platform=runtime_boundary(root,fixtures)
    base=out/'real-assets'
    mod=base/'mod'
    mod.mkdir(parents=True)
    data=mod/'dlssnr-amd'
    data.mkdir()
    # CI has no proprietary payloads. Use the same selection, paths, lengths,
    # algorithms and pin comparisons with deterministic files and explicit trust data.
    # --vendor uses the real release payload and leaves every compiled digest intact.
    manifest={'schema':1,'release':'H024','product_version':'1.1','runtime_files':[],'model_files':[]}
    changes={}
    def payload(group,rel,content=None,source=None):
        f=mod/rel
        f.parent.mkdir(parents=True,exist_ok=True)
        if source:shutil.copyfile(source,f)
        else:f.write_bytes(content)
        digest=sha(f.read_bytes())
        manifest[group].append({'path':rel,'bytes':f.stat().st_size,'sha256':digest})
        return digest
    def vendor_path(name):
        return Path(vendor[name]) if vendor else None
    payload('runtime_files','dlssnr-amd/lemmylevni/MochizukiNative.dll',b'fixture native runtime',
            vendor_path('runtime'))
    payload('runtime_files','MochizukiNrRuntime.dll',b'fixture compatibility runtime',vendor_path('compat'))
    weight=payload('model_files','dlssnr-amd/CC_SMALL_FP8.bin',b'controlled selected weight',vendor_path('weight'))
    model=source(backend/'NrAssetModelSelection.h')
    canonical='7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33'
    if vendor:assert weight==canonical
    else:changes[canonical]=weight;model=model.replace(canonical,weight)
    (out/'NrAssetModelSelection.h').write_text(model)
    catalogue=source(backend/'NrMochiShaderFiles.h')
    masks={name:int(value) for name,value in re.findall(r' (kMochi\w+) = (\d+)u',catalogue)}
    for rel,size,digest,mask in re.findall(r'{ "([^"]+)", (\d+), "([0-9a-f]+)", (kMochi\w+) }',catalogue):
        if not masks[mask] & (masks['kMochiCommon']|masks['kMochiCompatibility']):continue
        if vendor:
            original=vendor_path('shaders')/rel
            if not original.is_file():original=vendor_path('compat_shaders')/rel
            if not original.is_file() and '/legacy104/' in rel:
                legacy=rel.replace('/legacy104/','/')
                original=next(path for path in (vendor_path('compat_shaders')/legacy,vendor_path('legacy')/legacy)
                              if path.is_file() and sha(path.read_bytes())==digest)
            actual=payload('runtime_files',rel,source=original)
            assert actual==digest,rel
        else:
            actual=payload('runtime_files',rel,bytes(int(size)))
            changes[digest]=actual
    if not vendor:
        catalogue=re.sub(r'"([a-f0-9]{64})"',lambda m:'"'+changes.get(m[1],m[1])+'"',catalogue)
    (out/'NrMochiShaderFiles.h').write_text(catalogue)
    (out/'NrEngineAssets.h').write_text(source(backend/'NrEngineAssets.h'))
    (mod/'OptiScaler').mkdir(exist_ok=True)
    (mod/'OptiScaler/h024-assets.json').write_text(json.dumps(manifest))
    (mod/'dlssnr-amd.ini').write_text('[Lemmylevni]\nSettingsSchema=110\nAdapter=native\n[Network]\nModel=CC_SMALL_FP8\n')
    host=base/'host.bin'
    if vendor:shutil.copyfile(vendor_path('host'),host)
    else:
        with host.open('wb') as f:f.write(b'controlled host');f.truncate(15724544)
    contract=source(runtime/'DanielHostContract.h')
    canonical='2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
    if vendor:assert sha(host.read_bytes())==canonical
    else:
        changes[canonical]=sha(host.read_bytes())
        contract=contract.replace(canonical,changes[canonical])
    (out/'fixture-host.h').write_text(contract)
    platform=platform.replace('#include <framegen/nvngx/DanielHostContract.h>', '#include "fixture-host.h"')
    (out/'trust-data.json').write_text(json.dumps(dict(vendor=vendor,fixture_digest_replacements=changes),indent=2))
    storage=source(backend/'mochizuki_runtime/MochizukiStorageRoots.h').replace(
        '    return fs::is_directory(root, error) && !error;', '    ::ObserveRootQuery();\n    return fs::is_directory(root, error) && !error;')
    (out/'fixture-roots.h').write_text(storage)
    (out/'LemmylevniControls.h').write_text(source(backend/'LemmylevniControls.h').replace(
        '"mochizuki_runtime/MochizukiStorageRoots.h"','"fixture-roots.h"'))
    for name in ('MochizukiOfficialControlsMenu.h','MochizukiNativeSettingsMenu.h','ObservedNrOptions.h'):
        (out/name).write_text(source(backend/name))
    # Use the single existing Win32 file descriptor and OpenSSL BCrypt adapter for both providers.
    a=platform.index('namespace DlssNr::Backend {class CheckedAsset {')
    b=platform.index('static DWORD GetCurrentThreadId()',a)
    platform=platform[:a]+platform[b:]
    platform=platform.replace('struct Handle {','struct Handle {std::filesystem::path path;')
    platform=platform.replace('    handle->file=std::fopen','    handle->path=file;\n    handle->file=std::fopen')
    platform=platform.replace('struct Config {','''#include "dlssnr/backend/NrEngineProfiles.h"
#include "dlssnr/backend/Selector.h"
struct Config {
    CfgOpt<std::string> NrBackend{{std::string("mochizuki")}};
    CfgOpt<bool> DlssNrEnabled{{true}},DlssNrApplyAfterRR{{false}},DlssNrPresent{{false}};
    DlssNr::Backend::Profiles::State _nrEngineProfiles;
    std::mutex _nrProfileMutex;
    void PublishNrIdlePolicy(){}
    bool NrEngineSwitchSupported()const{return _nrEngineProfiles.CanSelect();}
    bool QueueNrEngine(DlssNr::Backend::Kind,bool);
''')
    controller=source(backend/'NrAssetCheck.h').split('namespace DlssNr::Backend {',1)[1]
    selected=source(backend/'Selector.cpp')
    controls=source(backend/'LemmylevniControls.cpp')
    config=source(root/'OptiScaler/Config.cpp')
    menu=source(root/'OptiScaler/dlssnr/DlssNr_Menu.cpp')
    body=re.sub(r'^\s*#include.*$','',source(runtime/'DanielRuntime.cpp'),flags=re.M)
    # Compile the exact Windows-only file ID branch against the metadata API boundary below.
    identity=cpp_block(body,'NrFileIdentity FileIdentity(')
    assert identity.count('#ifdef _WIN32')==1
    body=body.replace(identity,identity.replace('#ifdef _WIN32','#if 1'))
    platform=platform.replace('const auto file=std::filesystem::path(path);',
        'const auto file=std::filesystem::path(path);\n'
        '    if(access==FILE_READ_ATTRIBUTES && metadataFault==1 && file.filename()=="amd_fidelityfx_dx12.dll")return INVALID_HANDLE_VALUE;')
    platform=platform.replace('template<class C> static HANDLE CreateFileW',
        'unsigned metadataFault=0; constexpr DWORD FILE_READ_ATTRIBUTES=128, FILE_SHARE_WRITE=2,FILE_SHARE_DELETE=4;\n'
        'template<class C> static HANDLE CreateFileW')
    check=source(backend/'NrCheckedAsset.h').replace('#include <windows.h>','')
    # The normal render callback, including Config->Profiles->RequestSelection/Invalidate.
    draw=menu[menu.index('        Backend::EngineMenu::Draw'):menu.index('        ImGui::Separator();',menu.index('        Backend::EngineMenu::Draw'))]
    scope=next((line.strip() for line in menu.splitlines() if 'ObserveStorageRoots observedRoots' in line),'')
    extra=(fixtures/'tests/nr_menu_real_platform.cpp.in').read_text()
    extra=extra.replace('// @CHECKED_ASSET@',check).replace('// @RUNTIME@',body).replace('// @ROOTS@',
        '\n'.join(cpp_block(controls,sign) for sign in ('mochi::storage::Roots StorageRoots()', 'std::filesystem::path File()', 'Options Read()', 'bool OriginalModelInstalled()', 'bool ReadNativeConfig(', 'mochi::settings110::RouteRequest NativeRouteRequest()')))
    # Older menus perform direct reads and have no asynchronous menu worker.
    menu_cache=''
    if 'LemmylevniControls::ObserveMenuSettings()' in menu:
        menu_cache=controls[controls.index('namespace {\nusing MenuClock'):controls.rindex('} // namespace DlssNr::LemmylevniControls')]
    if 'bool SaveMenuDrag(' in menu_cache:
        # The cold/warm file-check fixture forbids user writes. The held-slider fixture exercises the real writer.
        menu_cache='static bool SaveObserved(const Options&,const Options*,const MenuReadout*,uint64_t(*)()){throw std::runtime_error("unexpected menu drag save");}\n'+menu_cache
    extra=extra.replace('// @MENU_CACHE@',menu_cache)
    extra=extra.replace('const bool installed=std::filesystem::is_regular_file(model,ec);',
        '++(CheckFixture::workerRole ? CheckFixture::workerModelReads : CheckFixture::uiModelReads);\n'
        '                const bool installed=std::filesystem::is_regular_file(model,ec);')
    root_entry='mochi::storage::Roots StorageRoots()\n{'
    assert extra.count(root_entry)==1
    extra=extra.replace(root_entry,root_entry+'\n    if(!CheckFixture::workerRole)++CheckFixture::uiRootCalls;')
    extra=extra.replace('// @READ_OPTIONS@',cpp_block(source(backend/'LemmylevniControlsSettings.h'),'inline Options ReadOptions('))
    compat=menu[menu.index('            auto lemmy = '):menu.index('            HelpMarker("Lemmylevni Edition')]
    extra=extra.replace('// @COMPAT_READS@',compat+'\n        CheckFixture::observedModel=oldInstalled;')
    extra=extra.replace('return mochi::storage::Usable(roots) &&\n        std::filesystem::is_regular_file',
        'return mochi::storage::Usable(roots) && (++(CheckFixture::workerRole ? CheckFixture::workerModelReads : CheckFixture::uiModelReads),true) &&\n        std::filesystem::is_regular_file')
    extra=extra.replace('// @NATIVE_DRAW@','\n'.join(line for line in menu.splitlines() if 'const bool mochiSelected=' in line or 'const bool officialControlsOwn=' in line or 'auto menuSettings=' in line))
    extra=extra.replace('// @SELECTOR@','\n'.join(cpp_block(selected,sign) for sign in ('std::atomic<std::uint64_t>& Selection()', 'Live::Request RequestedSelection()', 'bool RequestSelection(')))
    extra=extra.replace('// @QUEUE@',cpp_block(config,'bool Config::QueueNrEngine('))
    extra=extra.replace('// @CONTROLLER@','namespace DlssNr::Backend {'+controller)
    extra=extra.replace('// @DRAW@',draw).replace('// @SCOPE@',scope)
    (out/'nr_asset_controller.inc').write_text(platform+'\n'+extra)
