"""Watershed parametre ızgarası, YALNIZCA ayar kümesinde. En iyiyi SEÇMEZ, sadece tablo üretir.

Kullanım (proje kökünden):
  python -m experiments.run_watershed_grid coarse   # 1. tur, 19 kombinasyon
  python -m experiments.run_watershed_grid fine     # 2. tur (SON), 10 kombinasyon

Çıktılar (tur = coarse | fine):
  results/watershed_grid.csv / watershed_grid_fine.csv              kombinasyon başına özet
  results/watershed_grid_per_image.csv / ..._fine_per_image.csv     kombinasyon x görüntü (TP/FP/FN dahil)

Bootstrap: görüntü düzeyinde, 1000 tekrar, seed=0, 40 görüntü yerine koymalı. İndeks matrisi
bir kez üretilir ve tüm kombinasyonlarda (iki turda da) aynıdır -> eşli karşılaştırma mümkün
(CONTEXT.md 12.6). Micro F1, her tekrarda TP/FP/FN toplanarak hesaplanır.
"""
import sys

import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from hucre_sayimi.pipeline import pipeline
from hucre_sayimi.evaluation.count import count_metrics
from hucre_sayimi.evaluation.segmentation import evaluate_image, aggregate
from experiments.paths import DATASET_ROOT, RESULTS_DIR, SPLIT_FILE

THRESHOLDS = (0.5, 0.7, 0.9)
N_BOOT, BOOT_SEED = 1000, 0


def plm(s, d):
    return {"use_watershed": True, "marker_method": "peak_local_max", "dist_smooth_sigma": s, "min_distance": d}


def hmax(s, h):
    return {"use_watershed": True, "marker_method": "h_maxima", "dist_smooth_sigma": s, "h": h}


GRIDS = {
    # 1. tur: 1 baseline + 9 peak_local_max + 9 h_maxima = 19
    "coarse": [{"use_watershed": False}]
              + [plm(s, d) for s, d in itertools.product([0.0, 1.0, 2.0], [5, 7, 10])]
              + [hmax(s, h) for s, h in itertools.product([0.0, 1.0, 2.0], [1.0, 2.0, 3.0])],
    # 2. tur (SON): 8 peak_local_max + 2 h_maxima = 10
    "fine": [plm(s, d) for s, d in itertools.product([1.0, 1.5], [3, 4, 5, 6])]
            + [hmax(1.0, h) for h in [0.25, 0.5]],
}
SUFFIX = {"coarse": "", "fine": "_fine"}


def tag(g):
    if not g["use_watershed"]:
        return "baseline"
    if g["marker_method"] == "peak_local_max":
        return f"plm s={g['dist_smooth_sigma']:g} md={g['min_distance']}"
    return f"hmax s={g['dist_smooth_sigma']:g} h={g['h']:g}"


def micro_f1(tp, fp, fn):
    d = 2 * tp + fp + fn
    return np.where(d > 0, 2 * tp / np.maximum(d, 1), np.nan)


def boot_ci(df, idx, t):
    """df: tek kombinasyonun görüntü satırları (split sırasıyla). idx: (N_BOOT, n) indeks."""
    k = f"{t:g}"
    tp, fp, fn = (df[f"{c}_{k}"].to_numpy()[idx].sum(axis=1) for c in ("tp", "fp", "fn"))
    lo, hi = np.nanpercentile(micro_f1(tp, fp, fn), [2.5, 97.5])
    return lo, hi


round_ = sys.argv[1] if len(sys.argv) > 1 else ""
if round_ not in GRIDS:
    sys.exit(f"kullanım: python {sys.argv[0]} coarse|fine")
GRID = GRIDS[round_]

print(f"Izgara '{round_}' ({len(GRID)} kombinasyon; diğer parametreler varsayılan):")
for i, g in enumerate(GRID):
    print(f"  {i:2d}  {tag(g)}")

names = json.loads(SPLIT_FILE.read_text())["tune"]          # sıralı -> bootstrap indeksleri sabit
data = []
for name in names:
    im = io.imread(next((DATASET_ROOT / "images").rglob(name)))
    ref = decode(io.imread(next((DATASET_ROOT / "masks").rglob(Path(name).stem + ".png"))))
    data.append((name, im, ref))
