"""Rapor şekilleri (TEST kümesi sonuçlarından; yeni seçim yapmaz). Çıktı: results/figures/*.png
Önce experiments/run_test.py koşulmuş olmalı. Proje kökünden:  python -m experiments.make_figures
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from skimage import io, segmentation, color
from hucre_sayimi.evaluation.reference import decode
from hucre_sayimi.pipeline import pipeline, FINAL_PARAMS
from experiments.paths import DATASET_ROOT, RESULTS_DIR

OUT = RESULTS_DIR / "figures"
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GRAY, TEXT, TEXT2 = "#257de0", "#f47230", "#9c9c9c", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})


def load(prefix):
    ip = next((DATASET_ROOT / "images").rglob(prefix + "*.tif"))
    mp = next((DATASET_ROOT / "masks").rglob(ip.stem + ".png"))
    return ip.stem, io.imread(ip), decode(io.imread(mp))


def stretch(im):
    lo, hi = np.percentile(im, [1, 99.8])
    return np.clip((im - lo) / max(hi - lo, 1e-9), 0, 1)


def overlay(im, ref, pred, mode="inner"):
    """Gri görüntü üzerinde referans (turuncu) ve tahmin (mavi) sınırları. Tam görüntüde mode="thick"."""
    rgb = np.dstack([stretch(im)] * 3)
    rgb = segmentation.mark_boundaries(rgb, ref, color=matplotlib.colors.to_rgb(ORANGE), mode=mode)
    return segmentation.mark_boundaries(rgb, pred, color=matplotlib.colors.to_rgb(BLUE), mode=mode)


def labels_rgb(lab):
    return color.label2rgb(lab, bg_label=0, bg_color=(0, 0, 0), colors=None) if lab.max() else np.zeros(lab.shape + (3,))


def off(ax, title):
    ax.set_title(title, color=TEXT, fontsize=10)
    ax.axis("off")


per = pd.read_csv(RESULTS_DIR / "test_per_image.csv")
F = per[(per.row == "F") & (per.min_ref_area == 0) & (per.n_ref > 0)].copy()
F["f1"] = 2 * F["tp_0.5"] / (2 * F["tp_0.5"] + F["fp_0.5"] + F["fn_0.5"])
rep = F.iloc[(F.f1 - F.f1.median()).abs().argsort().iloc[0]]["name"]    # medyan F1'e en yakın test görüntüsü

# 1) Hat adımları
stem, im, ref = load(rep[:-4])
lab, n, st = pipeline(im, FINAL_PARAMS, return_steps=True)
fig, axs = plt.subplots(2, 3, figsize=(12, 6.2))
panels = [(stretch(im), "1. Ham görüntü (kontrast germeli)", "gray"),
          (st["filtered"], "2. Normalize + medyan 3", "gray"),
          (st["binary"], "3. Adaptif eşik + morfoloji", "gray"),
          (st["distance"], "4. Uzaklık dönüşümü", "magma"),
          (labels_rgb(lab), f"5. Watershed etiketleri (n={n})", None),
          (overlay(im, ref, lab, "thick"), f"6. Referans (turuncu, {int(ref.max())}) / tahmin (mavi)", None)]
for ax, (img, t, cm) in zip(axs.flat, panels):
    ax.imshow(img, cmap=cm)
    off(ax, t)
fig.suptitle(f"Son yapılandırma, test görüntüsü {stem.split('_w')[0]} (F1@0.5 medyana en yakın)", color=TEXT)
fig.tight_layout()
fig.savefig(OUT / "fig1_hat_adimlari.png")
plt.close(fig)

# 2) Watershed var / yok: en çok birleşme düzelen yoğun test görüntüsü, kırpılmış
ws = per[(per.row == "watershed_yok") & (per.min_ref_area == 0)].set_index("name")
gain = (F.set_index("name")["tp_0.5"] - ws.loc[F.name, "tp_0.5"]).sort_values(ascending=False)
stem2, im2, ref2 = load(gain.index[0][:-4])
lab_ws, n_ws = pipeline(im2, FINAL_PARAMS)
lab_no, n_no = pipeline(im2, {**FINAL_PARAMS, "use_watershed": False})
crop = (slice(130, 390), slice(170, 520))
fig, axs = plt.subplots(1, 3, figsize=(12, 3.6))
for ax, (img, t) in zip(axs, [(stretch(im2)[crop], "Ham görüntü"),
                              (overlay(im2, ref2, lab_no)[crop], f"Watershed yok (tüm görüntü n={n_no})"),
                              (overlay(im2, ref2, lab_ws)[crop], f"Watershed var (n={n_ws}, referans {int(ref2.max())})")]):
    ax.imshow(img, cmap="gray")
    off(ax, t)
fig.suptitle(f"Birleşik çekirdeklerin ayrılması, {stem2.split('_w')[0]} (kırpılmış; turuncu = referans, mavi = tahmin)", color=TEXT)
fig.tight_layout()
fig.savefig(OUT / "fig2_watershed_var_yok.png")
plt.close(fig)

# 3) En kötü görüntüler (|hata| en büyük 2 eksik + en büyük fazla sayım)
F["abs"] = F.err.abs()
worst = list(F[F.err < 0].nlargest(2, "abs").name) + list(F[F.err > 0].nlargest(1, "abs").name)
fig, axs = plt.subplots(1, 3, figsize=(13, 3.9))
for ax, name in zip(axs, worst):
    s, im3, ref3 = load(name[:-4])
    l3, n3 = pipeline(im3, FINAL_PARAMS)
    ax.imshow(overlay(im3, ref3, l3, "thick"))
    off(ax, f"{s.split('_w')[0]}: referans {int(ref3.max())}, bulunan {n3}")
fig.suptitle("Hata analizi: en büyük sayım hataları (turuncu = referans, mavi = tahmin)", color=TEXT)
fig.tight_layout()
fig.savefig(OUT / "fig3_en_kotu.png")
plt.close(fig)

# 4) Test özeti: iki ayrı panel (F1@0.5 ve MAE farklı ölçekler -> tek eksen yok)
sm = pd.read_csv(RESULTS_DIR / "test_summary.csv")
names = {"F": "Son yapılandırma", "filtre_degisik": "Gauss σ=1 (medyan yerine)",
         "esik_degisik": "Otsu (adaptif yerine)", "watershed_yok": "Watershed yok", "baseline": "Baseline"}
sm = sm.set_index("row").loc[["F", "filtre_degisik", "esik_degisik", "watershed_yok", "baseline"]]
y = np.arange(len(sm))[::-1]
fig, axs = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
for ax, (col, lo, hi, xl) in zip(axs, [("F1_0.5", "F1_0.5_lo", "F1_0.5_hi", "F1 @ IoU 0.5 (yüksek iyi)"),
                                       ("MAE", "MAE_lo", "MAE_hi", "MAE, nesne/görüntü (düşük iyi)")]):
    c = [BLUE if r == "F" else GRAY for r in sm.index]
    ax.hlines(y, sm[lo], sm[hi], color=c, lw=2)
    ax.scatter(sm[col], y, color=c, s=40, zorder=3, edgecolor="white", linewidth=1.5)
    for yi, v in zip(y, sm[col]):
        ax.annotate(f"{v:.3f}" if col.startswith("F1") else f"{v:.1f}", (v, yi), xytext=(0, 7),
                    textcoords="offset points", ha="center", fontsize=8, color=TEXT2)
    ax.set_xlabel(xl)
    ax.grid(axis="x", color="#eeeeee")
    ax.set_axisbelow(True)
axs[0].set_yticks(y, [names[r] for r in sm.index])
fig.suptitle("Test kümesi (n=160): bileşen karşılaştırması, çizgiler = bootstrap %95 aralığı", color=TEXT)
fig.tight_layout()
fig.savefig(OUT / "fig4_test_ozet.png")
plt.close(fig)

# 5) min_ref_area süpürmesi
mra = pd.read_csv(RESULTS_DIR / "test_min_ref_area.csv")
fig, ax = plt.subplots(figsize=(6.5, 3.6))
for col, c, lbl in [("F1_0.5", BLUE, "IoU 0.5"), ("F1_0.7", ORANGE, "IoU 0.7"), ("F1_0.9", "#00b894", "IoU 0.9")]:
    ax.plot(mra.min_ref_area, mra[col], color=c, lw=2, marker="o", ms=6, mec="white", mew=1.5, label=lbl)
    ax.annotate(lbl, (mra.min_ref_area.iloc[-1], mra[col].iloc[-1]), xytext=(6, 0),
                textcoords="offset points", va="center", fontsize=8, color=TEXT2)
ax.set_xlabel("min_ref_area (bu alanın altındaki nesneler değerlendirmeden çıkarılır, piksel)")
ax.set_ylabel("F1 (micro)")
ax.set_xticks(mra.min_ref_area)
ax.grid(axis="y", color="#eeeeee")
ax.legend(frameon=False, loc="center right", bbox_to_anchor=(0.86, 0.5))
ax.set_xlim(-3, 60)
ax.set_title("Son yapılandırma, test kümesi: küçük nesnelerin etkisi", color=TEXT)
fig.tight_layout()
fig.savefig(OUT / "fig5_min_ref_area.png")
plt.close(fig)

print("Şekiller:", *sorted(p.name for p in OUT.glob("*.png")), sep="\n  ")
print("temsilî:", rep, "| watershed örneği:", gain.index[0], "| en kötü:", worst)
