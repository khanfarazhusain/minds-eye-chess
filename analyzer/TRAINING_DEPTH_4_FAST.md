# Human Chess Training Manual — Variant 2: Depth 4 (Fast)

> **Ye guide kis ke liye hai?**
> Maan lo aapko chess me sirf ye pata hai ke **mohre (pieces) kaise chalte hain**. Ye manual aapko bilkul basic se sikhayega ke **Depth 4 (Fast)** variant ke saath ek insaan kaise soche, calculate kare, aur **all 20 White openings par 90.3% Top-3 (`94.3% Top-4`, `98.3% Top-6`)** accuracy ke saath khele — bina kisi Maia ya external engine ke!

---

## 1. Variant Profile: `Depth 4 (Fast)` Kya Hai?

| Property | Value | Iska Insaani Matlab |
|---|---|---|
| **Speed / Style** | Fast & Sharp (`~1.2–1.5s / move`) | Standard rapid / serious casual play |
| **Stage 3A (Scanning)** | **4-Ply** | Apni chaal -> Opponent -> Aap -> Opponent (poore 2 moves aage dekhna) |
| **Stage 3B (Main Check)** | **6-Ply** (Endgame me **7-Ply**) | Top 18 moves ko poore 3 moves aage tak verify karna |
| **Stage 3C (Close Tie-Break)** | **8-Ply** (Top 6 moves agar 12cp ke andar hon) | Jab Top moves 0.12 pawn ke andar hon, toh 4 moves aage tak calculate karna |
| **Maia Dependency** | **0%** | 100% insaani rules + calculation |
| **Verified Benchmark** | **90.3% Top-3** (`542/600` across all 20 White openings × 30 plies; `1. c4` = **100%**) | Har opening me Top-3 almost locked rehti hai |

---

## 2. Basic Concepts (Agar Sirf Piece Movement Aata Hai)

1. **Piece Values**: Pawn = `1`, Knight = `3.2`, Bishop = `3.3`, Rook = `5`, Queen = `9.5`.
2. **Ply vs Move**: 1 Ply = ek side ki ek chaal. **4-Ply** = 2 moves (aap + opponent + aap + opponent). **6-Ply** = 3 full moves. **8-Ply** = 4 full moves.
3. **Center (`e4, d4, e5, d5`)**: Board ka dil. Opening me apni pawns aur pieces se center par kabza karna sabse zaroori hai.
4. **Hanging Piece (LPDO)**: Bina protection wala piece. Agar aapke piece ko koi defend nahi kar raha, toh opponent tactic se use maar sakta hai.
5. **SEE (Static Exchange Evaluation)**: Agar ek square par 2-3 pieces lad rahe hain, toh ginti karna ke aakhir me kiska fayda hoga (e.g. Pawn se Knight maarna = winning capture; Queen se defended Pawn maarna = losing blunder).
6. **Pin, Fork & Skewer**:
   - **Pin**: Piece hil nahi sakta kyunki peeche King/Queen hai (`Bg5` vs `Nf6` aur `Qd8`).
   - **Fork**: Ek move se 2 targets par attack.
7. **Castling (`O-O`)**: King ko safe side par le jaana aur Rook ko center ke liye free karna.
8. **Prophylaxis**: Opponent ka agla best idea pehle hi samajh kar rok dena.

---

## 3. Depth 4 (Fast) Me Kya Khaas Hai? (Depth 3 Se Kya Farq Hai?)

`Depth 3` me aap `3 -> 5 -> 7` ply dekhte the. **`Depth 4`** me aap **ek extra ply** (`4 -> 6 -> 8`) dekhte hain:
- **4-Ply Scan (`Stage 3A`)**: Aap sirf apni chaal aur opponent ka jawab nahi dekhte — aap ye bhi dekhte hain ke **aapke jawab ke baad opponent kya karega**. Isse **even-ply trap** (koi hidden tactic 2 moves baad) turant pakad me aata hai!
- **Top 6 Tie-Break (`Stage 3C` at 8-Ply)**: Kai baar `#4`, `#5`, ya `#6` move pehle 2 moves me thodi shant lagti hai, lekin 4 moves (`8-Ply`) baad best nikalti hai. `Depth 4` me hum closely tied **Top 6** moves ko check karte hain!

---

## 4. Step-by-Step Human Decision System (`Depth 4`)

