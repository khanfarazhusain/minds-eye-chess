# Complete Analyzer — Self-Contained Package

This folder is **100% self-contained** — all paths are relative to this directory (`APP_DIR`), with **0% Maia dependency** in `human_brain.py`.

## How to Run
- Double-click **`Analyze Position.bat`** (or run `analyze.ps1`).
- It launches `server.py` on `http://127.0.0.1:8765` and opens the UI in your browser.
- Python dependency: `python-chess` (`pip install python-chess`).

## Architecture for AI / Developers
1. **`human_brain.py`** — Complete Human Rule Engine (`run_human_system`):
   - **0% Maia** (`mprob = 0.0`).
   - `detect_threats(board)` & `see_fhk(board, mv)`: Immediate threats & Static Exchange Evaluation.
   - `Stage 1 / scored_pool`: Priority bucketing (Defense/LPDO, Checks, Winning Captures, Forks/Threats, Open-file Rooks, Development, Center Anchor, Prophylaxis).
   - `Stage 3A -> Stage 3B -> Stage 3C`: Depth-profiled search using `human_nn.dll`:
     - `Depth 3 (Turbo)`: `3 -> 5 (endgame 7) -> 7`
     - `Depth 4 (Fast)`: `4 -> 6 (endgame 7) -> 8`
     - `Depth 6 (Balanced)`: `4 -> 6 (endgame 8) -> 8`
     - `Depth 7/9 (Strong)`: `3 (endgame 4) -> 7 (endgame 9) -> 9`
   - `filter_top5_red_flags`: Hope-chess, King exposure, Hanging pieces (non-pawn), Castling `+5.5`, Central captures `+2.5`, Open-file Rooks `+2.2`, Early wing pawn / Knight on rim / Queen early / Queen blocks diagonal penalties.
   - `choose_top1_from_top3`: Falsification-First, Pin Trap (`-160`), Prophylaxis, Pawn-Control Override, Bishop Pin, Clinical Conversion.
2. **`human_nn.c` / `human_nn.dll`** — AVX2 incremental NNUE + Iterative Deepening + Alpha-Beta + Killers/History + LMR + In-check Qsearch (loads `engines/fhk-net.bin`).
3. **`server.py` & `index.html`** — Web server, Match Arena (`Human Rules` vs `FHK Engine` / `Stockfish 19`), live matchrate tracking, and PGN/JSON match history (`matches/`).
4. **`engines/`** — `fhk-tuned.exe`, `fhk-net.bin`, `stockfish.exe`.
5. **`TRAINING_DEPTH_*.md`** — Beginner-friendly step-by-step human training manuals for all 4 variants.

## Latest Additions
- **Optional Static Candidate Filter (`candidate_limit`)**: Exposed in `human_brain.run_human_system(..., candidate_limit=0)`, `server.py`, and `index.html` (`#matchCandLimit`: `0=All`, `5`, `8`, `12`, `15`).
- **`_find_enemy_incursions(board)`**: Scans enemy 1-move open-area incursions threatening our pieces and boosts blocking/defending moves.
- **Pawn-Attacked Piece Escape (`+65`)**: Non-pawn pieces attacked by an enemy pawn (even if defended) get `+65` priority to move to a safe square.
- **`UndevelopedMinor` (`+2.5cp`) & `Depth 3 Stage 3C`**: Tuned `Depth 3` `Stage 3C` to `tie_cap=6, tie_band=12, budget_s=1.0` (`7-Ply`) and boosted `RoadTo3000:UndevelopedMinor` to `+2.5cp`.
- **2-Step Candidate Funnel (`pre_cap=30 -> d=4`)**: `candidate_limit > 0` now screens Top 30 static moves at `d=4` before selecting Top `N` (`95.0%` Top-5 / `91.7%` Top-3 on 60-ply `1. d4`).
- **Endgame `Stage 3C` Tie-Break**: Enabled `Stage 3C` in `endgame` (`8/9/10-Ply`) to stabilize endgame Top 1–3 selection.
- **Verified Funnel Recall (`pre30 -> d4`, 60-ply `1. d4`)**: `Top 5 = 95.0%` (`98.3%` in pool), `Top 8 = 98.3%`, `Top 12 = 100.0%`, `Top 15 = 100.0%` (synced with `index.html` `#matchCandLimit` dropdown).
- **Maneuver Rules (`+3.4%` Top-3 / `+3.3%` Top-5 on 60-ply `1. d4`)**: Added `_is_outpost` + `Maneuver:KnightOutpost`, `Maneuver:KnightReroute`, `Maneuver:RookDouble`, and `Maneuver:BishopActivate` in `filter_top5_red_flags`.
- **Zero-Optimistic-Bias Parity**: All variants (`3`, `4`, `6`, `7/9`) and the `pre_cap=24 -> d=5` candidate screen now use odd child search depths (`3, 5, 7, 9, 11` = even total plies from root, ending on opponent's reply).
- **Tactical Swing Extension & Slight-Advantage Repetition Avoidance**: In `Stage 3C`, any candidate in Top 8 with `|sc_3b - sc_3a| >= 25cp` is deepened to `tie_d` across all profiles; `rep_pen = 20.0` added for `15 <= sc < 30` on 2-fold repetition.
- **Candidate Funnel `pre_cap=24` Bug Fix**: Upgraded `candidate_limit > 0` to scan `pre_cap = 45` moves at `3-Ply` (~60ms) -> `Top 16` at `5-Ply`, fixing all quiet winning pawn pushes (`f5`, `g4`, `c3`) and Rook lifts (`Rh3`, `Rf6`, `Rh7`, `Ra2`) that were previously pruned (`8/8` fixed at `clim=8`).
- **Contradicting-Rule Fix (`RoadTo3000:Develop`)**: Restricted back-rank minor-piece `Develop` tie-break to `+0.4cp` ONLY on `0–1cp` ties (`best_eval - sc <= 1`) in `choose_top1_from_top3`, stopping `Nf3`/`Qe2` from overriding stronger central/developing moves (`d4`, `e4`, `Be3` -> `#1`!).
