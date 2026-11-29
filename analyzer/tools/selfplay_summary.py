"""Summarise self-play games: W/D/L and strict/fair Top-3 per depth x candidate setting."""
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from batch_cli import fair_set  # noqa: E402

root = sys.argv[1]
g = defaultdict(lambda: {"win": 0, "draw": 0, "loss": 0, "*": 0})
p = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])
for f in glob.glob(f"{root}/**/*_games.jsonl", recursive=True):
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        key = r["game"].split("_")[-3:-1]
        g["_".join(key)][r["human_result"]] += 1
for f in glob.glob(f"{root}/**/*.jsonl", recursive=True):
    if f.endswith("_games.jsonl"):
        continue
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        k = f"d{r['depth'].replace('/', '')}_c{r['cands']}"
        c = p[k]
        c[0] += 1
        c[1] += r["pick"] == r["ref"]["best"]
        c[2] += r["ref"]["best"] in r["top3"]
        c[3] += bool(fair_set(r["ref"]["lines"]) & set(r["top3"]))
        rf = r.get("ref_fhk")
        if rf and rf.get("best"):
            c[4] += 1
            c[5] += rf["best"] in r["top3"]
            c[6] += bool(fair_set(rf["lines"]) & set(r["top3"]))
print("| Cell | Games W/D/L | Positions | SF Top-1 % | SF Top-3 strict % | SF Top-3 fair % | FHK Top-3 strict % | FHK Top-3 fair % |")
print("| --- | --- | --- | --- | --- | --- | --- | --- |")
for k in sorted(p, key=lambda x: (["d3", "d4", "d6", "d79"].index(x.split("_")[0]), int(x.split("_c")[1]))):
    c = p[k]
    w = g.get(k, {"win": 0, "draw": 0, "loss": 0})
    print(f"| {k} | {w['win']}/{w['draw']}/{w['loss']} | {c[0]} | {100*c[1]/c[0]:.1f} | {100*c[2]/c[0]:.1f} | {100*c[3]/c[0]:.1f} | {(100*c[5]/c[4]) if c[4] else 0:.1f} | {(100*c[6]/c[4]) if c[4] else 0:.1f} |")