boot_idx = np.random.default_rng(BOOT_SEED).integers(0, len(names), size=(N_BOOT, len(names)))

# Eşli karşılaştırma için baseline her turda referans alınır.
base_err = None
per_image, summary = [], []
for i, g in enumerate([{"use_watershed": False}] + GRID if round_ == "fine" else GRID):
    rows, segs = [], []
    for name, im, ref in data:
        lab, n = pipeline(im, g)
        seg = evaluate_image(ref, lab, thresholds=THRESHOLDS, min_ref_area=0)
        segs.append(seg)
        row = dict(tag=tag(g), name=name, n_ref=int(ref.max()), n_pred=n, err=n - int(ref.max()))
        for t in THRESHOLDS:
            row.update({f"{c}_{t:g}": seg[t][c] for c in ("tp", "fp", "fn", "f1")})
        rows.append(row)
    df = pd.DataFrame(rows)
    if base_err is None and not g["use_watershed"]:
        base_err = df.set_index("name").err.abs()
        if round_ == "fine":       # baseline yalnız karşılaştırma için koşuldu, tabloya girmez
            continue
    combo = len(summary)
    df.insert(0, "combo", combo)
    per_image.append(df)

    nz = df[df.n_ref > 0]
    cm, cm_nz = count_metrics(df.n_ref, df.n_pred), count_metrics(nz.n_ref, nz.n_pred)
    agg = aggregate(segs)
    d = df.set_index("name").err.abs().reindex(base_err.index) - base_err
    s = dict(round=round_, combo=combo, tag=tag(g),
             **{k: g.get(k) for k in ["use_watershed", "marker_method", "dist_smooth_sigma", "min_distance", "h"]},
             MAE=cm["MAE"], MAE_nonempty=cm_nz["MAE"],
             signed_err=cm["mean_signed_error"], total_signed=cm["total_pred"] - cm["total_ref"],
             total_rel_err_pct=cm["total_rel_error_%"], r=cm["pearson_r"], r_nonempty=cm_nz["pearson_r"],
             n_over=cm["n_over"], n_under=cm["n_under"], n_exact=cm["n_exact"],
             P_05=agg[0.5]["precision"], R_05=agg[0.5]["recall"],
             F1_05=agg[0.5]["f1"], F1_07=agg[0.7]["f1"], F1_09=agg[0.9]["f1"])
    for t in (0.5, 0.7):
        s[f"F1_{t:g}_ci_lo".replace(".", "")], s[f"F1_{t:g}_ci_hi".replace(".", "")] = boot_ci(df, boot_idx, t)
    s.update(vs_base_better=int((d < 0).sum()), vs_base_worse=int((d > 0).sum()), vs_base_same=int((d == 0).sum()))
    summary.append(s)
    print(f"  bitti {combo:2d}/{len(GRID) - 1}", end="\r")

out = pd.DataFrame(summary)
RESULTS_DIR.mkdir(exist_ok=True)
out.to_csv(RESULTS_DIR / f"watershed_grid{SUFFIX[round_]}.csv", index=False)
pd.concat(per_image).to_csv(RESULTS_DIR / f"watershed_grid{SUFFIX[round_]}_per_image.csv", index=False)

pd.set_option("display.width", 250)
print(f"\nAyar kümesi (n={len(names)}), kombinasyon sırasıyla (SIRALANMADI, seçim yapılmadı):")
print(out[["combo", "tag", "MAE", "MAE_nonempty", "signed_err", "total_signed", "total_rel_err_pct",
           "r", "r_nonempty", "n_over", "n_under", "vs_base_better", "vs_base_worse", "vs_base_same"]]
      .to_string(index=False, float_format=lambda x: f"{x:.3f}"))
print()
print(out[["combo", "tag", "P_05", "R_05", "F1_05", "F1_05_ci_lo", "F1_05_ci_hi",
           "F1_07", "F1_07_ci_lo", "F1_07_ci_hi", "F1_09"]]
      .to_string(index=False, float_format=lambda x: f"{x:.3f}"))
