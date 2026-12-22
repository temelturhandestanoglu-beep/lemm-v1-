"""Produce the Turkish tables from signed error records, without inference."""

from pathlib import Path
import argparse, json


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_text())


def tr(x, n=2):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    if isinstance(x, int):
        return f"{x:,}".replace(",", ".")
    return f"{x:.{n}f}".replace(".", ",")


def tab(lines, cols, rows):
    lines.extend(
        ["| " + " | ".join(cols) + " |", "|---" + "|---:" * (len(cols) - 1) + "|"]
    )
    for row in rows:
        assert len(row) == len(cols)
        lines.append("| " + " | ".join(tr(x) for x in row) + " |")
    lines.append("")


def age_tables(folder):
    dec = read(folder, "age_decision")
    captions = {
        "motion": "Hareketli eğitim dizileri",
        "step": "Sabit zemin ve iki açılış fazı",
    }
    titles = {
        "A_all": "A, her iki rol",
        "B_all": "B, her iki rol",
        "A_fresh": "Taze A",
        "B_fresh": "Taze B",
        "A_held": "Taşınan A",
        "B_held": "Taşınan B",
        "clean_B": "Seyrek ama temiz P1 ile B",
    }
    lines = [
        "# Aynı yüzeyde 12 yaş boyunca katkı oranları ve farkları\n",
        "[Ön karar](SADE-PLAN.md) · [Hesap](sade_age.py) · [Sekiz doğrulama katı](age_decision.json)\n",
        "Yalnız eğitim kaynakları 0–7 kullanıldı. k, gerçek katkıyı sıralı katkıya yaklaştıran ortak RGB kazancıdır. k > 1 olduğunda sıralı katkı kendi yönünde büyütülür. k < 1 olduğunda küçültülür. E, iki Gerçek 2 tekrarına göre kazanç uygulanmadan ölçülmüş çapraz hata (kod²). Δ, sıralı eksi gerçek ortalama kanal sapmasıdır (kod). Her iki rolde hesaplanan A ve B, taze ölçümle çevreden doldurulmuş veya taşınmış değeri birlikte içerir. Aşağıdaki ikinci tablo her rolü ayırır.\n",
    ]
    for tag, title in captions.items():
        data = read(folder, "age_" + tag)
        lines.extend(
            [
                "## " + title + "\n",
                f"[Yaş sonuçları](age_{tag}.json) · [Her eğitim kaynağının ayrı değerleri](age_{tag}_scenes.json)\n",
                "Her yaşta aynı "
                + tr(sum(dec[tag + "_counts"].values()))
                + " yüzey örneği izlendi. Sabit kontrolde her konum iki açılış fazında sayılır.\n",
            ]
        )
        rows = []
        for j in range(12):
            row = [j + 1]
            for k in ["A_all", "B_all"]:
                a = data[k]["ages"][j]
                row += [tr(a["gain"], 3), a["cross"], tr(a["signed"], 3)]
            rows.append(row)
        tab(lines, ["Yaş", "A k", "A E", "A Δ", "B k", "B E", "B Δ"], rows)
        lines.append("### Taze ve taşınan katkılar\n")
        rows = []
        for j in range(12):
            row = [j + 1]
            for k in ["A_fresh", "B_fresh", "A_held", "B_held"]:
                a = data[k]["ages"][j]
                row += [tr(a["gain"], 3), a["cross"]]
            rows.append(row)
        tab(
            lines,
            [
                "Yaş",
                "Taze A k",
                "E",
                "Taze B k",
                "E",
                "Taşınan A k",
                "E",
                "Taşınan B k",
                "E",
            ],
            rows,
        )
        lines.append("### Sahneye göre en küçük ve en büyük k\n")
        tab(
            lines,
            ["Yaş", "Taze A", "Taze B", "Taşınan A", "Taşınan B"],
            [
                [j + 1]
                + [
                    tr(data[k]["ages"][j]["min_k"], 3)
                    + " – "
                    + tr(data[k]["ages"][j]["max_k"], 3)
                    for k in ["A_fresh", "B_fresh", "A_held", "B_held"]
                ]
                for j in range(12)
            ],
        )
        lines.extend(
            [
                "### Hangi zaman hedefi daha yakın?\n",
                "Aynı yaş, bir kare önce ve aynı sayıda yüzey gözlemi yapılmış Gerçek 2 ile karşılaştırma. Son sütunlar aynı gözlem sayısının diğer zaman hedeflerini geçtiği kaynak sayısıdır. Bu karşılaştırmada yalnız taze ölçümler kullanılır. Temiz kontrol her ikinci örnekte o anki P1'i üretip B'ye veren ayrı bir normal iki geçiş akışıdır.\n",
            ]
        )
        rows = []
        for sl in ("1_3", "4_6", "7_12", "4_12"):
            for k in ("A_fresh", "B_fresh", "clean_B"):
                r = data[k]["ranges"][sl]
                rows.append(
                    [
                        titles[k],
                        sl.replace("_", "–"),
                        r["cross"],
                        r["lag1"],
                        r["half"],
                        str(r["half_wins"]) + "/8",
                        str(r["beats_lag1"]) + "/8",
                    ]
                )
        tab(
            lines,
            [
                "Katkı",
                "Yaş",
                "Aynı yaş",
                "Bir önceki",
                "Eşit gözlem",
                "Aynı yaşı geçti",
                "Öncekini geçti",
            ],
            rows,
        )
    v = dec["validation"]
    lines.extend(
        [
            "## Bir eğitim kaynağını dışarıda bırakarak doğrulama\n",
            "Her turda yalnız kalan yedi kaynaktan iki kazanç hesaplandı. Yaşa göre değişen kazançlar burada teşhis için karşılaştırılıyor. 0,6 terimi, girdi ve ağ geçmişi değişmiyor. Küçük değer daha iyi.\n",
        ]
    )
    cols = ["fresh", "held", "screen", "chroma", "flick"]
    methods = {"identity": "Sade", "constant": "İki sabit", "age": "İki yaş eğrisi"}
    rows = [[title] + [v["pooled"][k][h] for h in cols] for k, title in methods.items()]
    rows.append(
        ["İki kontrolü geçti"] + [str(v["wins_vs_both"][h]) + "/8" for h in cols]
    )
    tab(lines, ["Yöntem", "Taze", "Taşınan", "Ekran", "Renk", "Titreme"], rows)
    tab(
        lines,
        [
            "Dışarıda kalan",
            "Sade ekran",
            "Sabit ekran",
            "Yaş ekran",
            "Sade renk",
            "Yaş renk",
            "Sade titreme",
            "Yaş titreme",
        ],
        [
            [k]
            + [row[m]["screen"] for m in methods]
            + [row[m][q] for q in ["chroma", "flick"] for m in ["identity", "age"]]
            for k, row in v["folds"].items()
        ],
    )
    lines.append(
        "Önceden belirlenen koşullar "
        + (
            "sağlandı."
            if v["freeze"]
            else "birlikte sağlanmadı. Sınava yaş katsayısı taşınmadı."
        )
        + "\n"
    )
    (folder / "SADE-YAS.md").write_text("\n".join(lines))


