"""Segmentasyon düzeyi değerlendirme: IoU ile bire bir nesne eşleştirme, P/R/F1.

Kullanım:
    res = evaluate_image(ref_labels, pred_labels)            # eşikler 0.5, 0.7, 0.9
    res[0.5]["f1"], res[0.5]["tp"], ...
    total = aggregate([res_img1, res_img2, ...])            # veri seti düzeyi (mikro)

Tasarım kararları (ayrıntı modül sonunda değil, ilgili fonksiyonlarda):
- IoU, örtüşme histogramıyla hesaplanır (bkz. iou_matrix).
- Eşleştirme Macar algoritmasıyla (scipy.optimize.linear_sum_assignment) yapılır.
- Tanımsız oranlar (0/0) NaN döner, hiçbir zaman sıfıra bölme olmaz.
"""
import numpy as np
from scipy.optimize import linear_sum_assignment

THRESHOLDS = (0.5, 0.7, 0.9)


def remove_small(labels, min_area):
    """min_area'dan küçük nesneleri siler (0 yapar). Etiket numaraları korunur."""
    labels = np.asarray(labels)
    if not min_area:
        return labels
    areas = np.bincount(labels.ravel())
    small = np.flatnonzero(areas < min_area)
    small = small[small > 0]
    if small.size == 0:
        return labels
    out = labels.copy()
    out[np.isin(out, small)] = 0
    return out


def iou_matrix(ref, pred):
    """Referans x tahmin IoU matrisi.

    Döner: (iou, ref_ids, pred_ids). iou[i, j] = ref_ids[i] ile pred_ids[j] arasındaki IoU.
    Etiketlerin ardışık olması gerekmez; 0 arka plandır.

    Yöntem: her iki matriste de ön plan olan piksellerdeki (ref, pred) etiket çiftleri
    sayılır (np.unique) -> kesişimler; nesne alanları bincount ile. Toplam maliyet
    piksel sayısıyla doğrusal, tek geçiş. Nesne başına bounding box kırpmaktan
    (nesne sayısı kadar Python döngüsü) hem daha hızlı hem daha basit, sonuç aynı:
    yalnız gerçekten örtüşen çiftler için kesişim üretir.
    """
    ref = np.asarray(ref)
    pred = np.asarray(pred)
    if ref.shape != pred.shape:
        raise ValueError(f"şekil uyuşmuyor: {ref.shape} vs {pred.shape}")
    ref_ids = np.unique(ref)
    ref_ids = ref_ids[ref_ids > 0]
    pred_ids = np.unique(pred)
    pred_ids = pred_ids[pred_ids > 0]
    iou = np.zeros((len(ref_ids), len(pred_ids)))
    if len(ref_ids) == 0 or len(pred_ids) == 0:
        return iou, ref_ids, pred_ids

    r = np.searchsorted(ref_ids, ref.ravel())     # ardışık indekse çevir
    p = np.searchsorted(pred_ids, pred.ravel())
    fg_r, fg_p = ref.ravel() > 0, pred.ravel() > 0
    area_r = np.bincount(r[fg_r], minlength=len(ref_ids))
    area_p = np.bincount(p[fg_p], minlength=len(pred_ids))

    both = fg_r & fg_p
    pairs = r[both].astype(np.int64) * len(pred_ids) + p[both]
    keys, inter = np.unique(pairs, return_counts=True)
    ri, pi = keys // len(pred_ids), keys % len(pred_ids)
    iou[ri, pi] = inter / (area_r[ri] + area_p[pi] - inter)
    return iou, ref_ids, pred_ids


