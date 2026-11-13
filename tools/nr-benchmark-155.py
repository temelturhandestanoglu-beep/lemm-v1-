#!/usr/bin/env python3
"""Aynı model kaydını dönüşümlü A/B tekrarlarıyla ölçer; oyun FPS ölçmez."""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess

_spec = importlib.util.spec_from_file_location('nr_compare', Path(__file__).with_name('nr-compare-136.py'))
reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference)
require = reference.require


def digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def distribution(samples):
    require(samples and all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in samples),
            'CPU gönderim/GPU bekleme süresi eksik veya geçersiz.')
    ordered = sorted(samples)
    # Nearest rank, explicitly retained even when the sample count is small.
    return dict(n=len(samples), p50=ordered[math.ceil(.50 * len(samples)) - 1],
                p95=ordered[math.ceil(.95 * len(samples)) - 1],
                p99=ordered[math.ceil(.99 * len(samples)) - 1], min=ordered[0], max=ordered[-1])


def read_report(path):
    path = Path(path) / 'sonuc.json'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 65536, 'Tekrar raporu eksik veya geçersiz.')
    result = json.loads(path.read_text(encoding='utf-8'))
    require(result.get('schema') == 1 and result.get('gpu_executed') is True and
            digest(result.get('capture_sha256')) and digest(result.get('runtime_sha256')) and
            isinstance(result.get('frames'), list) and len(result['frames']) == 8, 'Tamamlanmış GPU tekrar raporu gerekli.')
    for i, frame in enumerate(result['frames']):
        require(frame.get('index') == i and digest(frame.get('input_sha256')) and digest(frame.get('output_sha256')) and
                digest(frame.get('model_sha256')) and type(frame.get('real_passes')) is int and frame['real_passes'] > 0,
                'Kare, model veya gerçek geçiş kimliği eksik.')
        require(frame.get('fast_requested_settings') == 'eşleşiyor', 'Fast isteği kayıtla eşleşmiyor veya bilinmiyor.')
        distribution([frame.get('cpu_wall_ms')])
    return result


def summarize(pairs):
    require(3 <= len(pairs) <= 100, '3..100 A/B çifti gereklidir.')
    require(all(len(pair) == 2 for pair in pairs), 'Her tekrarda A ve B gereklidir.')
    reports = [[read_report(p) for p in pair] for pair in pairs]
    baseline = reports[0][0]
    for pair in reports:
        for label, report in enumerate(pair):
            require(report['capture_sha256'] == baseline['capture_sha256'] and
                    report['runtime_sha256'] == reports[0][label]['runtime_sha256'], 'Tekrar sırasında kayıt veya çalışma zamanı değişmiş.')
            for x, y in zip(baseline['frames'], report['frames']):
                require(all(x.get(k) == y.get(k) for k in ('input_sha256', 'model_sha256', 'real_passes', 'texture')),
                        'Girdi, model, geçiş sayısı veya çıktı biçimi değişmiş.')
    comparisons = [reference.compare(*pair) for pair in pairs]
    rows = []
    for i in range(8):
        rows.append(dict(kare=i,
            A_cpu_gonderim_gpu_bekleme_ms=distribution([r[0]['frames'][i]['cpu_wall_ms'] for r in reports]),
            B_cpu_gonderim_gpu_bekleme_ms=distribution([r[1]['frames'][i]['cpu_wall_ms'] for r in reports]),
            tekrarlar_arasi_A_bayt_esligi=len({r[0]['frames'][i]['output_sha256'] for r in reports}) == 1,
            tekrarlar_arasi_B_bayt_esligi=len({r[1]['frames'][i]['output_sha256'] for r in reports}) == 1))
    return dict(schema=1, product_version='1.5.5', complete=True, cift_sayisi=len(pairs),
        capture_sha256=baseline['capture_sha256'],
        A_runtime_sha256=reports[0][0]['runtime_sha256'], B_runtime_sha256=reports[0][1]['runtime_sha256'],
        oyun_fps_olculdu=False, gpu_stage_olculdu=False,
        kapsam='Her kare indeksi ayrı örneklem: CPU gönderimi + GPU tamamlanmasını bekleme. Saf GPU Stage, oyun FPS veya sunum gecikmesi değildir. p50/p95/p99 en yakın sıra yöntemiyle hesaplanır; küçük örneklemde uç yüzdelikler maksimuma eşittir.',
        kalite='Kanal hatası ve bayt eşliği yalnız ham NR çıktısını karşılaştırır; algısal kalite, HUD veya son kompozisyon kabulü değildir. Fast anahtarı yalnız isteği doğrular, aynı uygulanan işlemi kanıtlamaz.',
        tum_ciktilar_birebir=all(c['tum_ciktilar_birebir'] for c in comparisons), kareler=rows, karsilastirmalar=comparisons)


