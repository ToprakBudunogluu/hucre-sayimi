"""Boş görüntüler basit bir parlaklık istatistiğiyle ayrılabilir mi?

Her görüntü için p1 (arka plan), p99 ve p99/p1 oranını hesaplar; boş maskeli
(referans sayısı 0) ve boş olmayan görüntüleri karşılaştırır. Asıl soru:
boş olmayan görüntülerin EN DÜŞÜK değeri, boş görüntülerin EN YÜKSEK değerinden
ne kadar uzakta (ayırma payı)?

Proje kökünden çalıştırın:  python -m explore.check_empty
"""

import numpy as np
import pandas as pd
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from experiments.paths import find

imgs = find("images", "*.tif", "*.tiff")
masks = {p.stem: p for p in find("masks", "*.png")}

rows = []
for ip in imgs:
    im = io.imread(ip).astype(np.float64)
    p1, p50, p99, p999 = np.percentile(im, [1, 50, 99, 99.9])
    n_ref = int(decode(io.imread(masks[ip.stem])).max())
    rows.append(dict(name=ip.name, n_ref=n_ref, p1=p1, p50=p50, p99=p99,
                     p999=p999, ratio=p99 / p1))
df = pd.DataFrame(rows)

empty, full = df[df.n_ref == 0], df[df.n_ref > 0]
print(f"Boş: {len(empty)}, boş olmayan: {len(full)}\n")

print("Boş görüntüler:")
print(empty[["name", "p1", "p99", "p999", "ratio"]].round(2).to_string(index=False))

for col in ["p99", "p999", "ratio"]:
    e_max, f_min = empty[col].max(), full[col].min()
    print(f"\n{col:6s}: boşların max = {e_max:.2f} | boş olmayanların min = {f_min:.2f} "
          f"| pay = {f_min - e_max:+.2f} ({'AYRILIYOR' if f_min > e_max else 'ÇAKIŞIYOR'})")

print("\nEn düşük p99'lu 10 boş olmayan görüntü:")
print(full.nsmallest(10, "p99")[["name", "n_ref", "p1", "p99", "p999", "ratio"]]
      .round(2).to_string(index=False))
