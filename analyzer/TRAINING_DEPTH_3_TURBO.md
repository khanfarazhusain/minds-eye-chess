# Human Chess Training Manual — Variant 1: Depth 3 (Turbo)

> **Ye guide kis ke liye hai?**
> Maan lo aapko chess me sirf ye pata hai ke **mohre (pieces) kaise chalte hain** (Pawn seedha chalta hai aur tircha maarta hai, Knight L-shape, Bishop tircha, Rook seedha, Queen sab taraf, King 1 kadam). Iske alawa kuch nahi pata — toh ye manual aapko **zero se** sikhayega ke **ek insaan** bina kisi engine ya Maia ke, sirf apne dimaag aur **Depth 3 (Turbo)** system se strong moves (90%+ Top-3 accuracy) kaise dhoondh sakta hai!

---

## 1. Variant Profile: `Depth 3 (Turbo)` Kya Hai?

| Property | Value | Iska Insaani Matlab |
|---|---|---|
| **Speed / Style** | Sabse tez (`~0.8s / move`) | Rapid / Blitz / Fast intuition + quick check |
| **Stage 3A (Scanning)** | **3-Ply** | Apni chaal -> Opponent ka jawab -> Apna jawab (1.5 move aage dekhna) |
| **Stage 3B (Main Check)** | **5-Ply** (Endgame me **7-Ply**) | Top 16 moves ko 2.5 moves aage check karna (Endgame me 3.5 moves) |
| **Stage 3C (Close Tie-Break)** | **7-Ply** (Top 5 moves agar 10cp ke andar hon) | Jab 2-3 chaalen barabar lagein, toh unhe 3.5 moves aage tak verify karna |
| **Maia Dependency** | **0%** | 100% insaani rules + calculation |
| **Verified Benchmark** | **90.3% Top-3** (`271/300` across all 20 White openings × 15 plies) | 10 me se 9 baar aapki Top-3 moves engine ki #1 chaal ko cover karti hain |

---

## 2. Sabse Pehle: Basic Chess Dictionary (Bilkul Zero Se)

1. **Piece Values (Mohron ki Keemat)**:
   - **Pawn (Pyada)** = `1` point (`100` centipawns)
   - **Knight (Ghoda)** = `3.2` points
   - **Bishop (Oont)** = `3.3` points
   - **Rook (Haathi)** = `5` points
   - **Queen (Wazir)** = `9.5` points
   - **King (Raja)** = Anmol (game khatam!)
   - *Centipawn (`cp`)* ka matlab `1/100`th of a pawn. `+100 cp` = aap 1 pawn aage hain.

2. **Ply vs Move**:
   - **1 Move** = White ki chaal + Black ki chaal.
   - **1 Ply** = Sirf ek taraf ki chaal.
   - **3-Ply** = Aap chale -> Opponent chala -> Aap phir chale.
   - **5-Ply** = Aap -> Opponent -> Aap -> Opponent -> Aap.

3. **Center Squares (`e4, d4, e5, d5`)**:
   - Board ke bilkul beech ke 4 squares (`e4, d4, e5, d5`). Jo in 4 squares par control rakhta hai, uske pieces poore board par tezi se pahunch sakte hain.

4. **Hanging Piece (Bina Support ka Mohra / LPDO)**:
   - Agar aapka koi piece kisi Square par akela khada hai aur usko aapka koi doosra piece **defend (support)** nahi kar raha, toh woh **Hanging (Loose)** hai. Rule: **"Loose Pieces Drop Off (LPDO)"** — bina support wale pieces aksar muft me mar jaate hain!

5. **Pin (Bandhan)**:
   - Jab aapka Bishop ya Rook opponent ke kisi Knight/Bishop par attack kare, aur uske peeche opponent ka **King ya Queen** ho (taake wo piece hil na sake), use **Pin** kehte hain (jaise `Bg5` ya `Bb5`).

6. **Fork / Double Attack**:
   - Ek hi chaal se opponent ke **2 ya zyada pieces** par ek saath attack karna (jaise Knight se King aur Rook dono par attack).

