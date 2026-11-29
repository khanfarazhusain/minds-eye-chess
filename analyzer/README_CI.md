# Analyzer CI (GitHub Actions)

- `batch_cli.py play` plays games (human rules vs Stockfish) from all 20 legal first moves and saves every human-move position with a fixed answer key (Stockfish, fixed nodes, 1 thread, MultiPV 5).
- `batch_cli.py recheck` re-runs the current rules on all saved positions for every depth (3, 4, 6, 7/9) x candidate setting (All, 5, 8, 12, 15).
- `HB_DETERMINISTIC=1` makes Stage 3C ignore the wall clock, so the same position always gives the same Top 3.
- Every push to `analyzer-ci` runs the recheck in 20 parallel jobs. Add `[play]` to the commit message to also play 80 new games first.
- Results: job summary + `analyzer/results/latest.md` + per-cell miss lists in `analyzer/results/misses/`.
- Top-3 strict = Stockfish's #1 is in our Top 3. Top-3 fair = one of Stockfish's equally good moves is in our Top 3 (10cp near equal, 25cp at +2, 50cp at +5, any move keeping a forced mate).
