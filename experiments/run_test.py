"""TEST KÜMESİ — TEK KOŞUM (CONTEXT.md 12.9). Satırlar ve dilimler önceden sabitlendi; buradan seçim yapılmaz.

Satırlar ayar kümesi sonuçlarından (results/filter_grid.csv) türetilir:
  F            : filter_grid'de seçilen kombinasyon
  watershed_yok: F, use_watershed=False
  filtre_degisik: F'nin eşiğiyle, diğer filtre türünün ayar kümesinde en yüksek skorlu kombinasyonu
  esik_degisik : F'nin filtresiyle, diğer eşik türünün ayar kümesinde en yüksek skorlu kombinasyonu
  baseline     : tüm varsayılanlar, watershed yok
Çıktılar: results/test_summary.csv, results/test_per_image.csv, results/test_min_ref_area.csv, results/test_strata.csv
Proje kökünden:  python -m experiments.run_test
"""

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
from experiments.selection import boot_indices, micro_f1
from experiments.paths import DATASET_ROOT, RESULTS_DIR, SPLIT_FILE

THRESHOLDS = (0.5, 0.7, 0.9)
MIN_REF_AREAS = (0, 10, 20, 30, 50)
KEYS = ["use_watershed", "marker_method", "dist_smooth_sigma", "h", "denoise", "gauss_sigma",
        "median_size", "threshold", "adaptive_block", "adaptive_offset"]
SATURATED = ("IXMtest_F22_s6_w1F4C7ADE4", "IXMtest_L11_s4_w13C057BB5")   # F22_s6 adında iki dosya var; doygun olan w1F4C7ADE4


def params_of(row):
    p = {k: row[k] for k in KEYS if k in row and pd.notna(row[k])}
    for k in ("median_size", "adaptive_block"):
        if k in p:
            p[k] = int(p[k])
    p["use_watershed"] = bool(p["use_watershed"])
    return p


def build_rows():
    g = pd.read_csv(RESULTS_DIR / "filter_grid.csv")
    F = g[g.chosen].iloc[0]
    same_t = (g.threshold == F.threshold) & (
        (g.threshold == "otsu") | ((g.adaptive_block == F.adaptive_block) & (g.adaptive_offset == F.adaptive_offset)))
    same_f = (g.denoise == F.denoise) & (
        (g.gauss_sigma == F.gauss_sigma) if F.denoise == "gauss" else (g.median_size == F.median_size))
    filt = g[same_t & (g.denoise != F.denoise)].sort_values(["score", "gid"], ascending=[False, True]).iloc[0]
    thr = g[same_f & (g.threshold != F.threshold)].sort_values(["score", "gid"], ascending=[False, True]).iloc[0]
    rows = {"F": params_of(F),
            "watershed_yok": {**params_of(F), "use_watershed": False},
            "filtre_degisik": params_of(filt),
            "esik_degisik": params_of(thr),
            "baseline": {}}
    tags = {"F": F.tag, "watershed_yok": F.tag + " | watershed yok", "filtre_degisik": filt.tag,
            "esik_degisik": thr.tag, "baseline": "varsayılan, watershed yok"}
    return rows, tags


_DATA = {}


def _load(name):
    if name not in _DATA:
        im = io.imread(next((DATASET_ROOT / "images").rglob(name)))
        ref = decode(io.imread(next((DATASET_ROOT / "masks").rglob(Path(name).stem + ".png"))))
        _DATA[name] = (im, ref)
    return _DATA[name]


def run_one(job):
    key, name, params = job
    im, ref = _load(name)
    lab, _ = pipeline(im, params)
    out = []
    for mra in (MIN_REF_AREAS if key == "F" else (0,)):
        seg = evaluate_image(ref, lab, thresholds=THRESHOLDS, min_ref_area=mra)
        row = dict(row=key, min_ref_area=mra, name=name, n_ref=seg[0.5]["n_ref"], n_pred=seg[0.5]["n_pred"],
                   p99=float(np.percentile(im, 99)))
        row["err"] = row["n_pred"] - row["n_ref"]
        for t in THRESHOLDS:
            row.update({f"{c}_{t:g}": seg[t][c] for c in ("tp", "fp", "fn")})
        out.append(row)
    return out


def seg_summary(d, idx=None):
    s = {}
    for t in ("0.5", "0.7", "0.9"):
        tp, fp, fn = (d[f"{c}_{t}"].to_numpy() for c in ("tp", "fp", "fn"))
        s[f"P_{t}"] = tp.sum() / max(tp.sum() + fp.sum(), 1)
        s[f"R_{t}"] = tp.sum() / max(tp.sum() + fn.sum(), 1)
        s[f"F1_{t}"] = float(micro_f1(tp.sum(), fp.sum(), fn.sum()))
        if idx is not None and t != "0.9":
            s[f"F1_{t}_lo"], s[f"F1_{t}_hi"] = np.nanpercentile(
                micro_f1(tp[idx].sum(1), fp[idx].sum(1), fn[idx].sum(1)), [2.5, 97.5])
    return s


