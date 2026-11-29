import ctypes
import json
import os
import sys
import struct
import time
from pathlib import Path

import chess

APP_DIR = Path(__file__).resolve().parent
_DLL_PATH = APP_DIR / ("human_nn.dll" if sys.platform.startswith("win") else "human_nn.so")
# HB_DETERMINISTIC=1 -> Stage 3C ignores the wall clock (same position = same Top-3 on every run/machine)
DETERMINISTIC = os.environ.get("HB_DETERMINISTIC", "0") == "1"
_NN_DLL = None
if _DLL_PATH.exists():
    _NN_DLL = ctypes.CDLL(str(_DLL_PATH))
    _NN_DLL.init_net.argtypes = [ctypes.c_char_p]
    _NN_DLL.init_net.restype = ctypes.c_int
    _NN_DLL.eval_fen.argtypes = [ctypes.c_char_p]
    _NN_DLL.eval_fen.restype = ctypes.c_int
    _NN_DLL.search_fen.argtypes = [ctypes.c_char_p, ctypes.c_int]
    _NN_DLL.search_fen.restype = ctypes.c_int
    _NN_DLL.search_root_multi.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    _NN_DLL.search_root_multi.restype = ctypes.c_int
    _NN_DLL.clear_tt.argtypes = []
    _NN_DLL.clear_tt.restype = None
    if not _NN_DLL.init_net(str(APP_DIR / "engines" / "fhk-net.bin").encode("utf-8")):
        _NN_DLL = None
PST = json.loads((APP_DIR / "pst_data.json").read_text(encoding="utf-8"))
PST_MG = PST["mg"]
PST_EG = PST["eg"]

NET_PATH = APP_DIR / "engines" / "fhk-net.bin"
_NET_DATA = NET_PATH.read_bytes()
NNH = struct.unpack("<i", _NET_DATA[:4])[0]
_FLOATS = struct.unpack(f"<{768 * NNH + NNH + 2 * NNH + 1}f", _NET_DATA[4:])


def _qz(v: float, sc: float) -> int:
    x = v * sc
    if x > 32767:
        x = 32767
    elif x < -32767:
        x = -32767
    return -int(-x + 0.5) if x < 0 else int(x + 0.5)


_o = 0
NW1 = []
for _i in range(768):
    NW1.append([_qz(_FLOATS[_o + _j], 255) for _j in range(NNH)])
    _o += NNH
NB1 = [_qz(_FLOATS[_o + _j], 255) for _j in range(NNH)]
_o += NNH
NW2_0 = [_qz(_FLOATS[_o + _j], 1024) for _j in range(NNH)]
_o += NNH
NW2_1 = [_qz(_FLOATS[_o + _j], 1024) for _j in range(NNH)]
_o += NNH
_b2 = _FLOATS[_o] * 255 * 1024
NB2 = int(_b2 - 0.5) if _b2 < 0 else int(_b2 + 0.5)

SEEVAL = {
    None: 0,
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 950,
    chess.KING: 20000,
}
PIECE_NAMES = {
    chess.PAWN: "Pawn",
    chess.KNIGHT: "Knight",
    chess.BISHOP: "Bishop",
    chess.ROOK: "Rook",
    chess.QUEEN: "Queen",
    chess.KING: "King",
}
CENTER_SQUARES = [chess.E4, chess.D4, chess.E5, chess.D5]

_NN_CACHE: dict[int, int] = {}
_TT: dict[tuple[int, int], tuple[int, int, int, list[str]]] = {}


def sq_to_120(sq: int) -> int:
    f = chess.square_file(sq)
    r = 7 - chess.square_rank(sq)
    return 21 + f + 10 * r


def piece_to_fhk(piece: chess.Piece) -> int:
    return piece.piece_type | (0 if piece.color == chess.WHITE else 8)


def nn_eval_fhk(board: chess.Board) -> int:
    """Exact FHK-Net (fhk-net.bin) NNUE evaluation from side-to-move POV (uses C DLL if available)."""
    if board.is_checkmate():
        return -30000
    if board.is_stalemate() or board.is_insufficient_material() or board.is_repetition(2):
        return 0
    if _NN_DLL is not None:
        return int(_NN_DLL.eval_fen(board.fen().encode("utf-8")))
    key = hash(board._transposition_key())
    cached = _NN_CACHE.get(key)
    if cached is not None:
        return cached

    a = list(NB1)
    b = list(NB1)
    for sq, p in board.piece_map().items():
        col = 0 if p.color == chess.WHITE else 1
        pt = p.piece_type - 1
        f = (col * 6 + pt) * 64 + sq
        g = ((1 - col) * 6 + pt) * 64 + (sq ^ 56)
        w1f = NW1[f]
        w1g = NW1[g]
        for j in range(NNH):
            a[j] += w1f[j]
            b[j] += w1g[j]

    u, t = (a, b) if board.turn == chess.WHITE else (b, a)
    s = 0
    for j in range(NNH):
        x = u[j]
        if x < 0:
            x = 0
        elif x > 255:
            x = 255
        y = t[j]
        if y < 0:
            y = 0
        elif y > 255:
            y = 255
        s += x * NW2_0[j] + y * NW2_1[j]

    val = (s + NB2) * 400 // (255 * 1024)
    if len(_NN_CACHE) > 40000:
        _NN_CACHE.clear()
    _NN_CACHE[key] = val
    return val


def see_fhk(board: chess.Board, move: chess.Move) -> int:
    """Static Exchange Evaluation (SEE) matching FHK's SEEVAL."""
    if board.is_castling(move):
        return 0
    to_sq = move.to_square
    moving_piece = board.piece_at(move.from_square)
    if moving_piece is None:
        return 0
    cap_type = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(to_sq)
    gain = [SEEVAL[cap_type]]
    if move.promotion:
        gain[0] += SEEVAL[move.promotion] - 100
        att_val = SEEVAL[move.promotion]
    else:
        att_val = SEEVAL[moving_piece.piece_type]

    b = board.copy(stack=False)
    b.push(move)
    sd = b.turn
    d = 0
    while d < 12:
        attackers = b.attackers(sd, to_sq)
        if not attackers:
            break
        best_sq = None
        best_val = 999999
        for sq in attackers:
            pt = b.piece_type_at(sq)
            if SEEVAL[pt] < best_val:
                best_val = SEEVAL[pt]
                best_sq = sq
        if best_sq is None:
            break
        d += 1
        gain.append(att_val - gain[d - 1])
        if max(-gain[d - 1], gain[d]) < 0:
            break
        att_val = best_val
        b.remove_piece_at(best_sq)
        sd = not sd

    while d > 0:
        gain[d - 1] = -max(-gain[d - 1], gain[d])
        d -= 1
    return gain[0]


def qsearch_fhk(board: chess.Board, alpha: int, beta: int, ply: int = 0) -> int:
    """Quiescence search using FHK-Net + SEE."""
    stand = nn_eval_fhk(board)
    if ply >= 3 or stand >= beta:
        return stand
    if stand > alpha:
        alpha = stand

    caps = [mv for mv in board.legal_moves if board.is_capture(mv) or mv.promotion]
    caps.sort(key=lambda m: see_fhk(board, m), reverse=True)
    for mv in caps[:3]:
        if see_fhk(board, mv) < 0:
            continue
        board.push(mv)
        score = -qsearch_fhk(board, -beta, -alpha, ply + 1)
        board.pop()
        if score >= beta:
            return score
        if score > alpha:
            alpha = score
    return alpha


