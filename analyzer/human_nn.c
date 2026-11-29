// Fast FHK-Net NNUE + Human-Beam Alpha-Beta DLL for human_brain.py
// Exports: init_net(path), eval_fen(fen), search_after_move(fen_after, depth, beam)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

typedef int32_t i32;
typedef uint32_t u32;
typedef int16_t i16;
typedef int8_t  i8;
typedef uint8_t u8;
typedef uint64_t u64;

#define NNH 512
#define PAWN 1
#define KNIGHT 2
#define BISHOP 3
#define ROOK 4
#define QUEEN 5
#define KING 6
#define WHITE 0
#define BLACK 8
#define OFF 7
#define MATE 30000
#define INF 32000
#define MAXPLY 64
#define MAXACC 128

static i16 NW1[768 * NNH];
static i16 NB1[NNH];
static i16 NW2[2 * NNH];
static i32 NB2 = 0;
static int net_loaded = 0;

static const i32 SEEVAL[7] = {0, 100, 320, 330, 500, 950, 20000};
static const i32 N_OFF[8] = {-21, -19, -12, -8, 8, 12, 19, 21};
static const i32 K_OFF[8] = {-11, -10, -9, -1, 1, 9, 10, 11};
static const i32 B_OFF[4] = {-11, -9, 9, 11};
static const i32 R_OFF[4] = {-10, -1, 1, 10};

static i8 FILE_T[120], ROW_T[120];
static u8 SQ64[120], CMASK[120];
static i32 ZL[16][120], ZH[16][120], ZSL, ZSH, ZCL[16], ZCH[16], ZEL[120], ZEH[120];

#define sqOf(f, r) (21 + (f) + 10 * (r))
#define mFrom(m) ((m) & 127)
#define mTo(m) (((m) >> 7) & 127)
#define mPromo(m) (((m) >> 14) & 7)
#define mFlag(m) (((m) >> 17) & 15)
#define mk(f, t, pr, fl) ((f) | ((t) << 7) | ((pr) << 14) | ((fl) << 17))
#define F_CAP 1
#define F_EP 2
#define F_CASTLE 4
#define F_DOUBLE 8

#define TTB 18
#define TTS (1 << TTB)
static i32 ttKey[TTS], ttMove[TTS];
static i16 ttScore[TTS];
static i8 ttDepth[TTS], ttFlag[TTS];
static i32 killers[MAXPLY][2];
static i32 hist[2][120][120];

static u32 seed = 0x9E3779B9u;
static i32 rnd(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return (i32)seed; }
static i32 rndH(void) { u32 x = (u32)rnd(); x = (x ^ (x >> 16)) * 0x85ebca6bu; x = (x ^ (x >> 13)) * 0xc2b2ae35u; x ^= x >> 16; return (i32)x; }
static inline i32 imax(i32 a, i32 b) { return a > b ? a : b; }
static inline i32 imin(i32 a, i32 b) { return a < b ? a : b; }

static void init_tables(void) {
    static int done = 0;
    if (done) return;
    done = 1;
    for (int s = 0; s < 120; s++) { FILE_T[s] = (i8)((s % 10) - 1); ROW_T[s] = (i8)((s / 10) - 2); }
    for (int r = 0; r < 8; r++) for (int f = 0; f < 8; f++) SQ64[sqOf(f, r)] = (u8)(r * 8 + f);
    for (int p = 0; p < 16; p++) for (int s = 0; s < 120; s++) { ZL[p][s] = rnd(); ZH[p][s] = rndH(); }
    ZSL = rnd(); ZSH = rndH();
    for (int i = 0; i < 16; i++) { ZCL[i] = rnd(); ZCH[i] = rndH(); }
    for (int s = 0; s < 120; s++) { ZEL[s] = rnd(); ZEH[s] = rndH(); CMASK[s] = 15; }
    CMASK[95] = 15 & ~3; CMASK[98] = 15 & ~1; CMASK[91] = 15 & ~2;
    CMASK[25] = 15 & ~12; CMASK[28] = 15 & ~4; CMASK[21] = 15 & ~8;
}

