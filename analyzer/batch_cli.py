"""Headless batch runner + position re-checker for the Complete Analyzer.

No browser, no server, no Maia. Runs on Windows (human_nn.dll + engines/stockfish.exe)
and on Linux / GitHub Actions (human_nn.so + any Stockfish binary via --sf).

Answer key = Stockfish, FIXED NODES, 1 thread, fresh hash per position, MultiPV 5.
Same position -> same reference move on every run and every machine (same SF version).

  play     : play games (human rules vs Stockfish) and save every human-move position
             with its fixed reference label to a .jsonl file.
  recheck  : re-run the CURRENT rules on saved positions for any depth x candidate grid,
             print Top-1 / Top-3 rates and a miss report (which stage lost the move,
             which rule reasons the wrong picks carried).

Examples:
  python batch_cli.py play --depth 4 --cands 0 --games 10 --out data/d4_c0.jsonl
  python batch_cli.py recheck data/*.jsonl --depths 3,4,6,7/9 --cands 0,5,8,12,15 --report out/report.json
"""
import argparse
import glob
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("HB_DETERMINISTIC", "1")  # Stage 3C without the wall clock

import chess
import chess.engine

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))
import human_brain  # noqa: E402

ALL20 = ["e4", "d4", "c4", "Nf3", "g3", "b3", "f4", "e3", "Nc3", "Nh3", "Na3",
         "h3", "f3", "d3", "c3", "a3", "h4", "g4", "b4", "a4"]


def default_sf() -> str:
    win = APP_DIR / "engines" / "stockfish.exe"
    if sys.platform.startswith("win") and win.exists():
        return str(win)
    for c in ("/usr/games/stockfish", "/usr/bin/stockfish", str(APP_DIR / "engines" / "stockfish")):
        if Path(c).exists():
            return c
    return "stockfish"


class Reference:
    """Deterministic answer key: Stockfish fixed nodes, 1 thread, cleared hash, MultiPV."""

    def __init__(self, path: str, nodes: int, multipv: int = 5):
        self.eng = chess.engine.SimpleEngine.popen_uci(path)
        self.eng.configure({"Threads": 1, "Hash": 64})
        self.nodes = nodes
        self.multipv = multipv
        self.name = self.eng.id.get("name", "stockfish")

    def label(self, board: chess.Board) -> dict:
        infos = self.eng.analyse(board, chess.engine.Limit(nodes=self.nodes), multipv=self.multipv, game=object())
        lines = []
        for inf in infos:
            if "pv" not in inf or not inf["pv"]:
                continue
            sc = inf["score"].pov(board.turn).score(mate_score=30000)
            lines.append({"uci": inf["pv"][0].uci(), "cp": sc})
        return {"best": lines[0]["uci"] if lines else None, "lines": lines}

    def close(self):
        self.eng.quit()


class Opponent:
    def __init__(self, path: str, elo: str, movetime_ms: int):
        self.eng = chess.engine.SimpleEngine.popen_uci(path)
        opts = {"Threads": 1, "Hash": 64}
        if str(elo).lower() != "full":
            opts.update({"UCI_LimitStrength": True, "UCI_Elo": max(1320, min(3190, int(elo)))})
        self.eng.configure(opts)
        self.movetime = movetime_ms / 1000.0

    def move(self, board: chess.Board) -> chess.Move:
        return self.eng.play(board, chess.engine.Limit(time=self.movetime)).move

    def close(self):
        self.eng.quit()