def human_alphabeta(board: chess.Board, depth: int, alpha: int, beta: int) -> tuple[int, list[str]]:
    """Human-style alpha-beta with TT + Priority 1-4 move ordering + adaptive beam."""
    if board.is_checkmate():
        return -30000, []
    if board.is_stalemate() or board.is_insufficient_material() or board.is_repetition(2):
        return 0, []
    if depth <= 0:
        return qsearch_fhk(board, alpha, beta), []

    orig_alpha = alpha
    tkey = (hash(board._transposition_key()), depth)
    tt_entry = _TT.get(tkey)
    tt_move = None
    if tt_entry is not None:
        _, tt_flag, tt_sc, tt_pv = tt_entry
        tt_move = tt_pv[0] if tt_pv else None
        if tt_flag == 0:
            return tt_sc, tt_pv
        elif tt_flag == 1 and tt_sc >= beta:
            return tt_sc, tt_pv
        elif tt_flag == 2 and tt_sc <= alpha:
            return tt_sc, tt_pv

    moves = list(board.legal_moves)
    them = not board.turn

    def order_key(mv: chess.Move):
        if tt_move and mv.uci() == tt_move:
            return 100000.0
        sc = 0.0
        if board.gives_check(mv):
            sc += 800
        if board.is_capture(mv) or mv.promotion:
            s = see_fhk(board, mv)
            sc += (1000 + s) if s >= 0 else (-200 + s)
        p = board.piece_at(mv.from_square)
        # Pawn-Control Override (Manual Part I Rule 3)
        if p.piece_type != chess.PAWN and (board.attackers(them, mv.to_square) & board.pieces(chess.PAWN, them)):
            if not board.is_capture(mv):
                sc -= 120
        fp = piece_to_fhk(p)
        sc += (PST_MG[fp][sq_to_120(mv.to_square)] - PST_MG[fp][sq_to_120(mv.from_square)]) * 0.5
        if mv.to_square in CENTER_SQUARES:
            sc += 15
        return sc

    moves.sort(key=order_key, reverse=True)
    beam = 16 if depth >= 3 else (14 if depth == 2 else 10)
    kept = []
    for idx, mv in enumerate(moves):
        if idx < beam or board.gives_check(mv) or ((board.is_capture(mv) or mv.promotion) and see_fhk(board, mv) >= 0):
            kept.append(mv)

    best_sc = -32000
    best_pv = []
    for idx, mv in enumerate(kept):
        board.push(mv)
        if idx == 0:
            sc, pv = human_alphabeta(board, depth - 1, -beta, -alpha)
            sc = -sc
        else:
            sc, pv = human_alphabeta(board, depth - 1, -alpha - 1, -alpha)
            sc = -sc
            if alpha < sc < beta:
                sc, pv = human_alphabeta(board, depth - 1, -beta, -alpha)
                sc = -sc
        board.pop()
        if sc > best_sc:
            best_sc = sc
            best_pv = [mv.uci()] + pv
        if sc > alpha:
            alpha = sc
        if alpha >= beta:
            break

    flag = 1 if best_sc >= beta else (0 if best_sc > orig_alpha else 2)
    if len(_TT) > 60000:
        _TT.clear()
    _TT[tkey] = (depth, flag, best_sc, best_pv)
    return best_sc, best_pv


def scan_human_threats(board: chess.Board) -> dict:
    """Manual Part I & II: 3-Layer Attack Scan + Type 1/2 Loose & Overloaded Pieces."""
    us = board.turn
    them = not us
    hanging = []
    for sq, p in board.piece_map().items():
        if p.color == us and p.piece_type != chess.KING:
            att = len(board.attackers(them, sq))
            defn = len(board.attackers(us, sq))
            if (att > 0 and defn == 0) or (att > defn):
                hanging.append((SEEVAL[p.piece_type], f"{PIECE_NAMES[p.piece_type]} on {chess.square_name(sq)}"))
    if board.is_check():
        return {"in_check": True, "hanging": [h[1] for h in hanging], "summary": "You are in check — resolve check first."}

    null_b = board.copy(stack=False)
    null_b.turn = them
    null_b.ep_square = None
    best_threat = None
    best_gain = 0
    if null_b.is_valid():
        for mv in null_b.legal_moves:
            if null_b.is_capture(mv) or null_b.gives_check(mv):
                g = see_fhk(null_b, mv) + (40 if null_b.gives_check(mv) else 0)
                if g > best_gain:
                    best_gain = g
                    best_threat = (mv, null_b.san(mv))

    if best_threat and best_gain >= 80:
        mv, san = best_threat
        return {
            "in_check": False, "uci": mv.uci(),
            "from": chess.square_name(mv.from_square), "to": chess.square_name(mv.to_square),
            "hanging": [h[1] for h in hanging],
            "summary": f"Opponent threatens {san} (tactical gain ~{best_gain} cp).",
        }
    if hanging:
        hanging.sort(reverse=True)
        return {
            "in_check": False, "uci": None, "hanging": [h[1] for h in hanging],
            "summary": f"Loose piece alert (LPDO): {', '.join(h[1] for h in hanging[:2])}.",
        }
    return {"in_check": False, "uci": None, "hanging": [], "summary": "No immediate tactical threat; apply Priorities 4-6."}


def creates_bishop_pin(board_after: chess.Board, to_sq: int, us: bool) -> bool:
    """Manual Part V Rule-Ignore #1: check if a Bishop on to_sq pins or threatens Bxf6/Bxc6 along Queen/King diagonal."""
    them = not us
    p = board_after.piece_at(to_sq)
    if not p or p.piece_type != chess.BISHOP:
        return False
    q_sq = next(iter(board_after.pieces(chess.QUEEN, them)), None)
    k_sq = board_after.king(them)
    for target_sq in (q_sq, k_sq):
        if target_sq is None:
            continue
        df = abs(chess.square_file(to_sq) - chess.square_file(target_sq))
        dr = abs(chess.square_rank(to_sq) - chess.square_rank(target_sq))
        if df == dr and df >= 2:
            ray = chess.between(to_sq, target_sq)
            blockers = ray & board_after.occupied
            cnt = chess.popcount(blockers)
            if cnt in (1, 2):
                # Check if at least one blocker on the ray is an enemy Knight (e.g. f6/c6 with e7/d7 behind)
                for bsq in chess.SquareSet(blockers):
                    bp = board_after.piece_at(bsq)
                    if bp and bp.color == them and bp.piece_type == chess.KNIGHT:
                        return True
    return False


def _is_outpost(board: chess.Board, sq: int, us: bool) -> bool:
    """Return True if sq is a pawn-supported, enemy-pawn-free outpost on ranks 4-6 (3-5 for Black)."""
    them = not us
    r = chess.square_rank(sq)
    f = chess.square_file(sq)
    if us == chess.WHITE and r not in (3, 4, 5):
        return False
    if us == chess.BLACK and r not in (2, 3, 4):
        return False
    pr = r - 1 if us == chess.WHITE else r + 1
    if not any(0 <= pf < 8 and board.piece_at(chess.square(pf, pr)) == chess.Piece(chess.PAWN, us) for pf in (f - 1, f + 1)):
        return False
    for psq in board.pieces(chess.PAWN, them):
        pf = chess.square_file(psq)
        pr_o = chess.square_rank(psq)
        if abs(pf - f) == 1 and ((them == chess.BLACK and pr_o > r) or (them == chess.WHITE and pr_o < r)):
            return False
    return True


