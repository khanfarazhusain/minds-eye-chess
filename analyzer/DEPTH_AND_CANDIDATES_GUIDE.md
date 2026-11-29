# Complete Depth & Candidate Settings Guide (`complete analyzer`) — With Detailed Reasoning

Ye guide aapko exact **result + technical & human reasoning** deti hai ke **4 Variants (`Depth 3`, `Depth 4`, `Depth 6`, `Depth 7/9`)** aur **5 Candidate Settings (`All/Off`, `Top 5`, `Top 8`, `Top 12`, `Top 15`)** me se har ek par kya hota hai aur **kyun**.

---

## Quick Master Table (With Reasoning)

| Variant | Best Overall Strength (+ Why) | Best Fast / Human Training (+ Why) | Avoid (+ Why) |
|---|---|---|---|
| **`Depth 3 (Turbo)`** | **`Cands: Top 8` ya `Top 12`** — `pre24 -> d5` screen defensive rehta hai aur `3->5->7` parity ke saath solid/safe moves lock karta hai (no optimistic bias, `FHK Full` ko Draw karwata hai). | **`Cands: Top 5` ya `Top 8`** — `~350ms` me sirf 5–8 moves par `5->7-Ply` lagta hai, jo ek insaan 30–40 sec me khud practice kar sakta hai. | **Koi bhi Avoid nahi** — `Depth 3` ka `5->7` horizon shallow hai, isliye `Top 5/8/12/15/All` sab cleanly sync hote hain. |
| **`Depth 4 (Fast)`** | **`Cands: All (Off)` ya `Top 12`** — `All` par `45` moves `3-Ply` scan aur Top 20 `5-Ply` + Top 8 `7-Ply` dekhti hain; `Top 12` par `100%` pool coverage ke saath garbage moves filter ho jaati hain. | **`Cands: Top 5 (95%)`** — `pre24 -> d5` screen pehle 30 moves me se 5 best nikalta hai (`95%+` recall), jisse insaan ko sirf 5 moves par `5->7-Ply` sochna padta hai. | **Koi bhi Avoid nahi** — har setting safe hai, bas sharp positions me `All`/`Top 12` sabse reliable hai. |
| **`Depth 6 (Balanced)`** | **`Cands: All (Off)`** — `Stage 3A (3-Ply)` poori breadth scan karke Top 16 ko `7-Ply` (endgame `9-Ply`) aur `Stage 3C (9-Ply)` deta hai; koi bhi slow positional/maneuvering move miss nahi hoti. | **`Cands: Top 12` ya `Top 15`** — `100%` pool coverage rakhte hue `17–25` bekar moves hata deta hai, taake `7->9-Ply` sirf real candidates par time lagaye. | **`Cands: Top 5`** — `Depth 6` ka faayda `7->9-Ply` par chhupi hui #6/#7 positional moves dhoondhna hai; `Top 5` unhe `d5` par hi kaat deta hai (isliye `Depth 4 + Top 5` better hai). |
| **`Depth 7/9 (Strong)`** | **`Cands: All (Off)` (`0`)** — `45` moves `3-Ply` (endgame `5-Ply`) se chhant kar Top 14 par `7/9/11-Ply` chalta hai; yahi ek setting hai jo `FHK Full` ke khilaf **Win/Draw** aur **`96.7%` Top-3** deti hai. | **`Cands: All (Off)` (`0`)** — `Depth 7/9` master-level deep calculation ke liye hai; candidate filter lagane se iski strength aur accuracy dono ghatti hain (`96.7% -> 91.7%`). | **`Cands: Top 5` ya `Top 8`** — shallow `d5` screen un deep quiet/prophylactic moves ko #9–#15 samajh kar delete kar deta hai jo `9/11-Ply` par winning nikalti hain (losses badhte hain). |

---

## 1. `Depth 3 (Turbo)` (`3 -> 5 (Top 18) -> 7 (Top 7)`, Endgame `3 -> 7 -> 9`)
*Verified (`1. d4` 30-Ply): `#1 = 60.0%` | `Top 3 = 90.0%` | `Top 5 = 100.0%` (`~297ms` startpos)*

- **`Cands: All (Off)`**
  - **Result**: Fast (`~0.3–0.9s/move`), `Top 3 = 90.0%`, `Top 5 = 100.0%`.
  - **Reasoning**: `Stage 3A (3-Ply)` saari legal moves check karta hai, isliye koi weird tactical move miss nahi hoti. Lekin `Stage 3B` sirf Top 18 par `5-Ply` chalta hai.
