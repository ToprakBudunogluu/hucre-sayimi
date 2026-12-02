"""Baseline hattını (watershed yok, varsayılan parametreler) YALNIZCA ayar kümesinde koşturur.

Metrikler iki kez raporlanır: 40 görüntünün tümü ve yalnız boş olmayanlar
(boş görüntüler hatası 0 olan "bedava" noktalar; MAE'yi düşürür, r'yi şişirir).
Görüntü başına sonuçlar: results/baseline_tune.csv
Proje kökünden:  python -m experiments.run_baseline
"""

import json
from pathlib import Path
import pandas as pd
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from hucre_sayimi.pipeline import pipeline, DEFAULT_PARAMS
from hucre_sayimi.evaluation.count import count_metrics
from experiments.paths import DATASET_ROOT, RESULTS_DIR, SPLIT_FILE

split = json.loads(SPLIT_FILE.read_text())
names = split["tune"]

rows = []
for name in names:
    ip = next((DATASET_ROOT / "images").rglob(name))
    mp = next((DATASET_ROOT / "masks").rglob(Path(name).stem + ".png"))
    im = io.imread(ip)
    n_ref = int(decode(io.imread(mp)).max())
    _, n_pred = pipeline(im)
    rows.append(dict(name=name, n_ref=n_ref, n_pred=n_pred, err=n_pred - n_ref))

df = pd.DataFrame(rows)
RESULTS_DIR.mkdir(exist_ok=True)
df.to_csv(RESULTS_DIR / "baseline_tune.csv", index=False)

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