class FhkReference:
    """Second answer key: fhk-tuned.exe, fixed depth, 1 thread, new game (cleared hash) per position."""

    def __init__(self, path: str, depth: int, nodes: int = 300000):
        path = str(Path(path).resolve())
        self.eng = chess.engine.SimpleEngine.popen_uci(path, cwd=str(Path(path).parent))
        opts = {}
        if "Threads" in self.eng.options:
            opts["Threads"] = 1
        if "Hash" in self.eng.options:
            hmax = self.eng.options["Hash"].max or 64
            opts["Hash"] = min(64, hmax)
        self.eng.configure(opts)
        self.multipv = 5 if "MultiPV" in self.eng.options else 1
        self.depth = depth
        self.nodes = nodes
        self.name = self.eng.id.get("name", "fhk")
        print(f"FHK ref: {self.name} depth={depth} multipv={self.multipv} options={sorted(self.eng.options)}", flush=True)

    def _one(self, board: chess.Board, root_moves=None):
        t0 = time.time()
        info = self.eng.analyse(board, chess.engine.Limit(depth=self.depth, time=3.0), root_moves=root_moves, game=object())
        self.last_ms = int((time.time() - t0) * 1000)
        if isinstance(info, list):
            info = info[0]
        if not info.get("pv"):
            return None
        return {"uci": info["pv"][0].uci(), "cp": info["score"].pov(board.turn).score(mate_score=30000)}

    def label(self, board: chess.Board) -> dict:
        """FHK ignores searchmoves/MultiPV, so its root ranking is built move by move:
        score(move) = -FHK(child position, depth-1). Top 5 by score; same minimax value as a root search."""
        scored, t_all = [], 0
        for m in board.legal_moves:
            board.push(m)
            if board.is_checkmate():
                sc = 30000
            elif board.is_game_over():
                sc = 0
            else:
                t0 = time.time()
                info = self.eng.analyse(board, chess.engine.Limit(depth=max(1, self.depth - 1), time=3.0), game=object())
                t_all += int((time.time() - t0) * 1000)
                sc = -info["score"].pov(board.turn).score(mate_score=30000)
            board.pop()
            scored.append({"uci": m.uci(), "cp": sc})
        scored.sort(key=lambda x: -x["cp"])
        self.last_ms = t_all
        return {"best": scored[0]["uci"] if scored else None, "lines": scored[:5], "method": "child-search"}

    def close(self):
        self.eng.quit()


def cmd_label_fhk(a):
    ref = FhkReference(a.engine, a.depth)
    files = sorted({f for pat in a.files for f in glob.glob(pat, recursive=True) if not f.endswith("_games.jsonl")})
    done = 0
    for f in files:
        rows = [json.loads(l) for l in open(f, encoding="utf-8")]
        changed = False
        for r in rows:
            if r.get("ref_fhk", {}) and r["ref_fhk"].get("method") == "child-search" and r.get("ref_fhk_depth") == a.depth:
                continue
            r["ref_fhk"] = ref.label(chess.Board(r["fen"]))
            r["ref_fhk_depth"] = a.depth
            changed = True
            done += 1
        if changed:
            with open(f, "w", encoding="utf-8") as fo:
                for r in rows:
                    fo.write(json.dumps(r, separators=(",", ":")) + "\n")
        print(f"{f}: {len(rows)} positions", flush=True)
    ref.close()
    print(f"labelled {done} positions with {ref.name}")


def summarize(res: dict, n: int = 8) -> list:
    out = []
    for c in res.get("candidates", [])[:n]:
        out.append({"uci": c["uci"], "san": c["san"], "cp": c["fhk_eval_cp"], "score": c["combined_score"],
                    "reasons": c["reasons"]})
    return out


