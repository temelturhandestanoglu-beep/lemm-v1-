"""Freeze parser-only historical fixtures after checking the exact HF2 ABI addition."""

import importlib.util
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
HF1_EXPORTS_SHA256 = '7b303a769e884742f05217f8f0b885841f11b7bc4fdc40e6760bda2cecf3a117'
HF2_ADDITION = (1459, 'LemmylevniAttachHostProgress')
ATTACH_DECLARATION = re.compile(r'\s*LemmylevniAttachHostProgress\s+@1459\s*(?:;[^\r\n]*)?')


def load_v104_fixture():
    path = ROOT / 'packaging/v104/export_fixture.py'
    spec = importlib.util.spec_from_file_location('v110_private_v104_export_fixture', path)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    return fixture


def hf1_definition(definition, fixture):
    """Remove exactly the checked new declaration; retain the remaining source text."""
    current = fixture.exports(definition=definition)
    lines = definition.splitlines(keepends=True)
    declarations = [line for line in lines
                    if line.strip() and line.strip() != 'EXPORTS'
                    and not line.lstrip().startswith(';')]
    if len(declarations) != len(current):
        raise ValueError('Every core export must retain an explicit ordinal')
    added = [line for line in lines if ATTACH_DECLARATION.fullmatch(line)]
    if current.count(HF2_ADDITION) != 1 or len(added) != 1:
        raise ValueError('HF2 must add exactly LemmylevniAttachHostProgress @1459')
    historical = ''.join(line for line in lines if not ATTACH_DECLARATION.fullmatch(line))
    previous = fixture.exports(definition=historical)
    if fixture.digest(previous) != HF1_EXPORTS_SHA256:
        raise ValueError('HF1 name/ordinal export contract differs')
    if current != sorted([*previous, HF2_ADDITION]):
        raise ValueError('HF2 has an unexpected export-table change')
    return historical


def frozen_v104_fixture(definition=None):
    """Adapt only default fixture input; explicit mutation inputs remain untouched."""
    fixture = load_v104_fixture()
    if definition is None:
        definition = (ROOT / 'OptiScaler/Source.def').read_text(encoding='utf-8-sig')
    frozen = hf1_definition(definition, fixture)
    original_exports = fixture.exports

    def exports(current=True, definition=None):
        return original_exports(current, frozen if definition is None else definition)

    fixture.exports = exports
    return fixture