- **`Cands: Top 5`**
  - **Result**: Sabse tez (`~350ms`), `95%+` Top-5 coverage, blitz/human drill ke liye perfect.
  - **Reasoning**: `pre24 -> d5` (`6-Ply` defensive screen) pehle hi blunder aur weak moves hata kar sirf 5 finalists `Depth 3` ko deta hai. Kyunki `d5` aur `Depth 3`'s `Stage 3B (d=5)` same defensive depth par hain, dono 100% sync hote hain.
- **`Cands: Top 8`** — **⭐ BEST OVERALL**
  - **Result**: `FHK Full` ko Draw karwane me sabse consistent, `~354ms` startpos, `98%+` pool recall.
  - **Reasoning**: `Top 5` me kabhi-kabhi ek quiet maneuver #6/#7 par chhoot sakta hai; `Top 8` un teeno extra moves ko bhi `7-Ply` (`Stage 3C`) tak pahunchata hai bina speed slow kiye.
- **`Cands: Top 12`** — **⭐ BEST SAFE**
  - **Result**: `100%` candidate pool coverage (`60/60`), zero pruning mistakes, solid middlegame & endgame.
  - **Reasoning**: 12 moves rakhne se static + `d5` screen lagbhag har sound move cover kar leta hai aur `Stage 3C` (`7-Ply` + Tactical Swing) unhe accurately rank karta hai.
- **`Cands: Top 15`**
  - **Result**: `All (Off)` ke lagbhag barabar result, thoda kam noise.
  - **Reasoning**: 30–35 moves me se sirf obvious losing/passive 15–20 moves hatata hai; accuracy `All` jaisi hi rehti hai.

---

## 2. `Depth 4 (Fast)` (`3 -> 5 (Top 20) -> 7 (Top 8)`, Endgame `3 -> 7 -> 9`)
*Verified (`1. d4` 30-Ply): `#1 = 63.3%` | `Top 3 = 90.0%` | `Top 5 = 100.0%` (`~342ms` startpos)*

- **`Cands: All (Off)`** — **⭐ BEST (Zero Pruning Risk)**
  - **Result**: `#1 = 63.3%`, `Top 3 = 90.0%`, `Top 5 = 100.0%`, zero horizon bias.
  - **Reasoning**: `Stage 3A (3-Ply)` saari 45 moves scan karke Top 20 ko `5-Ply` aur Top 8 (`14cp` band + Tactical Swings) ko `7-Ply` (endgame `9-Ply`) deta hai — `Depth 3` se zyada wide tie-break (`Top 8` vs `Top 7`) milta hai.
- **`Cands: Top 5`** — **⭐ BEST FOR HUMAN TRAINING**
  - **Result**: `~0.4–1.0s/move`, `95.0%+` Top-5 matchrate.
  - **Reasoning**: `pre24 -> d5` screen 30 moves me se Top 5 nikalta hai aur `Depth 4` unhi 5 par `5->7-Ply` + maneuver rules lagata hai — ek insaan ke liye exact 5-move discipline sikhne ka best simulator.
- **`Cands: Top 8`**
  - **Result**: `~362ms` startpos, `98%+` pool coverage.
  - **Reasoning**: `Depth 4` ka `Stage 3C` waise bhi Top 8 par `7-Ply` chalta hai, isliye `Top 8` filter `Stage 3C` ke saath perfectly match hota hai.
- **`Cands: Top 12`** — **⭐ BEST (Speed + Full Accuracy)**
  - **Result**: `100%` pool coverage (`60/60`), fast speed.
  - **Reasoning**: Top 12 me saari genuine candidate moves aa jaati hain aur `Stage 3B/3C` bina kachra moves ke clean rank karta hai.
- **`Cands: Top 15`**
  - **Result**: Almost `All (Off)` ke barabar.
  - **Reasoning**: 15 moves ke baad `Stage 3B` (`Top 20`) ke liye sirf 5 moves kam hoti hain, jo aksar losing/irrelevant hoti hain.

---

## 3. `Depth 6 (Balanced)` (`3 -> 7 (Top 16) -> 9 (Top 4)`, Endgame `3 -> 9 -> 9`)
*Verified (`1. d4` 30-Ply): `#1 = 63.3%` | `Top 3 = 90.0%` | `Top 5 = 96.7%` (`~1.4–1.6s` startpos)*

- **`Cands: All (Off)`** — **⭐ BEST OVERALL**
  - **Result**: `#1 = 63.3%`, `Top 3 = 90.0%`, `Top 5 = 96.7%`, strong middlegame & 9-Ply endgame.
  - **Reasoning**: `Depth 6` ki asli taqat `Stage 3B = 7-Ply` aur `Stage 3C = 9-Ply` hai. `All (Off)` rakhne se `3-Ply` scan saari 45 moves ko mauka deta hai taake koi hidden `7/9-Ply` move bahar na ho.
