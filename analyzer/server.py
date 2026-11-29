import http.server
import json
import math
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import chess
import chess.pgn
import human_brain

APP_DIR = Path(__file__).resolve().parent
ENGINE_PATH = APP_DIR / "engines" / "fhk-tuned.exe"
ENGINE_CWD = APP_DIR / "engines"
STOCKFISH_PATH = APP_DIR / "engines" / "stockfish.exe"
LC0_PATH = APP_DIR / "maia" / "lc0.exe"
MAIA_WEIGHTS = {
    "1500": APP_DIR / "maia" / "maia-1500.pb.gz",
    "1900": APP_DIR / "maia" / "maia-1900.pb.gz",
}
HOST = "127.0.0.1"
PORT = 8765

PIECE_VALUES = {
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


class FhkUciEngine:
    """Thread-safe wrapper around fhk-tuned.exe UCI process."""

    def __init__(self, exe_path: Path, cwd: Path):
        self.exe_path = exe_path
        self.cwd = cwd
        self.lock = threading.Lock()
        self.proc = None
        self.threads = 2
        self._start()

    def _start(self):
        self.proc = subprocess.Popen(
            [str(self.exe_path)],
            cwd=str(self.cwd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self._send("uci")
        self._read_until("uciok")
        self._send(f"setoption name Threads value {self.threads}")
        self._send("isready")
        self._read_until("readyok")

    def _ensure_alive(self):
        if self.proc is None or self.proc.poll() is not None:
            self._start()

    def _send(self, cmd: str):
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()

    def _read_until(self, token: str):
        lines = []
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("Engine process terminated unexpectedly")
            line = line.strip()
            if line:
                lines.append(line)
            if line == token or line.startswith(token + " "):
                break
        return lines

    def set_threads(self, threads: int):
        threads = max(1, min(16, int(threads)))
        if threads != self.threads:
            self.threads = threads
            self._send(f"setoption name Threads value {self.threads}")
            self._send("isready")
            self._read_until("readyok")

    def set_option(self, name: str, value):
        self._ensure_alive()
        self._send(f"setoption name {name} value {value}")
        self._send("isready")
        self._read_until("readyok")

    def new_game(self):
        self._send("ucinewgame")
        self._send("isready")
        self._read_until("readyok")

    def search(self, fen: str, moves_uci: list[str], movetime_ms: int, depth: int | None = None):
        self._ensure_alive()
        pos_cmd = f"position fen {fen}"
        if moves_uci:
            pos_cmd += " moves " + " ".join(moves_uci)
        self._send(pos_cmd)
        if depth is not None and depth > 0:
            self._send(f"go depth {int(depth)}")
        else:
            self._send(f"go movetime {int(movetime_ms)}")
        lines = self._read_until("bestmove")

        iters = []
        bestmove = None
        for line in lines:
            if line.startswith("info "):
                parsed = parse_info_line(line)
                if parsed:
                    iters.append(parsed)
            elif line.startswith("bestmove "):
                parts = line.split()
                if len(parts) >= 2:
                    bestmove = parts[1]

        last = iters[-1] if iters else {
            "depth": 0,
            "score_cp": 0,
            "mate": None,
            "score_text": "+0.00",
            "nodes": 0,
            "time_ms": 0,
            "nps": 0,
            "pv": [bestmove] if bestmove and bestmove != "0000" else [],
        }
        return {"bestmove": bestmove, "last": last, "iterations": iters}


def parse_info_line(line: str):
    tokens = line.split()
    data = {
        "depth": 0,
        "score_cp": 0,
        "mate": None,
        "score_text": "+0.00",
        "nodes": 0,
        "time_ms": 0,
        "nps": 0,
        "pv": [],
    }
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == "depth" and i + 1 < len(tokens):
            data["depth"] = int(tokens[i + 1])
            i += 2
        elif tok == "nodes" and i + 1 < len(tokens):
            data["nodes"] = int(tokens[i + 1])
            i += 2
        elif tok == "time" and i + 1 < len(tokens):
            data["time_ms"] = int(tokens[i + 1])
            i += 2
        elif tok == "nps" and i + 1 < len(tokens):
            data["nps"] = int(tokens[i + 1])
            i += 2
        elif tok == "score" and i + 2 < len(tokens):
            kind = tokens[i + 1]
            val = int(tokens[i + 2])
            if kind == "cp":
                data["score_cp"] = val
                data["score_text"] = f"{val / 100.0:+.2f}"
            elif kind == "mate":
                data["mate"] = val
                data["score_cp"] = (30000 - abs(val) * 10) * (1 if val > 0 else -1)
                data["score_text"] = f"M{val}" if val > 0 else f"-M{abs(val)}"
            i += 3
        elif tok == "pv":
            data["pv"] = tokens[i + 1:]
            break
        else:
            i += 1
    return data


def invert_score(info: dict) -> dict:
    out = dict(info)
    if info.get("mate") is not None:
        m = -info["mate"]
        if m > 0:
            out["mate"] = m
            out["score_cp"] = 30000 - abs(m) * 10
            out["score_text"] = f"M{m}"
        else:
            out["mate"] = m
            out["score_cp"] = -(30000 - abs(m) * 10)
            out["score_text"] = f"-M{abs(m)}"
    else:
        cp = -info.get("score_cp", 0)
        out["score_cp"] = cp
        out["score_text"] = f"{cp / 100.0:+.2f}"
    return out


def classify_move(rank: int, diff_cp: int) -> str:
    if rank == 1:
        return "Best"
    if diff_cp >= -15:
        return "Excellent"
    if diff_cp >= -45:
        return "Good"
    if diff_cp >= -100:
        return "Inaccuracy"
    if diff_cp >= -220:
        return "Mistake"
    return "Blunder"


def describe_single_move(board: chess.Board, move: chess.Move) -> str:
    san = board.san(move)
    piece = board.piece_at(move.from_square)
    pname = PIECE_NAMES[piece.piece_type] if piece else "Piece"
    parts = []

    if board.is_castling(move):
        side_str = "kingside" if chess.square_file(move.to_square) == 6 else "queenside"
        return f"{san} (castles {side_str} for king safety)"

    if board.is_capture(move):
        if board.is_en_passant(move):
            parts.append("captures pawn en passant")
        else:
            cap = board.piece_at(move.to_square)
            if cap:
                parts.append(f"captures {PIECE_NAMES[cap.piece_type].lower()} on {chess.square_name(move.to_square)}")
    elif move.promotion:
        parts.append(f"promotes to {PIECE_NAMES[move.promotion].lower()}")
    else:
        from_rank = chess.square_rank(move.from_square)
        back_rank = 0 if board.turn == chess.WHITE else 7
        if piece and piece.piece_type in (chess.KNIGHT, chess.BISHOP) and from_rank == back_rank:
            parts.append(f"develops {pname.lower()} to {chess.square_name(move.to_square)}")
        elif move.to_square in CENTER_SQUARES:
            parts.append(f"claims central square {chess.square_name(move.to_square)}")
        elif piece and piece.piece_type == chess.PAWN:
            parts.append(f"advances pawn to {chess.square_name(move.to_square)}")
        else:
            parts.append(f"moves {pname.lower()} to {chess.square_name(move.to_square)}")

    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        parts.append("checkmate!")
    elif after.is_check():
        parts.append("gives check")
    else:
        enemy = not board.turn
        high_targets = []
        for sq in after.attacks(move.to_square):
            tp = after.piece_at(sq)
            if tp and tp.color == enemy and tp.piece_type not in (chess.PAWN, chess.KING):
                high_targets.append(f"{PIECE_NAMES[tp.piece_type].lower()} on {chess.square_name(sq)}")
        if high_targets:
            parts.append("attacks " + ", ".join(high_targets[:2]))

    return f"{san} ({'; '.join(parts)})"


def build_move_detail(board: chess.Board, move: chess.Move, pv_uci: list[str], rank: int, best_cp: int, score_info: dict):
    us = board.turn
    them = not us
    san = board.san(move)
    piece = board.piece_at(move.from_square)
    pname = PIECE_NAMES[piece.piece_type] if piece else "Piece"

    after = board.copy(stack=False)
    after.push(move)

    tactical = []
    positional = []
    arrows = [
        {
            "from": chess.square_name(move.from_square),
            "to": chess.square_name(move.to_square),
            "kind": "primary",
            "label": f"#{rank} {san}",
        }
    ]

    if after.is_checkmate():
        tactical.append("Delivers immediate **checkmate**.")
    elif after.is_check():
        tactical.append("Delivers **check**, forcing the opponent to respond immediately.")

    if board.is_capture(move):
        if board.is_en_passant(move):
            tactical.append("Captures pawn **en passant**.")
        else:
            cap = board.piece_at(move.to_square)
            if cap:
                side_lbl = "White" if them == chess.WHITE else "Black"
                tactical.append(
                    f"Captures {side_lbl} **{PIECE_NAMES[cap.piece_type]}** on `{chess.square_name(move.to_square)}` "
                    f"({PIECE_VALUES[cap.piece_type]} cp)."
                )

    if move.promotion:
        tactical.append(f"Promotes pawn on `{chess.square_name(move.to_square)}` to **{PIECE_NAMES[move.promotion]}**.")

    # Check if moved piece lands on a square attacked by enemy and undefended or higher-value
    if after.is_attacked_by(them, move.to_square) and piece.piece_type != chess.KING:
        defended = after.is_attacked_by(us, move.to_square)
        if not defended:
            tactical.append(
                f"**Risk**: `{chess.square_name(move.to_square)}` is attacked by the opponent and undefended."
            )

    # Threats created by moved piece
    attacked_targets = []
    for sq in after.attacks(move.to_square):
        tp = after.piece_at(sq)
        if tp and tp.color == them and tp.piece_type != chess.KING:
            undef = not after.is_attacked_by(them, sq)
            if undef or PIECE_VALUES[tp.piece_type] > PIECE_VALUES[piece.piece_type]:
                tag = "undefended " if undef else ""
                attacked_targets.append((sq, f"{tag}{PIECE_NAMES[tp.piece_type]} on {chess.square_name(sq)}"))
    if len(attacked_targets) >= 2:
        tactical.append(
            "**Fork / double attack** against " + " and ".join(desc for _, desc in attacked_targets[:3]) + "."
        )
    elif len(attacked_targets) == 1:
        tactical.append(f"Attacks {attacked_targets[0][1]}.")

    for sq, _ in attacked_targets[:2]:
        arrows.append({
            "from": chess.square_name(move.to_square),
            "to": chess.square_name(sq),
            "kind": "threat",
            "label": "Threat",
        })

    if board.is_attacked_by(them, move.from_square) and not after.is_attacked_by(them, move.to_square):
        if piece.piece_type != chess.PAWN:
            tactical.append(f"Saves the **{pname}** from threat on `{chess.square_name(move.from_square)}`.")

    # Positional
    if board.is_castling(move):
        side_str = "kingside" if chess.square_file(move.to_square) == 6 else "queenside"
        positional.append(f"Castles **{side_str}**, securing the king and activating the rook.")
    else:
        back_rank = 0 if us == chess.WHITE else 7
        if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == back_rank:
            positional.append(f"Develops the **{pname.lower()}** from the back rank.")

    before_center = sum(1 for sq in CENTER_SQUARES if board.is_attacked_by(us, sq))
    after_center = sum(1 for sq in CENTER_SQUARES if after.is_attacked_by(us, sq))
    if after_center > before_center:
        positional.append(f"Boosts central control (`e4/d4/e5/d5` coverage {before_center} → {after_center}).")
    elif after_center < before_center:
        positional.append(f"Reduces central control (`e4/d4/e5/d5` coverage {before_center} → {after_center}).")

    mob = len(list(after.attacks(move.to_square)))
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) and mob >= 6:
        positional.append(f"Controls **{mob} squares** from `{chess.square_name(move.to_square)}`.")

    if piece.piece_type == chess.ROOK:
        f_idx = chess.square_file(move.to_square)
        own_pawns = any(after.piece_at(chess.square(f_idx, r)) == chess.Piece(chess.PAWN, us) for r in range(8))
        if not own_pawns:
            positional.append(f"Occupies open/semi-open `{chess.FILE_NAMES[f_idx]}`-file.")

    if not tactical:
        tactical.append("No immediate material gain or tactical blow.")
    if not positional:
        positional.append(f"Repositions {pname.lower()} to `{chess.square_name(move.to_square)}`.")

    # PV walkthrough
    pv_steps = []
    pv_board = board.copy(stack=False)
    for idx, uci_str in enumerate(pv_uci[:8]):
        try:
            mv = chess.Move.from_uci(uci_str)
            if mv not in pv_board.legal_moves:
                break
        except ValueError:
            break
        mnum = pv_board.fullmove_number
        prefix = f"{mnum}." if pv_board.turn == chess.WHITE else f"{mnum}..."
        pv_steps.append({
            "ply": idx + 1,
            "turn": "White" if pv_board.turn == chess.WHITE else "Black",
            "uci": uci_str,
            "san": pv_board.san(mv),
            "label": f"{prefix} {describe_single_move(pv_board, mv)}",
        })
        if idx == 1:
            arrows.append({
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
                "kind": "reply",
                "label": f"Expected Reply: {pv_board.san(mv)}",
            })
        elif idx == 2:
            arrows.append({
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
                "kind": "followup",
                "label": f"Follow-up: {pv_board.san(mv)}",
            })
        pv_board.push(mv)

    diff_cp = score_info["score_cp"] - best_cp
    quality = classify_move(rank, diff_cp)

    return {
        "rank": rank,
        "uci": move.uci(),
        "san": san,
        "from": chess.square_name(move.from_square),
        "to": chess.square_name(move.to_square),
        "quality": quality,
        "score_cp": score_info["score_cp"],
        "score_text": score_info["score_text"],
        "mate": score_info.get("mate"),
        "diff_cp": diff_cp,
        "depth": score_info.get("depth", 0),
        "nodes": score_info.get("nodes", 0),
        "nps": score_info.get("nps", 0),
        "tactical": tactical,
        "positional": positional,
        "pv_steps": pv_steps,
        "pv_uci": pv_uci,
        "arrows": arrows,
    }


class MaiaPolicyEngine:
    """Thread-safe wrapper around lc0.exe + Maia weights for human move probabilities."""

    def __init__(self, lc0_path: Path, weights_map: dict[str, Path]):
        self.lc0_path = lc0_path
        self.weights_map = weights_map
        self.lock = threading.Lock()
        self.proc = None
        self.current_elo = "1900"
        if self.lc0_path.exists() and self.weights_map.get("1900", Path()).exists():
            self._start("1900")

    def _start(self, elo: str):
        wpath = self.weights_map.get(elo) or self.weights_map["1900"]
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.stdin.write("quit\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=2)
            except Exception:
                self.proc.kill()
        self.proc = subprocess.Popen(
            [str(self.lc0_path), f"--weights={wpath}"],
            cwd=str(self.lc0_path.parent),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.current_elo = elo
        self._send("uci")
        self._read_until("uciok")
        self._send("setoption name VerboseMoveStats value true")
        self._send("isready")
        self._read_until("readyok")

    def _send(self, cmd: str):
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()

    def _read_until(self, token: str):
        lines = []
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("Maia/lc0 process terminated unexpectedly")
            line = line.strip()
            if line:
                lines.append(line)
            if line == token or line.startswith(token + " "):
                break
        return lines

    def get_policy(self, fen: str, elo: str = "1900") -> dict[str, float]:
        if elo not in self.weights_map or not self.lc0_path.exists():
            return {}
        with self.lock:
            if self.proc is None or self.proc.poll() is not None or elo != self.current_elo:
                self._start(elo)
            self._send(f"position fen {fen}")
            self._send("go nodes 1")
            lines = self._read_until("bestmove")

        probs = {}
        pat = re.compile(r"^info string ([a-h][1-8][a-h][1-8][qrbn]?)\s+\(.*?\(P:\s*([\d.]+)%\)")
        for line in lines:
            m = pat.match(line)
            if m:
                probs[m.group(1)] = float(m.group(2))
        return probs


def detect_opponent_threat(board: chess.Board) -> dict:
    """Ask FHK what the opponent threatens if we pass the turn (when not in check)."""
    if board.is_check():
        return {"in_check": True, "summary": "You are in check — must resolve the check immediately.", "uci": None}
    null_b = board.copy(stack=False)
    null_b.turn = not board.turn
    null_b.ep_square = None
    if not null_b.is_valid():
        return {"in_check": False, "summary": "No passive threat detected.", "uci": None}
    r = ENGINE.search(null_b.fen(), [], 45)
    uci = r["bestmove"]
    if not uci or uci == "0000":
        return {"in_check": False, "summary": "No immediate threat.", "uci": None}
    mv = chess.Move.from_uci(uci)
    if mv not in null_b.legal_moves:
        return {"in_check": False, "summary": "No immediate threat.", "uci": None}
    san = null_b.san(mv)
    score_cp = r["last"].get("score_cp", 0)
    desc = describe_single_move(null_b, mv)
    return {
        "in_check": False,
        "uci": uci,
        "san": san,
        "from": chess.square_name(mv.from_square),
        "to": chess.square_name(mv.to_square),
        "score_cp": score_cp,
        "summary": f"If you do nothing, opponent threatens {desc}.",
    }


def score_human_rules(board: chess.Board, move: chess.Move, opp_threat: dict) -> dict:
    """Rules-based human candidate classification and tactical/positional scoring."""
    us = board.turn
    them = not us
    piece = board.piece_at(move.from_square)
    after = board.copy(stack=False)
    after.push(move)

    score = 0
    reasons = []
    categories = []

    # Material balance (us - them)
    mat_diff = sum(
        (len(board.pieces(pt, us)) - len(board.pieces(pt, them))) * PIECE_VALUES[pt]
        for pt in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
    )
    total_non_king = sum(
        (len(board.pieces(pt, us)) + len(board.pieces(pt, them))) * PIECE_VALUES[pt]
        for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
    )
    is_endgame = total_non_king <= 2600

    # 1. Tactical: Check / Mate
    if after.is_checkmate():
        score += 500
        reasons.append("+500 Checkmate")
        categories.append("Checkmate")
    elif after.is_check():
        score += 28
        reasons.append("+28 Gives check (forcing)")
        categories.append("Check")

    # 2. Tactical: Capture / Trade logic
    if board.is_capture(move):
        cap_val = 100 if board.is_en_passant(move) else PIECE_VALUES.get(
            board.piece_at(move.to_square).piece_type if board.piece_at(move.to_square) else chess.PAWN, 100
        )
        my_val = PIECE_VALUES[piece.piece_type]
        if cap_val >= my_val or not after.is_attacked_by(them, move.to_square):
            score += 30
            reasons.append("+30 Clean/winning capture")
            categories.append("Capture")
        elif mat_diff >= 200:
            score += 14
            reasons.append("+14 Simplifying trade while ahead")
            categories.append("Trade")
        else:
            categories.append("Capture")

    if move.promotion:
        score += 45
        reasons.append("+45 Pawn promotion")
        categories.append("Promotion")

    # 3. Tactical: Defense (saving hanging piece or blocking/capturing threat)
    was_hanging = (
        piece.piece_type != chess.PAWN
        and board.is_attacked_by(them, move.from_square)
        and (not board.is_attacked_by(us, move.from_square) or PIECE_VALUES[piece.piece_type] >= 500)
    )
    if was_hanging and not after.is_attacked_by(them, move.to_square):
        score += 36
        reasons.append("+36 Saves attacked piece")
        categories.append("Defense")
    if opp_threat.get("uci") and move.to_square == chess.parse_square(opp_threat["to"]):
        score += 20
        reasons.append("+20 Contests opponent's threat square")
        if "Defense" not in categories:
            categories.append("Defense")

    # 4. Tactical: Threats created (forks / attacks on undefended or higher pieces)
    targets = 0
    for sq in after.attacks(move.to_square):
        tp = after.piece_at(sq)
        if tp and tp.color == them and tp.piece_type != chess.KING:
            if not after.is_attacked_by(them, sq) or PIECE_VALUES[tp.piece_type] > PIECE_VALUES[piece.piece_type]:
                targets += 1
    if targets >= 2:
        score += 32
        reasons.append("+32 Creates fork / double attack")
        categories.append("Threat")
    elif targets == 1:
        score += 14
        reasons.append("+14 Attacks high-value/undefended target")
        categories.append("Threat")

    # Risk penalty: landing on an enemy-attacked undefended square
    if after.is_attacked_by(them, move.to_square) and not after.is_attacked_by(us, move.to_square) and piece.piece_type != chess.KING:
        if not board.is_capture(move) and not after.is_check():
            score -= 22
            reasons.append("-22 Lands on undefended attacked square")

    # 5. Positional: Castling & Development
    if board.is_castling(move):
        score += 36
        reasons.append("+36 Castles for king safety")
        categories.append("Development")
    else:
        back_rank = 0 if us == chess.WHITE else 7
        if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == back_rank:
            score += 26
            reasons.append("+26 Develops minor piece off back rank")
            categories.append("Development")

    # Center-Pawn Anchor (Manual Part III: e4+d4 or e5+d5 side-by-side)
    if piece.piece_type == chess.PAWN and board.fullmove_number <= 8:
        if (us == chess.WHITE and move.to_square == chess.D4 and board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE)) or (
            us == chess.BLACK and move.to_square == chess.D5 and board.piece_at(chess.E5) == chess.Piece(chess.PAWN, chess.BLACK)
        ):
            score += 32
            reasons.append("+32 Center-Pawn Anchor (full center)")
            categories.append("Positional")

    # Center control
    b_cen = sum(1 for sq in CENTER_SQUARES if board.is_attacked_by(us, sq))
    a_cen = sum(1 for sq in CENTER_SQUARES if after.is_attacked_by(us, sq))
    if a_cen > b_cen:
        pts = 12 * (a_cen - b_cen)
        score += pts
        reasons.append(f"+{pts} Improves central control")
        categories.append("Positional")

    # Rook on open/semi-open file
    if piece.piece_type == chess.ROOK:
        f_idx = chess.square_file(move.to_square)
        own_p = any(after.piece_at(chess.square(f_idx, r)) == chess.Piece(chess.PAWN, us) for r in range(8))
        if not own_p:
            score += 16
            reasons.append("+16 Rook to open/semi-open file")
            categories.append("Positional")

    # Endgame king activation
    if is_endgame and piece.piece_type == chess.KING:
        f_dist = abs(chess.square_file(move.to_square) - 3.5) + abs(chess.square_rank(move.to_square) - 3.5)
        old_dist = abs(chess.square_file(move.from_square) - 3.5) + abs(chess.square_rank(move.from_square) - 3.5)
        if f_dist < old_dist:
            score += 15
            reasons.append("+15 Centralizes king in endgame")
            categories.append("Positional")

    # Opening edge-pawn discipline
    if board.fullmove_number <= 10 and piece.piece_type == chess.PAWN and chess.square_file(move.from_square) in (0, 7):
        if not board.is_capture(move) and not after.is_check():
            score -= 10
            reasons.append("-10 Slow flank pawn push in opening")

    if not categories:
        categories.append("Quiet")
    if not reasons:
        reasons.append("0 Neutral waiting/maneuvering move")

    return {
        "candidate_type": categories[0],
        "rule_score": score,
        "rule_reasons": reasons,
    }


ENGINE = FhkUciEngine(ENGINE_PATH, ENGINE_CWD)
MAIA = MaiaPolicyEngine(LC0_PATH, MAIA_WEIGHTS)


def get_legal_moves_info(fen: str):
    board = chess.Board(fen)
    moves = []
    for mv in board.legal_moves:
        moves.append({
            "uci": mv.uci(),
            "san": board.san(mv),
            "from": chess.square_name(mv.from_square),
            "to": chess.square_name(mv.to_square),
            "promotion": chess.piece_symbol(mv.promotion) if mv.promotion else None,
        })
    outcome = board.outcome(claim_draw=True)
    return {
        "fen": board.fen(),
        "turn": "w" if board.turn == chess.WHITE else "b",
        "game_over": board.is_game_over(claim_draw=True),
        "result": outcome.result() if outcome else None,
        "legal_moves": moves,
    }


def play_bot_move(fen: str, movetime_ms: int = 600, threads: int = 2):
    board = chess.Board(fen)
    if board.is_game_over(claim_draw=True):
        return {"game_over": True, "fen": board.fen()}
    with ENGINE.lock:
        ENGINE.set_threads(threads)
        res = ENGINE.search(board.fen(), [], movetime_ms)
    uci = res["bestmove"]
    mv = chess.Move.from_uci(uci)
    if mv not in board.legal_moves:
        mv = next(iter(board.legal_moves))
    san = board.san(mv)
    board.push(mv)
    return {
        "game_over": board.is_game_over(claim_draw=True),
        "move": {
            "uci": mv.uci(),
            "san": san,
            "from": chess.square_name(mv.from_square),
            "to": chess.square_name(mv.to_square),
        },
        "new_fen": board.fen(),
        "score_text": res["last"].get("score_text", "+0.00"),
        "depth": res["last"].get("depth", 0),
        "nodes": res["last"].get("nodes", 0),
    }


def analyze_all_legal_moves(fen: str, mode: str = "standard", threads: int = 4, human_elo: str = "1900"):
    t0 = time.time()
    board = chess.Board(fen)
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return {
            "fen": board.fen(),
            "turn": "White" if board.turn == chess.WHITE else "Black",
            "game_over": True,
            "total_moves": 0,
            "human_elo": human_elo,
            "human_best": None,
            "moves": [],
            "elapsed_ms": 0,
        }

    presets = {
        "quick": (12, 80),
        "standard": (20, 140),
        "deep": (60, 400),
    }
    scan_ms, refine_ms = presets.get(mode, presets["standard"])

    # Get Maia human move probabilities (1 node pattern recognition, ~25-40ms)
    maia_probs = MAIA.get_policy(board.fen(), elo=human_elo)

    # Start pure Human-Method System in parallel while fhk-tuned.exe runs
    human_holder = {}
    def _run_human():
        human_holder["res"] = human_brain.run_human_system(
            board.copy(stack=False), max_candidates=16, maia_probs=maia_probs, fast_mode=(mode != "deep")
        )
    human_thread = threading.Thread(target=_run_human, daemon=True)
    human_thread.start()

    raw_results = []
    with ENGINE.lock:
        ENGINE.set_threads(threads)
        opp_threat = detect_opponent_threat(board)

        for mv in legal_moves:
            after = board.copy(stack=False)
            after.push(mv)
            if after.is_checkmate():
                raw_results.append((mv, {
                    "depth": 1, "score_cp": 30000, "mate": 1,
                    "score_text": "M1", "nodes": 1, "nps": 0, "pv": [mv.uci()],
                }))
                continue
            if after.is_stalemate() or after.is_insufficient_material():
                raw_results.append((mv, {
                    "depth": 1, "score_cp": 0, "mate": None,
                    "score_text": "+0.00", "nodes": 1, "nps": 0, "pv": [mv.uci()],
                }))
                continue
            r = ENGINE.search(board.fen(), [mv.uci()], scan_ms)
            inv = invert_score(r["last"])
            inv["pv"] = [mv.uci()] + r["last"].get("pv", [])
            raw_results.append((mv, inv))

        # Sort initial scan and refine top 3 candidates for deeper accuracy & PV
        raw_results.sort(key=lambda x: x[1]["score_cp"], reverse=True)
        for i in range(min(3, len(raw_results))):
            mv, info = raw_results[i]
            if info.get("mate") == 1 or info.get("nodes") == 1:
                continue
            r_ref = ENGINE.search(board.fen(), [mv.uci()], refine_ms)
            inv = invert_score(r_ref["last"])
            inv["pv"] = [mv.uci()] + r_ref["last"].get("pv", [])
            raw_results[i] = (mv, inv)

    raw_results.sort(key=lambda x: x[1]["score_cp"], reverse=True)
    best_cp = raw_results[0][1]["score_cp"]

    analyzed = []
    for rank, (mv, info) in enumerate(raw_results, start=1):
        d = build_move_detail(
            board=board,
            move=mv,
            pv_uci=info.get("pv", [mv.uci()]),
            rank=rank,
            best_cp=best_cp,
            score_info=info,
        )
        prob = round(maia_probs.get(mv.uci(), 0.0), 2)
        # Hybrid Human-Best score: human likelihood * exponential tactical penalty for blunders
        penalty = 1.0 if d["diff_cp"] >= 0 else math.exp(max(-600, d["diff_cp"]) / 85.0)
        d["human_prob"] = prob
        d["human_score"] = round(prob * penalty, 3)

        # Rules-based human candidate & principle score combined with FHK eval
        rules_info = score_human_rules(board, mv, opp_threat)
        d["candidate_type"] = rules_info["candidate_type"]
        d["rule_score"] = rules_info["rule_score"]
        d["rule_reasons"] = rules_info["rule_reasons"]
        d["rules_combined"] = round(d["score_cp"] + 0.55 * rules_info["rule_score"], 1)
        analyzed.append(d)

    # Compute human rank & human tags
    by_human = sorted(analyzed, key=lambda x: (x["human_score"], -x["rank"]), reverse=True)
    for hrank, item in enumerate(by_human, start=1):
        item["human_rank"] = hrank
        prob = item["human_prob"]
        diff = item["diff_cp"]
        if hrank == 1 and prob > 0:
            item["human_tag"] = "Human Best"
            item["human_note"] = (
                f"Top human-sound choice (Maia-{human_elo}: {prob:.1f}% of humans play this; "
                f"engine diff {diff:+d} cp)."
            )
        elif prob >= 12.0 and diff <= -120:
            item["human_tag"] = "Common Human Trap"
            item["human_note"] = (
                f"Tempting to humans (Maia-{human_elo}: {prob:.1f}%), but FHK flags it as a "
                f"{item['quality'].lower()} ({diff:+d} cp)."
            )
        elif item["rank"] <= 2 and prob < 3.0 and maia_probs:
            item["human_tag"] = "Computer-Only"
            item["human_note"] = (
                f"Strong engine move ({item['score_text']}), but rare for humans "
                f"(only {prob:.1f}% at Maia-{human_elo})."
            )
        elif prob >= 8.0 and diff >= -35:
            item["human_tag"] = "Natural & Sound"
            item["human_note"] = (
                f"Natural human move (Maia-{human_elo}: {prob:.1f}%) and tactically sound ({diff:+d} cp)."
            )
        else:
            item["human_tag"] = ""
            item["human_note"] = (
                f"Maia-{human_elo} human likelihood: {prob:.1f}%."
                if maia_probs else "Maia weights unavailable."
            )

    human_best = by_human[0] if by_human else None

    by_rules = sorted(analyzed, key=lambda x: (x["rules_combined"], -x["rank"]), reverse=True)
    for rrank, item in enumerate(by_rules, start=1):
        item["rules_rank"] = rrank
    rules_best = by_rules[0] if by_rules else None

    # Wait for parallel pure Human-Method System result
    human_thread.join()
    pure_human = human_holder["res"]

    return {
        "fen": board.fen(),
        "turn": "White" if board.turn == chess.WHITE else "Black",
        "game_over": False,
        "engine": f"FHK + Rules + Maia-{human_elo}",
        "mode": mode,
        "threads": threads,
        "human_elo": human_elo,
        "opp_threat": opp_threat,
        "pure_human": pure_human,
        "rules_best": {
            "uci": rules_best["uci"],
            "san": rules_best["san"],
            "rule_score": rules_best["rule_score"],
            "candidate_type": rules_best["candidate_type"],
            "score_text": rules_best["score_text"],
            "diff_cp": rules_best["diff_cp"],
        } if rules_best else None,
        "human_best": {
            "uci": human_best["uci"],
            "san": human_best["san"],
            "human_prob": human_best["human_prob"],
            "score_text": human_best["score_text"],
            "diff_cp": human_best["diff_cp"],
        } if human_best else None,
        "total_moves": len(analyzed),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "moves": analyzed,
    }


STOCKFISH = FhkUciEngine(STOCKFISH_PATH, STOCKFISH_PATH.parent) if STOCKFISH_PATH.exists() else None
MATCH_STATE = {"running": False, "stop": False, "thread": None}
MATCHES_DIR = APP_DIR / "matches"
MATCHES_DIR.mkdir(exist_ok=True)

FHK_ELO_MAP = {
    "1200": (2, 40),
    "1350": (3, 50),
    "1500": (4, 60),
    "1700": (5, 80),
    "1900": (6, 100),
    "2100": (8, 130),
    "2300": (10, 180),
    "2500": (None, 220),
    "Full": (None, 350),
}


def _pick_match_move(board: chess.Board, side_type: str, elo: str, fast: bool, candidate_limit: int = 0):
    fen = board.fen()
    if side_type == "human":
        mp = None  # Maia not used by human_brain (mprob = 0); skipping lc0 saves CPU and keeps timing stable
        d_prof = elo if str(elo) in ("3", "4", "5", "6", "7/9") else ("6" if fast else "7/9")
        res = human_brain.run_human_system(board.copy(stack=False), max_candidates=16, maia_probs=mp, depth_profile=d_prof, candidate_limit=candidate_limit)
        best = res["best"]
        cands = res.get("candidates", [])
        return best["uci"], best["san"], best.get("fhk_eval_text", "+0.00"), [c["san"] for c in cands[:3]]
    if side_type == "stockfish":
        if STOCKFISH is None:
            raise RuntimeError(f"Stockfish not found at {STOCKFISH_PATH}")
        with STOCKFISH.lock:
            STOCKFISH.set_threads(2)
            if str(elo).lower() == "full":
                STOCKFISH.set_option("UCI_LimitStrength", "false")
            else:
                sf_elo = max(1320, min(3190, int(elo)))
                STOCKFISH.set_option("UCI_LimitStrength", "true")
                STOCKFISH.set_option("UCI_Elo", sf_elo)
            r = STOCKFISH.search(fen, [], 120)
        mv = chess.Move.from_uci(r["bestmove"])
        return mv.uci(), board.san(mv), r["last"].get("score_text", "+0.00"), [board.san(mv)]
    # fhk
    dep, mt = FHK_ELO_MAP.get(str(elo), (None, 150))
    with ENGINE.lock:
        ENGINE.set_threads(4)
        r = ENGINE.search(fen, [], mt, depth=dep)
    mv = chess.Move.from_uci(r["bestmove"])
    return mv.uci(), board.san(mv), r["last"].get("score_text", "+0.00"), [board.san(mv)]


AUDIT_LOCK = threading.Lock()
AUDIT_SNAPSHOT: dict | None = None

BATCH_MAIN9_FENS = [
    ("1.e4",  "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"),
    ("1.d4",  "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq d3 0 1"),
    ("1.c4",  "rnbqkbnr/pppppppp/8/8/2P5/8/PP1PPPPP/RNBQKBNR b KQkq c3 0 1"),
    ("1.Nf3", "rnbqkbnr/pppppppp/8/8/8/5N2/PPPPPPPP/RNBQKB1R b KQkq - 1 1"),
    ("1.g3",  "rnbqkbnr/pppppppp/8/8/8/6P1/PPPPPP1P/RNBQKBNR b KQkq - 0 1"),
    ("1.b3",  "rnbqkbnr/pppppppp/8/8/8/1P6/P1PPPPPP/RNBQKBNR b KQkq - 0 1"),
    ("1.f4",  "rnbqkbnr/pppppppp/8/8/5P2/8/PPPPP1PP/RNBQKBNR b KQkq f3 0 1"),
    ("1.e3",  "rnbqkbnr/pppppppp/8/8/8/4P3/PPPP1PPP/RNBQKBNR b KQkq - 0 1"),
    ("1.Nc3", "rnbqkbnr/pppppppp/8/8/8/2N5/PPPPPPPP/R1BQKBNR b KQkq - 1 1"),
]
BATCH_ALL20_FENS = BATCH_MAIN9_FENS + [
    ("1.Nh3", "rnbqkbnr/pppppppp/8/8/8/7N/PPPPPPPP/RNBQKB1R b KQkq - 1 1"),
    ("1.Na3", "rnbqkbnr/pppppppp/8/8/8/N7/PPPPPPPP/R1BQKBNR b KQkq - 1 1"),
    ("1.h3",  "rnbqkbnr/pppppppp/8/8/8/7P/PPPPPPP1/RNBQKBNR b KQkq - 0 1"),
    ("1.f3",  "rnbqkbnr/pppppppp/8/8/8/5P2/PPPPP1PP/RNBQKBNR b KQkq - 0 1"),
    ("1.d3",  "rnbqkbnr/pppppppp/8/8/8/3P4/PPP1PPPP/RNBQKBNR b KQkq - 0 1"),
    ("1.c3",  "rnbqkbnr/pppppppp/8/8/8/2P5/PP1PPPPP/RNBQKBNR b KQkq - 0 1"),
    ("1.a3",  "rnbqkbnr/pppppppp/8/8/8/P7/1PPPPPPP/RNBQKBNR b KQkq - 0 1"),
    ("1.h4",  "rnbqkbnr/pppppppp/8/8/7P/8/PPPPPPP1/RNBQKBNR b KQkq h3 0 1"),
    ("1.g4",  "rnbqkbnr/pppppppp/8/8/6P1/8/PPPPPP1P/RNBQKBNR b KQkq g3 0 1"),
    ("1.b4",  "rnbqkbnr/pppppppp/8/8/1P6/8/P1PPPPPP/RNBQKBNR b KQkq b3 0 1"),
    ("1.a4",  "rnbqkbnr/pppppppp/8/8/P7/8/1PPPPPPP/RNBQKBNR b KQkq a3 0 1"),
]
BATCH_ROTATE_DEPTHS = ["3", "4", "6", "7/9"]

BATCH_LOCK = threading.Lock()
BATCH_STATE = {
    "running": False,
    "abort": False,
    "thread": None,
    "current_game": 0,
    "total": 0,
    "current_opening": "",
    "current_depth": "",
    "wins": 0,
    "draws": 0,
    "losses": 0,
    "total_human_moves": 0,
    "m1": 0,
    "t3": 0,
    "last_error": "",
    "status": "idle",
}


def stop_live_match():
    MATCH_STATE["stop"] = True
    MATCH_STATE["running"] = False
    return {"ok": True, "status": "stopping"}


def stop_batch_matches():
    with BATCH_LOCK:
        BATCH_STATE["abort"] = True
    stop_live_match()
    return {"ok": True, "status": "stopping"}


def get_batch_status():
    with BATCH_LOCK:
        return {k: v for k, v in BATCH_STATE.items() if k != "thread"}


def start_live_match(req: dict):
    if MATCH_STATE["running"]:
        MATCH_STATE["stop"] = True
        if MATCH_STATE["thread"] and MATCH_STATE["thread"].is_alive():
            MATCH_STATE["thread"].join(timeout=2.0)

    white = req.get("white", "human")
    white_elo = str(req.get("white_elo", "1900"))
    black = req.get("black", "stockfish")
    black_elo = str(req.get("black_elo", "1500"))
    start_fen = req.get("fen", chess.STARTING_FEN).strip() or chess.STARTING_FEN
    fast = bool(req.get("fast", True))
    delay_ms = max(0, min(5000, int(req.get("delay_ms", 600))))
    cand_limit = max(0, int(req.get("candidate_limit", 0)))

    b = chess.Board(start_fen)
    audit_file = APP_DIR / "game_audit.json"
    w_label = f"HUMAN (d{white_elo})" if white == "human" else f"{white.upper()} ({white_elo})"
    b_label = f"HUMAN (d{black_elo})" if black == "human" else f"{black.upper()} ({black_elo})"
    fixes = [f"LIVE MATCH: White = {w_label} vs Black = {b_label}"]
    log = []

    def _save(st: str, last_uci: str | None = None, extra: dict | None = None):
        global AUDIT_SNAPSHOT
        payload = {"status": st, "fen": b.fen(), "last_uci": last_uci, "fixes": list(fixes), "log": list(log)}
        if extra:
            payload.update(extra)
        with AUDIT_LOCK:
            AUDIT_SNAPSHOT = payload
        tmp_file = APP_DIR / "game_audit.json.tmp"
        tmp_file.write_text(json.dumps(payload), encoding="utf-8")
        tmp_file.replace(audit_file)

    MATCH_STATE["stop"] = False
    MATCH_STATE["running"] = True
    _save("running")

    def _worker():
        try:
            for ply in range(1, 181):
                if MATCH_STATE["stop"] or b.is_game_over(claim_draw=True):
                    break
                is_w = (b.turn == chess.WHITE)
                stype = white if is_w else black
                selo = white_elo if is_w else black_elo
                uci, san, ev_txt, top3 = _pick_match_move(b, stype, selo, fast, candidate_limit=cand_limit)
                turn_lbl = f"{'W' if is_w else 'B'}({stype[:2].upper()})"
                entry = {
                    "ply": ply,
                    "turn": turn_lbl,
                    "fen": b.fen(),
                    "uci": uci,
                    "human_san": san,
                    "fhk_san": san,
                    "eval": ev_txt,
                    "is_human": (stype == "human"),
                    "match": True,
                    "in_top3": True,
                    "top3": top3,
                }
                if stype == "human":
                    fen_now = b.fen()
                    with ENGINE.lock:
                        ENGINE.set_threads(4)
                        fr = ENGINE.search(fen_now, [], 60)
                    fhk_mv = chess.Move.from_uci(fr["bestmove"])
                    fhk_s = b.san(fhk_mv)
                    entry["fhk_san"] = fhk_s
                    entry["fhk_m1"] = (san == fhk_s)
                    entry["fhk_t2"] = (fhk_s in top3[:2])
                    entry["fhk_t3"] = (fhk_s in top3[:3])
                    entry["match"] = entry["fhk_m1"]
                    entry["in_top3"] = entry["fhk_t3"]
                    if STOCKFISH is not None:
                        with STOCKFISH.lock:
                            STOCKFISH.set_threads(2)
                            STOCKFISH.set_option("UCI_LimitStrength", "false")
                            sr = STOCKFISH.search(fen_now, [], 60)
                        sf_mv = chess.Move.from_uci(sr["bestmove"])
                        sf_s = b.san(sf_mv)
                        entry["sf_san"] = sf_s
                        entry["sf_m1"] = (san == sf_s)
                        entry["sf_t2"] = (sf_s in top3[:2])
                        entry["sf_t3"] = (sf_s in top3[:3])
                log.append(entry)
                b.push(chess.Move.from_uci(uci))
                _save("running", last_uci=uci)
                if delay_ms > 0 and not MATCH_STATE["stop"] and not b.is_game_over(claim_draw=True):
                    waited = 0.0
                    target = delay_ms / 1000.0
                    while waited < target and not MATCH_STATE["stop"]:
                        step = min(0.1, target - waited)
                        time.sleep(step)
                        waited += step
            out = b.outcome(claim_draw=True)
            if MATCH_STATE["stop"]:
                res_str = "*"
                term_str = "STOPPED"
                winner_text = f"⏹ Match Stopped after {len(log)} plies ({w_label} vs {b_label})"
                fixes.append(f"STOPPED by user after {len(log)} plies")
            elif out:
                res_str = out.result()
                term_str = out.termination.name
                if res_str == "1-0":
                    winner_text = f"🏆 WHITE WINS (1-0) — {w_label} beat {b_label} by {term_str}!"
                elif res_str == "0-1":
                    winner_text = f"🏆 BLACK WINS (0-1) — {b_label} beat {w_label} by {term_str}!"
                else:
                    winner_text = f"🤝 DRAW (1/2-1/2) — {w_label} vs {b_label} ({term_str})"
                fixes.append(f"GAME OVER: {res_str} ({term_str}) in {len(log)} plies")
            else:
                res_str = "*"
                term_str = "MAX_PLIES"
                winner_text = f"⏱️ MAX PLIES REACHED ({len(log)} plies)"
                fixes.append(f"MAX PLIES REACHED ({len(log)} plies)")
            _save("done", last_uci=log[-1]["uci"] if log else None, extra={
                "result": res_str, "termination": term_str, "winner_text": winner_text
            })

            # Save full match record (JSON + PGN) for post-game review & discussion
            if log:
                pgn_game = chess.pgn.Game()
                pgn_game.headers["Event"] = "FHK Analyzer Match Arena"
                pgn_game.headers["White"] = w_label
                pgn_game.headers["Black"] = b_label
                pgn_game.headers["Result"] = res_str
                if start_fen != chess.STARTING_FEN:
                    pgn_game.setup(chess.Board(start_fen))
                node = pgn_game
                for entry in log:
                    node = node.add_variation(chess.Move.from_uci(entry["uci"]))
                ts = time.strftime("%Y%m%d_%H%M%S")
                mid = f"match_{ts}_{white}_vs_{black}"
                record = {
                    "id": mid,
                    "timestamp": ts,
                    "white": w_label,
                    "black": b_label,
                    "result": res_str,
                    "termination": term_str,
                    "total_plies": len(log),
                    "start_fen": start_fen,
                    "final_fen": b.fen(),
                    "pgn": str(pgn_game),
                    "moves": log,
                }
                (MATCHES_DIR / f"{mid}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
                summary = {
                    "id": mid, "timestamp": ts, "white": w_label, "black": b_label,
                    "result": res_str, "termination": term_str, "total_plies": len(log),
                }
                with (MATCHES_DIR / "index.jsonl").open("a", encoding="utf-8") as mf:
                    mf.write(json.dumps(summary) + "\n")
        except Exception as exc:
            fixes.append(f"Match error: {exc}")
            _save("done", last_uci=log[-1]["uci"] if log else None)
        finally:
            MATCH_STATE["running"] = False

    t = threading.Thread(target=_worker, daemon=True)
    MATCH_STATE["thread"] = t
    t.start()
    return {"ok": True, "white": w_label, "black": b_label}


def start_batch_matches(req: dict):
    with BATCH_LOCK:
        old_t = BATCH_STATE.get("thread")
        if BATCH_STATE["running"]:
            BATCH_STATE["abort"] = True
    stop_live_match()
    if old_t and old_t.is_alive():
        old_t.join(timeout=3.0)

    total = max(1, min(100, int(req.get("count", 20))))
    op_mode = str(req.get("opening_mode", "all20"))
    d_mode = str(req.get("depth_mode", "fixed"))
    swap_sides = bool(req.get("swap_sides", False))
    base_white = str(req.get("white", "human"))
    base_white_elo = str(req.get("white_elo", "4"))
    base_black = str(req.get("black", "stockfish"))
    base_black_elo = str(req.get("black_elo", "full"))
    base_fen = str(req.get("fen", chess.STARTING_FEN)).strip() or chess.STARTING_FEN
    delay_ms = max(0, min(5000, int(req.get("delay_ms", 0))))
    cand_limit = max(0, int(req.get("candidate_limit", 0)))

    with BATCH_LOCK:
        BATCH_STATE.update({
            "running": True,
            "abort": False,
            "current_game": 0,
            "total": total,
            "current_opening": "",
            "current_depth": "",
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "total_human_moves": 0,
            "m1": 0,
            "t3": 0,
            "last_error": "",
            "status": "running",
        })

    def _batch_worker():
        try:
            for g in range(total):
                with BATCH_LOCK:
                    if BATCH_STATE["abort"]:
                        break
                swap = swap_sides and (g % 2 == 1)
                w_type = base_black if swap else base_white
                b_type = base_white if swap else base_black
                w_depth = BATCH_ROTATE_DEPTHS[g % 4] if d_mode == "rotate4" else base_white_elo
                b_depth = BATCH_ROTATE_DEPTHS[g % 4] if d_mode == "rotate4" else base_black_elo
                w_elo = w_depth if w_type == "human" else (base_black_elo if swap else base_white_elo)
                b_elo = b_depth if b_type == "human" else (base_white_elo if swap else base_black_elo)

                op_label = "Start/Cur"
                g_fen = base_fen
                if op_mode == "main9":
                    op_label, g_fen = BATCH_MAIN9_FENS[g % len(BATCH_MAIN9_FENS)]
                elif op_mode == "all20":
                    op_label, g_fen = BATCH_ALL20_FENS[g % len(BATCH_ALL20_FENS)]

                with BATCH_LOCK:
                    BATCH_STATE["current_game"] = g + 1
                    BATCH_STATE["current_opening"] = op_label
                    BATCH_STATE["current_depth"] = w_depth if d_mode == "rotate4" else ""

                start_live_match({
                    "white": w_type,
                    "white_elo": w_elo,
                    "black": b_type,
                    "black_elo": b_elo,
                    "fen": g_fen,
                    "fast": False,
                    "delay_ms": delay_ms,
                    "candidate_limit": cand_limit,
                })
                mt = MATCH_STATE.get("thread")
                if mt:
                    mt.join()

                with AUDIT_LOCK:
                    snap = dict(AUDIT_SNAPSHOT or {})
                log_items = snap.get("log", [])
                hm = [x for x in log_items if x.get("is_human")]
                res = snap.get("result", "*")
                with BATCH_LOCK:
                    BATCH_STATE["total_human_moves"] += len(hm)
                    BATCH_STATE["m1"] += sum(1 for x in hm if x.get("match"))
                    BATCH_STATE["t3"] += sum(1 for x in hm if x.get("in_top3"))
                    if res == "1/2-1/2":
                        BATCH_STATE["draws"] += 1
                    elif (res == "1-0" and w_type == "human") or (res == "0-1" and b_type == "human"):
                        BATCH_STATE["wins"] += 1
                    elif res in ("1-0", "0-1"):
                        BATCH_STATE["losses"] += 1
        except Exception as exc:
            with BATCH_LOCK:
                BATCH_STATE["last_error"] = str(exc)
        finally:
            with BATCH_LOCK:
                aborted = BATCH_STATE["abort"]
                BATCH_STATE["running"] = False
                BATCH_STATE["status"] = "stopped" if aborted else "done"

    bt = threading.Thread(target=_batch_worker, daemon=True)
    with BATCH_LOCK:
        BATCH_STATE["thread"] = bt
    bt.start()
    return get_batch_status()


class AppHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            html = (APP_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if path == "/api/health":
            self._send_json(200, {"ok": True, "engine": str(ENGINE_PATH)})
            return
        if path == "/api/matches":
            idx_file = MATCHES_DIR / "index.jsonl"
            items = [json.loads(line) for line in idx_file.read_text(encoding="utf-8").splitlines() if line.strip()] if idx_file.exists() else []
            self._send_json(200, {"matches": list(reversed(items))})
            return
        if path == "/api/batch/status":
            self._send_json(200, get_batch_status())
            return
        if path == "/api/game_audit":
            with AUDIT_LOCK:
                if AUDIT_SNAPSHOT is not None:
                    self._send_json(200, AUDIT_SNAPSHOT)
                    return
            audit_file = APP_DIR / "game_audit.json"
            if audit_file.exists():
                try:
                    self._send_json(200, json.loads(audit_file.read_text(encoding="utf-8")))
                except Exception:
                    self._send_json(200, {"log": [], "fixes": [], "status": "running"})
            else:
                self._send_json(200, {"log": [], "fixes": [], "status": "running"})
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            fen = req.get("fen", chess.STARTING_FEN).strip()

            if path == "/api/legal_moves":
                self._send_json(200, get_legal_moves_info(fen))
            elif path == "/api/bot_move":
                mt = int(req.get("movetime_ms", 600))
                threads = int(req.get("threads", 2))
                self._send_json(200, play_bot_move(fen, movetime_ms=mt, threads=threads))
            elif path == "/api/human_system":
                max_cand = int(req.get("max_candidates", 10))
                cand_lim = int(req.get("candidate_limit", 0))
                self._send_json(200, human_brain.run_human_system(chess.Board(fen), max_candidates=max_cand, candidate_limit=cand_lim))
            elif path == "/api/analyze_all":
                mode = req.get("mode", "standard")
                threads = int(req.get("threads", 4))
                human_elo = str(req.get("human_elo", "1900"))
                self._send_json(200, analyze_all_legal_moves(fen, mode=mode, threads=threads, human_elo=human_elo))
            elif path == "/api/match/start":
                self._send_json(200, start_live_match(req))
            elif path == "/api/match/stop":
                self._send_json(200, stop_live_match())
            elif path == "/api/batch/start":
                self._send_json(200, start_batch_matches(req))
            elif path == "/api/batch/stop":
                self._send_json(200, stop_batch_matches())
            else:
                self._send_json(404, {"error": "Not found"})
        except ValueError as exc:
            self._send_json(400, {"error": f"Invalid input: {exc}"})
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--port":
        PORT = int(sys.argv[2])
    server = http.server.ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"FHK All-Legal-Moves Analyzer running at http://{HOST}:{PORT}", flush=True)
    server.serve_forever()
