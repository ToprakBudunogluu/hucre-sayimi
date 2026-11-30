"""Betimleyici: görüntülerde doygun piksel (12 bit tavanı = 4095) ne kadar yaygın?

Görüntü özelliği, performans metriği değil; 200 görüntünün hepsine bakılır.
Tablo: results/saturation.csv
Proje kökünden:  python explore/check_saturation.py
"""
import sys
sys.path.insert(0, "src")

import json
from pathlib import Path
import numpy as np
import pandas as pd
from skimage import io
from data_utils import find

SAT = 4095
split = json.load(open("split.json"))
tune = set(split["tune"])

rows = []
for ip in find("images", "*.tif", "*.tiff"):
    im = io.imread(ip)
    rows.append(dict(name=ip.name, set="tune" if ip.name in tune else "test",
                     max=int(im.max()), n_saturated=int((im >= SAT).sum()),
                     p99=float(np.percentile(im, 99)), p999=float(np.percentile(im, 99.9))))
df = pd.DataFrame(rows).sort_values("n_saturated", ascending=False)
Path("results").mkdir(exist_ok=True)
df.to_csv("results/saturation.csv", index=False)

sat = df[df.n_saturated > 0]
print(f"Görüntü sayısı: {len(df)}")
print(f"Doygun pikseli (=={SAT}) olan görüntü: {len(sat)}")
print(f"p99.9 >= 3500 olan görüntü: {(df.p999 >= 3500).sum()}")
print(f"max >= 3500 olan görüntü: {(df['max'] >= 3500).sum()}")
print("\nmax dağılımı (yüzdelik 50/90/95/99):",
      np.percentile(df["max"], [50, 90, 95, 99]).round().astype(int))
print("p99.9 dağılımı (yüzdelik 50/90/95/99):",
      np.percentile(df.p999, [50, 90, 95, 99]).round().astype(int))
if len(sat):
    print("\nDoygun pikseli olan görüntüler:")
    print(sat.round(1).to_string(index=False))
