# Lemmylevni 2.1.0 recovery.1 paketleme

Bu aday doğrulanmış 2.0 kontrol noktası commit’lerini ve 2.1 CI özetleriyle eşleşen iki Present dosyasını kullanır. Özgün 2.1 Git ağacının tamamı doğrulanamadı. `SOURCE_REVISION.txt`, teslim edilen bağımsız kurtarma revizyonunu gösterir. Altı özel ikili ve CPU kanıtı aynı değişmez commit’ten üretilir.

Kurucu 1.6.4 D1-preview tam paketin mühürlü ağacını kullanır. Taban ZIP’in SHA-256 değeri `f05585af1c4cb738e9bd07759c41693f2bbecce4a0672bf7b072ac024ade4691` olmalıdır. Paketleyici açılmış tabanın manifestini, kritik listesini ve mühürlü dosya envanterini doğrular. ANR B20 için `packaging/v20/anr-b20.json` içindeki resmî addon kilidi kullanılır. 30 çalışma dosyasının ve iki bildirimin her biri doğrulanır.

`packaging/toolchain/README.md` sabit çapraz araç zincirini tarif eder. PyYAML, C++ derleyicisi ve PowerShell 7.4.6 `PATH` üzerinde olmalıdır. `R` sabit kaynak ağacının, `T` araç kökünün, `B` doğrulanmış D1 ağacının, `A` doğrulanmış ANR arşivinin, `O` ise yeni çıktı kökünün mutlak yoludur. `G`, `S` ve `W` sırasıyla glslang 16.5.0, x86 SM5 derleyici hostu ve Wibo çalıştırıcısının yollarıdır.

```sh
export PYTHONDONTWRITEBYTECODE=1
export PATH="$T/pwsh-7.4.6:$PATH"
REV=$(git -C "$R" rev-parse HEAD)
python3 "$R/packaging/v21/run_cpu.py" --repo "$R" --out "$O/cpu"
python3 "$R/packaging/h025/rebuild/build-optiscaler-cross.py" \
  --repo "$R" --tools-root "$T" --shader-compiler "$S" --windows-runner "$W" --clean --out "$O/core"
python3 "$R/packaging/h025/rebuild/build-mochizuki-cross.py" \
  --repo "$R" --tools-root "$T" --glslang "$G" --out "$O/runtime"
python3 "$R/tools/build-dx9-host-cross.py" --repo "$R" --toolchain "$T" --revision "$REV" --out "$O/host"
for kind in dxgi d3d9 opengl32; do
  python3 "$R/tools/build-dxgi-proxy-cross.py" --repo "$R" --toolchain "$T" \
    --revision "$REV" --kind "$kind" --out "$O/$kind"
done
python3 "$R/packaging/v21/build.py" --base "$B" --addon "$A" --tests "$O/cpu/results.json" \
  --core "$O/core" --nr-runtime-build "$O/runtime" --host-build "$O/host" \
  --dxgi-proxy-build "$O/dxgi" --d3d9-proxy-build "$O/d3d9" \
  --opengl32-proxy-build "$O/opengl32" --out "$O/package"
python3 "$R/packaging/v21/test_install.py" --package "$O/package" --base "$B" \
  --pwsh "$T/pwsh-7.4.6/pwsh" --out "$O/install"
```

2.0.0 candidate.1’den yükseltme kontrolünde açılmış 2.0 paketini `--base` ile, `--base-version 2.0.0` seçeneğini ve yeni bir `--out` yolunu ver. Taban ZIP’in SHA-256 değeri `51b2f9289337f8620ae1dd7cc157af0d8e18f97ea1856f2b10b2a145256abbc3`. Matris bu paketin mühürlü kimliğini ve iki ağaçta da ANR B20’nin 32 dosyasını doğrular.

Ptrace kısıtı LeakSanitizer çalışmasını engelliyorsa CPU komutuna `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0` eklenir. Çalıştırıcının çıktısı kullanılan sanitizer ayarlarını kaydeder.

Model keşfi, model seçimi ve kullanıcı dosyalarını koruma yamaları 2.0 sözleşmesindeki gövde ve kaynak özetlerini kullanır. 2.1 sürüm etiketi uygulandıktan sonraki `components.ps1` ve `transaction.ps1` ayrıca sabit SHA-256 değerleriyle doğrulanır. 34 vakalı matris gerçek PowerShell kurulum işlemlerini sentetik oyun dosyaları üzerinde yürütür. Matris sonrasında paketi değiştirmeden arşivle ve `results.json` ile işlem günlüklerini ayrı kanıt olarak sakla. Fiziksel GPU ve gerçek oyun kabulü açıktır.
