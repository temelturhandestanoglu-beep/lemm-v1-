"""Türkçe kataloğu için ortak, yalnız standart kitaplık kullanan araçlar."""
from __future__ import annotations
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRINTF = re.compile(r'%(?:(\d+)\$)?([-+#0 \']*)(\*|\d+)?(?:\.(\*|\d+))?(hh|ll|I64|I32|[hljztL])?([diouxXfFeEgGaAcspn%])')
FORMAT = re.compile(r'\{(?:\d+)?(?::[^{}]*)?\}')
TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|(?:u8|u|U|L)?R"([^ ()\\\t\r\n]{0,16})\([\s\S]*?\)\1"|(?:u8|u|U|L)?"(?:\\.|[^"\\])*"|(?<![0-9])\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|\s+|.', re.S)

def load_entries(root: Path = ROOT):
    entries = {}
    for path in sorted((root / 'localization').glob('*tr-TR.json')):
        document = json.loads(path.read_text(encoding='utf-8'))
        if document.get('schema') != 1 or document.get('language') != 'tr':
            raise ValueError(f'{path}: desteklenmeyen katalog şeması')
        for item in document['entries']:
            if set(item) - {'source', 'translation', 'format_safe'}:
                raise ValueError(f'{path}: tanınmayan girdi alanı')
            if not isinstance(item['source'], str) or not isinstance(item['translation'], str):
                raise ValueError(f'{path}: metin bekleniyor')
            if not item['source'] or not item['translation'] or '\0' in item['source'] + item['translation']:
                raise ValueError(f'{path}: boş/NUL içeren metin')
            if not isinstance(item['format_safe'], bool):
                raise ValueError(f'{path}: format_safe boolean olmalı')
            previous = entries.get(item['source'])
            if previous and previous != item:
                raise ValueError(f'{path}: çelişen çeviri: {item["source"]!r}')
            entries[item['source']] = item
    if not entries:
        raise ValueError('Türkçe katalog bulunamadı')
    return sorted(entries.values(), key=lambda item: item['source'].encode('utf-8'))

def printf_signature(text):
    result = []
    for match in PRINTF.finditer(text):
        position, flags, width, precision, length, conversion = match.groups()
        if conversion == '%':
            result.append('%%')
            continue
        if conversion == 'n':
            raise ValueError('%n çıktı parametresi kullanıcı arayüzü kataloğunda yasaktır')
        if width == '*': result.append('width:int')
        if precision == '*': result.append('precision:int')
        result.append((position or '') + (length or '') + conversion)
    return result

def brace_signature(text):
    # Ignore escaped literal braces; retain the whole specifier so a translator
    # cannot silently change a numeric/hex resource identity into another form.
    text = text.replace('{{', '').replace('}}', '')
    return FORMAT.findall(text)

def validate_entries(entries):
    for item in entries:
        source, translated = item['source'], item['translation']
        if item['format_safe'] and printf_signature(source) != printf_signature(translated):
            raise ValueError(f'printf parametreleri değişmiş: {source!r}')
        if brace_signature(source) != brace_signature(translated):
            raise ValueError(f'Biçim parametreleri değişmiş: {source!r}')
        if source.count('##') != translated.count('##'):
            raise ValueError(f'ImGui kimlik ayıracı değişmiş: {source!r}')
        if '##' in source and source.split('##',1)[1] != translated.split('##',1)[1]:
            raise ValueError(f'ImGui teknik kimliği değişmiş: {source!r}')

