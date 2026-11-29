"""Add selectable XeMFG pacing to the delivered installer without replacing it.

The delivered transaction has Daniel/HF7 adaptations absent from the generic
source overlay. Only the profile function, argument forwarding, and translated
selection menu below may change. Runtime payloads and receipts are untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'packaging/h024/overlay'
FILES = ('installer/h024/transaction.ps1', 'installer/h024/install.ps1', 'installer/tr-TR.json')
BASE_PROFILE_SHA256 = '784cd38f621de96b491e7767d5cd71031142bfc411a36e6981de6f81c8b18b4c'
PROFILE = re.compile(rb'(?ms)^function H024-MfgProfile\(.*?^\}')
TRANSLATIONS = (
    'xemfg.profile.choose', 'xemfg.profile.choose_invalid', 'xemfg.profile.invalid',
    'xemfg.profile.keep', 'xemfg.profile.legacy', 'xemfg.profile.menu', 'xemfg.profile.modern',
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(data, old, new, label):
    """Accept either the exact old hunk or one already-applied new hunk."""
    newline = b'\r\n' if b'\r\n' in data else b'\n'
    old = old.encode().replace(b'\n', newline)
    new = new.encode().replace(b'\n', newline)
    count = data.count(new)
    if count == 1 and not data.replace(new, b'', 1).count(old):
        return data
    if count or data.count(old) != 1:
        raise ValueError('XeMFG installer anchor differs: ' + label)
    return data.replace(old, new, 1)


def transaction(data):
    matches = list(PROFILE.finditer(data))
    source_matches = list(PROFILE.finditer((SOURCE / FILES[0]).read_bytes()))
    if len(matches) != 1 or len(source_matches) != 1:
        raise ValueError('XeMFG profile function missing or duplicated')
    match = matches[0]
    old = match.group().replace(b'\r\n', b'\n')
    new = source_matches[0].group().replace(b'\r\n', b'\n')
    if old != new:
        if digest(old) != BASE_PROFILE_SHA256:
            raise ValueError('XeMFG profile is not the delivered function')
        newline = b'\r\n' if b'\r\n' in data else b'\n'
        data = data[:match.start()] + new.replace(b'\n', newline) + data[match.end():]
    data = replace_once(data,
        "[string]$Entry='auto')\n",
        "[string]$Entry='auto',[ValidateSet('auto','legacy','modern')][string]$XeMfgProfile='auto')\n",
        'transaction parameter')
    return replace_once(data, '    H024-MfgProfile $runtime\n',
                        '    H024-MfgProfile $runtime $XeMfgProfile\n', 'transaction profile call')


def entrypoint(data):
    data = replace_once(data, "[string]$Entry='auto')\n",
                        "[string]$Entry='auto',[string]$XeMfgProfile='auto')\n",
                        'entry parameter')
    validation = " if($Mode -notin @('auto','nr','mfg','both')){H024-Fail 'H024.ModeInvalid' (L11-T 'ui.50b948b75e9bd757')}\n"
    data = replace_once(data, validation, validation +
        " if($XeMfgProfile -notin @('auto','legacy','modern')){H024-Fail 'H112.XeMfgProfileInvalid' (L11-T 'xemfg.profile.invalid')}\n",
        'entry validation')
    data = replace_once(data, ';$Mode=$Mode.ToLowerInvariant()\n',
                        ';$Mode=$Mode.ToLowerInvariant();$XeMfgProfile=$XeMfgProfile.ToLowerInvariant()\n',
                        'entry normalization')
    mode = "   $Mode=switch($choice){'0'{'auto'};'1'{'nr'};'2'{'mfg'};'3'{'both'}}\n  }\n"
    menu = """  if($interactive -and -not $PSBoundParameters.ContainsKey('XeMfgProfile')){
   Write-Host (L11-T 'xemfg.profile.menu')
   Write-Host (L11-T 'xemfg.profile.keep')
   Write-Host (L11-T 'xemfg.profile.legacy')
   Write-Host (L11-T 'xemfg.profile.modern')
   do{$choice=(Read-Host (L11-T 'xemfg.profile.choose')).Trim();if(-not $choice){$choice='0'};if($choice -notin @('0','1','2')){Write-Host (L11-T 'xemfg.profile.choose_invalid') -ForegroundColor Yellow}}while($choice -notin @('0','1','2'))
   $XeMfgProfile=switch($choice){'0'{'auto'};'1'{'legacy'};'2'{'modern'}}
  }
"""
    data = replace_once(data, mode, mode + menu, 'entry menu')
    return replace_once(data, ';Mode=$Mode;UpdatePath=',
                        ';Mode=$Mode;XeMfgProfile=$XeMfgProfile;UpdatePath=', 'entry arguments')


def translations(data):
    source = json.loads((SOURCE / FILES[2]).read_bytes())
    values = {key: source[key] for key in TRANSLATIONS}
    catalog = json.loads(data)
    present = [key for key in TRANSLATIONS if key in catalog]
    if present:
        if len(present) == len(TRANSLATIONS) and all(catalog[key] == values[key] for key in TRANSLATIONS):
            return data
        raise ValueError('XeMFG translations are partial or differ from source')
    # Append only new entries; retain the existing translated catalog's bytes.
    closing = re.search(rb'\r?\n[ \t]*\}[ \t\r\n]*\Z', data)
    if not catalog or closing is None:
        raise ValueError('XeMFG translation catalog closing anchor differs')
    newline = b'\r\n' if b'\r\n' in data else b'\n'
    rows = [f'  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}'.encode()
            for key, value in values.items()]
    return data[:closing.start()] + b',' + newline + (b',' + newline).join(rows) + data[closing.start():]


def apply(root: Path):
    """Validate all three private staging files, then apply deterministic hunks.

    Returns changed_files and before/after hashes for the release evidence.
    Repeat application is a no-op. The caller owns resealing the whole package.
    """
    root = Path(root)
    plans = []
    for name, transform in zip(FILES, (transaction, entrypoint, translations)):
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('XeMFG installer file absent or linked: ' + name)
        before = path.read_bytes()
        after = transform(before)
        plans.append((name, path, before, after))
    # All anchors and translations are checked before the first mutation.
    for name, path, before, after in plans:
        if before != after:
            path.write_bytes(after)
    records = [dict(path=name, changed=before != after, before_sha256=digest(before),
                    after_sha256=digest(after), before_bytes=len(before), after_bytes=len(after))
               for name, path, before, after in plans]
    return dict(schema=1, changed=any(row['changed'] for row in records),
                changed_files=[row['path'] for row in records if row['changed']], files=records,
                base_profile_sha256=BASE_PROFILE_SHA256,
                source_sha256={name: digest((SOURCE / name).read_bytes()) for name in FILES})