static i16 qz(float v, float sc) {
    double x = (double)v * sc;
    if (x > 32767.0) x = 32767.0;
    if (x < -32767.0) x = -32767.0;
    return (i16)(x < 0 ? -(int)(-x + 0.5) : (int)(x + 0.5));
}

EXPORT int init_net(const char *path) {
    init_tables();
    FILE *nf = fopen(path, "rb");
    if (!nf) return 0;
    int Hn = 0;
    if (fread(&Hn, 4, 1, nf) != 1 || Hn != NNH) { fclose(nf); return 0; }
    size_t n = (size_t)768 * NNH + 3 * NNH + 1;
    float *f = (float *)malloc(n * sizeof(float));
    if (!f || fread(f, sizeof(float), n, nf) != n) { fclose(nf); free(f); return 0; }
    fclose(nf);
    size_t o = 0;
    for (int i = 0; i < 768 * NNH; i++) NW1[i] = qz(f[o++], 255.0f);
    for (int i = 0; i < NNH; i++) NB1[i] = qz(f[o++], 255.0f);
    for (int i = 0; i < 2 * NNH; i++) NW2[i] = qz(f[o++], 1024.0f);
    double b2 = (double)f[o] * 255.0 * 1024.0;
    NB2 = (i32)(b2 < 0 ? b2 - 0.5 : b2 + 0.5);
    free(f);
    net_loaded = 1;
    return 1;
}

typedef struct {
    i8 B[120];
    i32 side, castle, ep, half, hl, hh, kingSq[2];
    i32 stk[MAXACC * 10];
    i32 sp;
    i32 acc[MAXACC][2][NNH];
    i32 accPly;
} Pos;

static inline void acc_delta(i32 * __restrict a, i32 * __restrict b, i32 p, i32 s, int sign) {
    i32 sq64 = SQ64[s];
    i32 fi = (((p >> 3) * 6 + (p & 7) - 1) << 6) + (sq64 ^ 56);
    i32 gi = ((((1 - (p >> 3)) * 6 + (p & 7) - 1)) << 6) + sq64;
    const i16 * __restrict wf = &NW1[fi * NNH];
    const i16 * __restrict wg = &NW1[gi * NNH];
    if (sign > 0) {
        for (int j = 0; j < NNH; j++) { a[j] += wf[j]; b[j] += wg[j]; }
    } else {
        for (int j = 0; j < NNH; j++) { a[j] -= wf[j]; b[j] -= wg[j]; }
    }
}

static void load_fen(Pos *pos, const char *fen) {
    for (int i = 0; i < 120; i++) pos->B[i] = OFF;
    for (int r = 0; r < 8; r++) for (int f = 0; f < 8; f++) pos->B[sqOf(f, r)] = 0;
    const char *NM = ".pnbrqk";
    int r = 0, f = 0;
    const char *c = fen;
    for (; *c && *c != ' '; c++) {
        if (*c == '/') { r++; f = 0; continue; }
        if (*c >= '1' && *c <= '8') { f += *c - '0'; continue; }
        char lc = *c | 32;
        const char *q = strchr(NM, lc);
        if (!q) continue;
        pos->B[sqOf(f, r)] = (i8)((int)(q - NM) | ((*c == lc) ? BLACK : WHITE));
        f++;
    }
    pos->side = WHITE; pos->castle = 0; pos->ep = 0; pos->half = 0; pos->sp = 0;
    if (*c) { c++; pos->side = (*c == 'b') ? BLACK : WHITE; while (*c && *c != ' ') c++; }
    if (*c) { c++; for (; *c && *c != ' '; c++) { if (*c == 'K') pos->castle |= 1; if (*c == 'Q') pos->castle |= 2; if (*c == 'k') pos->castle |= 4; if (*c == 'q') pos->castle |= 8; } }
    if (*c) { c++; if (*c != '-' && c[1]) pos->ep = sqOf(c[0] - 'a', 8 - (c[1] - '0')); while (*c && *c != ' ') c++; }
    if (*c) { c++; pos->half = atoi(c); }
    i32 l = 0, h = 0;
    for (int s = 21; s < 99; s++) {
        i32 p = pos->B[s];
        if (p == 0 || p == OFF) continue;
        l ^= ZL[p][s]; h ^= ZH[p][s];
        if ((p & 7) == KING) pos->kingSq[p >> 3] = s;
    }
    if (pos->side == BLACK) { l ^= ZSL; h ^= ZSH; }
    l ^= ZCL[pos->castle]; h ^= ZCH[pos->castle];
    if (pos->ep) { l ^= ZEL[pos->ep]; h ^= ZEH[pos->ep]; }
    pos->hl = l; pos->hh = h;
    pos->accPly = 0;
    for (int j = 0; j < NNH; j++) { pos->acc[0][0][j] = NB1[j]; pos->acc[0][1][j] = NB1[j]; }
    for (int r = 0; r < 8; r++) {
        for (int f = 0; f < 8; f++) {
            i32 s = sqOf(f, r);
            i32 p = pos->B[s];
            if (p) acc_delta(pos->acc[0][0], pos->acc[0][1], p, s, 1);
        }
    }
}