### STEP 1: Safety & Blunder Filter (Sabse Pehle Gandi Moves Nikalo)
Apne dimaag me 4-5 candidate moves laane ke baad sabse pehle check karein:
1. **Opponent Threat Neutralization**: Kya opponent ne pichli chaal me kuch threat diya hai (mate, fork, hanging piece)? Agar haan, toh pehle use solve karein.
2. **No Hanging Pieces (`Checklist:HangingMoved`)**: Apne Knight, Bishop, Rook, ya Queen ko aise square par mat rakhein jahan wo undefended ho aur opponent ke attack me aa jaye. *(Note: Central pawn breaks jaise Queen's Gambit `c4` par ye penalty nahi lagti kyunki wo temporary pawn sacrifice/tension hoti hai.)*
3. **King Exposure (`Checklist:KingExposure`)**: Aisi chaal mat chalein jo opponent ko aapke King par **2 ya zyada safe checks** dene ka rasta khol de.
4. **Castled King Shield (`RedFlag:KingShieldPush`)**: Castling ke baad `f/g/h` (ya `a/b/c`) ke shield pawns ko bina direct attack ke mat hilayein.
5. **Back-Rank Retreat Avoid (`RedFlag:PassiveRetreat`)**: Bina kisi attack ke apne Knight ya Bishop ko wapas back rank (`1st`/`8th` rank) par mat bhejein. *(Lekin agar Queen ko center `d4` se safe square `d3` par laana ho, toh wo galat nahi hai!)*

### STEP 2: Forcing Moves (CCT Rule)
1. **Checks (`+`)**: Har legal check ko calculate karein (4-ply tak) — par **Falsification-First** yaad rakhein: agar check ya capture `+0.5` pawn se zyada achha dikhe, toh 6-ply tak verify karein ke aage koi trap toh nahi!
2. **Winning Captures (`SEE > 0`)**: Jahan material gain ho raha ho.
3. **Central Captures (`Checklist:CentralCapCCT`)**: Agar `e4, d4, e5, d5` par pawn tension hai (jaise `cxd5`, `cxd4`, `exd5`) aur trade equal ya better (`SEE >= 0`) hai, toh ise **Top 3 me lock** karein.
4. **Forks & Direct Attacks**: Ek move se 2 targets ya bade piece par hamla.

### STEP 3: Opening & Positional Mastery Rules
1. **Move 1 Center Anchor (Black)**: `1. e4 -> 1...e5`, `1. d4 -> 1...d5`, aur `1. e3 -> 1...e5/d5` ko strong priority dein.
2. **Castling (`O-O`) High Priority (`+5.5cp` tie-break)**: Jab evaluation kareeb ho, Castling ko silent pawn moves par hamesha upar rakhein.
3. **Minor Piece Development (`UndevelopedMinor`)**:
   - Opening (`move <= 10`) me jo Knights/Bishops abhi bhi back rank par baithe hain, unhe active karein.
   - **Fianchetto (`LongDiag`)**: Agar Bishop `g2/b2` (`g7/b7`) par lambe diagonal par ja sakta hai, toh use priority dein.
4. **4 Opening Mistakes Jinhe Eliminate Karna Hai**:
   - **Early Wing Pawns (`a3, a4, h3, h4`)**: Jab minor pieces develop karne baaki hon (`undev >= 1` for `a3/h3`, `undev >= 2` for `a4/h4`), bina attack ke kinare ke pawns mat dhakein.
   - **Knight on Rim (`Na3, Nh3, Na6, Nh6`)**: Ghode ko edge par mat bhejein jab tak capture/check na ho.
   - **Queen Early / Queen Blocks Diagonal**: Opening me Queen ko jaldi mat nikalein, aur `d3/e3` (`d6/e6`) par rakh kar apne Bishop ka rasta mat rokein.
   - **Doubled Pawns**: Bina capture ke apne hi pawns ko ek file par double mat karein.
5. **Open File Rooks (`Flex:OpenRook`)**: Rooks ko bina apne pawn wali files par le jayein.

### STEP 4: Top 3 -> #1 Tie-Breaker (Close Moves Me Best Kaise Chunein)
Jab 2-3 moves ke evaluation lagbhag barabar (`6cp` ke andar) hon:
1. **Pawn-Control Override**: Agar aapka koi piece opponent ke pawn se attacked hai aur ek safe square par ja sakta hai, toh use bachayein.
2. **Bishop Pin (`Bg5/Bb5`)**: Safe square se opponent ke Knight ko pin karna.
3. **Prophylaxis**: Opponent ke agle threat wale square ko control karna.
4. **7th Rank Rook / Open File**: Rook ko opponent ke camp (7th/2nd rank) me ghusana.
5. **Clinical Conversion**: Agar aap `+1.50` ya zyada aage hain, toh captures/trades ko prefer karein taake opponent counterplay na bana sake.

---

## 5. Daily Training Drill (`Depth 4`)
1. UI me **`Depth 4 (Fast)`** select karein aur **`FHK Engine (Full Strength)`** ke khilaf match lagayein.
2. Har move par pehle khud **2 moves (4-Ply)** aage calculate karein, phir **Step 1 -> Step 3** se gandi moves hata kar **Top 3** banayein.
3. Close ties me **3–4 moves (6–8 Ply)** aage dekh kar #1 chunein.

---

## 6. Optional Bonus: 33 Legal Moves Me Se Sirf Top 12–15 Candidates Kaise Chhantein?
1. **Saves Threatened / Pawn-Attacked Piece (`+65`)**: Undefended piece bachayein, **aur agar koi piece (chahe defended ho!) opponent ke pawn se attacked hai**, toh uske safe escape squares (`Bb8`, etc.) ko zaroor candidates me rakhein.
2. **Forcing CCT**: Checks, sound captures (`SEE >= 0`), central captures (`cxd5/cxd4`), forks.
3. **Enemy Open-Area Incursion Prophylaxis**: Dushman ke pieces agle move me kin open squares par aakar aapke pieces ko threat de sakte hain, un squares ko control/block karne wali moves chunein.
4. **Castling + Minor Dev + Solid Center Pawns** (`O-O`, `c4/c5`, `e3/d3/c3/b3`, no `Na3/Nh3`).
5. **1-Ply Glance**: In `12–15` (`95–97%` recall) me se **Top 5** chhant kar unhi par `Depth 4` lagayein (`Cands` dropdown me optional `Top 5 / 8 / 12 / 15` available hai).
- **Latest Update**: `UndevelopedMinor` tie-break ko `+2.5cp` par tune kiya taake opening development (`move <= 10`) early pawn pushes par priority banaye rakhe.
- **Top-5 Funnel & Endgame Stability Update**: `Cands: Top 5` ab `Top 30 -> d=4` (`5-Ply`) screen se **`95.0%` Top-5 / `91.7%` Top-3** (`1.30s/ply`) deta hai, aur `Stage 3C` ab **endgame** me bhi `9-Ply` tie-break chalata hai.
- **Verified `pre30 -> d4` Funnel Matchrates (`1. d4` 60-Ply)**: `Top 5 = 95.0%` (`98.3%` in pool), `Top 8 = 98.3%`, `Top 12 = 100.0%`, `Top 15 = 100.0%`.
- **Maneuver Rules Added (`+3.4%` Top-3 / `+3.3%` Top-5)**: Knight Outpost & 1-hop Rerouting (`Maneuver:KnightOutpost` / `KnightReroute`), Bad Bishop Activation (`Maneuver:BishopActivate`), aur Open-File Rook Doubling (`Maneuver:RookDouble`).
- **Zero-Optimistic-Bias Parity (`3 -> 5 -> 7`, Endgame `3 -> 7 -> 9`)**: `Stage 3A=3, 3B=5 (Top 20), 3C=7 (Top 8 within 14cp)` par shift kiya taake even-ply optimistic horizon bias khatam ho (`#1 = 66.7%`, `Top 5 = 93.3%` on `1. d4` 30-ply).
- **Tactical Swing & Repetition Fix (`1. d4` 30-Ply Verified)**: `>= 25cp` swing par auto `Stage 3C` (`7-Ply`) aur `>= +15cp` par `-20cp` repetition avoidance add kiya — `Depth 4` ab **`#1 = 63.3%`, `Top 3 = 90.0%`, `Top 5 = 100.0%` (`30/30`)**!
- **Candidate Funnel Fix (`pre_cap=45 -> 3-Ply -> Top 16 -> 5-Ply`)**: Quiet Rook lifts & pawn pushes (`Ply 37 Rh3`) ab `Cands` filter me kabhi prune nahi hotin!
- **Contradicting-Rule Fix (`Develop +0.4cp` on exact ties)**: `221317 Ply 2 (d4 -> #1)` aur `222606 Ply 22 (Be3 -> #1)` ab `#1` par lock hote hain!
