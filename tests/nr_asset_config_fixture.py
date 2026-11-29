"""Compile the actual protected Config model accessors into host-side fixtures."""
from pathlib import Path
from test_mochizuki_model_alias20 import function

ROOT = Path(__file__).resolve().parents[1]
def methods():
    header = (ROOT/'OptiScaler/Config.h').read_text()
    source = (ROOT/'OptiScaler/Config.cpp').read_text()
    parts = [function(header,'    struct NrModelFlags')+';',function(header,'    NrModelFlags AssetModelFlags()'),
             'std::atomic<unsigned> _nrModelFlags{}; bool _int4MigrationConsumed=false; mutable std::mutex _danielMfgPathsMutex;']
    for name in ['PublishNrModelFlagsLocked','SetNrAssetOriginal','NrOriginalChoice','ConsumeNrInt4Migration']:
        signature = 'std::optional<bool> ' if name=='NrOriginalChoice' else 'void '
        parts.append(function(source,signature+'Config::'+name+'(').replace('Config::','',1))
    return '\n'.join(parts)

def settings_unit():
    import re
    from pathlib import Path
    product=ROOT/'OptiScaler'
    header=(product/'Config.h').read_text()
    source=(product/'Config.cpp').read_text()
    menu=(product/'dlssnr/DlssNr_Menu.cpp').read_text()
    profiles=(product/'dlssnr/backend/MochizukiProfilesMenu.h').read_text()
    body=(ROOT/'tests/nr_asset_settings_hf6.cpp.in').read_text()
    reset=function(menu,'static void ResetMochizuki(')
    person=function(menu,'static void UnsetPerson(')
    keys=(product/'dlssnr/backend/MochizukiAppearanceKeys.inc').read_text()
    names=set(re.findall(r'c->(\w+)',reset+person)) - {'name','SetNrAssetOriginal'}
    names.update(re.findall(r'LMP_\w+\((\w+)',keys))
    names.update(('MochizukiOriginalModel','MochizukiInt4','MainDllPath','DanielMfgDataPath','DanielMfgRuntimePath'))
    fields=[]
    for name in sorted(names):
        fields.append(next(line for line in header.splitlines() if re.match(r'\s*CustomOptional<.*> '+name+r'\b',line)))
    fields.append(header[header.index('#define MZR_F'):header.index('#undef MZR_B')+len('#undef MZR_B')])
    data={
        'OPTION':header[header.index('enum HasDefaultValue'):header.index('constexpr inline int UnboundKey')],
        'BOOL_TEXT':function(source,'std::string GetBoolValue('),
        'FIELDS':'\n'.join(fields), 'MODEL_METHODS':methods(),
        'PATH_TYPES':header[header.index('    struct DanielPaths'):header.index('    void CheckUpscalerFiles')],
        'PATH_METHODS':'\n'.join(function(source,k) for k in ('bool Config::TryCaptureNrAssetConfig(','Config::AssetConfig Config::NrAssetConfigLocked(','void Config::PublishNormalizedNrLibrary(')),
        'RELOAD':function(source,'void Config::ReloadNrAssetInputs()').split('{',1)[1].rsplit('}',1)[0],
        'SAVE':source[source.index('        std::optional<bool> originalForConfig;'):source.index('        ini.SetValue("DlssNr", "MochizukiCascadeDetail"')],
        'UNSET':function(menu,'template <class... Option> static void Unset('),'UNSET_PERSON':person,'RESET':reset,
        'APPLY_OPTION':function(profiles,'template<class Option> void ApplyOption('),'COMMIT':function(profiles,'    void Commit('),
    }
    for k,v in data.items():body=body.replace('// @'+k+'@',v)
    return '#include <iostream>\n'+body