static int attacked(const Pos *pos, i32 s, i32 by) {
    if (by == WHITE) { if (pos->B[s + 9] == PAWN || pos->B[s + 11] == PAWN) return 1; }
    else { if (pos->B[s - 9] == (PAWN | 8) || pos->B[s - 11] == (PAWN | 8)) return 1; }
    i32 n = KNIGHT | by, k = KING | by, bq = BISHOP | by, rq = ROOK | by, q = QUEEN | by;
    for (int i = 0; i < 8; i++) {
        if (pos->B[s + N_OFF[i]] == n) return 1;
        if (pos->B[s + K_OFF[i]] == k) return 1;
    }
    for (int i = 0; i < 4; i++) {
        i32 d = B_OFF[i], t = s + d, p;
        while ((p = pos->B[t]) == 0) t += d;
        if (p == bq || p == q) return 1;
        d = R_OFF[i]; t = s + d;
        while ((p = pos->B[t]) == 0) t += d;
        if (p == rq || p == q) return 1;
    }
    return 0;
}

static i32 nn_eval(const Pos *pos) {
    const i32 *a = pos->acc[pos->accPly][0];
    const i32 *b = pos->acc[pos->accPly][1];
    const i32 *u = (pos->side == WHITE) ? a : b;
    const i32 *t = (pos->side == WHITE) ? b : a;
    i32 sum = 0;
    for (int j = 0; j < NNH; j++) {
        i32 x = u[j]; if (x < 0) x = 0; else if (x > 255) x = 255;
        i32 y = t[j]; if (y < 0) y = 0; else if (y > 255) y = 255;
        sum += x * NW2[j] + y * NW2[NNH + j];
    }
    return (i32)(((long long)sum + NB2) * 400 / (255 * 1024));
}