- **`Cands: Top 5`** — **Avoid / Not Recommended**
  - **Result**: Tez hota hai, par accuracy ghatt sakti hai.
  - **Reasoning**: `pre24 -> d5` (`6-Ply`) agar sirf 5 moves pass kare, toh `Depth 6` ka `7->9-Ply` search apna main kaam (#6/#7 positional move ko #1 banana) kar hi nahi pata.
- **`Cands: Top 8`**
  - **Result**: `~1.36s` startpos, decent par sharp positions me limited.
  - **Reasoning**: 8 moves me 90%+ ideas aa jaate hain, lekin `Depth 6` ka `Stage 3B` `16` moves handle kar sakta hai, isliye 8 se thoda bottleneck banta hai.
- **`Cands: Top 12` & `Top 15`** — **Very Good**
  - **Result**: `100%` pool coverage (`1. d4` par) aur `All (Off)` se thoda tez.
  - **Reasoning**: 12–15 moves me lagbhag har `7/9-Ply` candidate bacha rehta hai jabki bekar edge/blunder moves filter ho jaati hain.

---

## 4. `Depth 7/9 (Strong)` (`3/5 -> 7/9 (Top 14) -> 9/11`, `~1.5s` startpos)
*Verified: `96.7%` Top-3 / `98.3%` Top-4 (`All/Off`), `FHK Full` ke khilaf Win/Draw*

- **`Cands: All (Off)` (`0`)** — **⭐ ONLY RECOMMENDED SETTING**
  - **Result**: **`96.7%` Top-3**, **`98.3%` Top-4**, aur **`FHK Full` ke khilaf Win / Draw**.
  - **Reasoning**: `Depth 7/9` endgame me `5 -> 9 -> 11` Ply aur middlegame me `3 -> 7 -> 9` Ply dekhta hai. `All (Off)` rakhne par saari 45 legal moves `Stage 3A` se guzarti hain, isliye koi bhi deep sacrifice, zugzwang, ya quiet prophylactic maneuver prune nahi hota.
- **`Cands: Top 5` & `Top 8`** — **Avoid**
  - **Result**: `91.7%` (vs `96.7%` on `All`), aur live games me haar zyada.
  - **Reasoning**: `Cands` filter `d=5` par moves kaat deta hai. Jo deep Grandmaster moves `d=5` par `-10cp` dikhti hain lekin `d=9/11` par `+30cp` winning nikalti hain, woh Top 5/8 se pehle hi delete ho jaati hain!
- **`Cands: Top 12` & `Top 15`** — **Sub-optimal**
  - **Result**: `Top 5/8` se better, par phir bhi `All (Off)` se kam accurate (`91.7%` vs `96.7%`).
  - **Reasoning**: `Depth 7/9` me jab aap `1.5s` de hi rahe hain, toh `d=5` pre-filter lagane ka koi faayda nahi — `All (Off)` zyada accurate aur fast dono hai (`1.94s` vs `4.30s` earlier!).

---

## Insaano Ke Liye Asaan Guide (Bina Kisi Computer / Technical Shabd Ke!)

> **Ye section ek insaan ko sikhane ke liye hai** — yahan koi *Stage*, *Ply*, *Centipawn*, ya *Algorithm* jaise shabd nahi hain. Sirf seedhi insaani soch: **"Board par kitni chaalein dekhni hain, aur kitna aage sochna hai?"**

---

### 1. Chaar "Sochne Ki Gehrai" (Depth Levels) Ka Asli Matlab

1. **`Depth 3 (Turbo)` — Tez aur Safe Soch**:
   - **Kitna aage sochna hai?**: *"Main ye chalunga -> Opponent kya chalega -> Main kya chalunga -> Opponent kya jawab dega?"* (Aur jab 2–3 chaalein barabar lagein, toh ek chaal aur aage check karna).
   - **Khasiyat**: Aap hamesha **opponent ke jawab** par apna hisaab khatam karte hain — isliye aap jaldbazi me koi galti nahi karte.
   - **Kab use karein?**: Fast games, Blitz, ya jab aapko jaldi solid draw/safe game khelna ho.

2. **`Depth 4 (Fast)` — Solid aur Zyada Options Check Karna**:
   - **Kitna aage sochna hai?**: Bilkul `Depth 3` jaisa hi (safe, opponent ke jawab tak), **bas farq ye hai** ke barabar lagne wali moves me se aap thodi **zyada moves** check karte hain taake koi chhota faayda haath se na nikle.
   - **Kab use karein?**: Rapid games aur daily practice ke liye sabse balanced fast mode.

3. **`Depth 6 (Balanced)` — Tournament Level Gehri Soch**:
   - **Kitna aage sochna hai?**: Har achhi chaal ko **3.5 se 4.5 poori chaalein** aage tak sochna (Endgame me aur bhi gehra).
   - **Khasiyat**: Yahan aapko wo shant aur gehri chaalein dikhne lagti hain jo pehle 2 moves me sadharan lagti hain par 4 moves baad game palat deti hain.
   - **Kab use karein?**: Aaram se khele jaane wale serious games aur tournament practice.

4. **`Depth 7/9 (Strong)` — Master Level Poori Ginti**:
   - **Kitna aage sochna hai?**: **4.5 se 5.5 chaalein aage** tak poora hisaab lagana, aur har chhupi chal-baazi ko pakadna.
   - **Khasiyat**: Is level par aap kisi bhi strong opponent ko harane ya barabar rokne ki taqat rakhte hain.
   - **Kab use karein?**: Classical games, ya mushkil positions ko poori tarah samajhne ke liye.

---

### 2. Paanch "Chhaal Chhantne Ke Tareeqe" (Cands Settings) Ka Asli Matlab

Board par aksar 30 se 35 legal chaalein hoti hain. Ek insaan har ek ko gehrai se nahi soch sakta — toh ye 5 options batate hain ke aap kitni chaalein chhant kar aage sochenge:

- **`All (Off)` — "Saari Moves Par Nazar"**: Koi filter nahi. Pehle saari 30–35 moves par ek tez nazar daalo, phir unme se behtareen moves par gehra socho.
- **`Top 5` — "Sirf 5 Khaas Moves"**: Apni nazar aur basic rules se turant **sirf 5 sabse achhi moves** alag karo, aur baaki 25–30 moves ko dimaag se nikaal do.
- **`Top 8` — "5 Main + 3 Backup Moves"**: 5 sabse obvious moves ke saath **3 shant / bachav wali backup moves** bhi saath rakho (total 8).
- **`Top 12` — "Har Kaam Ki Move"**: Sirf bilkul bekar aur galti wali moves hatao — baaki lagbhag **12 achhi moves** apne paas rakho.
- **`Top 15` — "Aadha Board Saaf"**: Aadhi bekar moves hata kar baaki **15 kaam ki moves** par dhyan do.

---

### 3. Insaan Ko Kaunsi Jodi Kab Use Karni Chahiye? (Aur Kyun?)

#### A. `Depth 3` (Tez Soch) ke saath:
- **Best: `Top 8` ya `Top 12`** — Kyunki aap zyada gehra nahi soch rahe, toh `8–12` moves rakhne se aapki koi zaroori bachav wali move nahi chhootegi aur aap bina galti kiye strong opponent ko bhi Draw par rok sakte hain.
- **Fast Drill: `Top 5`** — Jab aapko 30 second me chaal chalni ho, toh sirf 5 moves chhant kar dekhna sabse tez aur asaan hai.

#### B. `Depth 4` (Fast + Solid) ke saath:
- **Best Overall: `All (Off)` ya `Top 12`** — Saari kaam ki moves saamne rehti hain aur barabar lagne wali moves me best chaal nikal aati hai.
- **Best Human Training: `Top 5`** — Ek insaan ke liye board par **sirf 5 moves** par focus karke sahi faisla lena sikhne ki best practice!

#### C. `Depth 6` (Tournament Soch) ke saath:
- **Best: `All (Off)` (ya `Top 12–15`)** — Jab aap 4 chaalein aage tak gehra soch rahe hain, toh kam se kam 12–15 moves (ya poora board) saamne rakhna zaroori hai taake koi chhupi hui shant chaal haath se na nikle.
- **Avoid: `Top 5`** — Agar aap sirf 5 obvious moves par hi ruk jayenge, toh itna gehra sochne ka poora faayda nahi milega!

#### D. `Depth 7/9` (Master Soch) ke saath:
- **Best (Aur Akela Sahi Tareeqa): `All (Off)`** — Jab aap Master level par 5 chaalein aage soch rahe hain, toh apni nazar par koi bandish mat lagaiye. Poora board dekhiye — tabhi aapko wo khatarnak aur jeetne wali chaalein milengi jo aam khiladi ko nazar hi nahi aatin.
- **Avoid: `Top 5` ya `Top 8`** — Pehle hi jaldi me sirf 5–8 moves chhant lene se kai baar game jeetne wali asli chaal shuru me hi bahar ho jaati hai, aur aapka gehra hisaab galat moves par lag jaata hai.

---
*Update (`pre_cap=45 -> 3-Ply -> Top 16 -> 5-Ply`): `Cands` filter ab `45` moves scan karke `Top 16 -> 5-Ply` par jaata hai, jisse `Depth 7/9` me bhi `Top 5 / 8` par quiet winning moves prune nahi hotin!*