def exam_tables(folder):
    data = read(folder, "sade_summary")
    clips = read(folder, "sade_clips")
    methods = dict(
        raw="Ham taşıma",
        type4="Tür 4 px",
        extrap="Ekstrapolasyon",
        gain57="57’lik",
        sade="Sade",
    )
    if "adjusted" in data["shared"]["methods"]:
        methods.update(adjusted="Sade + yaş")
    lines = [
        "# Sade ile dört sabit kontrolün sınavı\n",
        "[Toplamlar](sade_summary.json) · [Dizi bazında](sade_clips.json) · [Yöntem](GIRDI-YONTEM.md)\n",
        "R0 dB kare PSNR ortalamasıdır ve yüksek değer daha iyi. Diğer hata sütunları iki bağımsız referansla çapraz hata (kod²), küçük değer daha iyi. Ekran, olay, çizgi, leke ve titreme aynı piksellerdeki önceki protokolle hesaplandı. Olay renk hatası R−G ve B−G bileşenlerinden ölçüldü. Yakın titreme, son altı karede olay yaşayan piksellerde hareketle hizalanmış ikinci farktır. Sadece açılış tabloları geometrik arka plan görünürlüğünü şart koşar. Boş hücrede uygun örnek yoktur.\n",
    ]
    for group, title in [
        ("shared", "Ortak sekiz dizi"),
        ("s0", "S0 alt grubu, dört dizi"),
        ("local", "Yerel on dizi"),
        ("test_27", "Yerel 27, renk denetimi"),
    ]:
        r = data[group]
        v = r["methods"]

        def table(columns, fields):
            tab(
                lines,
                ["Yöntem"] + columns,
                [[lab] + [v[k].get(h) for h in fields] for k, lab in methods.items()],
            )

        lines.append("## " + title + "\n")
        table(
            [
                "R0 dB",
                "Tam",
                "Olay",
                "Sabit",
                "Tam renk",
                "Olay renk",
                "Tam titreme",
                "Yakın titreme",
            ],
            "frame_dB screen new stable chroma chroma_new flick flick_recent".split(),
        )
        table(
            [
                "Çizgi",
                "Leke",
                "Dış 1–4 px",
                "Dış 5–8 px",
                "Tek olay",
                "Çift olay",
                "Sonraki çift",
            ],
            "seam spot outside_1_4 outside_5_8 odd even next_even".split(),
        )
        ages = ["age" + str(i) for i in range(1, 7)] + ["age4_6", "age1_6"]
        labels = [str(i) for i in range(1, 7)] + ["4–6", "1–6"]
        lines.append("### Açılan arka planda yüzey yaşı\n")
        table(labels, ages)
        lines.append(
            "Her yaşın piksel-kare sayısı sırasıyla "
            + ", ".join(tr(r["samples"].get(field, 0)) for field in ages[:6])
            + ".\n"
        )
        table(
            ["Renk 1", "Renk 4–6", "Renk 1–6", "Titreme 4–6"],
            "chroma_age1 chroma_age4_6 chroma_age1_6 flick_age4_6".split(),
        )
        if group == "local":
            lines.extend(
                [
                    "### Yerel 20, 21 ve 24 için eşlenmiş iz\n",
                    "Aynı pikselde nesneli ve nesnesiz Gerçek 2 artıklarının farkı. Sade her tekrarda kendi güven haritasını üretir. 4 px kontrolünde önceki deneydeki gibi aynı olay yönlendirmesi korunur. Genel ton ve bağlam etkisi kalabilir.\n",
                ]
            )
            table(labels, ["trail_" + h for h in ages])
    for field, title in [
        ("screen", "Tam ekran"),
        ("new", "Değişen alan"),
        ("chroma_new", "Olay rengi"),
        ("age4_6", "Gerçek açılma, 4–6"),
    ]:
        lines.append("## " + title + " için dizi bazında hata\n")
        tab(
            lines,
            ["Dizi"] + list(methods.values()),
            [
                [name] + [r["methods"][k].get(field) for k in methods]
                for name, r in clips.items()
            ],
        )
    (folder / "SADE-SINAV.md").write_text("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("part", choices=["age", "exam"])
    a = p.parse_args()
    (age_tables if a.part == "age" else exam_tables)(a.folder)