static i32 gen(const Pos *pos, i32 *out, int capsOnly) {
    i32 n = 0, us = pos->side, them = us ^ 8;
    i32 fwd = (us == WHITE) ? -10 : 10;
    i32 startRow = (us == WHITE) ? 6 : 1;
    i32 promoRow = (us == WHITE) ? 0 : 7;
    for (int r = 0; r < 8; r++) {
        for (int f = 0; f < 8; f++) {
            i32 s = sqOf(f, r), p = pos->B[s];
            if (!p || (p & 8) != us) continue;
            i32 t = p & 7;
            if (t == PAWN) {
                i32 one = s + fwd;
                int promo = ROW_T[one] == promoRow;
                if (pos->B[one] == 0) {
                    if (promo) { for (int pr = QUEEN; pr >= KNIGHT; pr--) out[n++] = mk(s, one, pr, 0); }
                    else if (!capsOnly) {
                        out[n++] = mk(s, one, 0, 0);
                        if (ROW_T[s] == startRow && pos->B[one + fwd] == 0) out[n++] = mk(s, one + fwd, 0, F_DOUBLE);
                    }
                }
                for (int k = 0; k < 2; k++) {
                    i32 to = s + fwd - 1 + 2 * k, q = pos->B[to];
                    if (q != 0 && q != OFF && (q & 8) == them) {
                        if (promo) { for (int pr = QUEEN; pr >= KNIGHT; pr--) out[n++] = mk(s, to, pr, F_CAP); }
                        else out[n++] = mk(s, to, 0, F_CAP);
                    } else if (to == pos->ep && pos->ep) out[n++] = mk(s, to, 0, F_CAP | F_EP);
                }
            } else if (t == KNIGHT || t == KING) {
                const i32 *offs = (t == KNIGHT) ? N_OFF : K_OFF;
                for (int i = 0; i < 8; i++) {
                    i32 to = s + offs[i], q = pos->B[to];
                    if (q == 0) { if (!capsOnly) out[n++] = mk(s, to, 0, 0); }
                    else if (q != OFF && (q & 8) == them) out[n++] = mk(s, to, 0, F_CAP);
                }
                if (t == KING && !capsOnly) {
                    if (us == WHITE && s == 95) {
                        if ((pos->castle & 1) && !pos->B[96] && !pos->B[97] && pos->B[98] == ROOK && !attacked(pos, 95, BLACK) && !attacked(pos, 96, BLACK) && !attacked(pos, 97, BLACK)) out[n++] = mk(95, 97, 0, F_CASTLE);
                        if ((pos->castle & 2) && !pos->B[94] && !pos->B[93] && !pos->B[92] && pos->B[91] == ROOK && !attacked(pos, 95, BLACK) && !attacked(pos, 94, BLACK) && !attacked(pos, 93, BLACK)) out[n++] = mk(95, 93, 0, F_CASTLE);
                    } else if (us == BLACK && s == 25) {
                        if ((pos->castle & 4) && !pos->B[26] && !pos->B[27] && pos->B[28] == (ROOK | 8) && !attacked(pos, 25, WHITE) && !attacked(pos, 26, WHITE) && !attacked(pos, 27, WHITE)) out[n++] = mk(25, 27, 0, F_CASTLE);
                        if ((pos->castle & 8) && !pos->B[24] && !pos->B[23] && !pos->B[22] && pos->B[21] == (ROOK | 8) && !attacked(pos, 25, WHITE) && !attacked(pos, 24, WHITE) && !attacked(pos, 23, WHITE)) out[n++] = mk(25, 23, 0, F_CASTLE);
                    }
                }
            } else {
                const i32 *dirs = (t == BISHOP) ? B_OFF : (t == ROOK) ? R_OFF : K_OFF;
                int nd = (t == QUEEN) ? 8 : 4;
                for (int i = 0; i < nd; i++) {
                    i32 d = dirs[i], to = s + d, q;
                    while ((q = pos->B[to]) == 0) { if (!capsOnly) out[n++] = mk(s, to, 0, 0); to += d; }
                    if (q != OFF && (q & 8) == them) out[n++] = mk(s, to, 0, F_CAP);
                }
            }
        }
    }
    return n;
}

