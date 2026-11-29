"""Merge recheck cell reports into one Markdown table (depth x candidate setting)."""
import glob
import json
import sys

rows = []
for f in sorted(glob.glob(f"{sys.argv[1]}/cell_*.json")):
    r = json.load(open(f))
    for key, c in r["cells"].items():
        tol = next((v for k, v in c.items() if k.startswith("top3_tol")), "")
        kinds = ", ".join(f"{k} {v}" for k, v in list(c["miss_kinds"].items())[:3])
        rows.append((key, c["n"], c["top1"], c["top3"], tol, kinds))
order = {"3": 0, "4": 1, "6": 2, "79": 3}
rows.sort(key=lambda x: (order.get(x[0].split("_")[0][1:], 9), int(x[0].split("_c")[1])))
print("| Cell | Positions | Top-1 % | Top-3 % | Top-3 within 10cp % | Biggest miss types |")
print("| --- | --- | --- | --- | --- | --- |")
for r in rows:
    print("| " + " | ".join(str(x) for x in r) + " |")
done = rows and all(r[3] >= 100.0 for r in rows)
print(f"\n**All cells at 100% Top-3: {'YES' if done else 'NO'}**")
