"""Rebuild the Config, INI, RenoDX and control cross-reference from tracked production sources."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
reno = 'dlssnr/backend/MochizukiRenoKeys.inc'
EXCLUDE = {'Config.h', 'Config.cpp', 'menu/Inventory222.inc'}
ALIASES = {
    'DlssNr.LemmyGuardShadow': 'DlssNr.LemmyAdaptiveBlack',
    'FSR-RR.ZeroRoughHandover': 'FSR-RR.FloorHandover',
    'FSR.Fsr4ForceModel': 'FSR.Fsr4GpuSupport',
    'Nukems.MakeDepthCopy': 'NvngxFG.MakeDepthCopy',
}
LEGACY = set('''MochizukiLayerMode MochizukiOptimizedLayers MochizukiSmallOptimizedLayers
MochizukiRenoFastMethod LemmyAdaptiveBlack LemmyToneFidelity LemmyColourFidelity LemmyLightColour
_DONTUSE_Fsr4ForceEnableInt8'''.split())
TOKEN = re.compile(r'''R"(\w*)\(.*?\)\1"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])'|//[^\n]*|/\*.*?\*/''', re.S)


def read(path):
    return path.read_text(encoding='utf-8-sig', errors='replace')


def mask(text, strings=True):
    # Keep offsets and line numbers. URLs in strings are not C++ comments.
    def replace(match):
        value = match[0]
        return re.sub('[^\n]', ' ', value) if strings or value.startswith('/') else value
    return TOKEN.sub(replace, text)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def joined(values):
    return ','.join(sorted(values))


def fields_in(text, fields):
    return fields.intersection(re.findall(r'(?:\.|->|Config::)\s*(\w+)', text))


def closes(code):
    stack, ends = [], {}
    for m in re.finditer(r'[(){}]', code):
        i = m.start()
        if m[0] in '({':
            stack.append(i)
        elif stack and code[stack[-1]] == ('(' if m[0] == ')' else '{'):
            ends[stack.pop()] = i
    return ends


def scan_ini(text):
    section, keys = None, set()
    for line in text.splitlines():
        if m := re.match(r'^\s*\[([^]]+)\]\s*$', line):
            section = m[1]
        elif section and (m := re.match(r'^\s*([\w.\-]+)\s*=', line)):
            keys.add(section+'.'+m[1])
    return keys


def templates():
    raw = scan_ini(read(root/'OptiScaler.ini'))
    package = read(root/'tools/PACKAGE_RELEASE.ps1')
    blocks = [scan_ini(m[2]) for m in re.finditer(r"""@(["'])\s*\n(.*?)\n\1@""", package, re.S)]
    sections = {k.split('.')[0] for k in raw}
    packaged = {k for k in raw if not k.startswith('DlssNr.')}
    for block in blocks:
        packaged.update(k for k in block if k.startswith('DlssNr.') or k.split('.')[0] not in sections)
    check(any(k.startswith('DlssNr.') for k in packaged), 'missing replacement [DlssNr] here-string')
    return raw, packaged