def _safe_mobility(board: chess.Board, color: bool) -> int:
    """Count safe squares controlled by Knights, Bishops, Rooks, Queens (excluding own pieces & enemy pawn attacks)."""
    them = not color
    enemy_pawn_att = chess.SquareSet()
    for psq in board.pieces(chess.PAWN, them):
        enemy_pawn_att |= board.attacks(psq)
    own_occ = board.occupied_co[color]
    total = 0
    for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        for sq in board.pieces(pt, color):
            att = board.attacks(sq) & ~own_occ & ~enemy_pawn_att
            if pt == chess.ROOK and board.fullmove_number <= 10 and chess.square_file(sq) in (0, 7):
                att &= ~chess.BB_FILES[chess.square_file(sq)]
            total += len(att)
    return total


def filter_top5_red_flags(board: chess.Board, top5: list[dict], threats: dict, is_endgame: bool) -> list[dict]:
    """
    Eliminate sub-optimal #4/#5 moves among closely-tied Top 5 candidates using 4 Red Flags:
    1. Hope Chess (landing on pawn-attacked square without gain)
    2. Premature Tension Release (equal SEE==0 trade when no threat forces it)
    3. Passive/Defensive Retreat (unattacked backward piece retreat or idle corner king step)
    4. Permanent Pawn/King-Shield Weakness (pushing castled king shield without direct attack)
    Only nudges candidates within 12cp of #1 so strong evals are never overridden.
    """
    if len(top5) < 4:
        return top5
    us = board.turn
    them = not us
    ksq = board.king(us)
    k_file = chess.square_file(ksq) if ksq is not None else 4
    top_cp = top5[0]["fhk_eval_cp"]
    base_us_mob = _safe_mobility(board, us)
    base_them_mob = _safe_mobility(board, them)
    adjusted = []
    for item in top5:
        mv = chess.Move.from_uci(item["uci"])
        p = board.piece_at(mv.from_square)
        penalty = 0.0
        flags = []
        if p is not None and item["fhk_eval_cp"] >= top_cp - 18:
            fr_rank = chess.square_rank(mv.from_square)
            to_rank = chess.square_rank(mv.to_square)
            to_file = chess.square_file(mv.to_square)
            is_cap = board.is_capture(mv)

            # 1. Hope Chess: non-pawn moves onto a square attacked by enemy pawn without winning material
            if p.piece_type != chess.PAWN and not is_cap:
                pawn_att = False
                for df in (-1, 1):
                    pf = to_file + df
                    pr = to_rank + (1 if us == chess.WHITE else -1)
                    if 0 <= pf < 8 and 0 <= pr < 8:
                        if board.piece_at(chess.square(pf, pr)) == chess.Piece(chess.PAWN, them):
                            pawn_att = True
                            break
                if pawn_att:
                    penalty += 5.0
                    flags.append("RedFlag:HopeChess")

            # 2. Premature Tension Release: equal SEE==0 non-central pawn trade in opening/middlegame without forced threat
            if is_cap and not is_endgame and not threats.get("has_threat"):
                if see_fhk(board, mv) == 0 and p.piece_type == chess.PAWN and mv.to_square not in CENTER_SQUARES:
                    penalty += 4.0
                    flags.append("RedFlag:PrematureTrade")

            # 3. Passive/Defensive: unattacked backward minor/queen retreat
            if not is_endgame and not board.is_check() and not board.is_castling(mv):
                if p.piece_type in (chess.KNIGHT, chess.BISHOP) and not is_cap:
                    went_back = (to_rank < fr_rank) if us == chess.WHITE else (to_rank > fr_rank)
                    if went_back and to_rank in (0, 7) and not board.is_attacked_by(them, mv.from_square):
                        penalty += 4.0
                        flags.append("RedFlag:PassiveRetreat")

            # 4. Permanent Weakness: unprovoked castled king-shield pawn push in middlegame
            if p.piece_type == chess.PAWN and not is_cap and not is_endgame and not board.gives_check(mv):
                in_shield = (k_file >= 5 and to_file >= 5) or (k_file <= 2 and to_file <= 2)
                if in_shield and abs(to_rank - (1 if us == chess.WHITE else 6)) == 1:
                    # Only flag if it doesn't directly attack a non-king enemy piece
                    after = board.copy(stack=False)
                    after.push(mv)
                    hits_piece = any(
                        (tp := after.piece_at(sq)) is not None and tp.color == them and tp.piece_type != chess.KING
                        for sq in after.attacks(mv.to_square)
                    )
                    if not hits_piece:
                        penalty += 3.5
                        flags.append("RedFlag:KingShieldPush")

        new_item = dict(item)
        mob_bonus = 0.0
        flex_delta = 0.0
        if item["fhk_eval_cp"] >= top_cp - 14:
            after_m = board.copy(stack=False)
            after_m.push(mv)
            mob_gain = (_safe_mobility(after_m, us) - base_us_mob) + (base_them_mob - _safe_mobility(after_m, them))
            mob_bonus = max(-1.5, min(1.5, mob_gain * 0.2))
            if mob_bonus >= 1.2:
                flags.append(f"Mobility+{mob_gain}")

            # [Checklist Step 1: Safety] Penalize moves leaving moved piece undefended & attacked, or exposing King to safe checks
            if p is not None and p.piece_type not in (chess.KING, chess.PAWN):
                after_s = board.copy(stack=False)
                after_s.push(mv)
                if after_s.is_attacked_by(them, mv.to_square) and not after_s.is_attacked_by(us, mv.to_square) and not is_cap:
                    penalty += 4.5
                    flags.append("Checklist:HangingMoved")
                if not is_endgame and not board.is_check():
                    # Count safe enemy checks allowed after this move
                    safe_opp_chks = 0
                    for omv in after_s.legal_moves:
                        if after_s.gives_check(omv):
                            if not after_s.is_attacked_by(us, omv.to_square) or after_s.is_attacked_by(them, omv.to_square):
                                safe_opp_chks += 1
                                if safe_opp_chks >= 2:
                                    break
                    if safe_opp_chks >= 2:
                        penalty += 1.2
                        flags.append("Checklist:KingExposure")

            # [Checklist Step 2: Forcing CCT] Checks, sound captures, or tempo threats on higher/undefended pieces
            if board.gives_check(mv):
                flex_delta += 2.5
                flags.append("Checklist:CheckCCT")
            elif is_cap and see_fhk(board, mv) > 0:
                flex_delta += 2.0
                flags.append("Checklist:WinCapCCT")
            elif is_cap and mv.to_square in CENTER_SQUARES and see_fhk(board, mv) >= 0:
                flex_delta += 2.5
                flags.append("Checklist:CentralCapCCT")

            # [Checklist Step 3: Worst-Placed Piece & Pawn Structure]
            if p is not None and not is_endgame:
                # Worst-placed piece: rim/corner/back-rank piece with <= 3 safe squares before move
                if p.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK):
                    cur_att = len(board.attacks(mv.from_square) & ~board.occupied_co[us])
                    if cur_att <= 3 or mv.from_square in (chess.A1, chess.H1, chess.A8, chess.H8):
                        flex_delta += 0.8
                        flags.append("Checklist:WorstPiece")
                # Pawn structure: penalize creating new doubled pawn without capture
                if p.piece_type == chess.PAWN and not is_cap:
                    same_file_pawns = sum(1 for r in range(8) if board.piece_at(chess.square(to_file, r)) == chess.Piece(chess.PAWN, us))
                    if same_file_pawns >= 1 and chess.square_file(mv.from_square) != to_file:
                        penalty += 3.0
                        flags.append("Checklist:DoubledPawn")

            # [RULE #4: Flexibility & King Safety] Prefer Rook to open/semi-open file; slight bonus for Castling in ties
            if p is not None and not is_endgame:
                if board.is_castling(mv):
                    flex_delta += 5.5
                    flags.append("Flex:Castle")
                elif p.piece_type == chess.ROOK:
                    tf = chess.square_file(mv.to_square)
                    has_own_p = any(board.piece_at(chess.square(tf, r)) == chess.Piece(chess.PAWN, us) for r in range(8))
                    if not has_own_p:
                        flex_delta += 2.2
                        flags.append("Flex:OpenRook")
                        has_other_major = any(
                            sq != mv.from_square and (pc := board.piece_at(sq)) is not None and pc.color == us and pc.piece_type in (chess.ROOK, chess.QUEEN)
                            for sq in (chess.square(tf, rr) for rr in range(8))
                        )
                        if has_other_major and item["fhk_eval_cp"] >= top_cp - 8:
                            flex_delta += 1.5
                            flags.append("Maneuver:RookDouble")
                elif p.piece_type == chess.KNIGHT and item["fhk_eval_cp"] >= top_cp - 8:
                    if _is_outpost(board, mv.to_square, us):
                        flex_delta += 1.8
                        flags.append("Maneuver:KnightOutpost")
                    else:
                        after_k = board.copy(stack=False)
                        after_k.push(mv)
                        if any(_is_outpost(after_k, asq, us) for asq in after_k.attacks(mv.to_square)):
                            flex_delta += 1.0
                            flags.append("Maneuver:KnightReroute")
                elif p.piece_type == chess.BISHOP and item["fhk_eval_cp"] >= top_cp - 8:
                    cur_b = len(board.attacks(mv.from_square) & ~board.occupied_co[us])
                    after_b = board.copy(stack=False)
                    after_b.push(mv)
                    new_b = len(after_b.attacks(mv.to_square) & ~after_b.occupied_co[us])
                    if cur_b <= 3 and new_b >= cur_b + 3:
                        flex_delta += 1.5
                        flags.append("Maneuver:BishopActivate")
                # [RoadTo3000: QueenEarly & Opening Minor Development]
                if board.fullmove_number <= 10:
                    back_r = 0 if us == chess.WHITE else 7
                    undev = sum(
                        1 for sq, pc in board.piece_map().items()
                        if pc.color == us and pc.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(sq) == back_r
                    )
                    if p.piece_type in (chess.KNIGHT, chess.BISHOP) and fr_rank == back_r and item["fhk_eval_cp"] >= top_cp - 4:
                        flex_delta += 1.2
                        flags.append("RoadTo3000:UndevelopedMinor")
                    if p.piece_type == chess.KNIGHT and mv.to_square in (chess.A3, chess.H3, chess.A6, chess.H6) and not is_cap and not board.gives_check(mv):
                        flex_delta -= 1.5
                        flags.append("RoadTo3000:KnightOnRim")
                    if p.piece_type == chess.QUEEN and not board.is_capture(mv) and not board.gives_check(mv) and undev >= 2:
                        flex_delta -= 3.0
                        flags.append("RoadTo3000:QueenEarly")
                    if p.piece_type == chess.QUEEN and not is_cap and mv.to_square in ((chess.D3, chess.E3) if us == chess.WHITE else (chess.D6, chess.E6)) and undev >= 1:
                        flex_delta -= 1.0
                        flags.append("RoadTo3000:QueenBlocksDiag")
                    elif p.piece_type == chess.BISHOP and mv.to_square in (chess.G2, chess.B2, chess.G7, chess.B7):
                        flex_delta += 2.0
                        flags.append("RoadTo3000:LongDiag")
                    elif (
                        p.piece_type == chess.PAWN
                        and mv.to_square in ((chess.A3, chess.A4, chess.H3, chess.H4) if us == chess.WHITE else (chess.A6, chess.A5, chess.H6, chess.H5))
                        and undev >= (1 if mv.to_square in (chess.A3, chess.H3, chess.A6, chess.H6) else 2)
                        and not is_cap
                        and not board.gives_check(mv)
                    ):
                        board.push(mv)
                        attacks_piece = any(
                            (pc := board.piece_at(asq)) is not None and pc.color == them and pc.piece_type != chess.PAWN
                            for asq in board.attacks(mv.to_square)
                        )
                        board.pop()
                        if not attacks_piece:
                            flex_delta -= 1.5
                            flags.append("RoadTo3000:EarlyWingPawn")

        net_delta = mob_bonus + flex_delta - penalty
        if abs(net_delta) >= 0.1:
            new_item["combined_score"] = round(item["combined_score"] + net_delta, 1)
            new_item["reasons"] = list(item.get("reasons", [])) + flags
        adjusted.append(new_item)
    adjusted.sort(key=lambda x: x["combined_score"], reverse=True)
    return adjusted