static void unmake(Pos *pos) {
    pos->accPly--;
    pos->sp -= 10;
    i32 *st = &pos->stk[pos->sp];
    i32 cap = st[9];
    pos->hl = st[4]; pos->hh = st[5]; pos->half = st[3]; pos->ep = st[2]; pos->castle = st[1];
    i32 m = st[0];
    pos->side ^= 8;
    i32 from = mFrom(m), to = mTo(m), fl = mFlag(m), us = pos->side;
    i32 p = pos->B[to];
    if (mPromo(m)) p = PAWN | us;
    pos->B[from] = (i8)p; pos->B[to] = 0;
    if ((p & 7) == KING) pos->kingSq[us >> 3] = from;
    if (fl & F_EP) pos->B[to + (us == WHITE ? 10 : -10)] = (i8)cap;
    else if (cap) pos->B[to] = (i8)cap;
    if (fl & F_CASTLE) {
        i32 rf, rt;
        if (to == 97) { rf = 98; rt = 96; } else if (to == 93) { rf = 91; rt = 94; }
        else if (to == 27) { rf = 28; rt = 26; } else { rf = 21; rt = 24; }
        pos->B[rf] = pos->B[rt]; pos->B[rt] = 0;
    }
}

static int make(Pos *pos, i32 m) {
    if (pos->accPly + 1 >= MAXACC) return 0;
    i32 from = mFrom(m), to = mTo(m), fl = mFlag(m), pr = mPromo(m), us = pos->side;
    i32 *st = &pos->stk[pos->sp];
    st[0] = m; st[1] = pos->castle; st[2] = pos->ep; st[3] = pos->half; st[4] = pos->hl; st[5] = pos->hh; st[9] = 0;
    pos->sp += 10;
    memcpy(pos->acc[pos->accPly + 1], pos->acc[pos->accPly], sizeof(pos->acc[0]));
    pos->accPly++;
    i32 *na = pos->acc[pos->accPly][0], *nb = pos->acc[pos->accPly][1];
    if (pos->ep) { pos->hl ^= ZEL[pos->ep]; pos->hh ^= ZEH[pos->ep]; }
    i32 cap = 0;
    if (fl & F_EP) {
        i32 cs = to + (us == WHITE ? 10 : -10);
        cap = pos->B[cs]; pos->B[cs] = 0; pos->hl ^= ZL[cap][cs]; pos->hh ^= ZH[cap][cs];
        acc_delta(na, nb, cap, cs, -1);
    } else if (pos->B[to]) {
        cap = pos->B[to]; pos->hl ^= ZL[cap][to]; pos->hh ^= ZH[cap][to];
        acc_delta(na, nb, cap, to, -1);
    }
    st[9] = cap;
    i32 p = pos->B[from];
    pos->B[from] = 0; pos->hl ^= ZL[p][from]; pos->hh ^= ZH[p][from];
    acc_delta(na, nb, p, from, -1);
    i32 np = pr ? (pr | us) : p;
    pos->B[to] = (i8)np; pos->hl ^= ZL[np][to]; pos->hh ^= ZH[np][to];
    acc_delta(na, nb, np, to, 1);
    if ((p & 7) == KING) pos->kingSq[us >> 3] = to;
    if (fl & F_CASTLE) {
        i32 rf, rt;
        if (to == 97) { rf = 98; rt = 96; } else if (to == 93) { rf = 91; rt = 94; }
        else if (to == 27) { rf = 28; rt = 26; } else { rf = 21; rt = 24; }
        i32 rp = pos->B[rf]; pos->B[rf] = 0; pos->B[rt] = (i8)rp;
        pos->hl ^= ZL[rp][rf] ^ ZL[rp][rt]; pos->hh ^= ZH[rp][rf] ^ ZH[rp][rt];
        acc_delta(na, nb, rp, rf, -1);
        acc_delta(na, nb, rp, rt, 1);
    }
    pos->hl ^= ZCL[pos->castle]; pos->hh ^= ZCH[pos->castle];
    pos->castle &= CMASK[from] & CMASK[to];
    pos->hl ^= ZCL[pos->castle]; pos->hh ^= ZCH[pos->castle];
    pos->ep = 0;
    if (fl & F_DOUBLE) { pos->ep = (from + to) >> 1; pos->hl ^= ZEL[pos->ep]; pos->hh ^= ZEH[pos->ep]; }
    pos->half = ((p & 7) == PAWN || cap) ? 0 : pos->half + 1;
    pos->side ^= 8; pos->hl ^= ZSL; pos->hh ^= ZSH;
    if (attacked(pos, pos->kingSq[us >> 3], pos->side)) { unmake(pos); return 0; }
    return 1;
}