def config_io(cfg, fields, macros):
    # The section and key belong to this call. Never merge repeated names like Enabled or DebugView.
    text, code = mask(cfg, False), mask(cfg)
    ends = closes(code)
    refs, links, names = defaultdict(lambda: defaultdict(set)), defaultdict(set), defaultdict(set)
    def record(role, section, key, start, options):
        label = section+'.'+key
        ident = label.casefold()
        names[ident].add(label)
        refs[ident][role].add('Config.cpp#'+str(code.count('\n', 0, start)+1))
        links[ident].update(options)

    pattern = r'\b(read[A-Z]\w*(?:<[^>]+>)?|SetValue|SaveOverride|Delete)\s*\(\s*"([^"]+)"\s*,\s*"([^"]+)"'
    for m in re.finditer(pattern, text):
        role = 'read' if m[1].startswith('read') else 'delete' if m[1] == 'Delete' else 'write'
        start = m.start()
        if code[start].isspace():
            continue
        stop = ends[code.index('(', start)]
        if role == 'read':
            # Resolve direct set_from_config, ParseOverride, then validated if(auto setting=read(...)).
            before = code[max(code.rfind(x, 0, start) for x in ';{}')+1:start]
            match = re.search(r'\b(\w+)\s*\.\s*set_from_config\s*\([^;{}]*$', before)
            options = {match[1]} if match else set()
            if not options and m[3] in fields and m[2] == 'DlssNr':
                options = {m[3]}
            if not options:
                until = re.split(r'\bread[A-Z]\w*', code[stop+1:stop+850], 1)[0]
                after = re.search(r'\b(\w+)\s*\.\s*set_from_config\s*\(', until)
                if after:
                    options.add(after[1])
        else:
            options = fields_in(code[start:stop], fields)
        record(role, m[2], m[3], start, options & fields)
        if m[1] == 'SaveOverride':
            record('delete', m[2], m[3], start, options & fields)
    for m in re.finditer(r'SaveUpscaler\(\s*"([^"]+)"\s*,\s*Instance\(\)->(\w+)', text):
        record('write', 'Upscalers', m[1], m.start(), {m[2]})
    include = list(re.finditer(r'#include "[^"]*MochizukiRenoKeys.inc"', text))
    check(len(include) == 2, 'RenoDX read or write expansion missing')
    for role, where in zip(('read', 'write'), include):
        block = text[text.rindex('#define MZR_F', 0, where.start()):where.start()]
        token = r'read\w+\("DlssNr", #name\)' if role == 'read' else r'SetValue\("DlssNr", #name,'
        check(len(re.findall(token, block)) == 3, 'RenoDX '+role)
        for field in macros:
            record(role, 'DlssNr', field, where.start(), {field})
    for old, current in ALIASES.items():
        check(old.casefold() in refs and current.casefold() in refs, 'stale alias '+old)
        links[old.casefold()] = links[current.casefold()].copy()
    return refs, links, names


def tracked():
    files = subprocess.check_output(['git', 'ls-files', '-z', '--', 'OptiScaler'], cwd=root)
    for name in sorted(files.decode('utf8').split('\0')):
        if not name:
            continue
        path = Path(name).relative_to('OptiScaler')
        if (path.as_posix() in EXCLUDE or 'include' in path.parts or 'i18n' in path.parts or
                path.suffix not in ('.h', '.cpp', '.inc', '.hpp', '.inl')):
            continue
        yield path.as_posix(), read(root/name)


# Config wrappers are inventoried at their call sites as well as the underlying ImGui edits.
WIDGET = re.compile(r'\b(?:ImGui::(Checkbox\w*|Slider\w*|VSlider\w*|Drag\w*|Combo|BeginCombo|Input\w+|'
                    r'TreeNode(?:Ex)?|CollapsingHeader|TextLinkOpenURL|ColorEdit\d|ColorPicker\d|ColorButton|\w*Button|Selectable|MenuItem|ListBox|BeginListBox)|'
                    r'(search\.Draw|ScopedCollapsingHeader|DeferredSlider|InheritedProfileCombo|PassOverrideSlider|FastStrengthSlider|liveSlider|slider|'
                    r'ConfigCheckbox|ShowResetButton|SliderUInt|PopulateCombo|RenderKeybind|RenderRatioOverrideSlider|'
                    r'AddDLSSRenderPreset|AddDLSSDRenderPreset|AddResourceBarrier|presetSwatches|RenderFGModeSlider|'
                    r'RenderUpscalerCombo|RenderStepSlider|RenderLanguageCombo|MochizukiRenoGroup))\s*\(')


