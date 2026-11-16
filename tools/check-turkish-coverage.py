#!/usr/bin/env python3
"""Etkin arayüz çağrıları ve veri tabanlı menü metinlerinde katalog kapsamı."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from localization_catalogue import ROOT, TOKEN, PRINTF, FORMAT, cpp_literals, load_entries

DISPLAY = re.compile(r'(?<!\w)(?:(?:ImGui::)?(?:Text(?:Unformatted|Colored|Wrapped|Disabled|V)?|Button|SmallButton|Checkbox|RadioButton|Combo|BeginCombo|Selectable|TreeNode(?:Ex)?|CollapsingHeader|SeparatorText|TableSetupColumn|MenuItem|SetTooltip|LabelText|BulletText|Slider\w*|Input\w*|ProgressBar)|(?:Lemmylevni::UI::)?Tooltip|ShowTooltip|ShowHelpMarker|HelpMarker|SectionTitle|ScopedCollapsingHeader|ScopedCard|PopulateCombo|set_disabled|ResetAllButton|Keybind|RenderKeybind|ConfigCheckbox|SeparatorWithHelpMarker|DeferredSlider|DeferredInt|MochizukiRenoTree|NeuralPassLine|PassOverrideSlider|LiveSlider|LiveCheckbox|StrFmt|DisplayFormat|PrintLabel|setTitle|setContent|TelemetryMetric|TelemetryCount|MessageBox[AW]?|Translate)\s*\(')

# Reviewed functions whose returned labels reach the UI through a variable.
# Literal-call scanning alone does not cover these branches.
DISPLAY_FUNCTIONS = {'ModelIdentity.h': ('ModelName',), 'MfgTelemetry.h': ('IssueText',),
                     'ModelComparisonMenu.h': ('CaptureText',), 'MfgTelemetryMenu.h': ('HealthText','MotionText'),
                     'PresentationObservation.h': ('ClientStatusText',), 'LegacyGuideSafetyMenu.h': ('GuideReasonText',)}
MESSAGE_FILES={'LemmyLut.h','LemmyLutControl.h','LemmyLutDx12.h','LemmyLutSettings.h','LemmyLutLooks.h',
               'MochizukiNamedProfiles.h','MochizukiProfilesMenu.h','DiagnosticReport.h',
               'DiagnosticReportFiles.h','DiagnosticReportWorker.h','DiagnosticReportMenu.h'}
MESSAGE_CALLS=re.compile(r'\b(?:fail|Status|ReportError)\s*\(')
MESSAGE_ASSIGNMENTS=re.compile(r'\b(?:error|status|message|why)\s*(?:\+)?=')
DISPLAY_FUNCTIONS.update({'DiagnosticReport.h':('ModelJson','MotionText','HealthText','BuildSummary','BuildArchive','GameTestOsWindow'),
                         'FrameDropReport.h':('DropTriggerText',),
                         'F5GuideCaptureReport.h':('F5CaptureText',),
                         'GameTestReport.h':('GameTestJson','GameTestText'),
                         'DiagnosticReportWorker.h':('AddComponent','LoadedComponents','CollectAndWrite')})
# App-owned status producers feeding display text through an intermediate buffer.
DYNAMIC_CALLS = {
    'AmdBridge.cpp': ('Message',),
    'DanielRuntime.cpp': ('SetStatus', 'runtime_error'),
    'Nvngx_Daniel.cpp': ('SetProviderStatus', 'ReportDanielResult'),
    'DLSSG_Common.cpp': ('SetProviderStatus',),
    'DlssNr_ExposureScan.cpp': ('Status',),
    'F5LegacyFlow.h': ('runtime_error',),
    'GLPresentExperimental.cpp': ('Report', 'Stop'),
    'LmxxfBackend.cpp': ('SetStatus',),
    'MochizukiNrRuntime.cpp': ('Fail', 'RememberError', 'runtime_error', 'NrError'),
    'PersonInference.h': ('Fail', 'require', 'runtime_error'),
    'PersonPartition.h': ('SetStatus', 'runtime_error', 'Check'),
    'PersonModel.h': ('runtime_error',),
    'FaceModel.h': ('runtime_error',),
    'person_worker.cpp': ('runtime_error',),
    'PresentExperimental.h': ('runtime_error', 'TimedOut', 'SetStatus'),
    'VulkanPresentExperimental.cpp': ('Report',),
    'VulkanSeam.cpp': ('Report', 'Stop'),
}
DYNAMIC_ASSIGNMENTS = {
    'AmdBridge.cpp': ('standDown',),
    'DanielRuntime.cpp': ('status',),
    'DlssNr_ExposureScan.cpp': ('status',),
    'F5LegacyFlow.cpp': ('error_',),
    'LmxxfBackend.cpp': ('status', 'runtimeStatus'),
    'PersonInference.h': ('status',),
    'PresentExperimental.h': ('status', 'observationDetail'),
    'VulkanSeam.cpp': ('status',),
    'menu_common.cpp': ('splashText',),
}
SHADER_VARIABLES = {
    'PresentExperimental.h': {'shader', 'vs', 'ps'},
    'VulkanSeam.cpp': {'shader'},
}
TOAST_BODY = re.compile(r'\bImGuiToast\s+\w+\s*\(\s*\{')
EXTRA_DISPLAY_CALLS = re.compile(r'\b(?:PresentationMetricRow|PresentationCountRow|UserText)\s*\(')

def call_end(text, start):
    depth = 0
    for token in TOKEN.finditer(text, start):
        if token.group() == '(': depth += 1
        elif token.group() == ')':
            depth -= 1
            if depth == 0: return token.end()
    return start

def source_paths():
    result = []
    for path in (ROOT / 'OptiScaler').rglob('*'):
        if path.suffix not in {'.h', '.cpp', '.inc'}: continue
        if any(part in ('include', 'font', 'imgui', 'minhook', 'core') for part in path.parts): continue
        if path.name in {'LemmylevniTurkish.h', 'LemmylevniTranslation.h', 'lemmy_panel.cpp'}: continue
        try: text = path.read_text(encoding='utf-8')
        except UnicodeError: continue
        if DISPLAY.search(text) or path.name in {'MochizukiRenoKeys.inc','XeFgOverlayText.h'} or path.name in DISPLAY_FUNCTIONS or path.name in MESSAGE_FILES or path.name in DYNAMIC_CALLS or path.name in DYNAMIC_ASSIGNMENTS: result.append(path)
    observer=ROOT / 'tools/presentation-observer/main.cpp'
    if observer.is_file():result.append(observer)
    return sorted(set(result))

def inventory():
    items = {}
    for path in source_paths():
        text = path.read_text(encoding='utf-8')
        ranges = []
        for function_name in DISPLAY_FUNCTIONS.get(path.name, ()):
            match = re.search(r'\b'+function_name+r'\s*\([^)]*\)\s*\{', text)
            if match:
                start=match.end();depth=1
                for token in TOKEN.finditer(text,start):
                    if token.group()=='{':depth+=1
                    elif token.group()=='}':
                        depth-=1
                        if not depth:
                            ranges.append((start,token.start(),'display-result'));break
        for match in DISPLAY.finditer(text):
            start = text.index('(', match.start(), match.end())
            ranges.append((start, call_end(text, start), 'display-call'))
        for match in EXTRA_DISPLAY_CALLS.finditer(text):
            start = text.index('(', match.start(), match.end())
            ranges.append((start, call_end(text, start), 'display-call'))
        if path.name in MESSAGE_FILES:
            for match in MESSAGE_CALLS.finditer(text):
                start=text.index('(',match.start(),match.end())
                ranges.append((start,call_end(text,start),'runtime-message'))
            for match in MESSAGE_ASSIGNMENTS.finditer(text):
                end=text.find(';',match.end())
                if end>=0:ranges.append((match.end(),end,'runtime-message'))
        for name in DYNAMIC_CALLS.get(path.name, ()):
            for match in re.finditer(r'\b'+name+r'\s*\(',text):
                start=text.index('(',match.start(),match.end())
                ranges.append((start,call_end(text,start),'runtime-message'))
        for name in DYNAMIC_ASSIGNMENTS.get(path.name, ()):
            for match in re.finditer(r'\b'+name+r'\s*=(?!=)',text):
                end=next((t.start() for t in TOKEN.finditer(text,match.end()) if t.group()==';'),match.end())
                ranges.append((match.end(),end,'runtime-message'))
        if path.name == 'VulkanSeam.cpp':
            offset=text.index('const char* Init(')
            init=text[offset:text.index('// Command buffers of the queue family', offset)]
            for match in re.finditer(r'\breturn\s+("[^"\n]*")',init):
                ranges.append((offset+match.start(1),offset+match.end(1),'runtime-message'))
        for match in TOAST_BODY.finditer(text):
            start=text.index('(',match.start(),match.end())
            ranges.append((start,call_end(text,start),'display-call'))
        # Option arrays and assigned display messages feed ImGui indirectly.
        # Collect their entire expression; technical strings remain explicit in
        # the reviewed allowlist instead of being guessed as translated text.
        for match in re.finditer(r'(?:constexpr\s+)?(?:static\s+)?(?:const\s+)?char\s*\*\s*(?:const\s+)?(\w+)\s*(?:\[.*?\])?\s*=', text):
            end = text.find(';', match.end())
            if end >= 0 and match.group(1) not in SHADER_VARIABLES.get(path.name, ()):
                ranges.append((match.end(), end, 'display-data'))
        for option in re.finditer(r'(?:std::vector<)?MenuOption<[^>]+>>?\s+(\w+)',text):
            for assignment in re.finditer(r'\b'+re.escape(option.group(1))+r'\s*=\s*\{',text):
                end=text.find(';',assignment.end())
                if end>=0:ranges.append((assignment.end(),end,'menu-options'))
        if path.name in {'MochizukiRenoKeys.inc','XeFgOverlayText.h'}: ranges.append((0, len(text), 'reno-options'))
        for value, start, end in cpp_literals(text):
            matching = next((reason for a,b,reason in ranges if a <= start < b), None)
            if not matching: continue
            for value in value.split('\0'):
                value = value.split('##')[0]
                if not value: continue
                items.setdefault(value, []).append({'path': str(path.relative_to(ROOT)),
                    'line': text.count('\n', 0, start) + 1, 'kind': matching})
    # ImGui exposes these context menus even when its developer/debug windows
    # are not opened by the product. They use our installed display callbacks.
    vendor_scopes = {
        'OptiScaler/include/imgui/ImGuiNotify.hpp': [('const char* getDefaultTitle()', 'return this->title;')],
        'OptiScaler/include/imgui/imgui.cpp': [('static const ImGuiLocEntry GLocalizationEntriesEnUS[]', '};')],
        'OptiScaler/include/imgui/imgui_widgets.cpp': [
            ('void ImGui::ColorEditOptionsPopup(', '\nvoid ImGui::ColorPickerOptionsPopup('),
            ('void ImGui::ColorPickerOptionsPopup(', '\n//-------------------------------------------------------------------------')],
    }
    for relative, scopes in vendor_scopes.items():
        path=ROOT/relative
        if not path.exists(): continue
        text=path.read_text(encoding='utf-8')
        for first,last in scopes:
            start=text.index(first);end=text.index(last,start+len(first))
            for value,offset,_ in cpp_literals(text[start:end]):
                value=value.split('##')[0]
                if not value or value in {'context','Copy','Dear ImGui ',' (',')'}:continue
                items.setdefault(value,[]).append({'path':relative,'line':text.count('\n',0,start+offset)+1,'kind':'builtin-context-menu'})
    return items

def plain_technical(text):
    text = PRINTF.sub('', text)
    text = FORMAT.sub('', text)
    return not re.search(r'[A-Za-zÀ-ž]', text)

def check():
    entries = {item['source']: item['translation'] for item in load_entries()}
    allow_path = ROOT / 'localization/technical-allowlist.json'
    allowed = json.loads(allow_path.read_text(encoding='utf-8')) if allow_path.exists() else {}
    all_items = inventory()
    missing, covered, technical = {}, {}, {}
    for text, occurrences in all_items.items():
        if text in entries: covered[text] = occurrences
        elif text in allowed or plain_technical(text): technical[text] = occurrences
        else: missing[text] = occurrences
    return {'schema':1, 'display_literals':len(all_items), 'catalogue_covered':len(covered),
            'technical_or_numeric':len(technical), 'unmapped_count':len(missing), 'unmapped':missing,
            'scope':'Etkin statik arayüz çağrıları, seçenek dizileri, RenoDX makroları, profil/LUT, NR çalışma zamanı, sunum ve tanılama durum/hata metinleri. Gerçek oyun ekranlarının görsel testi değildir.',
            'sources':[str(p.relative_to(ROOT)) for p in source_paths()]}

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path)
    args=parser.parse_args();report=check()
    serialized=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if args.output: args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(serialized,encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('display_literals','catalogue_covered','technical_or_numeric','unmapped_count')},ensure_ascii=False))
    if report['unmapped_count']: raise SystemExit(1)
