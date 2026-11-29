# Human Chess Training Manual — Variant 4: Depth 7/9 (Strong)

> **Ye guide kis ke liye hai?**
> Maan lo aapko chess me sirf piece movement aata hai, lekin aap **Master-level deep thinking (`Depth 7/9`)** seekhna chahte hain. Ye hamara sabse strong Human Rules variant hai — jo opening/middlegame me **7-Ply se 9-Ply (3.5 se 4.5 moves aage)** aur endgame me **9-Ply (4.5 moves aage)** calculate karta hai, 100% insaani principles par (0% Maia).

---

## 1. Variant Profile: `Depth 7/9 (Strong)` Kya Hai?

| Property | Value | Iska Insaani Matlab |
|---|---|---|
| **Speed / Style** | Deep & Clinical (`~2–3s / move`) | Classical / Slow game / Deep analysis |
| **Stage 3A (Scanning)** | **3-Ply** (Endgame me **4-Ply**) | Poore board par Top 45 moves ka quick tactical filter |
| **Stage 3B (Main Check)** | **7-Ply** (Endgame me **9-Ply**) | Top 14 moves ko **3.5 moves** (Endgame me **4.5 moves**) aage calculate karna |
| **Stage 3C (Close Tie-Break)** | **9-Ply** (Top 3 moves agar 8cp ke andar hon) | Sabse tight Top-3 ties ko **4.5 moves** aage tak solve karna |
| **Maia Dependency** | **0%** | 100% insaani rules + deep calculation |

---

## 2. Basic Concepts (Bilkul Shuruat Se)

1. **Piece Values**: Pawn = `1`, Knight = `3.2`, Bishop = `3.3`, Rook = `5`, Queen = `9.5`.
2. **Ply vs Move**:
   - **7-Ply** = Aap -> Opp -> Aap -> Opp -> Aap -> Opp -> Aap (aapki 4th chaal tak dekhna!).
   - **9-Ply** = 4.5 full moves — is depth par almost har hidden tactical trap, back-rank mate, aur deep endgame zugzwang saaf dikh jaata hai.
3. **Center (`e4, d4, e5, d5`)**, **LPDO (Hanging pieces)**, **Pin**, **Fork**, **Castling**, **Open File**, **Prophylaxis** — ye sab aapke calculation ko sahi disha dete hain taake aapko 30-40 moves nahi, sirf **3-5 best candidate moves** hi deep calculate karne padein!

---

## 3. Master-Level Tree Pruning (Insaan 9-Ply Kaise Calculate Karta Hai?)

Ek insaan computer ki tarah 1 lakh positions nahi ginta! Insaan **Candidate Move Funnel** use karta hai (bilkul `Depth 7/9` ki tarah):
1. **Step A (Quick 3-Ply Filter)**: Saari 30-40 legal moves me se pehle safety aur forcing rules se sirf **Top 14** achhi moves chhant lein.
2. **Step B (Deep 7-Ply Calculation — Endgame me 9-Ply)**: In Top 14 moves par 3.5 moves aage tak calculation karein.
3. **Step C (9-Ply Verification on Top 3)**: Jo 2-3 moves sabse close (`8cp` ke andar) niklein, unpar **4.5 moves (`9-Ply`)** aage jaakar opponent ke sabse tough defensive replies check karein (**Falsification-First**).

---

## 4. 4-Step Master Checklist (`Depth 7/9`)

### STEP 1: Safety & Blunder Check (Zero Tolerance)
1. **LPDO (Loose Pieces)**: Undefended piece ko attack me mat chhodein; opponent ke pichle threat ko pehle address karein.
2. **King Exposure & Shield**: Castled King ke aage `f/g/h` pawns bina wajah mat dhakein; opponent ko 2+ safe checks dene wali moves hata dein.
3. **Pin Trap (`-160cp` danger)**: Agar aapka `f3`/`f6` Knight pinned hai, toh `Nxf6+`/`Nxf3+` check dekar Queen ki file mat kholein.
4. **No Passive Back-Rank Retreat**: Minor pieces ko bina attack ke back rank par wapas mat le jayein.

### STEP 2: Forcing Moves First (CCT)
1. **Checks (`+`)** -> **Winning Captures (`SEE > 0`)** -> **Central Tension Captures (`cxd5`, `cxd4`, `exd5`, `SEE >= 0`)** -> **Forks / Direct Threats**.
2. **Falsification-First Rule**: Agar koi forcing check/sacrifice achanak `+0.50` ya zyada jeet raha dikhe, toh turant ruk kar opponent ka **sabse ganda defensive reply** dhoondhein — kai baar brilliant dikhne wala sacrifice ek reply se fail ho jaata hai!