7. **Castling (`O-O` ya `O-O-O`)**:
   - King ko corner ki taraf safe karna aur Rook ko game me laana. Jab tak King center (`e1` ya `e8`) me hai, woh khatre me rehta hai.

8. **Open / Semi-Open File**:
   - Aisi seedhi khadi line (`a` se `h` tak) jis par **koi pawn na ho** (Open file) ya **sirf opponent ka pawn ho, aapka na ho** (Semi-open file). Rooks wahan sabse zyada taqatwar hote hain.

9. **Prophylaxis (Pehle se Rokna)**:
   - Khud se poochna: *"Agar abhi opponent ki baari hoti, toh woh kya khatarnak chaal chalta?"* Aur uske plan ko pehle hi rok dena.

---

## 3. Depth 3 (Turbo) 4-Step Thinking Process (Har Chaal Par Apply Karein)

Har baar jab aapki baari aaye, apni chaal chalne se pehle ye **4 Steps** isi order me follow karein:

### STEP 1: Safety & Blunder Check (Sabse Pehla Filter — Red Flags Hatao)
Koi bhi chaal select karne se pehle check karein ke aapki chaal in **4 ghaltiyon** me se koi toh nahi kar rahi:
1. **Opponent ka Threat (Kya kuch mar raha hai?)**:
   - Check karein opponent ki aakhri chaal ne aapke kisi piece par attack toh nahi kiya? Agar aapka piece attack me hai aur undefended hai, toh pehle use bachayein (`LPDO`).
2. **Hanging Piece Check**:
   - Apne kisi Knight, Bishop, Rook, ya Queen ko aise square par mat rakhein jahan opponent use free me ya saste me maar sake (`SEE < 0`).
3. **King Exposure & King-Shield Push**:
   - Agar aapne **Castling (`O-O`)** kar li hai, toh King ke aage wale pawns (`f2, g2, h2` ya `f7, g7, h7`) ko bina wajah aage mat dhakein! Isse King ke aas-paas kamzor squares (holes) ban jaate hain aur opponent ko **checks** dene ka mauka milta hai.
4. **Pin Trap Check**:
   - Agar aapka `f3` (ya `f6`) wala Knight opponent ke Bishop se pinned hai aur peeche aapki Queen hai, toh jaldbazi me `Nxf6+` / `Nxf3+` jaisi check dekar Queen ki line mat khol dein.

### STEP 2: Forcing Moves Priority (CCT Rule)
Safe moves dhoondhne ke baad, sabse pehle **Forcing Moves** dekhein kyunki inme opponent ke paas jawab dene ke options kam hote hain:
1. **Checks (`+`)**: Kya koi safe check mil rahi hai?
2. **Winning Captures**: Kya koi muft ka piece ya fayde ka trade (`Rook` ke badle `Bishop`, etc.) mil raha hai?
3. **Central Tension Captures (`cxd5`, `cxd4`, `exd5`, `dxc4`)**:
   - Agar center squares (`e4, d4, e5, d5`) par pawns aamne-saamne lade hue hain aur capture karne se aapka nuksan nahi ho raha (`SEE >= 0`), toh **central capture** ko Top 3 me zaroor rakhein!
4. **Forks & Direct Threats**: Kya aapki chaal opponent ke kisi bade piece ya 2 pieces par hamla karti hai?

### STEP 3: Opening & Positional Rules (Jab Koi Direct Attack Na Ho)
Agar board shant hai aur koi forcing capture/check nahi hai, toh **Depth 3** ke ye exact rules lagayein:
1. **Move 1 Anchor Rule (Jab aap Black hon)**:
   - Agar White `1. e4` chale toh `1...e5` aur `1. d4` chale toh `1...d5` ko sabse pehle consider karein. Agar White `1. e3` jaisi shant chaal chale toh bhi `1...e5` / `1...d5` se center pakdein.