def controls(name, source, code, fields):
    ends = closes(code)
    assignments = defaultdict(list)
    for match in re.finditer(r'\b(\w+)\s*=(?!=)\s*([^;{}]+);', code):
        assignments[match[1]].append((match.start(), fields_in(match[2], fields)))
    function = list(re.finditer(r'^\w[\w \t:<>,*&]*\b(\w+)\s*\([^;]*?\)\s*\n\{', code, re.M))
    for m in WIDGET.finditer(code):
        kind = m[1] or m[2]
        start, end = m.start(), ends[m.end()-1]
        # Exclude function declarations / definitions and macro names, not macro bodies.
        if m[2] and (name == 'menu/menu_common.h' or re.match(r'\s*(?:const\s*)?\{', code[end+1:])):
            continue
        routine = next((x[1] for x in reversed(function) if x.end() < start), '')
        args = code[m.end():end]
        label = ' '.join(source[m.end():end].split()).replace('\\ ', '')[:112]
        position = name+'#'+str(code.count('\n', 0, start)+1)
        options = fields_in(args, fields)
        if not options:
            # Follow only the variable passed as the edit's value, never adjacent settings.
            for var in re.findall(r',\s*&\s*(\w+)', args):
                for pos, bound in reversed(assignments[var]):
                    if pos < start:
                        if code.rfind('\n}', 0, start) < pos:
                            options.update(bound)
                        break
        if not options:
            # A validated/temporary edit may only assign Config in its success branch.
            condition = code.rfind('if (', 0, start)
            if condition >= 0 and ends.get(condition+3, -1) >= end:
                options = fields_in(code[condition:start], fields)
                opening = ends[condition+3]+1
                opening += len(code[opening:])-len(code[opening:].lstrip())
                stop = ends.get(opening, code.find(';', opening))
                if stop > opening and not WIDGET.search(code, opening, stop):
                    options |= fields.intersection(re.findall(r'(?:->|\.)\s*(\w+)\s*(?:=(?!=)|\.reset\()', code[opening:stop+1]))
        role = ''
        if kind in ('TreeNode', 'TreeNodeEx', 'CollapsingHeader', 'TextLinkOpenURL', 'ScopedCollapsingHeader'):
            options, role = set(), 'Navigation only'
        elif name == 'menu/Effective222.h' and kind in ('search.Draw', 'SmallButton'):
            options, role = set(), 'Read-only status search / pagination'
        elif name == 'plugins/PluginApi.cpp':
            role = 'Plugin owns its value (PluginApi)'
        elif name.endswith('BenchmarkPanel222.h'):
            role = 'Measurement command (Benchmark222)'
        elif name.endswith('DividerMenu222.h'):
            role = 'Session only (Divider222::control)'
        elif kind in ('Button', 'SmallButton', 'InvisibleButton'):
            role = 'One-shot command or navigation'
        elif kind == 'MochizukiRenoGroup' or routine in ('MochizukiRenoGroup','RenoChoice'):
            role = 'RenoDX key / group expansion'
        elif not options and routine in ('ConfigCheckbox','ShowResetButton','SliderUInt','DeferredSlider',
                                       'InheritedProfileCombo','PassOverrideSlider','FastStrengthSlider',
                                       'AddResourceBarrier','AddDLSSRenderPreset','AddDLSSDRenderPreset',
                                       'PopulateCombo','RenderStepSlider','RenderRatioOverrideSlider','RenderKeybind'):
            role = 'Caller binding via '+routine
        elif not options:
            options, role = indirect(routine, kind, label, code)
        if options:
            check(options <= fields, position+' unknown field(s) '+joined(options-fields))
        elif not role:
            raise ValueError(position+' unknown control '+kind+' '+label)
        yield position, kind, routine+' '+label, options, role

