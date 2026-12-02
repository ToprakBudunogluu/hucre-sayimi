"""Ayar kümesi seçimi için ortak yardımcılar (CONTEXT.md 12.6 / 12.9).

Skor = mean(micro F1@0.5, micro F1@0.7). Eşli bootstrap: aynı indeks matrisi tüm kombinasyonlarda.
"""
import numpy as np
import pandas as pd

N_BOOT, BOOT_SEED = 1000, 0
SCORE_T = ("0.5", "0.7")


def boot_indices(n, n_boot=N_BOOT, seed=BOOT_SEED):
    """run_watershed_grid.py ile birebir aynı matris (aynı rng çağrısı)."""
    return np.random.default_rng(seed).integers(0, n, size=(n_boot, n))


def micro_f1(tp, fp, fn):
    d = 2 * tp + fp + fn
    return np.where(d > 0, 2 * tp / np.maximum(d, 1), np.nan)


def combo_scores(d, idx, thresholds=SCORE_T):
    """d: tek kombinasyonun görüntü satırları (sabit görüntü sırasıyla), sütunlar tp_0.5, fp_0.5, ...
    Döner: (tam örnek skoru, bootstrap skor dizisi, {t: tam örnek F1})."""
    full, boot, f1 = [], [], {}
    for t in thresholds:
        tp, fp, fn = (d[f"{c}_{t}"].to_numpy() for c in ("tp", "fp", "fn"))
        f1[t] = float(micro_f1(tp.sum(), fp.sum(), fn.sum()))
        full.append(f1[t])
        boot.append(micro_f1(tp[idx].sum(1), fp[idx].sum(1), fn[idx].sum(1)))
    return float(np.mean(full)), np.mean(boot, axis=0), f1


def paired_equivalence(full, boot):
    """full: {gid: skor}, boot: {gid: bootstrap dizisi}. B = en yüksek skor (eşitlikte küçük gid).
    Döner: (B, DataFrame[gid, score, diff_vs_B, diff_ci_lo, diff_ci_hi, equiv_B])."""
    gids = sorted(full)
    B = max(gids, key=lambda g: (full[g], -g))
    rows = []
    for g in gids:
        lo, hi = np.nanpercentile(boot[B] - boot[g], [2.5, 97.5])
        rows.append(dict(gid=g, score=full[g], diff_vs_B=full[B] - full[g],
                         diff_ci_lo=lo, diff_ci_hi=hi, equiv_B=bool(lo <= 0 <= hi)))
    return B, pd.DataFrame(rows)
