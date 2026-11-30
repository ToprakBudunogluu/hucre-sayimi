"""Baseline hattını (watershed yok, varsayılan parametreler) YALNIZCA ayar kümesinde koşturur.

Metrikler iki kez raporlanır: 40 görüntünün tümü ve yalnız boş olmayanlar
(boş görüntüler hatası 0 olan "bedava" noktalar; MAE'yi düşürür, r'yi şişirir).
Görüntü başına sonuçlar: results/baseline_tune.csv
Proje kökünden:  python explore/run_baseline.py
"""
import sys
sys.path.insert(0, "src")

import json
from pathlib import Path
import pandas as pd
from skimage import io
from data_utils import ROOT, decode
from pipeline import pipeline, DEFAULT_PARAMS
from evaluate import count_metrics

split = json.load(open("split.json"))
names = split["tune"]

rows = []
for name in names:
    ip = next((ROOT / "images").rglob(name))
    mp = next((ROOT / "masks").rglob(Path(name).stem + ".png"))
    im = io.imread(ip)
    n_ref = int(decode(io.imread(mp)).max())
    _, n_pred = pipeline(im)
    rows.append(dict(name=name, n_ref=n_ref, n_pred=n_pred, err=n_pred - n_ref))

df = pd.DataFrame(rows)
Path("results").mkdir(exist_ok=True)
df.to_csv("results/baseline_tune.csv", index=False)

print("Parametreler:", DEFAULT_PARAMS)
nz = df[df.n_ref > 0]
table = pd.DataFrame({f"tümü (n={len(df)})": count_metrics(df.n_ref, df.n_pred),
                      f"boş olmayan (n={len(nz)})": count_metrics(nz.n_ref, nz.n_pred)})
keep = ["MAE", "MAPE_%", "median_APE_%", "mean_signed_error", "total_ref", "total_pred",
        "total_rel_error_%", "pearson_r", "n_over", "n_under", "n_exact", "n_zero_ref"]
print("\nAyar kümesi sayım metrikleri:")
print(table.loc[keep].to_string(float_format=lambda x: f"{x:.3f}"))
print("\nEn kötü 5 görüntü (|hata|):")
print(df.reindex(df.err.abs().sort_values(ascending=False).index).head(5).to_string(index=False))