if __name__ == "__main__":
    ROWS, TAGS = build_rows()
    NAMES = json.loads(SPLIT_FILE.read_text())["test"]
    jobs = [(key, name, params) for name in NAMES for key, params in ROWS.items()]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        per = pd.DataFrame([r for rs in ex.map(run_one, jobs, chunksize=len(ROWS)) for r in rs])
    idx = boot_indices(len(NAMES))

    summary = []
    for key in ROWS:
        d = per[(per.row == key) & (per.min_ref_area == 0)].set_index("name").reindex(NAMES)
        nz = d[d.n_ref > 0]
        cm, cmz = count_metrics(d.n_ref, d.n_pred), count_metrics(nz.n_ref, nz.n_pred)
        mae_boot = np.abs(d.err.to_numpy())[idx].mean(1)
        summary.append(dict(row=key, tag=TAGS[key], params=json.dumps(ROWS[key]),
                            MAE=cm["MAE"], MAE_lo=np.percentile(mae_boot, 2.5), MAE_hi=np.percentile(mae_boot, 97.5),
                            MAE_nonempty=cmz["MAE"], MAPE_nonempty=cmz["MAPE_%"],
                            mean_signed=cm["mean_signed_error"], total_signed=cm["total_pred"] - cm["total_ref"],
                            total_rel_pct=cm["total_rel_error_%"], r=cm["pearson_r"], r_nonempty=cmz["pearson_r"],
                            n_over=cm["n_over"], n_under=cm["n_under"], n_exact=cm["n_exact"],
                            **seg_summary(d, idx)))
    summ = pd.DataFrame(summary)

    Fd = per[per.row == "F"]
    mra = pd.DataFrame([dict(min_ref_area=m, **seg_summary(Fd[Fd.min_ref_area == m]),
                             n_ref_total=int(Fd[Fd.min_ref_area == m].n_ref.sum()))
                        for m in MIN_REF_AREAS])

    F0 = Fd[Fd.min_ref_area == 0].copy()
    nonempty = F0[F0.n_ref > 0]
    F0["yogunluk"] = pd.qcut(F0.n_ref.rank(method="first"), 3, labels=["seyrek", "orta", "yogun"])
    F0["parlaklik"] = pd.qcut(F0.p99.rank(method="first"), 3, labels=["sonuk", "orta", "parlak"])
    strata = []
    for col in ("yogunluk", "parlaklik"):
        for lvl, d in F0.groupby(col, observed=True):
            strata.append(dict(dilim=col, duzey=lvl, n=len(d), n_ref_min=int(d.n_ref.min()), n_ref_max=int(d.n_ref.max()),
                               p99_min=d.p99.min(), p99_max=d.p99.max(), MAE=d.err.abs().mean(),
                               total_signed=int(d.err.sum()), **{k: v for k, v in seg_summary(d).items() if k.startswith("F1")}))
    for name, d in [("bos", F0[F0.n_ref == 0])] + [(s, F0[F0.name.str.startswith(s)]) for s in SATURATED]:
        strata.append(dict(dilim="ozel", duzey=name, n=len(d), n_ref_min=int(d.n_ref.min()), n_ref_max=int(d.n_ref.max()),
                           p99_min=d.p99.min(), p99_max=d.p99.max(), MAE=d.err.abs().mean(), total_signed=int(d.err.sum()),
                           n_pred=int(d.n_pred.sum()), **{k: v for k, v in seg_summary(d).items() if k.startswith("F1")}))
    strata = pd.DataFrame(strata)

    RESULTS_DIR.mkdir(exist_ok=True)
    per.to_csv(RESULTS_DIR / "test_per_image.csv", index=False)
    summ.to_csv(RESULTS_DIR / "test_summary.csv", index=False)
    mra.to_csv(RESULTS_DIR / "test_min_ref_area.csv", index=False)
    strata.to_csv(RESULTS_DIR / "test_strata.csv", index=False)

    pd.set_option("display.width", 250)
    ff = lambda x: f"{x:.3f}"
    print(f"TEST KÜMESİ n={len(NAMES)} (boş olmayan {len(nonempty)})\n")
    print(summ.drop(columns=["params"]).set_index("row").T.to_string(float_format=ff))
    print("\nF, min_ref_area süpürmesi:")
    print(mra.to_string(index=False, float_format=ff))
    print("\nF, zorluk dilimleri:")
    print(strata.to_string(index=False, float_format=ff))