### STEP 3: Positional & Opening Principles
1. **Move 1 Center Anchor**: Black se `1. e4 -> 1...e5`, `1. d4 -> 1...d5`, aur `1. e3 -> 1...e5/d5`.
2. **Development & Castling**: Back-rank minor pieces jaldi nikalein, `O-O` ko priority dein (`+5.5cp`), aur `LongDiag` (`Bg2/Bb2`) fianchetto use karein.
3. **Opening Discipline**: `EarlyWingPawn` (`a3/h3/a4/h4`), `KnightOnRim` (`Na3/Nh3`), `QueenEarly`, `QueenBlocksDiag` (`Qd3/Qe3`), aur `DoubledPawn` se bachein.
4. **Worst-Placed Piece & Open Rook**: Apne sabse inactive piece ko improve karein, aur Rooks ko open/semi-open file par rakhein.
5. **Endgame King & Pawn Activity**: Endgame me King ko center me laayein aur passed pawns ko push karein (9-Ply calculation se promotion races check karein).

### STEP 4: Top 3 -> #1 Master Tie-Breaker (`9-Ply`)
1. **Prophylaxis**: Opponent ke best plan ko pehle hi fail kar dein.
2. **Pawn-Control Override**: Pawn se attacked piece ko safe square par bachayein.
3. **Bishop Pin**: Safe `Bg5/Bb5` pin lagayein.
4. **7th-Rank Rook**: Rook ko opponent ki 7th/2nd rank par ghusayein.
5. **Clinical Conversion & No Repetition**: Jab `+1.50`+ winning hon, toh pieces trade karein aur galti se **3-fold repetition draw** mat hone dein!

---

## 5. Master Training Routine (`Depth 7/9`)
1. UI me **`Depth 7/9 (Strong)`** select karein aur **`Stockfish 19` (`1900–2500 ELO`)** ya **`FHK Engine (Full Strength)`** ke khilaf matches dekhein.
2. Har critical position par pause karke **3 Candidate Moves** chunein, un par **3.5–4.5 moves aage** calculate karein, aur check karein ke aapka #1 aur `Depth 7/9` ka #1 match karta hai ya nahi!

---

## 6. Optional Bonus: Static Candidate Selection Funnel (33 -> 12–15 -> 5)
1. **Saves Threatened / Pawn-Attacked Piece (`+65`)**: Undefended piece **ya opponent ke pawn se attacked piece** ko safe square par bachayein.
2. **Forcing CCT**: Checks, sound captures (`SEE >= 0`), central captures, forks.
3. **Enemy Open-Area Incursion Prophylaxis**: Opponent ke `N/B/R/Q` agle move me kin open squares par aakar threat de sakte hain, un squares ko control/block karein.
4. **Castling + Minor Dev + Central Pawns** (`O-O`, `c4/c5`, `e3/d3/c3/b3`, no `Na3/Nh3`).
5. **Note**: UI me `Depth 7/9 (Strong)` + `Cands: All (Off)` default hai (`96.7%` Top-3), aur human practice ke liye `Cands: Top 12 / 15` optional toggle diya hai.
- **Latest Update**: `UndevelopedMinor` tie-break `+2.5cp` par tune kiya; `Depth 7/9` ne latest `Depth 3` game ke saare inspected misses (`Ply 16, 34, 40, 80, 82`) par `5/5 (100%)` Top-3 hit kiya.
- **Top-5 Funnel & Endgame Stability Update**: `Cands: Top 5` (`pre_cap=30 -> d=4`) aur **endgame `Stage 3C` (`10-Ply`)** tie-break add kiya gaya hai taake endgame variance minimum rahe.
- **Verified `pre30 -> d4` Funnel Matchrates (`1. d4` 60-Ply)**: `Top 5 = 95.0%` (`98.3%` in pool), `Top 8 = 98.3%`, `Top 12 = 100.0%`, `Top 15 = 100.0%`.
- **Maneuver Rules Added (`+3.4%` Top-3 / `+3.3%` Top-5)**: Knight Outpost & 1-hop Rerouting (`Maneuver:KnightOutpost` / `KnightReroute`), Bad Bishop Activation (`Maneuver:BishopActivate`), aur Open-File Rook Doubling (`Maneuver:RookDouble`).
- **Zero-Optimistic-Bias Parity (`3/5 -> 7/9 -> 9/11`)**: Har stage opponent ke jawab par khatam hota hai, aur `pre24 -> d5` candidate funnel bhi zero-bias hai.
- **Tactical Swing & Repetition Fix**: `>= 25cp` swing par auto `Stage 3C` (`9/11-Ply`) aur `>= +15cp` par `-20cp` repetition avoidance saare variants ke saath `Depth 7/9` me bhi active hai.
- **Candidate Funnel Fix (`pre_cap=45 -> 3-Ply -> Top 16 -> 5-Ply`)**: Quiet middlegame breaks (`Ply 33 g4`, `Ply 47 c3`) ab `Cands: Top 5/8` me bhi `#1` par aati hain!
- **Contradicting-Rule Fix (`Develop +0.4cp` on exact ties)**: `Ply 1 (e4 -> #1)` aur central/developing moves `#1` par lock rehti hain.
