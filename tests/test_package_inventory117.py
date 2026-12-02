#!/usr/bin/env python3
import csv
import importlib.util
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('assemble117', ROOT / 'packaging/v117/assemble.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp) / 'package'
    write(stage / 'payload/a.bin', b'same')
    write(stage / 'payload/b.bin', b'same')
    write(stage / 'notes/readme.txt', b'unique')
    catalog = {'components': [{'files': [{'source': 'payload/a.bin'}]}]}
    write(stage / 'installer/components.json', json.dumps(catalog).encode())
    write(stage / 'installer/runtime-files.txt', b'# fixture\npayload/b.bin\tignored\tpayload/b.bin\n')
    report = Path(temp) / 'inventory.tsv'
    summary = MODULE.write_inventory(stage, report)
    rows = {row['yol']: row for row in csv.DictReader(report.open(encoding='utf-8'), dialect='excel-tab')}
    assert summary['files'] == 5
    assert summary['installer_copies'] == 2
    assert summary['duplicate_files'] == 2
    assert summary['duplicate_excess'] == 1
    assert rows['payload/a.bin']['kurucu_kopyalar'] == 'evet'
    assert rows['payload/b.bin']['kurucu_kopyalar'] == 'evet'
    assert rows['notes/readme.txt']['kurucu_kopyalar'] == 'hayir'
    assert rows['payload/a.bin']['yinelenen'] == 'yinelenen'
    assert rows['payload/b.bin']['yinelenen'] == 'yinelenen'
    assert rows['notes/readme.txt']['yinelenen'] == ''
print('R6 package inventory: 11 checks passed')