2. **Develop Minor Pieces (`Knights` & `Bishops`)**:
   - Pehle 10 moves me apni back rank (`1st rank` White ke liye, `8th rank` Black ke liye) se Knights aur Bishops ko center ki taraf laayein (`Nf3, Nc3, Bc4, Bb5, Bf4, Bg5`).
   - **Worst-Placed Piece Rule**: Board par dekhein aapka sabse bekar/inactive piece kaunsa hai aur use active square par laayein.
3. **Castling (`O-O`) Priority**:
   - Jab bhi Castling safe ho aur evaluation kareeb ho, Castling ko aage rakhein (King safe + Rook active).
4. **Opening Discipline (Ye 4 Galtiyan Mat Karein)**:
   - **Early Wing Pawns (`a3, a4, h3, h4` / `a6, a5, h6, h5`)**: Jab tak aapke Knights/Bishops develop nahi hue hain, kinare ke pawns (`a3/h3`) bina kisi piece par attack kiye mat dhakein.
   - **Knight on the Rim (`Na3, Nh3, Na6, Nh6`)**: *"A Knight on the rim is dim"* — Ghode ko kinare par mat bhejein jab tak koi capture ya check na ho.
   - **Early Queen (`QueenEarly`)**: Jab tak 2+ minor pieces back rank par baaki hain, Queen ko bina capture/check ke jaldi bahar mat nikalein — opponent chhote pieces se Queen par attack karke tempo jeet lega.
   - **Queen Blocking Diagonal (`QueenBlocksDiag`)**: Opening me Queen ko `d3/e3` (`d6/e6` Black) par rakh kar apne hi Bishop ka rasta mat rokein.
5. **Rook & Pawn Structure**:
   - Rooks ko **open ya semi-open file** (`OpenRook`) par rakhein.
   - Bina wajah apne pawns ko **double** (ek hi line me do pawns) mat karein.

### STEP 4: Top 3 me se #1 Kaise Chunein? (3-5-7 Lookahead)
Depth 3 (Turbo) me jab aapke paas **Top 3 safe moves** aa jayein:
1. **3-Ply Quick Scan**: Teeno moves par check karein: *"Main ye chalunga -> Opponent best kya chalega -> Mera agla move kya hoga?"*
2. **5-Ply Check (Endgame me 7-Ply)**: Agar position me checks ya captures hain, toh ek kadam aur aage dekhein (2.5 moves). Endgame me (jab Queens na hon ya kam pieces hon) 3.5 moves aage tak dekhein — kyunki endgame me ek pawn promotion game jeeta deta hai!
3. **7-Ply Tie-Break**: Agar 2 moves bilkul barabar lag rahi hain:
   - Kya ek move opponent ke threat ko rok rahi hai (**Prophylaxis**)? Use chunein.
   - Kya ek move Bishop se **Pin** bana rahi hai (`Bg5/Bb5`)? Use chunein.
   - Kya aap `+1.5` pawn se zyada jeet rahe hain? Toh **pieces trade** karke game simple karein (**Clinical Conversion**).

---

## 4. Daily Practice Checklist (Depth 3)
Analyzer (`http://127.0.0.1:8765`) khol kar:
1. **Human Rules -> `Depth 3 (Turbo)`** select karein.
2. Kisi bhi position par pehle khud apne dimaag me **Step 1 -> Step 4** lagakar apni **Top 3 moves** likhein.
3. Phir **Analyze** dabakar dekhein ke `Depth 3` ke Top 3 me wahi moves hain ya nahi, aur har move ke aage likhe **Reasons** (`Checklist:CentralCapCCT`, `Flex:Castle`, `RoadTo3000:UndevelopedMinor`, etc.) padhkar apni soch verify karein!

---