# Only the settings edited through an intermediate picker, staging variable or engine call need an explicit link.
INDIRECT = {
    'Network': 'MochizukiInt4 MochizukiOriginalModel MochizukiExperimental',
    'Passes': 'DlssNrPasses',
    'Mode': 'OpenNrRrMode',
    'Compiler': 'OpenNrRrCompiler',
    'Network Models': 'NetworkModel',
    'Debug View': 'FfxDenoiserDebugMode',
    'FFX Upscaler': 'FfxUpscalerIndex',
    'FSR4 Model': 'Fsr4Model',
    'FG Input': 'FGInput',
    'FG Output': 'FGOutput',
    'FG Nvngx': 'FGNvngxReplacement',
    'FG Nvngx Replacement': 'FGNvngxReplacement',
    'FT Input': 'FTInput',
    'FFX FG Version': 'FfxFGIndex',
    'Frame Gen##fsrfg': 'FGEnabled',
    'MFG##VulkanXeFG': 'FGXeFGInterpolationCount',
    'Scene change detection##xefg': 'XeFGSceneChangeThreshold',
    'Sensitivity##xefgScene': 'XeFGSceneChangeThreshold',
    'Reprojection##mode': 'FGReprojectionEnabled',
    'Edge fill mode': 'ReprojectionFillMode',
    'Cache parallax scale': 'ReprojectionParallaxScale',
    'FFX FG': 'FfxFGIndex',
    'Input': 'LowLatencyInput',
    'Output': 'LowLatencyOutput',
    'Downscaler': 'OutputScalingDownscaler',
    'Log Level': 'LogLevel',
    'Overlay Position': 'FpsOverlayPosition',
    'Overlay Type': 'FpsOverlayType',
    '##enable': 'EnableFsr2Inputs EnableFsr3Inputs EnableFfxInputs',
    '##use': 'UseFsr2Inputs UseFsr3Inputs UseFfxInputs',
    '##pattern': 'Fsr2Pattern Fsr3Pattern',
    'Sync Int.': 'VsyncInterval',
    'Mipmap Bias##2': 'MipmapBiasOverride',
    'Force Anisotropic Filtering': 'AnisotropyOverride',
    'Menu Scale###menuscale': 'MenuScale',
}
SESSION = {
    'Restore opaque HUD on generated frames (experimental)': 'LemmyHud213::session',
    'Edit pass': 'Pass editor selector',
    'Dump (Shift+Del)': 'State.xessDebug',
    'frames': 'State.xessDebugFrames',
    '##Filter': 'Diagnostic text filter',
    'Refresh Rate': 'VRR cap calculator input',
}


def indirect(routine, kind, label, code):
    key = re.search(r'"([^"]*)"', label)
    key = key[1] if key else ''
    if key in INDIRECT:
        return set(INDIRECT[key].split()), 'Staged edit / engine setter'
    if key in SESSION:
        return set(), SESSION[key]
    if 'state.' in label:
        return set(), 'Session only '+re.search(r'state\.\w+', label)[0]
    if routine == 'RenderMipmapBiasWindow':
        return set(), 'Local mipmap calculator input'
    if routine == 'RenderLanguageCombo' or kind == 'RenderLanguageCombo':
        return {'MenuLanguage'}, 'MenuLocale::Request'
    if kind == 'RenderUpscalerCombo':
        return {label.split(',', 1)[0].split('::')[-1].replace('DX', 'Dx')+'Upscaler'}, 'API-specific picker'
    if key == '##UpscalerCombo':
        return {'Dx11Upscaler', 'Dx12Upscaler', 'VulkanUpscaler'}, 'RenderUpscalerCombo API'
    if label.startswith('e.label, &on'):
        table = code.split('extras[] = {', 1)[1].split('};', 1)[0]
        return set(re.findall(r'&config->(\w+)', table)), 'OpenNR-RR extras table'
    if 'selectedModel' in label:
        return {'Fsr4Model'}, 'FSR4Models::Name'
    if key == 'Override Preset':
        return {'DLSSDRenderPresetForAll' if 'DLSSD' in kind else 'RenderPresetForAll'}, 'Apply changes'
    if key in {'Enable Resource Inspector', 'Active only', 'Emissive pass only', 'Max write age',
               'Candidate Texture', 'Preview Channel', 'Preview Scale'} or label == 'label.c_str(), selected':
        return set(), 'Resource inspector diagnostic session'
    if label == 'row, sel':
        return set(), 'White point editor row selection'
    if label.startswith('label, &value, lo, hi,') or label.startswith('label, &v, 0.0f, 1.0f'):
        return set(), 'Caller binding via liveSlider / slider'
    if kind == 'ColorButton':
        return set(), 'Caller binding via presetSwatches RGB'
    return set(), ''