def cmd_play(a):
    ref = Reference(a.sf, a.ref_nodes)
    fref = FhkReference(a.fhk, a.fhk_depth, a.fhk_nodes) if a.fhk else None
    opp = Opponent(a.sf, a.opp_elo, a.opp_ms)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    tot = Counter()
    with open(a.out, "a", encoding="utf-8") as fo:
        t_start = time.time()
        cand_cycle = [int(x) for x in a.cands_cycle.split(",")] if a.cands_cycle else None
        for g in range(a.games):
            if a.hours and (time.time() - t_start) > a.hours * 3600:
                break
            gi = a.start + g
            if cand_cycle:
                a.cands = cand_cycle[gi % len(cand_cycle)]
            opening = ALL20[gi % 20]
            human_white = not (a.swap and gi % 2 == 1)
            b = chess.Board()
            b.push_san(opening)
            gid = f"{a.tag}d{a.depth.replace('/', '')}_c{a.cands}_g{gi}"
            hm = m1 = t3 = 0
            for ply in range(a.max_plies):
                if b.is_game_over(claim_draw=True):
                    break
                if (b.turn == chess.WHITE) == human_white:
                    t0 = time.time()
                    res = human_brain.run_human_system(b.copy(stack=False), depth_profile=a.depth, candidate_limit=a.cands)
                    ms = int((time.time() - t0) * 1000)
                    lab = ref.label(b)
                    top = [c["uci"] for c in res["candidates"][:3]]
                    rec = {"game": gid, "opening": opening, "ply": len(b.move_stack), "fen": b.fen(),
                           "depth": a.depth, "cands": a.cands, "phase": res.get("phase"),
                           "ref": lab, "ref_engine": ref.name, "ref_nodes": a.ref_nodes,
                           "ref_fhk": fref.label(b) if fref else None, "ref_fhk_depth": a.fhk_depth if fref else None,
                           "fhk_ms": fref.last_ms if fref else None,
                           "pick": top[0] if top else None, "top3": top, "human": summarize(res), "ms": ms}
                    fo.write(json.dumps(rec) + "\n")
                    fo.flush()
                    hm += 1
                    m1 += int(bool(top) and top[0] == lab["best"])
                    t3 += int(lab["best"] in top)
                    b.push(chess.Move.from_uci(res["best"]["uci"]))
                else:
                    b.push(opp.move(b))
            out = b.outcome(claim_draw=True)
            result = out.result() if out else "*"
            hres = "draw" if result == "1/2-1/2" else ("*" if result == "*" else
                   ("win" if (result == "1-0") == human_white else "loss"))
            tot[hres] += 1
            tot["hm"] += hm; tot["m1"] += m1; tot["t3"] += t3
            print(f"{gid} 1.{opening} human={'W' if human_white else 'B'} {result} ({hres}) "
                  f"moves={hm} #1={m1}/{hm} top3={t3}/{hm}", flush=True)
            with open(a.out.replace(".jsonl", "_games.jsonl"), "a", encoding="utf-8") as fg:
                fg.write(json.dumps({"game": gid, "opening": opening, "human_white": human_white, "result": result,
                                     "human_result": hres, "moves": [m.uci() for m in b.move_stack],
                                     "hm": hm, "m1": m1, "t3": t3}) + "\n")
    ref.close(); opp.close()
    if fref:
        fref.close()
    if tot["hm"]:
        print(f"TOTAL W/D/L={tot['win']}/{tot['draw']}/{tot['loss']} #1={100*tot['m1']/tot['hm']:.1f}% "
              f"top3={100*tot['t3']/tot['hm']:.1f}%")


def fair_set(lines: list) -> set:
    """Moves Stockfish rates as equally good as its #1 (several moves often win equally).
    tol = 10cp near equality, 25cp when |eval| >= 200, 50cp when >= 500; any move that keeps a forced mate."""
    if not lines:
        return set()
    b = lines[0]["cp"]
    if abs(b) >= 29000:
        return {ln["uci"] for ln in lines if ln["cp"] >= 29000} if b > 0 else {lines[0]["uci"]}
    tol = 10 if abs(b) < 200 else (25 if abs(b) < 500 else 50)
    return {ln["uci"] for ln in lines if b - ln["cp"] <= tol}


def classify_miss(res: dict, best: str) -> str:
    cands = [c["uci"] for c in res["candidates"]]
    if best not in cands:
        return "pruned_by_funnel"
    pre = res.get("pre_rerank", cands)
    if best in pre[:3]:
        return "pushed_out_by_rerank"  # red-flags / top-1 picker moved it from Top 3
    return f"search_rank_{min(pre.index(best) + 1, 9)}{'+' if pre.index(best) >= 8 else ''}"


