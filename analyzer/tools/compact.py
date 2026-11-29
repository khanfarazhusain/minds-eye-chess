"""Shrink self-play output before committing: keep every fair Top-3 miss + a random sample of hits.
Full files stay in the run's artifacts (90 days)."""
import glob
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from batch_cli import fair_set  # noqa: E402

src, dst, rate = sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.03
os.makedirs(dst, exist_ok=True)
rng = random.Random(7)
keep_m = keep_h = 0
for f in glob.glob(f"{src}/*.jsonl"):
    name = os.path.basename(f)
    out = open(os.path.join(dst, name), "w", encoding="utf-8")
    for line in open(f, encoding="utf-8"):
        if name.endswith("_games.jsonl"):
            out.write(line)
            continue
        r = json.loads(line)
        miss = not (fair_set(r["ref"]["lines"]) & set(r["top3"]))
        if r.get("ref_fhk"):
            miss = miss or not (fair_set(r["ref_fhk"]["lines"]) & set(r["top3"]))
        if miss or rng.random() < rate:
            r["human"] = [{k: h[k] for k in ("uci", "san", "cp", "reasons")} for h in r["human"][:6]]
            out.write(json.dumps(r, separators=(",", ":")) + "\n")
            keep_m += miss
            keep_h += not miss
    out.close()
print(f"kept {keep_m} misses + {keep_h} sampled hits")
