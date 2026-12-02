"""split.json üretir: katmanlı, deterministik 40 ayar (tune) / 160 test bölmesi.

Kurallar:
- Boş (referans sayısı 0) görüntülerden 1'i ayar, kalanı test kümesine.
  Hangisinin ayara gideceğini seed=0 belirler (sabit; seed denenmez).
- Boş olmayanlar referans nesne sayısına göre sıralanır (eşitlikte dosya adı),
  5'lik bloklar halinde düşünülür ve her bloğun ortadaki (3.) elemanı ayara,
  diğer dördü teste gider -> 197 boş olmayandan 39'u ayar, 158'i test.
  Böylece iki kümenin yoğunluk dağılımı benzer olur.

Proje kökünden:  python -m experiments.make_split
"""

import json
import numpy as np
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from experiments.paths import SPLIT_FILE, find

SEED = 0

imgs = find("images", "*.tif", "*.tiff")
masks = {p.stem: p for p in find("masks", "*.png")}
assert len(imgs) == 200, len(imgs)
n_ref = {p.name: int(decode(io.imread(masks[p.stem])).max()) for p in imgs}

empty = sorted(n for n, c in n_ref.items() if c == 0)
full = sorted((n for n, c in n_ref.items() if c > 0), key=lambda n: (n_ref[n], n))

rng = np.random.default_rng(SEED)
e_tune = int(rng.integers(len(empty)))
tune = [empty[e_tune]] + [n for i, n in enumerate(full) if i % 5 == 2]
test = [n for i, n in enumerate(empty) if i != e_tune] + \
       [n for i, n in enumerate(full) if i % 5 != 2]
assert len(tune) == 40 and len(test) == 160 and not set(tune) & set(test)

split = {"seed": SEED,
         "method": "stratified: 1 empty -> tune (seed), non-empty sorted by n_ref, "
                   "every 5th (offset 2) -> tune",
         "tune": sorted(tune), "test": sorted(test)}
with SPLIT_FILE.open("w") as f:
    json.dump(split, f, indent=1)

def describe(names, label):
    c = np.array([n_ref[n] for n in names])
    nz = c[c > 0]
    print(f"{label:5s} n={len(c):3d} boş={int((c == 0).sum())} | tümü: ort {c.mean():6.1f} "
          f"medyan {np.median(c):5.1f} min {c.min():3d} max {c.max():3d} | "
          f"boş olmayan: ort {nz.mean():6.1f} medyan {np.median(nz):5.1f} min {nz.min():3d}")

describe(tune, "tune")
describe(test, "test")
print("Ayardaki boş görüntü:", empty[e_tune])
print("-> split.json")