def cmd_recheck(a):
    files = sorted({f for pat in a.files for f in glob.glob(pat)})
    pos, seen = [], set()
    for f in files:
        if f.endswith("_games.jsonl"):
            continue
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if r["fen"] in seen or not r["ref"]["best"]:
                continue
            seen.add(r["fen"])
            pos.append(r)
    if a.limit:
        pos = pos[a.offset:a.offset + a.limit]
    depths = a.depths.split(",")
    cands = [int(x) for x in a.cands.split(",")]
    report = {"positions": len(pos), "cells": {}}
    print(f"{len(pos)} positions from {len(files)} files")
    for d in depths:
        for c in cands:
            n = m1 = t3 = t3cp = t3fair = 0
            nf = f1 = f3 = f3fair = 0
            miss_kind, miss_reason, misses = Counter(), Counter(), []
            for r in pos:
                b = chess.Board(r["fen"])
                res = human_brain.run_human_system(b, depth_profile=d, candidate_limit=c)
                top = [x["uci"] for x in res["candidates"][:3]]
                best = r["ref"]["best"]
                bcp = r["ref"]["lines"][0]["cp"]
                good = {ln["uci"] for ln in r["ref"]["lines"] if bcp - ln["cp"] <= a.tol}
                fair = fair_set(r["ref"]["lines"])
                n += 1
                m1 += int(top[:1] == [best])
                hit = best in top
                t3 += int(hit)
                t3cp += int(bool(good & set(top)))
                t3fair += int(bool(fair & set(top)))
                rf = r.get("ref_fhk")
                fhit_fair = None
                if rf and rf.get("best"):
                    nf += 1
                    f1 += int(top[:1] == [rf["best"]])
                    f3 += int(rf["best"] in top)
                    fhit_fair = bool(fair_set(rf["lines"]) & set(top))
                    f3fair += int(fhit_fair)
                if not (fair & set(top)) and not fhit_fair:
                    k = classify_miss(res, best)
                    miss_kind[k] += 1
                    for x in res["candidates"][:3]:
                        for rs in x["reasons"]:
                            miss_reason[rs.split(" (")[0]] += 1
                    misses.append({"fen": r["fen"], "ref": best, "ref_lines": r["ref"]["lines"], "top3": top,
                                   "kind": k, "phase": res.get("phase"),
                                   "top3_detail": summarize(res, 3)})
            key = f"d{d}_c{c}"
            cell = {"n": n, "top1": round(100 * m1 / max(1, n), 1), "top3": round(100 * t3 / max(1, n), 1),
                    f"top3_tol{a.tol}cp": round(100 * t3cp / max(1, n), 1),
                    "top3_fair": round(100 * t3fair / max(1, n), 1),
                    "fhk_n": nf, "fhk_top1": round(100 * f1 / max(1, nf), 1), "fhk_top3": round(100 * f3 / max(1, nf), 1),
                    "fhk_top3_fair": round(100 * f3fair / max(1, nf), 1),
                    "miss_kinds": dict(miss_kind.most_common()),
                    "reasons_on_wrong_picks": dict(miss_reason.most_common(15)), "misses": misses}
            report["cells"][key] = cell
            print(f"{key:10s} n={n} top1={cell['top1']}% top3={cell['top3']}% top3(<= {a.tol}cp)={cell[f'top3_tol{a.tol}cp']}% "
                  f"fair={cell['top3_fair']}% | FHK n={nf} top3={cell['fhk_top3']}% fair={cell['fhk_top3_fair']}% | misses={dict(miss_kind.most_common(4))}", flush=True)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(json.dumps(report, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("play")
    p.add_argument("--depth", default="4", choices=["3", "4", "6", "7/9"])
    p.add_argument("--cands", type=int, default=0)
    p.add_argument("--games", type=int, default=20)
    p.add_argument("--start", type=int, default=0, help="opening index offset (shards)")
    p.add_argument("--swap", action="store_true", help="human plays Black in odd games")
    p.add_argument("--opp-elo", default="2500")
    p.add_argument("--opp-ms", type=int, default=120)
    p.add_argument("--ref-nodes", type=int, default=250000)
    p.add_argument("--max-plies", type=int, default=180)
    p.add_argument("--fhk", default="", help="fhk-tuned.exe path: also label every position with FHK")
    p.add_argument("--fhk-depth", type=int, default=8)
    p.add_argument("--fhk-nodes", type=int, default=300000)
    p.add_argument("--tag", default="", help="prefix for game ids (e.g. run id)")
    p.add_argument("--hours", type=float, default=0, help="stop starting new games after this many hours")
    p.add_argument("--cands-cycle", default="", help="e.g. 0,5,8,12,15 : rotate candidate setting per game")
    p.add_argument("--sf", default=default_sf())
    p.add_argument("--out", required=True)
    r = sp.add_parser("recheck")
    r.add_argument("files", nargs="+")
    r.add_argument("--depths", default="3,4,6,7/9")
    r.add_argument("--cands", default="0,5,8,12,15")
    r.add_argument("--tol", type=int, default=10, help="cp tolerance for the lenient top-3 count")
    r.add_argument("--limit", type=int, default=0)
    r.add_argument("--offset", type=int, default=0)
    r.add_argument("--report")
    lf = sp.add_parser("label-fhk")
    lf.add_argument("files", nargs="+")
    lf.add_argument("--engine", default=str(APP_DIR / "engines" / "fhk-tuned.exe"))
    lf.add_argument("--depth", type=int, default=10)
    a = ap.parse_args()
    try:
        {"play": cmd_play, "recheck": cmd_recheck, "label-fhk": cmd_label_fhk}[a.cmd](a)
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush(); sys.stderr.flush()
        os._exit(1)  # never hang on engine threads after an error
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