def match(iou, threshold):
    """IoU >= threshold çiftleri arasında bire bir eşleştirme. Döner: (ref_idx, pred_idx).

    Macar algoritması seçildi: eşik >= 0.5 iken bir nesnenin IoU > 0.5 olan en fazla
    bir eşi olabilir, yani eşleşme zaten tekildir ve açgözlü ile aynı sonucu verir.
    Ama tam IoU = 0.5'te (ör. bir nesne iki eşit yarıya bölünmüşse) eşitlik çıkabilir,
    ve eşik 0.5'in altına indirilirse açgözlü yöntem sırayla seçtiği için TP sayısını
    düşük bulabilir. Macar algoritması eşik üstü çiftler arasında TP sayısını en büyük
    yapar (eşitlikte toplam IoU'yu); matrisler ~200x200 olduğu için maliyet ihmal edilebilir.
    """
    if iou.size == 0:
        return np.array([], int), np.array([], int)
    ok = iou >= threshold
    # Önce eşleşme sayısını, sonra toplam IoU'yu en büyükle: eşik altı çiftler yasak.
    # Çift başına ağırlık M + IoU, M > olası en büyük toplam IoU (= min boyut) olduğundan
    # k+1 eşleşme her zaman k eşleşmeden ağır basar.
    big = min(iou.shape) + 1.0
    cost = np.where(ok, -(big + iou), 0.0)
    ri, pi = linear_sum_assignment(cost)
    keep = ok[ri, pi]
    return ri[keep], pi[keep]


def _ratio(a, b):
    return a / b if b > 0 else float("nan")


def scores(tp, fp, fn):
    """Tanımsız durumlar NaN: ör. referans boş ve tahmin boşsa P, R, F1 hepsi NaN;
    referans boş ama tahmin varsa P = 0, R = NaN, F1 = 0."""
    return {"precision": _ratio(tp, tp + fp),
            "recall": _ratio(tp, tp + fn),
            "f1": _ratio(2 * tp, 2 * tp + fp + fn)}


def evaluate_image(ref, pred, thresholds=THRESHOLDS, min_ref_area=0, *, include_matches=False):
    """Tek görüntü için her eşikte TP/FP/FN, precision, recall, F1, eşleşenlerin ortalama IoU'su.

    min_ref_area > 0 ise bu alandan küçük nesneler HEM referanstan HEM tahminden silinir
    (CONTEXT.md 7.1: süpürme ikincil analiz; varsayılan 0 = tam referans).
    include_matches=True ise eşleşen nesnelerin özgün etiketlerini de döner.
    """
    ref = remove_small(ref, min_ref_area)
    pred = remove_small(pred, min_ref_area)
    iou, ref_ids, pred_ids = iou_matrix(ref, pred)
    n_ref, n_pred = len(ref_ids), len(pred_ids)
    out = {}
    for t in thresholds:
        ri, pi = match(iou, t)
        tp = len(ri)
        row = {"tp": tp, "fp": n_pred - tp, "fn": n_ref - tp,
               "n_ref": n_ref, "n_pred": n_pred,
               "mean_iou_tp": float(iou[ri, pi].mean()) if tp else float("nan")}
        row.update(scores(tp, row["fp"], row["fn"]))
        if include_matches:
            row["matched_ref_ids"] = ref_ids[ri]
            row["matched_pred_ids"] = pred_ids[pi]
        out[t] = row
    return out


def aggregate(results):
    """Görüntü sonuçlarını veri seti düzeyinde birleştirir.

    'micro': TP/FP/FN tüm görüntülerde toplanıp oran sonra hesaplanır (boş görüntüler
    sorunsuz katkı yapar). 'macro_f1': görüntü başına F1 ortalaması, NaN olanlar
    (referans ve tahminin ikisi de boş) hariç; kaç görüntünün hariç kaldığı 'n_nan_f1'.
    """
    results = list(results)
    out = {}
    for t in results[0] if results else ():
        tp = sum(r[t]["tp"] for r in results)
        fp = sum(r[t]["fp"] for r in results)
        fn = sum(r[t]["fn"] for r in results)
        f1s = np.array([r[t]["f1"] for r in results], float)
        out[t] = {"tp": tp, "fp": fp, "fn": fn, **scores(tp, fp, fn),
                  "macro_f1": float(np.nanmean(f1s)) if np.isfinite(f1s).any() else float("nan"),
                  "n_images": len(results), "n_nan_f1": int(np.isnan(f1s).sum())}
    return out
