# Human Chess Training Manual — Variant 3: Depth 6 (Balanced)

> **Ye guide kis ke liye hai?**
> Ye guide un logon ke liye hai jinhone chess ke sirf piece moves seekhe hain aur ab **balanced tournament-style thinking (`Depth 6`)** seekhna chahte hain — jahan opening, middlegame, aur **deep endgame (8-Ply)** teeno me solid accuracy milti hai, 100% insaani logic ke saath (0% Maia).

---

## 1. Variant Profile: `Depth 6 (Balanced)` Kya Hai?

| Property | Value | Iska Insaani Matlab |
|---|---|---|
| **Speed / Style** | Balanced (`~1.5–2.0s / move`) | Classical / Tournament rapid thinking |
| **Stage 3A (Scanning)** | **4-Ply** | Poore board par Top 20 moves ko 2 moves aage scan karna |
| **Stage 3B (Main Check)** | **6-Ply** (Endgame me **8-Ply**) | Middlegame me 3 moves aage; **Endgame me poore 4 moves aage!** |
| **Stage 3C (Close Tie-Break)** | **8-Ply** (Top 3 moves agar 10cp ke andar hon) | Top 3 ke beech sabse gehra 4-move calculation |
| **Maia Dependency** | **0%** | Pure human rules + deep calculation |

---

## 2. Basic Concepts Recap (Zero Se)

1. **Piece Values**: Pawn = `1`, Knight = `3.2`, Bishop = `3.3`, Rook = `5`, Queen = `9.5`.
2. **Ply vs Move**:
   - **4-Ply** = 2 full moves.
   - **6-Ply** = 3 full moves (Aap -> Opp -> Aap -> Opp -> Aap -> Opp).
   - **8-Ply** = 4 full moves — itni depth me lagbhag har 2-3 move ka tactic, skewer, aur endgame pawn race dikh jaata hai!
3. **Center Control (`e4, d4, e5, d5`)**: Beech ke 4 squares par control = pieces ki maximum power.
4. **LPDO (Loose Pieces Drop Off)**: Undefended piece hamesha danger me rehta hai.
5. **Endgame Transition**: Jab Queens board se chali jayein ya har side ke paas sirf 1-2 bade pieces bachein, toh **King ko chhupana band karein** — ab **King ek fighting piece hai** aur center ki taraf chalna chahiye!

---

## 3. Depth 6 (Balanced) Me Kya Special Hai?

- **`Depth 4` se fark**:
  1. `Stage 3B` me ye **Top 20 moves** (instead of 18) ko `6-Ply` par check karta hai — matlab koi tricky positional move bhi miss nahi hota.
  2. **Endgame me 8-Ply (`Stage 3B = 8`)**: Endgame me pieces kam hote hain, isliye ek insaan aasani se **4 moves (8-Ply)** aage tak calculate kar sakta hai (kaunsa pawn pehle Queen banega, King opposition, Rook cutoff).

---

## 4. 4-Step Human Thinking Checklist (`Depth 6`)

### STEP 1: Safety & Blunder Check (4-Ply Verification)
Har candidate move par pehle ye 5 red flags check karein:
1. **Direct Threat Defense**: Opponent ki pichli chaal ne kya threaten kiya?
2. **Hanging Piece Check**: Koi Knight, Bishop, Rook, ya Queen undefended + attacked toh nahi chhod rahe?
3. **King Exposure**: Kya aapki move opponent ko `2+ safe checks` deti hai?
4. **King-Shield Discipline**: Castling ke baad King ke samne wale pawns (`f2/g2/h2` ya `f7/g7/h7`) ko bina tactical reason ke mat hilayein.
5. **Back-Rank Retreat Avoid**: Minor pieces (`N/B`) ko bina attack ke wapas 1st/8th rank par mat bhejein.

### STEP 2: Forcing Moves (CCT Rule)
1. **Checks (`+`)**: Safe checks sabse pehle check karein (aur agar koi check/capture `+50cp` jeet raha dikhe, toh **Falsification-First**: 6-ply aage check karein ke ye sacrifice jhoota toh nahi!).
2. **Winning Captures (`SEE > 0`)**: Muft ya fayde wale captures.
3. **Central Captures (`cxd5`, `cxd4`, `exd5`)**: Center squares (`e4, d4, e5, d5`) par equal-or-better (`SEE >= 0`) captures ko Top 3 me lock karein.
4. **Double Attacks / Forks**: Ek move se 2 targets par hamla.

### STEP 3: Positional & Opening Mastery
1. **Center & Move-1 Anchor**: Black se `1. e4 -> 1...e5`, `1. d4 -> 1...d5`, aur `1. e3 -> 1...e5/d5`.
2. **Development & Castling**:
   - Back-rank Knights/Bishops ko active karein (`UndevelopedMinor`).
   - Castling (`O-O`) ko priority dein (`+5.5cp` tie-break).
   - **Worst-Placed Piece Rule**: Board ka sabse inactive piece (jaise corner Rook ya blocked Bishop) game me laayein.