def describe():
    header_text = read(opti/'Config.h')
    header = mask(header_text)
    start = re.search(r'\bclass Config\s*\{', header).end()
    definitions = {}
    for m in re.compile(r'^\s*CustomOptional<[^>]+>\s+(\w+)', re.M).finditer(header, start):
        field = m[1]
        check(field not in definitions, 'duplicate Config field '+field)
        definitions[field] = 'Config.h#'+str(header.count('\n', 0, m.start(1))+1)
    source = read(opti/reno)
    macros = {}
    for m in re.finditer(r'^MZR_([FUB])\((\w+),[^,]+,[^,]+,[^,]+,\s*(\d+),\s*"([^"]*)",\s*(\w+),', source, re.M):
        kind, field, group, label, member = m.groups()
        check(field not in definitions, 'duplicate RenoDX key '+field)
        definitions[field] = reno+'#'+str(source.count('\n', 0, m.start())+1)
        macros[field] = kind, group, label, member
    check(len(macros) == len(re.findall(r'^MZR_', source, re.M)) > 0, 'unparsed RenoDX declaration')
    check(reno in header_text and len(re.findall(r'#define MZR_.\(.*CustomOptional<', header_text)) == 3,
          'missing RenoDX option expansion')
    return definitions, macros


def category(field, links, ui, consumers):
    if field.startswith(('AmdLook', 'AmdRtgi')) or field in LEGACY:
        return 'Legacy'
    if re.search('Log|Trace|Debug|Inspect|Dump|Verbose|CaptureRef|CaptureDir|CaptureFrames|Compare', field):
        return 'Diagnostic'
    if field.startswith('_') or (not links and not ui):
        return 'Internal'
    if links and not ui and not consumers:
        return 'Legacy'  # Retained preference with no detected direct call outside configuration.
    return 'Setting'


def audit_controls(fields):
    # Negative check. A new unbound checkbox must not borrow a nearby setting or get an automatic exemption.
    sample = 'config->MochizukiGhost503 = false; ImGui::Checkbox("orphan", &temporary);'
    try:
        list(controls('probe.cpp', sample, mask(sample), fields))
    except ValueError as exc:
        check('unknown control' in str(exc), 'unexpected negative control failure')
    else:
        raise ValueError('orphan checkbox accepted')


