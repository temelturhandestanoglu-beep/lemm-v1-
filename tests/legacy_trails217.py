"""Recount archived 2x XeFG midpoint captures. No generated frames are simulated here."""
import csv
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with (root / "arastirma/akis/gecisler-213.csv").open(encoding="utf-8-sig") as file:
    rows = list(csv.DictReader(file))

for height in ("1440", "2160"):
    samples = None
    for engine in ("f5", "ffx", "ffx64"):
        def counts(method):
            table = {(r["scene"], int(r["transition"])): int(r["hits"]) for r in rows
                     if r["height"] == height and r["engine"] == engine and
                     r["method"] == method and r["scene"] != "unseen"}
            assert len(table) == 16
            return table
        raw = counts("raw")
        if samples is None:
            samples = raw.keys()
        assert raw.keys() == samples
        fast = sum(v for (_, step), v in raw.items() if step in (2, 4))
        hits = sum(raw.values())
        assert hits > 0 and raw == counts("hud")
        print(f"{height}p {engine}: hits={hits}, fast+reverse={fast} ({100*fast/hits:.2f}%), HUD-only delta=0")
