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
import struct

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


def config_policy(a, b, mode):
    require(mode in ('same', 'interleaved'), 'Bilinmeyen karşılaştırma ayar modu.')
    def parse(raw):
        settings = {}; section = ''
        for line in raw.decode('utf-8-sig').splitlines():
            line = re.split('[;#]', line, maxsplit=1)[0].strip()
            if not line:
                continue
            if line.startswith('['):
                require(line.endswith(']'), 'INI bölüm başlığı geçersiz.')
                section = line[1:-1].strip().lower()
                continue
            require(section and '=' in line, 'INI anahtarı geçersiz.')
            key, value = line.split('=', 1)
            key = section + '.' + key.strip().lower().replace(' ', '')
            require(key not in settings, 'INI yinelenmiş anahtar içeriyor.')
            settings[key] = value.strip()
        optimized = settings.get('network.optimized', '0').lower()
        require(optimized in ('0', '1', 'false', 'true', 'off', 'on', 'no', 'yes'), 'Optimized yalnız kapalı veya Quality isteği destekler.')
        for key in ('optimizedlayers', 'optimizedlevel', 'optimizedquality'):
            require(settings.get('network.' + key, 'quality').lower() == 'quality',
                    'Optimized Balanced/Performance/Ultra Performance bu motorda desteklenmiyor; yalnız Quality mevcut.')
        return settings
    left, right = parse(a), parse(b)
    differences = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    if mode == 'same':
        require(a == b, 'A/B INI ayarları aynı olmalıdır.')
    else:
        allowed = {'network.interleavedpasses', 'network.interleavedpreset'}
        require(set(differences) <= allowed, 'Yalnız Interleaved Passes/Preset değişebilir; diğer INI ayarları sabit kalmalı.')
        for settings in (left, right):
            require(settings.get('network.fastpasses', '0').lower() in ('0', 'false', 'off', 'no'),
                    'Interleaved karşılaştırmasında Fast Passes kapalı olmalıdır.')
            require(settings.get('network.interleavedpasses', '0') in ('0', '2', '3', '4', '5', '6', '7', '8') and
                    settings.get('network.interleavedpreset', '1') in ('1', '2'), 'Interleaved ayar aralığı geçersiz.')
    return dict(mod=mode, izinli_farklar=differences,
                optimized_destek='Quality yalnız; gerçek etkinlik GPU raporuyla ayrıca doğrulanmalıdır')


def capture_policy(capture, mode, roi_profile):
    # Called after complete capture format/hash validation, before GPU execution.
    for i in range(8):
        with (Path(capture) / f'kare-{i}.lmr').open('rb') as stream:
            header = stream.read(160)
        require(len(header) == 160, 'Kayıt başlığı eksik.')
        motion = struct.unpack_from('<4IQ', header, 88)
        if mode == 'interleaved':
            require(motion[4] > 0, 'Interleaved kıyası için her karede kayıtlı hareket girdisi gereklidir.')
        if roi_profile:
            w, h, fmt, stride, size = struct.unpack_from('<4IQ', header, 136)
            require(roi_profile['texture'] == dict(width=w, height=h, format=fmt, bytes=size), 'ROI kayıt çıktı geometrisiyle eşleşmiyor.')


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