def inventory():
    definitions, macros = describe()
    fields = set(definitions)
    audit_controls(fields)
    raw, packaged = templates()
    refs, links, names = config_io(read(opti/'Config.cpp'), fields, macros)
    by_field = defaultdict(set)
    for key in raw | packaged:
        check(key.casefold() in refs and refs[key.casefold()]['read'], 'template key has no reader '+key)
    for ident in sorted(refs):
        if set(refs[ident]) == {'delete'}:
            continue
        check(len(links[ident]) == 1 and links[ident] <= fields,
              'unresolved or ambiguous mapping '+ident+' '+joined(links[ident]))
        for field in links[ident]:
            by_field[field].update(names[ident])

    ui, consumers, panel = defaultdict(set), defaultdict(set), defaultdict(set)
    calls = []
    for name, source in tracked():
        if not source or name == reno:
            continue
        code = mask(source)
        if 'ImGui::' in code or name in ('menu/menu_common.cpp', 'dlssnr/DlssNr_Menu.cpp'):
            calls.extend(controls(name, source, code, fields))
        if name == 'menu/Effective222.h':
            # The status view reads options but does not implement them. Keep these links separate.
            check('Inventory222.inc' in source and 'OPTION222' in code, 'detached status inventory')
            for m in re.finditer(r'\bc\.(\w+)', code):
                if m[1] in fields:
                    panel[m[1]].add(name+'#'+str(code.count('\n', 0, m.start())+1))
            continue
        destinations = ui if name in ('menu/menu_common.cpp', 'dlssnr/DlssNr_Menu.cpp') else consumers
        for m in re.finditer(r'(?:\.|->|Config::)\s*(\w+)', code):
            if m[1] in fields and len(destinations[m[1]]) < 4:
                destinations[m[1]].add(name+'#'+str(code.count('\n', 0, m.start())+1))

    check(panel, 'status panel absent from tracked sources')
    physical_calls = len(calls)
    # Inline helpers in Config.h consume pass memory even though they use unqualified member names.
    header = mask(read(opti/'Config.h'))
    for field in ('MochizukiRenoSadeStrength', 'MochizukiRenoExtrapolationStrength'):
        for m in re.finditer(r'\b'+field+r'\b', header):
            location = 'Config.h#'+str(header.count('\n', 0, m.start())+1)
            if location != definitions[field]:
                consumers[field].add(location)
    backend = 'dlssnr/backend/MochizukiBackend.cpp'
    menu = 'dlssnr/DlssNr_Menu.cpp'
    bridge, gui = read(opti/backend), read(opti/menu)
    for text in (bridge, gui):
        check('MochizukiRenoKeys.inc' in text and all('#define MZR_'+k in text for k in 'FUB'),
              'missing RenoDX consumer or menu expansion')
    for field, (kind, group, label, member) in macros.items():
        if member != 'host_only':
            consumers[field].add(backend+'#'+str(bridge.count('\n', 0, bridge.index('MochizukiRenoKeys.inc'))+1)
                                 +' ('+member+')')
        else:
            check(consumers[field], 'missing host-only consumer '+field)
        if field != 'MochizukiRenoFastMethod':
            calls.append((definitions[field], 'MZR_'+kind, 'group '+group+' '+label, {field}, 'RenoDX dispatch'))

    ctrl = ['source\tcontrol\tfunction_and_arguments\tstatus_source\trole']
    check(calls and fields and any(row[3] for row in calls), 'empty control inventory')
    for where, kind, label, options, role in calls:
        check(options <= fields and (options or role), 'missing binding '+where)
        for field in options:
            ui[field].add(where)
        binding = ','.join('Config.'+field for field in sorted(options))
        ctrl.append('\t'.join((where, kind, label, binding or '-', role or 'Inventory222 preference / session')))

    types = {f: category(f, by_field[f], ui[f], consumers[f]) for f in fields}
    inc = ['// Generated by inventory_status222.py --write']
    tab = ['ini_key\tsource_template\tpackaged_template\tread\twrite\tdelete\tfield\tclass\talias_of']
    for ident in sorted(refs):
        key = sorted(names[ident])[0]
        options = links[ident]
        category_name = types[next(iter(options))] if options else 'Legacy'
        target = ALIASES.get(key, '')
        if target:
            category_name = 'Alias'
        origin = {k for k in raw if k.casefold() == ident}
        shipped = {k for k in packaged if k.casefold() == ident}
        tab.append('\t'.join((key, joined(origin), joined(shipped), *(joined(refs[ident][role]) for role in
                                  ('read', 'write', 'delete')), joined(options), category_name, target)))
        for alternative in sorted((origin | shipped | names[ident]) - {key}):
            tab.append('\t'.join((alternative, '', '', '', '', '', joined(options), 'Alias', key)))
    tab.extend(['', 'option\ttype\tdeclared\tini_keys\tmenu_examples\tconsumer_examples\tstatus_panel_references'])
    for field in sorted(fields):
        inc.append(f'OPTION222({field}, "{types[field]}")')
        tab.append('\t'.join((field, types[field], definitions[field], joined(by_field[field]),
                              joined(sorted(ui[field])[:4]), joined(sorted(consumers[field])[:4]), joined(panel[field]))))
    tab = ['\t'.join(col or '-' for col in row.split('\t')) if row else '' for row in tab]
    files = {opti/'menu/Inventory222.inc': inc, root/'evidence/2.1.22/AYARLAR.tsv': tab,
             root/'evidence/2.1.22/KONTROLLER.tsv': ctrl}
    return ({path: '\n'.join(lines)+'\n' for path, lines in files.items()},
            dict(template=len(raw), packaged=len(packaged), keys=len(refs), options=len(fields),
                 reno=len(macros), controls=physical_calls, macro_bindings=len(calls)-physical_calls))


def main(write):
    files, counts = inventory()
    for path, data in files.items():
        if path.name == 'AYARLAR.tsv':
            # The archived inventory predates FG-01. Only these two references moved.
            old = 'll_antilag2.cpp#134,low_latency/low_latency_tech/ll_antilag2.cpp#49'
            new = 'll_antilag2.cpp#138,low_latency/low_latency_tech/ll_antilag2.cpp#51'
            check(data.count(new) == 1 and old not in data, 'unexpected Anti-Lag references')
            data = data.replace(new, old)
        if write and '2.1.22' not in path.parts:
            path.write_bytes(data.encode('utf8'))
        elif not path.is_file() or read(path) != data:
            raise SystemExit('Stale status inventory: '+str(path))
    print('PASS inventory', counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    main(parser.parse_args().write)