3. **Opening Discipline**:
   - `EarlyWingPawn` (`a3/h3/a4/h4` jab minor pieces baaki hon), `KnightOnRim` (`Na3/Nh3`), `QueenEarly`, `QueenBlocksDiag` (`Qd3/Qe3`), aur `DoubledPawn` se bachein.
4. **Middlegame Alignment**:
   - Rooks ko open/semi-open file par rakhein (`OpenRook`).
   - **Endgame Rule**: Endgame shuru hote hi **King aur Pawns** ko activate karein (King ko center ki taraf laayein, passed pawns ko aage badhayein).

### STEP 4: 8-Ply Tie-Break (Top 3 -> #1)
Jab Top 3 moves ke beech `<= 10cp` ka farq ho, toh **4 moves (8-Ply)** aage soch kar in rules se #1 chunein:
1. **Prophylaxis**: Opponent ke agle threat ko rokna.
2. **Bishop Pin**: Safe square se `Bg5` / `Bb5` pin.
3. **7th-Rank Rook Invasion**: Rook ko opponent ke 7th/2nd rank par le jaana.
4. **Favorable Endgame / Clinical Trade**: Agar aap `+1.50` ya zyada winning hain, toh pieces exchange karke winning endgame me jayein (lekin winning position me **3-fold repetition draw** se hamesha bachein!).

---

## 5. Training Routine (`Depth 6`)
1. Analyzer UI me **`Depth 6 (Balanced)`** select karein.
2. Middlegame positions me **3 moves (6-Ply)** aur Endgame positions me **4 moves (8-Ply)** aage calculate karne ki aadat daalein.
3. Har move ke baad `Human Brain` ke `Reasons` aur `Expected Reply` ko apni calculation se match karein.

---

## 6. Optional Bonus: Static Candidate Selection Funnel (33 -> 12–15 -> 5)
1. **Saves Threatened / Pawn-Attacked Piece (`+65`)**: Undefended piece **ya opponent ke pawn se attacked piece** ko safe square par le jaane wali moves pehle chunein.
2. **Forcing CCT**: Safe checks, sound captures, central tension captures, forks.
3. **Enemy Open-Area Incursion Prophylaxis**: Opponent ke `N/B/R/Q` agle move me kin open squares par aakar threat de sakte hain, unhe block/control karein.
4. **Castling + Minor Dev + Central Pawns** (no `Na3/Nh3`, no early Queen/flank flood).
5. **1-Ply Glance -> Top 5 Finalists**: `Top 12–15` (`94.8%–97.0%` recall) par 1-Ply glance se **Top 5** nikal kar `Depth 6` (`6/8-Ply`) lagayein. (UI me `Cands: All (Off)` default hai, `Top 5 / 8 / 12 / 15` optional hai.)
- **Latest Update**: `UndevelopedMinor` tie-break ko `+2.5cp` par tune kiya taake opening development (`move <= 10`) hamesha prioritize rahe.
- **Top-5 Funnel & Endgame Stability Update**: `Cands: Top 5` (`pre_cap=30 -> d=4`) aur **endgame `Stage 3C` (`9-Ply`)** tie-break add kiya gaya hai.
- **Verified `pre30 -> d4` Funnel Matchrates (`1. d4` 60-Ply)**: `Top 5 = 95.0%` (`98.3%` in pool), `Top 8 = 98.3%`, `Top 12 = 100.0%`, `Top 15 = 100.0%`.
- **Maneuver Rules Added (`+3.4%` Top-3 / `+3.3%` Top-5)**: Knight Outpost & 1-hop Rerouting (`Maneuver:KnightOutpost` / `KnightReroute`), Bad Bishop Activation (`Maneuver:BishopActivate`), aur Open-File Rook Doubling (`Maneuver:RookDouble`).
- **Zero-Optimistic-Bias Parity (`3 -> 7 -> 9`, Endgame `3 -> 9 -> 9`)**: `Stage 3A=3, 3B=7 (Top 16), 3C=9` par shift kiya — `1. d4` 30-ply par **`Top 3 = 93.3%`, `Top 5 = 96.7%`** verified!
- **Tactical Swing & Repetition Fix (`1. d4` 30-Ply Verified)**: `>= 25cp` swing par auto `Stage 3C` (`9-Ply`) aur `>= +15cp` par `-20cp` repetition avoidance add kiya — `Depth 6` ab **`#1 = 63.3%`, `Top 3 = 90.0%`, `Top 5 = 96.7%`**!
- **Candidate Funnel Fix (`pre_cap=45 -> 3-Ply -> Top 16 -> 5-Ply`)**: Quiet Rook lifts (`Ply 73 Ra2`) ab `Cands` filter me `#2` par lock hoti hain!
- **Contradicting-Rule Fix (`Develop +0.4cp` on exact ties)**: Minor development tie-break ab `>1cp` search differences ko override nahi karta.
