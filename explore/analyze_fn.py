"""FN (eşleşmeyen referans) nesnelerinin sınıflandırılması, IoU>=0.5, YALNIZCA ayar kümesi.

Kombinasyonlar (1. tur numaraları): #4 plm σ1 md5, #6 plm σ1 md10, #13 hmax σ1 h1.
Betimleyicidir; parametre önermez.

Her FN referans nesnesi R için "baskın tahmin" P = R ile en çok piksel paylaşan tahmin nesnesi.
  (a) örtüşme yok      : R hiçbir tahminle örtüşmüyor.
  (b) birleşme         : P, R dışında en az bir başka referans nesnesinin alanının >= %50'sini kapsıyor.
  (c) küçük/kısmi      : (b) değil ve alan(P) < alan(R)  (sınır kaybı veya R'nin birden çok parçaya bölünmesi).
  (d) diğer (taşma)    : (b) değil ve alan(P) >= alan(R) (P, R'den büyük ama başka referansı kapsamıyor).
(d) istenen üç sınıfın dışında kalan durumlar için eklendi; boş kalırsa sorun yok.

Göreli parlaklık = (R'nin ham ortalama yoğunluğu - p1) / (görüntüdeki referans nesnelerinin
ortalama yoğunluklarının medyanı - p1). p1 = görüntünün arka plan seviyesi.

Çıktılar: results/fn_objects.csv (nesne başına), ekrana özet tablolar.
Proje kökünden:  python -m explore.analyze_fn
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import ndimage as ndi
from skimage import io
from hucre_sayimi.evaluation.reference import decode
from hucre_sayimi.pipeline import pipeline
from hucre_sayimi.evaluation.segmentation import iou_matrix, match
from experiments.paths import DATASET_ROOT, RESULTS_DIR, SPLIT_FILE

T = 0.5
COMBOS = {
    "#4 plm s=1 md=5": {"use_watershed": True, "marker_method": "peak_local_max", "dist_smooth_sigma": 1.0, "min_distance": 5},
    "#6 plm s=1 md=10": {"use_watershed": True, "marker_method": "peak_local_max", "dist_smooth_sigma": 1.0, "min_distance": 10},
    "#13 hmax s=1 h=1": {"use_watershed": True, "marker_method": "h_maxima", "dist_smooth_sigma": 1.0, "h": 1.0},
}
CLASSES = ["a_ortusme_yok", "b_birlesme", "c_kucuk_kismi", "d_diger_tasma"]
AREA_BINS, AREA_LABELS = [0, 30, 300, np.inf], ["<30", "30-300", ">=300"]


def ref_object_table(im, ref):
    """Referans nesne başına alan, kenar teması, göreli parlaklık."""
    ids = np.arange(1, ref.max() + 1)
    area = ndi.sum_labels(np.ones_like(ref), ref, ids)
    mean = ndi.mean(im.astype(float), ref, ids)
    p1 = np.percentile(im, 1)
    rel = (mean - p1) / (np.median(mean) - p1)
    border = np.zeros(len(ids) + 1, bool)
    border[np.unique(np.concatenate([ref[0], ref[-1], ref[:, 0], ref[:, -1]]))] = True
    return pd.DataFrame({"ref_id": ids, "area": area, "border": border[1:], "rel_brightness": rel})


names = json.loads(SPLIT_FILE.read_text())["tune"]
data = []
for name in names:
    im = io.imread(next((DATASET_ROOT / "images").rglob(name)))
    ref = decode(io.imread(next((DATASET_ROOT / "masks").rglob(Path(name).stem + ".png"))))
    if ref.max() == 0:
        continue                                  # boş görüntüde FN olamaz
    data.append((name, im, ref, ref_object_table(im, ref)))

all_ref = pd.concat([t.assign(name=n) for n, _, _, t in data])
rows = []
for combo, params in COMBOS.items():
    for name, im, ref, robj in data:
        pred, _ = pipeline(im, params)
        iou, ref_ids, pred_ids = iou_matrix(ref, pred)
        ri, _ = match(iou, T)
        fn_idx = np.setdiff1d(np.arange(len(ref_ids)), ri)
        if len(fn_idx) == 0:
            continue
        # Kesişim matrisi: inter[i, j] = |ref_i ∩ pred_j|  (iou_matrix ile aynı sıralama)
        pa = np.bincount(pred.ravel(), minlength=pred.max() + 1)[pred_ids]
        ra = robj.set_index("ref_id").area.reindex(ref_ids).to_numpy()
        inter = np.where(iou > 0, iou * (ra[:, None] + pa[None, :]) / (1 + iou), 0.0)
        cover = inter / ra[:, None]               # cover[i, j] = P_j'nin ref_i'nin kaçta kaçını kapsadığı
        for i in fn_idx:
            info = robj.iloc[ref_ids[i] - 1]
            if inter.shape[1] == 0 or inter[i].max() == 0:
                cls, j = CLASSES[0], None
            else:
                j = int(inter[i].argmax())
                others = np.delete(cover[:, j], i)
                if (others >= 0.5).any():
                    cls = CLASSES[1]
                elif pa[j] < ra[i]:
                    cls = CLASSES[2]
                else:
                    cls = CLASSES[3]
            rows.append(dict(combo=combo, name=name, ref_id=int(ref_ids[i]), cls=cls,
                             area=info.area, border=bool(info.border), rel_brightness=info.rel_brightness,
                             best_iou=float(iou[i].max()) if iou.shape[1] else 0.0,
                             pred_area=int(pa[j]) if j is not None else 0,
                             n_pred_overlap=int((inter[i] > 0).sum()) if iou.shape[1] else 0))

fn = pd.DataFrame(rows)
fn["area_bin"] = pd.cut(fn.area, AREA_BINS, right=False, labels=AREA_LABELS)
RESULTS_DIR.mkdir(exist_ok=True)
fn.to_csv(RESULTS_DIR / "fn_objects.csv", index=False)


def describe(g):
    ab = g.area_bin.value_counts(normalize=True).reindex(AREA_LABELS, fill_value=0) * 100
    return pd.Series({"n": len(g),
                      "%<30": ab["<30"], "%30-300": ab["30-300"], "%>=300": ab[">=300"],
                      "%kenar": 100 * g.border.mean(),
                      "parlaklik_medyan": g.rel_brightness.median(),
                      "parlaklik_q25": g.rel_brightness.quantile(0.25),
                      "parlaklik_q75": g.rel_brightness.quantile(0.75),
                      "%>=2_tahminle_ortusen": 100 * (g.n_pred_overlap >= 2).mean()})


fmt = lambda x: f"{x:.2f}" if abs(x) < 10 else f"{x:.0f}"
all_ref["area_bin"] = pd.cut(all_ref.area, AREA_BINS, right=False, labels=AREA_LABELS)
all_ref["n_pred_overlap"] = np.nan
print(f"Ayar kümesi, boş olmayan {len(data)} görüntü, IoU>={T}.")
print("\nKarşılaştırma için TÜM referans nesneleri:")
print(describe(all_ref).drop("%>=2_tahminle_ortusen").to_frame("tum_referans").T.to_string(float_format=fmt))

for combo in COMBOS:
    g = fn[fn.combo == combo]
    tab = g.groupby("cls").apply(describe, include_groups=False).reindex(CLASSES).fillna(0)
    tab.loc["TOPLAM FN"] = describe(g)
    tab.insert(1, "%FN", 100 * tab["n"] / len(g))
    tab.loc["TOPLAM FN", "%FN"] = 100.0
    print(f"\n=== {combo}: {len(g)} FN ===")
    print(tab.to_string(float_format=fmt))
