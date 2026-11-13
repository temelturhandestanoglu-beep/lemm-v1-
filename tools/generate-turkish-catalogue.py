#!/usr/bin/env python3
"""Merkezî Türkçe dosyalarından doğrulanmış C++ görüntüleme kataloğu üretir."""
import argparse
from localization_catalogue import ROOT, load_entries, render_header

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--check', action='store_true', help='Kaynağı değiştirmeden üretilen dosya eşleşmesini denetle')
args = parser.parse_args()
target = ROOT / 'OptiScaler/menu/LemmylevniTurkish.h'
expected = render_header(load_entries())
if args.check:
    if not target.exists() or target.read_text(encoding='utf-8') != expected:
        raise SystemExit('Türkçe başlık güncel değil; generate-turkish-catalogue.py çalıştırılmalı')
    print('Türkçe katalog ve biçim sözleşmeleri doğrulandı')
else:
    target.write_text(expected, encoding='utf-8')
    print('Türkçe katalog üretildi:', target)