def run(args):
    # Validate all inputs before making any output directory or launching a process.
    exe = args.tekrar.resolve()
    capture = args.kayit.resolve()
    output = args.cikti.resolve()
    require(exe.is_file() and not exe.is_symlink(), 'NR-TEKRAR yürütülebilir dosyası bulunamadı.')
    reference.validate(capture)
    require(3 <= args.cift <= 100 and not output.exists(), 'Çift sayısı 3..100 olmalı; çıktı klasörü yeni olmalıdır.')
    runtimes = [args.a.resolve(), args.b.resolve()]
    settings = []
    pinned = {exe: reference.sha(exe), capture / 'manifest.json': reference.sha(capture / 'manifest.json')}
    for runtime in runtimes:
        require(runtime.is_file() and (runtime.parent / 'dlssnr-amd').is_dir(),
                'Çalışma zamanı ve yanında dlssnr-amd varlık klasörü gereklidir.')
        ini = runtime.parent / 'dlssnr-amd.ini'
        require(ini.is_file() and not ini.is_symlink(), 'Her çalışma zamanının yanında açık dlssnr-amd.ini gereklidir.')
        settings.append(ini.read_bytes())
        pinned[runtime] = reference.sha(runtime)
        pinned[ini] = reference.sha(ini)
    require(settings[0] == settings[1], 'A/B INI ayarları aynı olmalıdır; bu araç aynı ayarlardaki uygulamaları karşılaştırır.')
    require(os.name == 'nt', 'Gerçek NR tekrarı Windows ve kaydı alan GPU modelini gerektirir.')
    output.mkdir(parents=True)
    pairs = []
    for iteration in range(args.cift):
        pair = [output / f'{iteration:03d}-{label}' for label in ('A', 'B')]
        # AB, BA, AB, BA reduces order bias; independent process on every run.
        for label in ((0, 1) if iteration % 2 == 0 else (1, 0)):
            require(all(reference.sha(path) == value for path, value in pinned.items()), 'Sabitlenen dosyalardan biri değişti.')
            runtime = runtimes[label]
            with (output / f'{iteration:03d}-{label}.log').open('w', encoding='utf-8') as log:
                subprocess.run([str(exe), str(runtime), str(runtime.parent), str(capture), str(pair[label])],
                               stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
            observed = read_report(pair[label])
            require(observed['runtime_sha256'] == pinned[runtime] and
                    observed['capture_sha256'] == pinned[capture / 'manifest.json'], 'Tekrar farklı DLL veya kayıt kullanmış.')
        pairs.append(pair)
    require(all(reference.sha(path) == value for path, value in pinned.items()), 'Sabitlenen dosyalardan biri değişti.')
    result = summarize(pairs)
    result['ayar_ini_sha256'] = reference.sha(runtimes[0].parent / 'dlssnr-amd.ini')
    result['sira'] = ['AB' if i % 2 == 0 else 'BA' for i in range(args.cift)]
    target = output / 'OLCUM.json'
    temporary = output / 'OLCUM.json.tmp'
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.rename(target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tekrar', required=True, type=Path, help='NR-TEKRAR.exe')
    parser.add_argument('--kayit', required=True, type=Path)
    parser.add_argument('--a', required=True, type=Path, help='A MochizukiNrRuntime.dll')
    parser.add_argument('--b', required=True, type=Path, help='B MochizukiNrRuntime.dll')
    parser.add_argument('--cikti', required=True, type=Path)
    parser.add_argument('--cift', default=10, type=int)
    args = parser.parse_args()
    try:
        print(run(args))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Ölçüm tamamlanamadı: {error}\n')


if __name__ == '__main__':
    main()