def summarize(pairs, interleaved=False, roi_profile=None):
    require(3 <= len(pairs) <= 100, '3..100 A/B çifti gereklidir.')
    require(all(len(pair) == 2 for pair in pairs), 'Her tekrarda A ve B gereklidir.')
    reports = [[read_report(p) for p in pair] for pair in pairs]
    baseline = reports[0][0]
    for pair in reports:
        for label, report in enumerate(pair):
            require(report.get('interleaved_comparison', False) is interleaved, 'Interleaved tekrar modu raporla eşleşmiyor.')
            require(not interleaved or all(f['real_passes'] <= 8 for f in report['frames']), 'Interleaved gerçek geçiş aralığı geçersiz.')
            require(report['capture_sha256'] == baseline['capture_sha256'] and
                    report['runtime_sha256'] == reports[0][label]['runtime_sha256'], 'Tekrar sırasında kayıt veya çalışma zamanı değişmiş.')
            for x, y in zip(baseline['frames'], report['frames']):
                require(all(x.get(k) == y.get(k) for k in ('input_sha256', 'model_sha256', 'texture')) and
                        y['real_passes'] == reports[0][label]['frames'][x['index']]['real_passes'] and
                        (interleaved or x['real_passes'] == y['real_passes']),
                        'Girdi, model, geçiş sayısı veya çıktı biçimi değişmiş.')
    comparisons = [reference.compare(*pair, roi_profile=roi_profile) for pair in pairs]
    rows = []
    for i in range(8):
        rows.append(dict(kare=i,
            A_gercek_gecis=reports[0][0]['frames'][i]['real_passes'], B_gercek_gecis=reports[0][1]['frames'][i]['real_passes'],
            A_cpu_gonderim_gpu_bekleme_ms=distribution([r[0]['frames'][i]['cpu_wall_ms'] for r in reports]),
            B_cpu_gonderim_gpu_bekleme_ms=distribution([r[1]['frames'][i]['cpu_wall_ms'] for r in reports]),
            tekrarlar_arasi_A_bayt_esligi=len({r[0]['frames'][i]['output_sha256'] for r in reports}) == 1,
            tekrarlar_arasi_B_bayt_esligi=len({r[1]['frames'][i]['output_sha256'] for r in reports}) == 1))
    return dict(schema=1, product_version='1.5.6', complete=True, cift_sayisi=len(pairs),
        capture_sha256=baseline['capture_sha256'],
        A_runtime_sha256=reports[0][0]['runtime_sha256'], B_runtime_sha256=reports[0][1]['runtime_sha256'],
        oyun_fps_olculdu=False, gpu_stage_olculdu=False, interleaved_karsilastirma=interleaved,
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
        raw = ini.read_bytes()
        settings.append(raw)
        pinned[runtime] = reference.sha(runtime)
        pinned[ini] = reference.hashlib.sha256(raw).hexdigest()
    mode = getattr(args, 'config_mode', 'same')
    policy = config_policy(*settings, mode)
    roi_path = getattr(args, 'roi', None)
    roi_profile = reference.load_rois(roi_path, pinned[capture / 'manifest.json']) if roi_path else None
    if roi_path:
        pinned[roi_path] = roi_profile['manifest_sha256']
    capture_policy(capture, mode, roi_profile)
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
                command = [str(exe), str(runtime), str(runtime.parent), str(capture), str(pair[label])]
                if mode == 'interleaved':
                    command.append('--interleaved-ab')
                subprocess.run(command,
                               stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
            observed = read_report(pair[label])
            require(observed['runtime_sha256'] == pinned[runtime] and
                    observed['capture_sha256'] == pinned[capture / 'manifest.json'], 'Tekrar farklı DLL veya kayıt kullanmış.')
        pairs.append(pair)
    require(all(reference.sha(path) == value for path, value in pinned.items()), 'Sabitlenen dosyalardan biri değişti.')
    result = summarize(pairs, interleaved=mode == 'interleaved', roi_profile=roi_profile)
    result['ayar_ini_sha256'] = [reference.sha(r.parent / 'dlssnr-amd.ini') for r in runtimes]
    result['ayar_karsilastirma'] = policy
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
    parser.add_argument('--config-mode', choices=('same', 'interleaved'), default='same')
    parser.add_argument('--roi', type=Path, help='Aynı kayıt özeti ve çıktı boyutuna bağlı kullanıcı dikdörtgenleri')
    args = parser.parse_args()
    try:
        print(run(args))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Ölçüm tamamlanamadı: {error}\n')


if __name__ == '__main__':
    main()