def choose_top1_from_top3(board: chess.Board, top3: list[dict], opp_threat: dict) -> list[dict]:
    """
    5-Step Human Tie-Breaker Protocol to pick #1 out of the Top 3 candidates:
    1. Falsification-First check (deepen outlier forcing checks/sacrifices).
    2. Active Prophylaxis (controls enemy jump squares g4/b4/g5/b5 & stops threats).
    3. Piece Coordination & Avoiding Bad Trades (Queen/Rook support, avoid walking into trades).
    4. Pawn Permanence & Practical Problem-Density (avoid f6/f3 holes; prefer forcing narrow replies).
    5. Evaluation-Band Mode (clinical trade-down when winning, tension when equal).
    """
    if len(top3) <= 1:
        return top3

    us = board.turn
    them = not us
    best_eval = max(c["fhk_eval_cp"] for c in top3)
    second_eval = sorted([c["fhk_eval_cp"] for c in top3], reverse=True)[1]

    for c in top3:
        mv = chess.Move.from_uci(c["uci"])
        sc = c["fhk_eval_cp"]
        tie_bonus = 0.0
        tie_notes = []

        # Step 1: Falsification-First on outlier forcing checks/captures (+50cp+ above #2)
        if sc - second_eval >= 50 and (board.gives_check(mv) or board.is_capture(mv)):
            board.push(mv)
            if _NN_DLL is not None:
                deep_sc = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), 6))
            else:
                deep_sc, _ = human_alphabeta(board, depth=4, alpha=-32000, beta=32000)
                deep_sc = -deep_sc
            board.pop()
            if deep_sc < sc - 25:
                sc = deep_sc
                c["fhk_eval_cp"] = sc
                c["fhk_eval_text"] = f"{sc / 100.0:+.2f}"
                tie_notes.append(f"Falsification-First adjusted eval to {c['fhk_eval_text']}")

        after = board.copy(stack=False)
        after.push(mv)
        p = board.piece_at(mv.from_square)

        # Manual Part III (Pin): Never trade with check into Qxf6/Qxf3 when our f3/f6 Knight is pinned to Queen/King
        if p and p.piece_type == chess.KNIGHT and board.gives_check(mv) and board.is_capture(mv):
            pin_sq = chess.F3 if us == chess.WHITE else chess.F6
            if board.piece_at(pin_sq) == chess.Piece(chess.KNIGHT, us) and board.is_attacked_by(them, pin_sq):
                tie_bonus -= 160.0
                tie_notes.append("Pin trap (-160: Nxf6+/Nxf3+ activates enemy Queen against pinned Knight)")

        # Step 2-5: Gentle human tie-breaker (max ~5cp) ONLY when evals are within 6cp of #1
        # (never overrides real depth=7/9 search differences!)
        if best_eval - sc <= 6:
            if opp_threat.get("uci") and mv.to_square == chess.parse_square(opp_threat["to"]):
                tie_bonus += 2.5
                tie_notes.append("Prophylaxis (+2.5: neutralizes threat)")
            if p and p.piece_type != chess.PAWN and (board.attackers(them, mv.from_square) & board.pieces(chess.PAWN, them)):
                if not (after.attackers(them, mv.to_square) & after.pieces(chess.PAWN, them)) and not after.is_attacked_by(them, mv.to_square):
                    tie_bonus += 4.0
                    tie_notes.append("Pawn-Control Override (+4: rescues piece attacked by pawn)")
            if p and p.piece_type == chess.BISHOP and creates_bishop_pin(after, mv.to_square, us):
                if not (after.attackers(them, mv.to_square) & after.pieces(chess.PAWN, them)):
                    tie_bonus += 3.0
                    tie_notes.append("Pin Override (+3: Bishop pin)")
            if p and p.piece_type == chess.PAWN and board.fullmove_number == 1 and us == chess.BLACK:
                if (mv.to_square == chess.E5 and board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE)) or (
                    mv.to_square == chess.D5 and board.piece_at(chess.D4) == chess.Piece(chess.PAWN, chess.WHITE)
                ):
                    tie_bonus += 4.0
                    tie_notes.append("Center-Pawn Anchor (+4: meets e4/d4)")
            if best_eval >= 150 and board.is_capture(mv):
                tie_bonus += 3.0
                tie_notes.append("Clinical conversion (+3)")

        # Step 6: Top-3 -> #1 Master Formula + Road-to-3000 (me-rules.js) on tightly tied Top-3 moves (within 6cp of #1)
        if best_eval - sc <= 6 and p is not None:
            back_r = 0 if us == chess.WHITE else 7
            to_r = chess.square_rank(mv.to_square)
            to_f = chess.square_file(mv.to_square)
            fr_r = chess.square_rank(mv.from_square)
            fr_f = chess.square_file(mv.from_square)
            if board.gives_check(mv) or after.legal_moves.count() <= 10:
                tie_bonus += 2.5
                tie_notes.append("MasterFormula:Forcing (+2.5)")
            if p.piece_type == chess.ROOK:
                on_7th = (to_r == 6 if us == chess.WHITE else to_r == 1)
                no_pawns_file = not any(
                    (pc := board.piece_at(chess.square(to_f, rr))) is not None and pc.piece_type == chess.PAWN
                    for rr in range(8)
                )
                if on_7th or no_pawns_file:
                    tie_bonus += 2.5
                    tie_notes.append("MasterFormula:RookOpenOr7th (+2.5)")
            if board.is_castling(mv):
                tie_bonus += 2.5
                tie_notes.append("MasterFormula:Castle (+2.5)")

            # Road-to-3000 (me-rules.js): fianchetto / longDiag
            if p.piece_type == chess.PAWN and board.fullmove_number <= 8:
                if (us == chess.WHITE and mv.to_square in (chess.G3, chess.B3)) or (us == chess.BLACK and mv.to_square in (chess.G6, chess.B6)):
                    bsq = chess.F1 if (us == chess.WHITE and mv.to_square == chess.G3) else (
                        chess.C1 if us == chess.WHITE else (chess.F8 if mv.to_square == chess.G6 else chess.C8)
                    )
                    if board.piece_at(bsq) == chess.Piece(chess.BISHOP, us):
                        tie_bonus += 2.0
                        tie_notes.append("RoadTo3000:Fianchetto (+2)")
            elif p.piece_type == chess.BISHOP and mv.to_square in (chess.G2, chess.B2, chess.G7, chess.B7):
                tie_bonus += 3.0
                tie_notes.append("RoadTo3000:LongDiag (+3)")

            # Road-to-3000 (me-rules.js): pawnBreak (pawn attacks enemy pawn in center) & captureTowardCenter
            if p.piece_type == chess.PAWN:
                if not board.is_capture(mv) and to_f in (2, 3, 4, 5):
                    attacks_epawn = any(
                        (ep := after.piece_at(sq)) is not None and ep == chess.Piece(chess.PAWN, them)
                        for sq in after.attacks(mv.to_square)
                    )
                    if attacks_epawn:
                        tie_bonus += 2.0
                        tie_notes.append("RoadTo3000:PawnBreak (+2)")
                elif board.is_capture(mv) and abs(to_f - 3.5) < abs(fr_f - 3.5):
                    tie_bonus += 2.0
                    tie_notes.append("RoadTo3000:CaptureTowardCenter (+2)")

            # Road-to-3000 (me-rules.js): develop minor off back rank in exact ties (never overrides >1cp eval)
            if p.piece_type in (chess.KNIGHT, chess.BISHOP) and fr_r == back_r and to_r != back_r and best_eval - sc <= 1:
                tie_bonus += 0.4
                tie_notes.append("RoadTo3000:Develop (+0.4)")

            # Road-to-3000 (me-rules.js): non-pawn piece attacks active enemy piece in center (e.g. Nc3 vs Nd5)
            if p.piece_type != chess.PAWN and any(
                sq in CENTER_SQUARES and (tp := after.piece_at(sq)) is not None and tp.color == them and tp.piece_type != chess.PAWN
                for sq in after.attacks(mv.to_square)
            ):
                tie_bonus += 2.0
                tie_notes.append("RoadTo3000:AttackCenterPiece (+2)")

            # Road-to-3000 (me-rules.js): connectRooks on back rank
            if fr_r == back_r and to_r != back_r and p.piece_type != chess.ROOK:
                rooks = [sq for sq in after.pieces(chess.ROOK, us) if chess.square_rank(sq) == back_r]
                if len(rooks) == 2:
                    f1, f2 = sorted(chess.square_file(sq) for sq in rooks)
                    if all(after.piece_at(chess.square(ff, back_r)) is None for ff in range(f1 + 1, f2)):
                        tie_bonus += 2.5
                        tie_notes.append("RoadTo3000:ConnectRooks (+2.5)")

        c["top3_score"] = round(sc + tie_bonus, 1)
        if tie_notes:
            c["reasons"] = c["reasons"] + tie_notes

    top3.sort(key=lambda x: x["top3_score"], reverse=True)
    return top3


