"""Filtre / eşikleme ızgarası ve seçimi, CONTEXT.md 12.9. YALNIZCA ayar kümesi.

Watershed #28'de sabit (h_maxima, σ=1, h=0.5). 4 filtre x 10 eşik = 40 kombinasyon; #0 = varsayılan.
Seçim: 12.6 skoru + eşli bootstrap eşdeğerliği; #0 B'ye eşdeğerse #0, değilse eşdeğerler arasında
en küçük |toplam sapma|, eşitlikte küçük numara.

Çıktılar: results/filter_grid.csv (özet + seçim), results/filter_grid_per_image.csv
Proje kökünden:  python -m experiments.run_filter_grid
"""

import itertools
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from hucre_sayimi.pipeline import pipeline
from hucre_sayimi.evaluation.count import count_metrics
from hucre_sayimi.evaluation.segmentation import evaluate_image
from experiments.selection import boot_indices, combo_scores, paired_equivalence
from experiments.paths import DATASET_ROOT, RESULTS_DIR, SPLIT_FILE

THRESHOLDS = (0.5, 0.7, 0.9)
WATERSHED = {"use_watershed": True, "marker_method": "h_maxima", "dist_smooth_sigma": 1.0, "h": 0.5}
FILTERS = [{"denoise": "gauss", "gauss_sigma": 1.0}, {"denoise": "gauss", "gauss_sigma": 2.0},
           {"denoise": "median", "median_size": 3}, {"denoise": "median", "median_size": 5}]
THRESH = [{"threshold": "otsu"}] + [{"threshold": "adaptive", "adaptive_block": b, "adaptive_offset": o}
                                    for b, o in itertools.product([51, 101, 151], [0.0, -0.02, -0.05])]
GRID = [{**WATERSHED, **f, **t} for f, t in itertools.product(FILTERS, THRESH)]   # #0 = gauss1 + otsu


def tag(g):
    f = f"gauss s={g['gauss_sigma']:g}" if g["denoise"] == "gauss" else f"median {g['median_size']}"
    t = "otsu" if g["threshold"] == "otsu" else f"adapt b={g['adaptive_block']} o={g['adaptive_offset']:g}"
    return f"{f} | {t}"


NAMES = json.loads(SPLIT_FILE.read_text())["tune"]
_DATA = {}


def _load(name):
    if name not in _DATA:
        im = io.imread(next((DATASET_ROOT / "images").rglob(name)))
        ref = decode(io.imread(next((DATASET_ROOT / "masks").rglob(Path(name).stem + ".png"))))
        _DATA[name] = (im, ref)
    return _DATA[name]


def run_one(job):
    gid, name = job
    im, ref = _load(name)
    lab, n = pipeline(im, GRID[gid])
    seg = evaluate_image(ref, lab, thresholds=THRESHOLDS, min_ref_area=0)
    row = dict(combo=gid, tag=tag(GRID[gid]), name=name, n_ref=int(ref.max()), n_pred=n, err=n - int(ref.max()))
    for t in THRESHOLDS:
        row.update({f"{c}_{t:g}": seg[t][c] for c in ("tp", "fp", "fn", "f1")})
    return row


if __name__ == "__main__":
    assert GRID[0]["denoise"] == "gauss" and GRID[0]["gauss_sigma"] == 1.0 and GRID[0]["threshold"] == "otsu"
    # Görüntü sırasına göre gruplanmış işler: her işçi kendi görüntülerini önbelleğe alır.
    jobs = [(g, n) for n in NAMES for g in range(len(GRID))]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        rows = list(ex.map(run_one, jobs, chunksize=len(GRID)))
    per = pd.DataFrame(rows).sort_values(["combo", "name"])
    idx = boot_indices(len(NAMES))

    full, boot, info = {}, {}, {}
    for g in range(len(GRID)):
        d = per[per.combo == g].set_index("name").reindex(NAMES)
        full[g], boot[g], f1 = combo_scores(d, idx)
        cm = count_metrics(d.n_ref, d.n_pred)
        f9 = d[["tp_0.9", "fp_0.9", "fn_0.9"]].sum()
        info[g] = dict(tag=tag(GRID[g]), F1_05=f1["0.5"], F1_07=f1["0.7"],
                       F1_09=2 * f9.iloc[0] / max(2 * f9.iloc[0] + f9.iloc[1] + f9.iloc[2], 1),
                       P_05=d["tp_0.5"].sum() / max(d["tp_0.5"].sum() + d["fp_0.5"].sum(), 1),
                       R_05=d["tp_0.5"].sum() / max(d["tp_0.5"].sum() + d["fn_0.5"].sum(), 1),
                       MAE=cm["MAE"], total_signed=cm["total_pred"] - cm["total_ref"],
                       n_over=cm["n_over"], n_under=cm["n_under"], **GRID[g])
    B, eq = paired_equivalence(full, boot)
    out = pd.DataFrame([{"gid": g, **info[g]} for g in range(len(GRID))]).merge(eq, on="gid")
    cand = out[out.equiv_B]
    if bool(out.loc[out.gid == 0, "equiv_B"].iloc[0]):
        chosen, why = 0, "varsayılan #0 B'ye eşdeğer -> #0 kalır"
    else:
        chosen = int(cand.assign(a=cand.total_signed.abs()).sort_values(["a", "gid"]).gid.iloc[0])
        why = "#0 eşdeğer değil -> eşdeğerler arasında en küçük |toplam sapma|"
    out["chosen"] = out.gid == chosen

    RESULTS_DIR.mkdir(exist_ok=True)
    per.to_csv(RESULTS_DIR / "filter_grid_per_image.csv", index=False)
    out.to_csv(RESULTS_DIR / "filter_grid.csv", index=False)
    pd.set_option("display.width", 250)
    cols = ["gid", "tag", "P_05", "R_05", "F1_05", "F1_07", "F1_09", "MAE", "total_signed",
            "n_over", "n_under", "score", "diff_ci_lo", "diff_ci_hi", "equiv_B", "chosen"]
    print(out.sort_values("score", ascending=False)[cols].to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print(f"\nB = #{B} ({info[B]['tag']}); eşdeğerler: {sorted(cand.gid.tolist())}")
    print(f"SEÇİLEN: #{chosen} ({info[chosen]['tag']}) — {why}")
