#!/usr/bin/env python3
"""Lemmylevni OyunTesti.1 fail-closed evidence-quality check.

This is a NON-RELEASE diagnostic: a passing telemetry check never establishes
real frame generation, physical scanout, ghosting, or product stability.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = 'Lemmylevni.OyunTesti.1'
PROVIDERS = {2: 'ANR', 4: 'XeFG', 8: 'Daniel'}
REQUIRED = (
    'kaydedilen_kare', 'kabul_edilen_present', 'fg_istendi', 'f5_istendi',
    'kilavuz_bilinen', 'kilavuz_nedenleri', 'saglayici_maskesi',
    'kaydi_tutulmayan_kaynak_girisi', 'mesgulken_atlanan_ornek_ust_siniri',
    'saat_hatasi', 'kesinti', 'bitiste_eski', 'kosul_degisimi',
    'invalid_motion', 'reset_istegi_bilinen_kilavuz',
    'xefg_sifir', 'xefg_tek', 'xefg_coklu', 'xefg_bilinmeyen',
    'daniel_istendi', 'daniel_degerlendirme_basarili',
    'daniel_degerlendirme_hata', 'daniel_degerlendirme_bilinmeyen',
    'daniel_uretim_gozlemi', 'daniel_sunum_gozlemi',
    'anr_benzersiz_hiz_gozlemi', 'anr_gecersiz_veya_eksik',
)


def natural(n):
    return type(n) is int and 0 <= n < 2**64


def issue(code, detail):
    return {'code': code, 'detail': detail}


def check(document):
    """Return independent diagnostics; never decides to release a product."""
    errors, limitations, observations = [], [], []
    result = {
        'schema': 'Lemmylevni.Automation.EvidenceGate.1',
        'input_schema_valid': False,
        'session_telemetry_usable': False,
        'provider_evidence': {name: 'unknown' for name in PROVIDERS.values()},
        'features_accepted': False,
        'actual_gpu_game_verified': False,
        'actual_generated_and_displayed_frames_verified': False,
        'product_release_authorized': False,
        'errors': errors, 'observations': observations, 'limitations': limitations,
    }
    if not isinstance(document, dict) or document.get('sema') != SCHEMA:
        errors.append(issue('schema', 'Expected a GameTestJson object with the exact OyunTesti.1 schema.'))
        return result
    totals = document.get('toplamlar')
    if not isinstance(totals, dict):
        errors.append(issue('totals', 'Missing totals object.'))
        return result
    for k in REQUIRED:
        if k not in totals:
            errors.append(issue('missing_field', k))
    if errors:
        return result
    for k in REQUIRED:
        if k in ('kilavuz_nedenleri', 'bitiste_eski'):
            continue
        if not natural(totals[k]):
            errors.append(issue('invalid_counter', k))
    if type(totals['bitiste_eski']) is not bool:
        errors.append(issue('invalid_stale_flag', 'bitiste_eski'))
    reasons = totals['kilavuz_nedenleri']
    if not isinstance(reasons, list) or len(reasons) < 13 or not all(natural(v) for v in reasons):
        errors.append(issue('guide_reasons', 'Invalid F5 guide reason histogram.'))
    duration = document.get('sure_ms')
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
        errors.append(issue('duration', 'Duration is missing, negative or nonfinite.'))
    if type(document.get('kapsam_eksikleri')) is not list or not all(type(x) is str for x in document['kapsam_eksikleri']):
        errors.append(issue('coverage', 'Coverage deficits must be an array of strings.'))
    if errors:
        return result
    n, accepted = totals['kaydedilen_kare'], totals['kabul_edilen_present']
    if accepted > n or totals['fg_istendi'] > n or totals['f5_istendi'] > n:
        errors.append(issue('counter_invariant', 'Accepted/requested frames exceed recorded frames.'))
    if totals['daniel_degerlendirme_basarili'] + totals['daniel_degerlendirme_hata'] + totals['daniel_degerlendirme_bilinmeyen'] > totals['daniel_istendi']:
        errors.append(issue('counter_invariant', 'Daniel evaluate outcomes exceed requests.'))
    if totals['xefg_sifir'] + totals['xefg_tek'] + totals['xefg_coklu'] + totals['xefg_bilinmeyen'] > n:
        errors.append(issue('counter_invariant', 'XeFG observations exceed completed Present receipts.'))
    if errors:
        return result
    result['input_schema_valid'] = True
    exact_provider = totals['saglayici_maskesi'] in PROVIDERS
    sufficient = (document.get('durum') == 'Bitti' and duration >= 60000 and n >= 300 and
                  accepted == n and totals['kaydi_tutulmayan_kaynak_girisi'] == 0 and
                  totals['mesgulken_atlanan_ornek_ust_siniri'] == 0 and
                  totals['saat_hatasi'] == 0 and totals['kesinti'] == 0 and
                  totals['bitiste_eski'] is False and totals['kosul_degisimi'] == 0 and
                  exact_provider and not document['kapsam_eksikleri'])
    if sufficient:
        result['session_telemetry_usable'] = True
        observations.append('Session sampling and basic counter consistency are adequate for a diagnostic review.')
    else:
        limitations.append('Incomplete/short/mixed-source, mixed-provider or interrupted telemetry; no clean-run inference.')
    if totals['saglayici_maskesi'] == 2:
        if totals['anr_benzersiz_hiz_gozlemi'] > 0 and totals['anr_gecersiz_veya_eksik'] == 0:
            result['provider_evidence']['ANR'] = 'sdk_fps_observed_only'
        else:
            result['provider_evidence']['ANR'] = 'insufficient_sdk_observation'
    elif totals['saglayici_maskesi'] == 4:
        groups = totals['xefg_sifir'] + totals['xefg_tek'] + totals['xefg_coklu']
        if totals['xefg_coklu'] > 0 and totals['xefg_bilinmeyen'] == 0 and groups == n:
            result['provider_evidence']['XeFG'] = 'sdk_queue_groups_observed_only'
        else:
            result['provider_evidence']['XeFG'] = 'insufficient_queue_observation'
    elif totals['saglayici_maskesi'] == 8:
        if totals['daniel_degerlendirme_basarili'] > 0 and totals['daniel_degerlendirme_hata'] == 0 and totals['daniel_degerlendirme_bilinmeyen'] == 0:
            result['provider_evidence']['Daniel'] = 'ngx_evaluate_success_only'
        else:
            result['provider_evidence']['Daniel'] = 'insufficient_native_evaluate_observation'
        if totals['daniel_uretim_gozlemi'] and totals['daniel_sunum_gozlemi']:
            observations.append('SDK production/presentation counters reported; no independently matched physical scanout or GPU capture.')
    if totals['f5_istendi']:
        if (totals['f5_istendi'] == n and totals['kilavuz_bilinen'] == n and
                reasons[12] == n and totals['invalid_motion'] == 0 and
                totals['reset_istegi_bilinen_kilavuz'] == 0):
            observations.append('F5 guide Ready was consistently observed in the bridge telemetry; not independent GPU correctness.')
        else:
            limitations.append('F5 was requested but Ready/guide quality was not proven for every recorded frame.')
    limitations.extend([
        'No independent Windows 11/RX 9070 XT hardware/driver/process provenance is bound to this JSON.',
        'No matched vendor-host factory -> native bind -> natural Present -> compute-ready -> Evaluate -> displayed frame chain.',
        'No independent frame-output capture, scanout telemetry, black-screen review, latency or ghosting measurement.',
        'A passing JSON check never authorizes a product package, stable label or release.',
    ])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('game_test', type=Path)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    try:
        document = json.loads(args.game_test.read_text(encoding='utf-8-sig'))
        verdict = check(document)
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        verdict = check(None)
        verdict['errors'].append(issue('read', str(e)))
    text = json.dumps(verdict, ensure_ascii=False, indent=2) + '\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding='utf-8')
    else:
        sys.stdout.write(text)
    return 0 if verdict['session_telemetry_usable'] and not verdict['errors'] else 2

if __name__ == '__main__':
    raise SystemExit(main())