static i32 qsearch(Pos *pos, i32 alpha, i32 beta, i32 ply) {
    int inChk = attacked(pos, pos->kingSq[pos->side >> 3], pos->side ^ 8);
    if (ply >= 5) return nn_eval(pos);
    i32 stand = -INF;
    if (!inChk) {
        stand = nn_eval(pos);
        if (stand >= beta) return stand;
        if (stand > alpha) alpha = stand;
    }
    i32 buf[256], sc[256];
    i32 n = gen(pos, buf, inChk ? 0 : 1);
    for (int i = 0; i < n; i++) {
        i32 m = buf[i];
        if (mFlag(m) & F_CAP) {
            i32 v = (mFlag(m) & F_EP) ? PAWN : (pos->B[mTo(m)] & 7);
            i32 a = pos->B[mFrom(m)] & 7;
            sc[i] = 10000 + SEEVAL[v] * 10 - SEEVAL[a];
        } else if (mPromo(m)) {
            sc[i] = 9000;
        } else {
            sc[i] = 0;
        }
    }
    int legal = 0;
    for (int i = 0; i < n; i++) {
        int best = i;
        for (int j = i + 1; j < n; j++) if (sc[j] > sc[best]) best = j;
        i32 m = buf[best]; buf[best] = buf[i]; sc[best] = sc[i];
        if (!inChk && !mPromo(m)) {
            i32 v = (mFlag(m) & F_EP) ? PAWN : (pos->B[mTo(m)] & 7);
            if (stand + SEEVAL[v] + 200 < alpha) continue;
        }
        if (!make(pos, m)) continue;
        legal++;
        i32 s = -qsearch(pos, -beta, -alpha, ply + 1);
        unmake(pos);
        if (s >= beta) return s;
        if (s > alpha) alpha = s;
    }
    if (inChk && !legal) return -MATE + ply;
    return alpha;
}

static int has_non_pawn(const Pos *pos, i32 side) {
    for (int r = 0; r < 8; r++) {
        for (int f = 0; f < 8; f++) {
            i32 p = pos->B[sqOf(f, r)];
            if (p && (p & 8) == side) {
                i32 t = p & 7;
                if (t >= KNIGHT && t <= QUEEN) return 1;
            }
        }
    }
    return 0;
}

