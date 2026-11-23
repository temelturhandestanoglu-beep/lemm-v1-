"""Derive the two H024 scripts from the exact installer distributed with e472547."""
import hashlib
from pathlib import Path

TRANSACTION = 'installer/h024/transaction.ps1'
ASSETS = 'installer/h024/assets.ps1'
BASE_SHA256 = {
    TRANSACTION: 'c7382fc2a81096a6d65e1888da3924608614302fc89ce5b9bac255651d64d443',
    ASSETS: 'bcf3853597de598c0ba32532fa7fb1c339ecc25f8922fabef4d0eaa316303149',
}

_SELECTION = " $old=H024-IniValue $Path DlssNr NrBackend ''\n"
_MODERN = """ if($Existing -and $old -in @('daniel','neuralhub')){
  if($Mode -ne 'auto'){
   $nr=if($Mode -eq 'mfg'){'false'}else{'true'}
   $fg=if($Mode -eq 'nr'){'false'}else{'true'}
   H024-IniSet $Path DlssNr Enabled $nr
   H024-IniSet $Path DlssNr DanielEnabled $nr
   H024-IniSet $Path FrameGen Enabled $fg
  }
  return
 }
"""
_X86 = ' H024-Profile $Path $Engine $Language $Mode $Existing\n'
_NEED_MOCHI = " $needMochi=(H024-IniValue (Join-Path $Stage 'OptiScaler.ini') DlssNr Enabled true) -match '^(true|1|yes|on)$'"
_EDITS = {
    TRANSACTION: (
        ('function H024-IniRemoveRetiredKeys($Path){',
         'function H024-IniRemoveRetiredKeys($Path,[bool]$LegacyDaniel){'),
        ('$retired=$false;if($prefixes){foreach',
         '$retired=$false;if($LegacyDaniel -and $prefixes){foreach'),
        (_SELECTION, _SELECTION + _MODERN),
        (' H024-IniRemoveRetiredKeys $Path\n', " H024-IniRemoveRetiredKeys $Path ($old -eq 'daniel09')\n"),
        ("if($old -in @('daniel','daniel09'))", "if($old -eq 'daniel09')"),
        (_X86, _X86 + " if($Existing -and (H024-IniValue $Path DlssNr NrBackend '') -in @('daniel','neuralhub')){return}\n"),
    ),
    ASSETS: (
        (_NEED_MOCHI, """ $config=Join-Path $Stage 'OptiScaler.ini'
 $backend=H024-IniValue $config DlssNr NrBackend ''
 $enabled=(H024-IniValue $config DlssNr Enabled true) -match '^(true|1|yes|on)$'
 $needMochi=$enabled -and $backend -in @('','auto','mochizuki')"""),
    ),
}


def render(relative: str, base: bytes) -> bytes:
    """Require both the sealed input identity and one match for each edited fragment."""
    if relative not in BASE_SHA256 or hashlib.sha256(base).hexdigest() != BASE_SHA256[relative]:
        raise ValueError('Unexpected e472547 installer bytes: ' + relative)
    for old, new in _EDITS[relative]:
        original = old.encode('utf-8')
        if base.count(original) != 1:
            raise ValueError('Installer derivation requires exactly one match: ' + relative + ' ' + old)
        base = base.replace(original, new.encode('utf-8'), 1)
    return base


def patch_files(sealed_base: Path) -> dict[str, bytes]:
    result = {}
    for relative in BASE_SHA256:
        path = sealed_base / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError('Installer input missing or linked: ' + relative)
        result[relative] = render(relative, path.read_bytes())
    return result
