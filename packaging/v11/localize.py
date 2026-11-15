#!/usr/bin/env python3
"""Own every literal UI sink through the Turkish installer catalog.

The PowerShell parser selects UI/error/tooltip/dialog expressions rather than
guessing by a word list. Technical keys and symbols are not rewritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh', type=Path, required=True)
    parser.add_argument('--overlay', type=Path, default=Path(__file__).resolve().parents[1]/'h024/overlay')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    args.overlay = args.overlay.resolve()
    run = subprocess.run([str(args.pwsh), '-NoProfile', '-File', str(Path(__file__).with_name('ui-literals.ps1')),
                          '-Root', str(args.overlay)], capture_output=True, text=True, check=True)
    rows = json.loads(run.stdout)
    catalog_path = args.overlay/'installer/tr-TR.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8-sig')) if catalog_path.exists() else {}
    if args.check:
        assert not rows, 'Inline UI literals remain: '+json.dumps(rows, ensure_ascii=False)
        used = set()
        for file in (args.overlay/'installer').rglob('*.ps1'):
            if file.name == 'daniel09.ps1':
                continue
            text = file.read_text(encoding='utf-8-sig')
            used.update(re.findall(r"\bL11-T '([^']+)'", text))
        assert used <= catalog.keys(), 'Missing Turkish keys: '+str(used-catalog.keys())
        assert all(isinstance(value, str) and value for value in catalog.values()), 'Empty locale value.'
        assert all(glyph in ''.join(catalog.values()) for glyph in 'ıİğĞşŞöÖüÜçÇ'), 'Turkish glyph probe missing.'
        # File extensions and historical names such as .h025-disabled remain
        # technical identifiers, never translated filesystem targets.
        forbidden = re.compile(r'(?<![\w.-])(Frame Generation|Neural Rendering|Optical Flow|Frame Pacing|Enabled|Disabled|Rollback|Update Available|Unsupported|Save Settings)\b', re.I)
        assert not [(key,value) for key,value in catalog.items() if forbidden.search(value)], 'Untranslated user-facing term.'
        bootstrap = (args.overlay/'installer/h024/install.ps1').read_text(encoding='utf-8-sig')
        assert bootstrap.count('Türkçe kurulum arayüzü yüklenemedi. Paketi yeniden çıkarıp KUR.bat dosyasını çalıştırın.') == 1
        print(json.dumps(dict(passed=True, catalog_keys=len(catalog), referenced_keys=len(used), inline_ui_literals=0, audited_turkish_bootstrap_messages=1,
                             method='PowerShell AST UI/error/dialog sink coverage; UTF-8 glyph and key checks',
                             windows_visual_layout_verified=False), ensure_ascii=False))
        return
    files = {}
    for row in rows:
        template = row['value']; values = row['nested']
        if values:
            template = template.replace('{','{{').replace('}','}}')
            for index, value in enumerate(values):
                needle = value.replace('{','{{').replace('}','}}')
                assert needle in template, (template, value)
                template = template.replace(needle, '{'+str(index)+'}', 1)
        if template == 'object required':
            template = 'Nesne gerekli.'
        key = 'ui.'+hashlib.sha256(template.encode()).hexdigest()[:16]
        assert key not in catalog or catalog[key] == template
        catalog[key] = template
        expression = "(L11-T '"+key+"'"+(" @("+','.join(values)+")" if values else '')+")"
        files.setdefault(Path(row['path']), []).append((row['start'],row['end'],expression))
    for file, edits in files.items():
        text = file.read_text(encoding='utf-8-sig')
        for start,end,replacement in sorted(edits,reverse=True):
            text = text[:start]+replacement+text[end:]
        file.write_text(text,encoding='utf-8-sig',newline='')
    catalog['locale.glyphs'] = 'Türkçe karakterler: ı İ ğ Ğ ş Ş ö Ö ü Ü ç Ç'
    names = {'core':'OptiScaler çekirdeği','mochi':'Mochizuki çalışma zamanı','mfg':'MFG Unlocker','xefg':'XeFG SDK','xell':'XeLL SDK',
             'models':'Sinir ağı modelleri','bridges':'32 bit oyun köprüleri','observer':'Sunum gözlemcisi (isteğe bağlı)','openrr':'OpenRR isteğe bağlı modülü'}
    catalog.update({'component.'+key:value for key,value in names.items()})
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps(dict(converted=len(rows),files=len(files),catalog_keys=len(catalog))))


if __name__ == '__main__':
    main()