static i32 alphabeta(Pos *pos, i32 depth, i32 alpha, i32 beta, i32 ply, int allowNull) {
    int inChk = attacked(pos, pos->kingSq[pos->side >> 3], pos->side ^ 8);
    if (inChk && ply < MAXPLY - 4) depth++;
    if (depth <= 0) return qsearch(pos, alpha, beta, 0);
    if (ply > 0 && pos->half >= 100) return 0;
    if (ply >= MAXPLY - 2) return nn_eval(pos);

    i32 idx = pos->hl & (TTS - 1);
    i32 ttM = 0;
    if (ttKey[idx] == pos->hh && ttFlag[idx]) {
        ttM = ttMove[idx];
        if (ply > 0 && ttDepth[idx] >= depth) {
            i32 ts = ttScore[idx];
            if (ts > 29000) ts -= ply; else if (ts < -29000) ts += ply;
            if (ttFlag[idx] == 1 || (ttFlag[idx] == 2 && ts >= beta) || (ttFlag[idx] == 3 && ts <= alpha)) return ts;
        }
    }

    // Exact alpha-beta with TT, Killers, History & conservative LMR (no NMP/RFP/LMP to avoid tactical horizon errors)

    i32 buf[256], sc[256];
    i32 n = gen(pos, buf, 0);
    i32 sIdx = pos->side >> 3;
    for (int i = 0; i < n; i++) {
        i32 m = buf[i];
        if (m == ttM) sc[i] = 2000000;
        else if (mFlag(m) & F_CAP) {
            i32 v = (mFlag(m) & F_EP) ? PAWN : (pos->B[mTo(m)] & 7);
            i32 a = pos->B[mFrom(m)] & 7;
            sc[i] = 1000000 + SEEVAL[v] * 10 - SEEVAL[a];
        } else if (mPromo(m)) sc[i] = 950000;
        else if (m == killers[ply][0]) sc[i] = 900000;
        else if (m == killers[ply][1]) sc[i] = 800000;
        else sc[i] = hist[sIdx][mFrom(m)][mTo(m)];
    }

    int legal = 0;
    i32 best = -INF, bestM = 0, origA = alpha;
    for (int i = 0; i < n; i++) {
        int bi = i;
        for (int j = i + 1; j < n; j++) if (sc[j] > sc[bi]) bi = j;
        i32 m = buf[bi]; buf[bi] = buf[i]; sc[bi] = sc[i];
        if (!make(pos, m)) continue;
        legal++;
        i32 s;
        if (legal == 1) s = -alphabeta(pos, depth - 1, -beta, -alpha, ply + 1, 1);
        else {
            int quiet = !(mFlag(m) & F_CAP) && !mPromo(m);
            i32 R = (depth >= 3 && legal > 4 && quiet && !inChk) ? 1 : 0;
            s = -alphabeta(pos, depth - 1 - R, -alpha - 1, -alpha, ply + 1, 1);
            if (s > alpha && R > 0) s = -alphabeta(pos, depth - 1, -alpha - 1, -alpha, ply + 1, 1);
            if (s > alpha && s < beta) s = -alphabeta(pos, depth - 1, -beta, -alpha, ply + 1, 1);
        }
        unmake(pos);
        if (s > best) {
            best = s; bestM = m;
            if (s > alpha) {
                alpha = s;
                if (s >= beta) {
                    if (!(mFlag(m) & F_CAP) && !mPromo(m)) {
                        if (killers[ply][0] != m) {
                            killers[ply][1] = killers[ply][0];
                            killers[ply][0] = m;
                        }
                        i32 bonus = depth * depth;
                        hist[sIdx][mFrom(m)][mTo(m)] += bonus;
                        if (hist[sIdx][mFrom(m)][mTo(m)] > 500000) {
                            for (int f = 0; f < 120; f++)
                                for (int t = 0; t < 120; t++)
                                    hist[sIdx][f][t] >>= 1;
                        }
                    }
                    break;
                }
            }
        }
    }
    if (!legal) return inChk ? (-MATE + ply) : 0;
    i32 st_s = best;
    if (st_s > 29000) st_s += ply; else if (st_s < -29000) st_s -= ply;
    ttKey[idx] = pos->hh; ttMove[idx] = bestM; ttScore[idx] = (i16)st_s;
    ttDepth[idx] = (i8)depth; ttFlag[idx] = (i8)(best >= beta ? 2 : (best > origA ? 1 : 3));
    return best;
}

EXPORT int eval_fen(const char *fen) {
    if (!net_loaded) return 0;
    Pos *pos = (Pos *)malloc(sizeof(Pos));
    if (!pos) return 0;
    load_fen(pos, fen);
    int r = nn_eval(pos);
    free(pos);
    return r;
}

EXPORT int search_fen(const char *fen, int depth) {
    if (!net_loaded) return 0;
    Pos *pos = (Pos *)malloc(sizeof(Pos));
    if (!pos) return 0;
    load_fen(pos, fen);
    i32 best = 0;
    for (int d = 1; d <= depth; d++) {
        if (d < 4) {
            best = alphabeta(pos, d, -INF, INF, 0, 1);
        } else {
            i32 delta = 35;
            i32 a = imax(-INF, best - delta), b = imin(INF, best + delta);
            while (1) {
                i32 sc = alphabeta(pos, d, a, b, 0, 1);
                if (sc <= a) { a = imax(-INF, a - delta); delta *= 2; }
                else if (sc >= b) { b = imin(INF, b + delta); delta *= 2; }
                else { best = sc; break; }
                if (delta > 2000) { best = alphabeta(pos, d, -INF, INF, 0, 1); break; }
            }
        }
    }
    free(pos);
    return best;
}