def _find_enemy_incursions(board: chess.Board) -> tuple[set[int], set[int]]:
    """Scan open squares enemy pieces can jump/slide to and threaten our pieces, plus our targeted pieces."""
    us = board.turn
    them = not us
    b_opp = board.copy(stack=False)
    b_opp.turn = them
    b_opp.ep_square = None
    incursion_sqs: set[int] = set()
    targeted_ours: set[int] = set()
    for omv in b_opp.legal_moves:
        op = b_opp.piece_at(omv.from_square)
        if op is None or op.piece_type == chess.KING:
            continue
        if b_opp.attackers(us, omv.to_square) & b_opp.pieces(chess.PAWN, us):
            continue
        b_opp.push(omv)
        hits_big = False
        for asq in b_opp.attacks(omv.to_square):
            tp = b_opp.piece_at(asq)
            if tp and tp.color == us and tp.piece_type != chess.KING:
                if SEEVAL[tp.piece_type] > SEEVAL[op.piece_type] or not b_opp.is_attacked_by(us, asq):
                    hits_big = True
                    targeted_ours.add(asq)
        b_opp.pop()
        if hits_big:
            incursion_sqs.add(omv.to_square)
    return incursion_sqs, targeted_ours


def run_human_system(board: chess.Board, max_candidates: int = 16, maia_probs: dict[str, float] | None = None, fast_mode: bool = False, depth_profile: str = "7/9", candidate_limit: int = 0) -> dict:
    """
    Pure Human-Method System (zero calls to fhk-tuned.exe):
    1. Manual Part I & II Threat & Loose-Piece Scan.
    2. Candidate Funnel using Manual Priorities 1-6 + Maia priors + FHK PST/SEE/FHK-Net 1-ply.
    3. Iterative Deepening (depth 2 on funnel -> depth 4 on top 4) using FHK-Net + Falsification-First.
    """
    t0 = time.time()
    us = board.turn
    them = not us
    threats = scan_human_threats(board)
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return {"threats": threats, "candidates": [], "pruned": [], "best": None, "elapsed_ms": 0}

    total_non_king = sum(
        (len(board.pieces(pt, us)) + len(board.pieces(pt, them))) * SEEVAL[pt]
        for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
    )
    is_endgame = total_non_king <= 2600
    is_opening = (not is_endgame) and (board.fullmove_number <= 8 and total_non_king >= 4800)
    phase = "endgame" if is_endgame else ("opening" if is_opening else "middlegame")

    scored_pool = []
    for mv in legal_moves:
        p = board.piece_at(mv.from_square)
        fp = piece_to_fhk(p)
        pst_delta = PST_MG[fp][sq_to_120(mv.to_square)] - PST_MG[fp][sq_to_120(mv.from_square)]
        see_val = see_fhk(board, mv) if (board.is_capture(mv) or mv.promotion) else 0
        gives_chk = board.gives_check(mv)

        after = board.copy(stack=False)
        after.push(mv)
        is_mate = after.is_checkmate()

        nn_1ply = -nn_eval_fhk(after)
        mprob = 0.0

        priority = nn_1ply * 0.7 + pst_delta * 0.25
        reasons = []
        bucket = "Positional"
        must_keep = False

        if is_mate:
            priority += 5000
            bucket = "Priority 1: Mate"
            reasons.append("Immediate checkmate")
            must_keep = True
        elif gives_chk:
            priority += 45
            bucket = "Priority 1: Check"
            reasons.append("Forcing check")
            must_keep = True

        if board.is_capture(mv) or mv.promotion:
            if see_val >= 0:
                priority += 65 + see_val * 0.2
                if bucket == "Positional":
                    bucket = "Priority 2: Capture"
                reasons.append(f"Sound capture (SEE {see_val:+d})")
                must_keep = True
            else:
                enemy_ksq = board.king(them)
                near_ek = enemy_ksq is not None and chess.square_distance(mv.to_square, enemy_ksq) <= 2 and (gives_chk or p.piece_type in (chess.BISHOP, chess.KNIGHT))
                priority -= (15 if near_ek else 60)
                reasons.append(f"{'King-zone sacrifice' if near_ek else 'Losing capture'} (SEE {see_val:+d})")

        if p.piece_type != chess.KING and board.is_attacked_by(them, mv.from_square) and not board.is_attacked_by(us, mv.from_square):
            if not after.is_attacked_by(them, mv.to_square):
                priority += 65
                if bucket == "Positional":
                    bucket = "Priority 2: Defense"
                reasons.append("Saves loose piece (LPDO)")
                must_keep = True
        elif p.piece_type not in (chess.KING, chess.PAWN) and (board.attackers(them, mv.from_square) & board.pieces(chess.PAWN, them)):
            if not (after.attackers(them, mv.to_square) & after.pieces(chess.PAWN, them)) and (not after.is_attacked_by(them, mv.to_square) or after.is_attacked_by(us, mv.to_square)):
                priority += 65
                if bucket == "Positional":
                    bucket = "Priority 2: Defense"
                reasons.append("Saves piece attacked by pawn")
                must_keep = True

        att_targets = 0
        for sq in after.attacks(mv.to_square):
            tp = after.piece_at(sq)
            if tp and tp.color == them and tp.piece_type != chess.KING:
                if not after.is_attacked_by(them, sq) or SEEVAL[tp.piece_type] > SEEVAL[p.piece_type]:
                    att_targets += 1
        if att_targets >= 2:
            priority += 65
            if bucket == "Positional":
                bucket = "Priority 3: Fork"
            reasons.append("Fork / double attack")
            must_keep = True
        elif att_targets == 1:
            priority += 25
            if bucket == "Positional":
                bucket = "Priority 3: Threat"
            reasons.append("Creates direct attack")

        # Priority 4: Major piece to open/semi-open/central file or preparing central break (Manual Pillar 13 & 16)
        if p.piece_type in (chess.ROOK, chess.QUEEN):
            f_idx = chess.square_file(mv.to_square)
            has_own_p = any(after.piece_at(chess.square(f_idx, r)) == chess.Piece(chess.PAWN, us) for r in range(8))
            has_enemy_major = any(
                after.piece_at(chess.square(f_idx, r)) in (chess.Piece(chess.ROOK, them), chess.Piece(chess.QUEEN, them))
                for r in range(8)
            )
            prepares_break = (f_idx in (3, 4)) and any(
                after.piece_at(chess.square(f_idx, r)) == chess.Piece(chess.PAWN, us)
                for r in ((2, 3) if us == chess.WHITE else (4, 5))
            )
            if not has_own_p or f_idx in (3, 4) or has_enemy_major or prepares_break:
                priority += 38
                if bucket == "Positional":
                    bucket = "Priority 4: Alignment"
                reasons.append("Major piece to open/central/break file")

        # Queen's Gambit / Flank Central Break (2. c4 / c5 supporting d4 / d5)
        if p.piece_type == chess.PAWN and board.fullmove_number <= 6:
            if (us == chess.WHITE and mv.to_square == chess.C4 and board.piece_at(chess.D4) == chess.Piece(chess.PAWN, chess.WHITE)) or (
                us == chess.BLACK and mv.to_square == chess.C5 and board.piece_at(chess.D5) == chess.Piece(chess.PAWN, chess.BLACK)
            ):
                priority += 35
                reasons.append("Queen's Gambit / c4-c5 central break")

        # Priority 5: Development / Prophylaxis / Queen Lift (Manual Part III)
        if board.is_castling(mv):
            priority += 35
            bucket = "Priority 5: Development"
            reasons.append("Castles king")
        elif p.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(mv.from_square) == (0 if us == chess.WHITE else 7):
            priority += 18
            bucket = "Priority 5: Development"
            reasons.append("Develops minor piece")
            if p.piece_type == chess.BISHOP and creates_bishop_pin(after, mv.to_square, us):
                priority += 25
                reasons.append("Immediate pin (Bg5/Bb5)")
        elif p.piece_type == chess.QUEEN and chess.square_rank(mv.from_square) == (0 if us == chess.WHITE else 7):
            if chess.square_rank(mv.to_square) in (0, 1, 6, 7) and not after.is_attacked_by(them, mv.to_square):
                priority += 20
                if bucket == "Positional":
                    bucket = "Priority 5: Development"
                reasons.append("Queen lift / back-rank clearance")

        # Priority 6: Endgame King & Pawns
        if is_endgame and p.piece_type in (chess.PAWN, chess.KING):
            priority += 24
            bucket = "Priority 6: Endgame"
            reasons.append("Endgame king/pawn activity")

        if mv.to_square in CENTER_SQUARES:
            priority += 15
            reasons.append("Central square")
            if p.piece_type == chess.PAWN and board.fullmove_number == 1 and us == chess.BLACK:
                if (mv.to_square == chess.E5 and board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE)) or (
                    mv.to_square == chess.D5 and board.piece_at(chess.D4) == chess.Piece(chess.PAWN, chess.WHITE)
                ):
                    priority += 45
                    reasons.append("Center-Pawn Anchor (1...e5 vs e4 / 1...d5 vs d4)")
        # Prophylaxis rule (Manual Part III/IV): f3/h3/a3 stopping enemy Bg4/Ng4/Bb4, or King safety step (Kh2/Kh7/Kg2)
        if p.piece_type == chess.PAWN and mv.to_square in (chess.F3, chess.H3, chess.A3, chess.F6, chess.H6, chess.A6):
            priority += 8
            reasons.append("Prophylaxis (controls jump squares)")
        elif p.piece_type == chess.KING and not board.is_castling(mv) and mv.to_square in (chess.H2, chess.G2, chess.H1, chess.H7, chess.G7, chess.H8):
            priority += 18
            reasons.append("Prophylaxis (king safety / luft)")
        # Challenging enemy central outpost pawn/piece (e.g. f6 vs e5, f3 vs e4) or flank storm (h4/g4/b5/a4)
        if p.piece_type == chess.PAWN and not is_endgame:
            if (us == chess.BLACK and mv.to_square == chess.F6 and board.piece_at(chess.E5) is not None) or (
                us == chess.WHITE and mv.to_square == chess.F3 and board.piece_at(chess.E4) is not None
            ):
                priority += 24
                reasons.append("Challenges central outpost")
            elif mv.to_square in (chess.H4, chess.G4, chess.B5, chess.A4, chess.H5, chess.G5, chess.B4, chess.A5):
                priority += 14
                reasons.append("Flank pawn expansion")
        # Solid pawn chain support (d6/d3 supporting e5/e4)
        if p.piece_type == chess.PAWN and ((us == chess.BLACK and mv.to_square == chess.D6 and board.piece_at(chess.E5) == chess.Piece(chess.PAWN, chess.BLACK)) or (us == chess.WHITE and mv.to_square == chess.D3 and board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE))):
            priority += 22
            reasons.append("Supports central e5/e4 pawn")

        scored_pool.append({
            "move": mv,
            "san": board.san(mv),
            "uci": mv.uci(),
            "bucket": bucket,
            "priority": round(priority, 1),
            "mprob": mprob,
            "reasons": reasons or ["Quiet positional move"],
        })

    scored_pool.sort(key=lambda x: x["priority"], reverse=True)
    if int(candidate_limit) > 0:
        back_r_opt = 0 if us == chess.WHITE else 7
        undev_opt = sum(
            1 for sq_o, pc_o in board.piece_map().items()
            if pc_o.color == us and pc_o.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(sq_o) == back_r_opt
        )
        inc_sqs, target_ours = _find_enemy_incursions(board)
        for item_o in scored_pool:
            mv_o = item_o["move"]
            p_o = board.piece_at(mv_o.from_square)
            if p_o is None:
                continue
            adj_o = 0.0
            is_cap_o = board.is_capture(mv_o)
            if board.is_castling(mv_o):
                adj_o += 20.0
            elif p_o.piece_type == chess.KNIGHT and mv_o.to_square in (chess.A3, chess.H3, chess.A6, chess.H6) and not is_cap_o:
                adj_o -= 38.0
            elif p_o.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(mv_o.from_square) == back_r_opt:
                adj_o += 16.0
                if p_o.piece_type == chess.KNIGHT and mv_o.to_square in (chess.C3, chess.F3, chess.C6, chess.F6, chess.E2, chess.D2, chess.E7, chess.D7):
                    adj_o += 10.0
            elif p_o.piece_type == chess.QUEEN and undev_opt >= 2 and not is_cap_o and not board.gives_check(mv_o):
                adj_o -= 40.0
            elif p_o.piece_type == chess.PAWN and board.fullmove_number <= 10:
                if mv_o.to_square in (chess.E3, chess.D3, chess.C3, chess.C4, chess.G3, chess.B3, chess.E6, chess.D6, chess.C6, chess.C5, chess.G6, chess.B6):
                    adj_o += 28.0
            if inc_sqs or target_ours:
                after_o = board.copy(stack=False)
                after_o.push(mv_o)
                if mv_o.to_square in inc_sqs:
                    adj_o += 16.0
                else:
                    new_ctrl = sum(1 for isq in inc_sqs if after_o.is_attacked_by(us, isq) and not board.is_attacked_by(us, isq))
                    if new_ctrl > 0:
                        adj_o += min(18.0, new_ctrl * 10.0)
                if mv_o.from_square in target_ours:
                    adj_o += 14.0
                elif any(after_o.is_attacked_by(us, tsq) and not board.is_attacked_by(us, tsq) for tsq in target_ours):
                    adj_o += 12.0
            item_o["priority"] = round(item_o["priority"] + adj_o, 1)
        scored_pool.sort(key=lambda x: x["priority"], reverse=True)
        pre_cap = max(int(candidate_limit), 45) if _NN_DLL is not None else int(candidate_limit)
        pre_pool = scored_pool[:pre_cap]
        if _NN_DLL is not None and len(pre_pool) > int(candidate_limit):
            _NN_DLL.clear_tt()
            # Step 1: Ultra-fast 3-Ply scan on up to 45 moves (~60ms) so quiet wins/lifts are never pruned
            q3_scored = []
            for item_o in pre_pool:
                mv_o = item_o["move"]
                board.push(mv_o)
                sc3_o = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), 3))
                board.pop()
                q3_scored.append((sc3_o + max(-1.5, min(1.5, item_o["priority"] * 0.005)), item_o))
            q3_scored.sort(key=lambda x: x[0], reverse=True)
            # Step 2: Defensive 5-Ply screen on Top max(candidate_limit, 16)
            mid_cap = max(int(candidate_limit), 16)
            q5_scored = []
            for _, item_o in q3_scored[:mid_cap]:
                mv_o = item_o["move"]
                board.push(mv_o)
                sc_o = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), 5))
                board.pop()
                q5_scored.append((sc_o + max(-1.5, min(1.5, item_o["priority"] * 0.005)), item_o))
            q5_scored.sort(key=lambda x: x[0], reverse=True)
            scored_pool = [x[1] for x in q5_scored] + [x[1] for x in q3_scored[mid_cap:]] + scored_pool[pre_cap:]
        funnel_cap = max(3, int(candidate_limit))
    elif _NN_DLL is not None:
        funnel_cap = max(max_candidates, 45)
    else:
        funnel_cap = max_candidates
    selected = scored_pool[:funnel_cap]
    pruned = scored_pool[funnel_cap:]

    # Stage 3A: Phase-aware screening search in C DLL (odd child depth = even total plies = ends on opponent reply, zero optimistic bias)
    if _NN_DLL is not None:
        _NN_DLL.clear_tt()
    prof = str(depth_profile)
    if prof in ("3", "4", "5", "6"):
        stage1_d = 3
    else:
        stage1_d = (5 if phase == "endgame" else 3) if _NN_DLL is not None else 2
    if _NN_DLL is None:
        stage1_d = 2
    stage1 = []
    for item in selected:
        mv = item["move"]
        board.push(mv)
        if _NN_DLL is not None:
            sc = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), stage1_d))
            pv = []
        else:
            sc, pv = human_alphabeta(board, depth=stage1_d, alpha=-32000, beta=32000)
            sc = -sc
        board.pop()
        stage1.append((item, sc, pv))

    stage1.sort(key=lambda x: x[1] + max(-1.0, min(1.0, x[0]["priority"] * 0.005)), reverse=True)

    # Stage 3B: Defensive odd-child-depth deepening (ends on opponent's reply; zero optimistic horizon bias)
    stage2 = []
    if _NN_DLL is not None:
        if prof == "3":
            deep_limit = 18
            deep_d = 7 if phase == "endgame" else 5
        elif prof == "4":
            deep_limit = 20
            deep_d = 7 if phase == "endgame" else 5
        elif prof in ("5", "6") or fast_mode:
            deep_limit = 14 if phase == "endgame" else 16
            deep_d = 9 if phase == "endgame" else 7
        else:
            deep_limit = 14
            deep_d = 9 if phase == "endgame" else 7
    else:
        deep_limit, deep_d = 4, 3
    for idx, (item, sc2, pv2) in enumerate(stage1):
        mv = item["move"]
        sc, pv = sc2, pv2
        if idx < deep_limit or board.is_castling(mv):
            board.push(mv)
            if _NN_DLL is not None:
                sc = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), deep_d))
                pv = []
            else:
                sc, pv = human_alphabeta(board, depth=deep_d, alpha=-32000, beta=32000)
                sc = -sc
            board.pop()
        stage2.append((item, sc, pv))

    # Stage 3C: Defensive odd-child-depth tie-breaker + Tactical Swing Extension (>= 25cp swing)
    if _NN_DLL is not None and len(stage2) >= 4:
        stage1_scores = {it["uci"]: sc1 for it, sc1, _ in stage1}
        stage2.sort(key=lambda x: x[1], reverse=True)
        sc3 = stage2[2][1]
        is_p3 = (prof == "3")
        is_p4 = (prof == "4")
        is_p6 = (prof in ("5", "6") or fast_mode)
        tie_band = 14 if (is_p3 or is_p4 or is_p6) else 10
        tie_cap = 7 if is_p3 else (8 if is_p4 else 6)
        tie_band = float(os.environ.get("HB_TIE_BAND", tie_band))
        tie_cap = int(os.environ.get("HB_TIE_CAP", tie_cap))
        if phase == "endgame":
            tie_d = 9 if (is_p3 or is_p4 or is_p6) else 11
            budget_s = 1.4
        else:
            tie_d = 7 if (is_p3 or is_p4) else 9
            budget_s = 1.1 if is_p3 else 1.3
        swing_indices = [i for i in range(min(8, len(stage2))) if abs(stage2[i][1] - stage1_scores.get(stage2[i][0]["uci"], stage2[i][1])) >= 25]
        tie_indices = [i for i in range(min(tie_cap, len(stage2))) if stage2[i][1] >= sc3 - tie_band] if stage2[3][1] >= sc3 - tie_band else []
        for si in swing_indices:
            if si not in tie_indices:
                tie_indices.append(si)
        for i in tie_indices:
            if (not DETERMINISTIC) and (time.time() - t0) >= budget_s:
                break
            item, sc7, pv7 = stage2[i]
            mv = item["move"]
            board.push(mv)
            sc9 = -int(_NN_DLL.search_fen(board.fen().encode("utf-8"), tie_d))
            board.pop()
            stage2[i] = (item, sc9, pv7)

    calculated = []
    for item, sc, pv in stage2:
        mv = item["move"]

        reply_san = None
        if pv:
            try:
                rm = chess.Move.from_uci(pv[0])
                board.push(mv)
                if rm in board.legal_moves:
                    reply_san = board.san(rm)
                board.pop()
            except Exception:
                pass

        # Phase-aware tie-breaker: opening principles guide tie-breaks early; middlegame/endgame trust deep calculation
        anchor_boost = 0.0
        if board.fullmove_number == 1 and us == chess.BLACK:
            if (mv.to_square == chess.E5 and board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE)) or (
                mv.to_square == chess.D5 and board.piece_at(chess.D4) == chess.Piece(chess.PAWN, chess.WHITE)
            ):
                anchor_boost = 30.0
            elif mv.to_square in (chess.E5, chess.D5) and board.piece_at(mv.from_square) == chess.Piece(chess.PAWN, chess.BLACK) and not board.is_attacked_by(chess.WHITE, mv.to_square):
                anchor_boost = 3.0
        if phase == "opening":
            if _NN_DLL is not None and prof in ("3", "4"):
                dev_tie = 0.4 if "Develops minor piece" in item["reasons"] else 0.0
                tie_rule = max(-0.4, min(0.4, item["priority"] * 0.002)) + dev_tie
            else:
                tie_rule = max(-2.0, min(2.0, item["priority"] * 0.01))
        else:
            tie_rule = 0.0
        rep_pen = 0.0
        board.push(mv)
        if sc >= 30 and board.is_repetition(2):
            rep_pen = 120.0
        elif sc >= 15 and board.is_repetition(2):
            rep_pen = 20.0
        board.pop()
        combined = sc + anchor_boost + tie_rule - rep_pen
        mv_reasons = list(item["reasons"]) + (["Avoids repetition (-120: winning)"] if rep_pen > 0 else [])
        calculated.append({
            "uci": item["uci"],
            "san": item["san"],
            "bucket": item["bucket"],
            "rule_priority": item["priority"],
            "fhk_eval_cp": sc,
            "combined_score": round(combined, 1),
            "fhk_eval_text": f"{sc / 100.0:+.2f}" if abs(sc) < 29000 else ("M1" if sc > 0 else "-M1"),
            "expected_reply": reply_san,
            "mprob": item["mprob"],
            "reasons": mv_reasons,
        })

    calculated.sort(key=lambda x: x["combined_score"], reverse=True)
    pre_rerank = [c["uci"] for c in calculated]
    if len(calculated) >= 4:
        top5_filtered = filter_top5_red_flags(board, calculated[:5], threats, is_endgame)
        calculated = top5_filtered + calculated[5:]
    if len(calculated) >= 2:
        # Include any immediate pinning Bishop move in the Top-3 tie-breaker if it sits at #4
        pool_n = 4 if len(calculated) >= 4 and "Immediate pin" in " ".join(calculated[3].get("reasons", [])) else 3
        top_reranked = choose_top1_from_top3(board, calculated[:pool_n], threats)
        calculated = top_reranked + calculated[pool_n:]
    return {
        "phase": phase,
        "threats": threats,
        "total_legal": len(legal_moves),
        "candidates_considered": len(calculated),
        "pruned_count": len(pruned),
        "candidates": calculated,
        "pruned": [{"san": p["san"], "uci": p["uci"], "bucket": p["bucket"], "priority": p["priority"]} for p in pruned],
        "best": calculated[0] if calculated else None,
        "pre_rerank": pre_rerank,
        "elapsed_ms": int((time.time() - t0) * 1000),
    }