## 5. Optional Bonus: 33 Legal Moves Me Se Sirf Top 12–15 Candidates Kaise Chhantein? (0 Calculation!)
Agar board par 30+ legal moves hain aur aap har move check nahi karna chahte, toh **bina ek bhi move aage soche** ye **Static Candidate Funnel** lagayein (`94.8%` Top-12 / `97.0%` Top-15 recall):
1. **Saves Threatened / Pawn-Attacked Piece**: Agar aapka koi piece undefended attack me hai, **ya opponent ke kisi pawn se attacked hai**, toh use safe square par bachane wali moves sabse pehle chunein (`+65`).
2. **Forcing CCT**: Checks, sound captures (`SEE >= 0`), aur forks/threats.
3. **Enemy Open-Area Incursion Prophylaxis**: Dekhein opponent ke pieces (`N, B, R, Q`) agle move me kin open squares par aakar hamare bade/loose pieces ko threat de sakte hain — un squares ko block/control karne ya apne piece ko bachane wali moves ko upar rakhein.
4. **Castling + Natural Minor Dev + Solid Center Pawns**: `O-O`, `Nc3/Nf3/Bc4/Bb5/Be2/Bd3` (kabhi `Na3/Nh3` nahi!), `e4/d4/c4/e3/d3/c3`.
5. **1-Ply Glance -> Top 5 Finalists**: Un `12–15` candidates me sirf ye dekh lein ke move chalne ke baad board kaisa lag raha hai — aapke **Top 5 finalists** me **`88.1%`–`92.6%`** baar engine ki `#1` move aa jaati hai! (UI me bhi `Cands: Top 12 (95%)` / `Top 15 (97%)` optional dropdown diya hai.)
- **Latest Game Tuning (`Depth 3` vs `FHK Full`, `1/2-1/2`, 116 plies)**: `UndevelopedMinor` tie-break `+2.5cp` aur `Stage 3C` ko `Top 6 within 12cp @ 7-Ply` par tune kiya — jisse `Ply 16 (Nf3 -> #2)` aur `Ply 40 (b3 -> #1)` fix ho gaye.
- **Top-5 Funnel & Endgame Stability Update**: `Cands: Top 5` ab `Top 30` static candidates ko `d=4` (`5-Ply`) par screen karta hai (`95.0%` Top-5 / `91.7%` Top-3 on `1. d4`), aur `Stage 3C` ab **endgame** me bhi `8-Ply` tie-break chalata hai.
- **Verified `pre30 -> d4` Funnel Matchrates (`1. d4` 60-Ply)**: `Top 5 = 95.0%` (`98.3%` in pool), `Top 8 = 98.3%`, `Top 12 = 100.0%`, `Top 15 = 100.0%`.
- **Maneuver Rules Added (`+3.4%` Top-3 / `+3.3%` Top-5)**: Knight Outpost & 1-hop Rerouting (`Maneuver:KnightOutpost` / `KnightReroute`), Bad Bishop Activation (`Maneuver:BishopActivate`), aur Open-File Rook Doubling (`Maneuver:RookDouble`).
- **Zero-Optimistic-Bias Parity (`3 -> 5 -> 7`, Endgame `3 -> 7 -> 9`)**: `Stage 3B` (`Top 18`) aur `Stage 3C` (`Top 7` within `14cp`, `1.1s`) hamesha opponent ke jawab par khatam hote hain; `pre24 -> d5` candidate funnel bhi zero-bias hai.
- **Tactical Swing & Repetition Fix (`1. d4` 30-Ply Verified)**: `>= 25cp` swing par auto `Stage 3C` (`7-Ply`) aur `>= +15cp` par `-20cp` repetition avoidance add kiya — `Depth 3` ab **`#1 = 60.0%`, `Top 3 = 90.0%`, `Top 5 = 100.0%` (`30/30`)**!
- **Candidate Funnel Fix (`pre_cap=45 -> 3-Ply -> Top 16 -> 5-Ply`)**: Quiet winning pawn pushes aur Rook lifts jo `pre_cap=24` par cut ho rahi thin (`Ply 17 Bxh6`, `Ply 31 Rf6`, `Ply 49 Rh7`, `Ply 83 f5`), ab sab Top-3 me lock hoti hain!
- **Contradicting-Rule Fix (`Develop +0.4cp` on exact ties)**: Minor-piece development tie-break ab sirf `0–1cp` exact ties me lagta hai taake `d4`, `e4`, aur `Be3` jaisi strong moves `#1` par bani rahein.