EXPORT void clear_tt(void) {
    memset(ttKey, 0, sizeof(ttKey));
    memset(ttFlag, 0, sizeof(ttFlag));
    memset(killers, 0, sizeof(killers));
    memset(hist, 0, sizeof(hist));
}

static void uci_sq(i32 sq, char *out) {
    out[0] = (char)('a' + FILE_T[sq]);
    out[1] = (char)('8' - ROW_T[sq]);
}

EXPORT int search_root_multi(const char *fen, int depth, int top_n, char *out_buf, int out_len) {
    if (!net_loaded || !out_buf || out_len <= 0) return 0;
    out_buf[0] = 0;
    Pos *pos = (Pos *)malloc(sizeof(Pos));
    if (!pos) return 0;
    load_fen(pos, fen);

    i32 buf[256], moves[256], scores[256];
    i32 n = gen(pos, buf, 0);
    int nm = 0;
    for (int i = 0; i < n; i++) {
        if (!make(pos, buf[i])) continue;
        unmake(pos);
        moves[nm] = buf[i];
        scores[nm] = 0;
        nm++;
    }
    if (nm == 0) { free(pos); return 0; }
    if (top_n > nm) top_n = nm;

    for (int d = 1; d <= depth; d++) {
        for (int i = 0; i < nm; i++) {
            i32 m = moves[i];
            make(pos, m);
            i32 s;
            int eff_top = (d >= 7 && top_n > 3) ? 3 : top_n;
            if (d < 4 || i < eff_top) {
                if (d < 4) {
                    s = -alphabeta(pos, d - 1, -INF, INF, 1, 1);
                } else {
                    i32 delta = 35;
                    i32 a = imax(-INF, scores[i] - delta), b = imin(INF, scores[i] + delta);
                    while (1) {
                        s = -alphabeta(pos, d - 1, -b, -a, 1, 1);
                        if (s <= a) { a = imax(-INF, a - delta); delta *= 2; }
                        else if (s >= b) { b = imin(INF, b + delta); delta *= 2; }
                        else break;
                        if (delta > 2000) { s = -alphabeta(pos, d - 1, -INF, INF, 1, 1); break; }
                    }
                }
            } else {
                i32 cutoff = scores[eff_top - 1] - 10;
                s = -alphabeta(pos, d - 1, -cutoff - 1, -cutoff, 1, 1);
                if (s > cutoff) {
                    s = -alphabeta(pos, d - 1, -INF, -cutoff, 1, 1);
                }
            }
            unmake(pos);
            scores[i] = s;
        }
        // Sort moves descending by score after each depth
        for (int i = 0; i < nm; i++) {
            int bi = i;
            for (int j = i + 1; j < nm; j++) if (scores[j] > scores[bi]) bi = j;
            if (bi != i) {
                i32 tm = moves[i]; moves[i] = moves[bi]; moves[bi] = tm;
                i32 ts = scores[i]; scores[i] = scores[bi]; scores[bi] = ts;
            }
        }
    }

    int pos_out = 0;
    for (int i = 0; i < nm; i++) {
        i32 m = moves[i];
        char u[8];
        uci_sq(mFrom(m), u);
        uci_sq(mTo(m), u + 2);
        int ul = 4;
        i32 pr = mPromo(m);
        if (pr) {
            u[4] = (pr == QUEEN ? 'q' : (pr == ROOK ? 'r' : (pr == BISHOP ? 'b' : 'n')));
            ul = 5;
        }
        u[ul] = 0;
        int w = snprintf(out_buf + pos_out, out_len - pos_out, "%s:%d\n", u, (int)scores[i]);
        if (w <= 0 || pos_out + w >= out_len) break;
        pos_out += w;
    }
    free(pos);
    return nm;
}