def pieces(text):
    """(literal, slot, type); used only for already-formatted display spans."""
    matches = [m for m in PRINTF.finditer(text) if m.group(6) != '%']
    style = 'printf'
    if not matches:
        matches = list(FORMAT.finditer(text.replace('{{', '\x01\x01').replace('}}', '\x02\x02')))
        style = 'format'
    if not matches: return []
    output, offset = [], 0
    for index, match in enumerate(matches):
        if match.start() > offset:
            output.append((text[offset:match.start()].replace('%%', '%').replace('{{', '{').replace('}}', '}'), -1, ''))
        if style == 'printf':
            kind = match.group(6)
            if kind in 'di': kind = 'i'
            elif kind in 'ouxX': kind = 'u' if kind == 'u' else 'x'
            elif kind in 'fFeEgGaA': kind = 'f'
            elif kind == 'p': kind = 'x'
            if match.group(1) or match.group(3) == '*' or match.group(4) == '*': return []
        else:
            spec = match.group()
            kind = 'x' if spec[-2:-1] in ('x', 'X') else 's'
        output.append(('', index, kind)); offset = match.end()
    if offset < len(text):
        output.append((text[offset:].replace('%%', '%').replace('{{', '{').replace('}}', '}'), -1, ''))
    return output

def cpp_string(text):
    return json.dumps(text, ensure_ascii=False).replace('\\u0000', '\\0')

def render_header(entries):
    validate_entries(entries)
    lines = ['// ÜRETİLEN DOSYA. localization/*tr-TR.json üzerinden tools/generate-turkish-catalogue.py ile güncelleyin.',
             '#pragma once', '#include <string_view>', '#include <cstddef>',
             'namespace Lemmylevni::Locale {',
             'struct Entry { std::string_view english; const char* turkish; bool formatSafe; };',
             'inline constexpr Entry Catalogue[] = {']
    for item in entries:
        lines.append('    { ' + cpp_string(item['source']) + ', ' + cpp_string(item['translation']) + ', ' + str(item['format_safe']).lower() + ' },')
    lines += ['};', 'struct PatternPart { std::string_view literal; int slot; char kind; };',
              'struct PatternEntry { std::size_t source, sourceCount, target, targetCount, slots; };']
    patterns, parts = [], []
    for item in entries:
        if not item['format_safe']: continue
        source, target = pieces(item['source']), pieces(item['translation'])
        if not source or not target: continue
        anchors = sum(sum(c.isalnum() for c in text) for text, slot, kind in source if slot < 0)
        if anchors < 5: continue  # Never guess for an unrestricted %s/%s label.
        if sum(slot >= 0 for _, slot, _ in source) > 12: continue
        patterns.append((anchors, item['source'], source, target))
        # ImGui translates the outer printf format before it interpolates %s.
        # Match that already-Turkish outer form as well, so owned English status
        # values inside it still use the same recursive display translation.
        if item['source'] != item['translation']:
            patterns.append((anchors, item['translation'], target, target))
    patterns.sort(key=lambda p: (-p[0], p[1]))
    ranges = []
    for _, _, source, target in patterns:
        begin = len(parts); parts.extend(source); target_begin = len(parts); parts.extend(target)
        ranges.append((begin, len(source), target_begin, len(target), sum(slot >= 0 for _, slot, _ in source)))
    lines.append('inline constexpr PatternPart PatternParts[] = {')
    for literal, slot, kind in parts:
        lines.append(f'    {{ {cpp_string(literal)}, {slot}, ' + (repr(kind) if kind else '0') + ' },')
    lines += ['};', 'inline constexpr PatternEntry Patterns[] = {']
    lines.extend('    { ' + ', '.join(map(str, values)) + ' },' for values in ranges)
    lines += ['};', '} // namespace Lemmylevni::Locale', '']
    return '\n'.join(lines)

def cpp_literals(text):
    """Return concatenated C++ string literals with source offsets; comments ignored."""
    result, current, start = [], [], 0
    for match in TOKEN.finditer(text):
        token = match.group()
        if token.isspace() or token.startswith(('//', '/*')): continue
        prefix = re.match(r'^(?:u8|u|U|L)?(?=R?\")', token)
        if prefix:
            literal = token[len(prefix.group()):]
            if not current: start = match.start()
            if literal.startswith('R"'):
                opening = literal.index('('); delimiter = literal[2:opening]
                value = literal[opening + 1:-(len(delimiter) + 2)]
            else:
                try: value = ast.literal_eval(literal)
                except (ValueError, SyntaxError): value = literal[1:-1]
            current.append(value)
            continue
        if current:
            result.append((''.join(current), start, match.start())); current = []
    if current: result.append((''.join(current), start, len(text)))
    return result
