"""Watershed kombinasyon seçimi, CONTEXT.md 12.6 kuralıyla. YALNIZCA ayar kümesi; test kümesine dokunmaz.

Girdi: results/watershed_grid_per_image.csv (1. tur) ve results/watershed_grid_fine_per_image.csv (2. tur).
Genel numaralama (koşum sırası): 1. tur 0-18, 2. tur 19-28 (2. turun yerel numarası + 19).

Kural:
  skor = mean(micro F1@0.5, micro F1@0.7), min_ref_area=0.
  B = en yüksek skorlu kombinasyon.
  Eşli bootstrap: 1000 tekrar, seed=0, 40 görüntü yerine koymalı (run_watershed_grid.py ile aynı
  indeks matrisi); her tekrarda tüm kombinasyonlar aynı örnekle. X ~ B  <=>  (skor_B - skor_X)
  farkının %95 yüzdelik aralığı 0'ı içerir.
  Eşdeğerler arasından |toplam işaretli sayım sapması| (tam ayar kümesinde) en küçük olan seçilir;
  eşitlikte küçük genel numara.

Çıktı: results/watershed_selection.csv, ekrana tablo ve seçilen kombinasyon.
Proje kökünden:  python -m experiments.select_watershed
"""

import json
import pandas as pd
from experiments.selection import N_BOOT, BOOT_SEED, boot_indices, combo_scores, paired_equivalence
from experiments.paths import RESULTS_DIR, SPLIT_FILE

FINE_OFFSET = 19

names = json.loads(SPLIT_FILE.read_text())["tune"]
coarse = pd.read_csv(RESULTS_DIR / "watershed_grid_per_image.csv")
fine = pd.read_csv(RESULTS_DIR / "watershed_grid_fine_per_image.csv")
assert coarse.combo.nunique() == 19 and fine.combo.nunique() == 10, "beklenmeyen kombinasyon sayısı"
coarse["gid"], coarse["round"] = coarse.combo, "coarse"
fine["gid"], fine["round"] = fine.combo + FINE_OFFSET, "fine"
df = pd.concat([coarse, fine], ignore_index=True)

boot_idx = boot_indices(len(names))

gids = sorted(df.gid.unique())
full, boot, info = {}, {}, {}
for g in gids:
    d = df[df.gid == g].set_index("name").reindex(names)
    assert d.n_ref.notna().all(), f"kombinasyon {g}: eksik görüntü"
    full[g], boot[g], f1 = combo_scores(d, boot_idx)
    info[g] = dict(round=d["round"].iloc[0], tag=d.tag.iloc[0], F1_05=f1["0.5"], F1_07=f1["0.7"],
                   total_signed=int(d.n_pred.sum() - d.n_ref.sum()),
                   MAE=float(d.err.abs().mean()))

B, eq = paired_equivalence(full, boot)
out = pd.DataFrame([{"gid": g, **info[g]} for g in gids]).merge(eq, on="gid")
cand = out[out.equiv_B].assign(abs_signed=lambda x: x.total_signed.abs())
chosen = cand.sort_values(["abs_signed", "gid"]).iloc[0]
out["chosen"] = out.gid == chosen.gid
out.to_csv(RESULTS_DIR / "watershed_selection.csv", index=False)

pd.set_option("display.width", 250)
print(f"Ayar kümesi n={len(names)}, {len(gids)} kombinasyon, bootstrap {N_BOOT} (seed={BOOT_SEED}).")
print(f"B = #{B} ({info[B]['tag']}), skor {full[B]:.4f}\n")
print(out.sort_values("score", ascending=False).to_string(index=False, float_format=lambda x: f"{x:.4f}"))
print(f"\nB'ye eşdeğer: {len(cand)} kombinasyon -> {sorted(cand.gid.tolist())}")
print(f"SEÇİLEN: #{chosen.gid} ({chosen.tag}) skor {chosen.score:.4f}, "
      f"F1@0.5 {chosen.F1_05:.4f}, F1@0.7 {chosen.F1_07:.4f}, toplam sapma {chosen.total_signed}, MAE {chosen.MAE:.3f}")
