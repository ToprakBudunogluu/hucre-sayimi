"""Hücre/çekirdek sayım hattı: pipeline(image, params) -> (label_matrix, count).

Baseline: normalizasyon -> sinyal kontrolü -> Gauss (veya medyan) -> Otsu (veya adaptif)
-> açma / kapama / delik doldurma / küçük nesne silme -> bağlı bileşen etiketleme.
use_watershed=True ise son adım yerine: uzaklık dönüşümü -> (Gauss) -> marker'lar
(peak_local_max veya h_maxima) -> marker tabanlı watershed.
"""
import numpy as np
from scipy import ndimage as ndi
from skimage import feature, filters, measure, morphology, segmentation

DEFAULT_PARAMS = {
    # Görüntü başına yüzdelik kırpmalı normalizasyon -> [0, 1]
    "norm_low": 1.0,
    "norm_high": 99.9,
    # Boş görüntü koruması: p99.9 / p1 bu değerin altındaysa "sinyal yok" -> 0 nesne.
    # Ölçüm: boşlarda en fazla 1.35, boş olmayanlarda en az 6.26 (CONTEXT.md 12.4).
    "min_signal_ratio": 2.0,
    "denoise": "gauss",        # "gauss" | "median" | None
    "gauss_sigma": 1.0,
    "median_size": 3,
    "threshold": "otsu",       # "otsu" | "adaptive"
    "adaptive_block": 51,      # tek sayı, piksel
    "adaptive_offset": 0.0,    # normalize ölçekte
    "open_radius": 1,          # 0 = kapalı
    "close_radius": 1,         # 0 = kapalı
    "fill_holes": True,
    "min_area": 10,            # bundan küçük nesneler silinir (piksel)
    "connectivity": 1,
    # Watershed (varsayılan kapalı = baseline). Aşağıdaki değerler yer tutucu, ayarlanmış değil.
    "use_watershed": False,
    "marker_method": "peak_local_max",   # "peak_local_max" | "h_maxima"
    "dist_smooth_sigma": 1.0,  # uzaklık haritasına Gauss; 0 = yumuşatma yok
    "min_distance": 7,         # peak_local_max: tepeler arası en az mesafe (piksel)
    "h": 2.0,                  # h_maxima: tepe yüksekliği, uzaklık birimi (piksel)
}


# Ayar kümesinde seçilen son yapılandırma (CONTEXT.md 12.7 + 12.10). Arayüz bunu kullanmalı.
# DEFAULT_PARAMS bilerek değiştirilmedi: baseline ve ızgara scriptleri ona göre koşuldu.
FINAL_PARAMS = {
    **DEFAULT_PARAMS,
    "denoise": "median", "median_size": 3,
    "threshold": "adaptive", "adaptive_block": 101, "adaptive_offset": -0.02,
    "use_watershed": True, "marker_method": "h_maxima", "dist_smooth_sigma": 1.0, "h": 0.5,
}


def split_watershed(bw, p):
    """İkili maskeyi marker tabanlı watershed ile ayırır. Döner: (labels, dist, markers).

    - Marker'lar ikili tepe görüntüsünün bağlı bileşenleridir (düz tepe = tek marker).
    - Hiç marker almayan ön plan bileşenleri (ör. h'den sığ küçük nesneler) kaybolmasın
      diye kendi etiketleriyle geri eklenir.
    """
    dist = ndi.distance_transform_edt(bw)
    if p["dist_smooth_sigma"]:
        dist = filters.gaussian(dist, sigma=p["dist_smooth_sigma"])
    cc = measure.label(bw, connectivity=p["connectivity"])
    if p["marker_method"] == "peak_local_max":
        coords = feature.peak_local_max(dist, min_distance=p["min_distance"],
                                        labels=cc, exclude_border=False)
        peaks = np.zeros(bw.shape, bool)
        peaks[tuple(coords.T)] = True
    elif p["marker_method"] == "h_maxima":
        peaks = morphology.h_maxima(dist, p["h"]).astype(bool) & bw
    else:
        raise ValueError(f"bilinmeyen marker yöntemi: {p['marker_method']}")
    markers = measure.label(peaks, connectivity=2)
    lab = segmentation.watershed(-dist, markers, mask=bw)

    orphan = bw & (lab == 0)
    if orphan.any():
        extra = measure.label(orphan, connectivity=p["connectivity"])
        lab[extra > 0] = extra[extra > 0] + lab.max()
    return lab, dist, markers


def normalize(image, low, high):
    im = image.astype(np.float64)
    lo, hi = np.percentile(im, [low, high])
    return np.clip((im - lo) / max(hi - lo, 1e-9), 0, 1)


def has_signal(image, ratio):
    p1, p999 = np.percentile(image, [1, 99.9])
    return p999 / max(p1, 1e-9) >= ratio


def pipeline(image, params=None, return_steps=False):
    """image: 2B ham görüntü. params: DEFAULT_PARAMS'ın üzerine yazılacak sözlük.

    return_steps=True ise üçüncü eleman olarak ara adımlar (arayüz için) döner.
    """
    p = {**DEFAULT_PARAMS, **(params or {})}
    steps = {}

    norm = normalize(image, p["norm_low"], p["norm_high"])
    steps["normalized"] = norm

    if not has_signal(image, p["min_signal_ratio"]):
        lab = np.zeros(image.shape, np.int32)
        steps.update(filtered=norm, binary=lab.astype(bool), labels=lab)
        return (lab, 0, steps) if return_steps else (lab, 0)

    if p["denoise"] == "gauss":
        sm = filters.gaussian(norm, sigma=p["gauss_sigma"])
    elif p["denoise"] == "median":
        sm = ndi.median_filter(norm, size=p["median_size"])
    else:
        sm = norm
    steps["filtered"] = sm

    if p["threshold"] == "otsu":
        bw = sm > filters.threshold_otsu(sm)
    elif p["threshold"] == "adaptive":
        bw = sm > filters.threshold_local(sm, p["adaptive_block"],
                                          offset=p["adaptive_offset"])
    else:
        raise ValueError(f"bilinmeyen eşikleme: {p['threshold']}")

    if p["open_radius"]:
        bw = morphology.opening(bw, morphology.disk(p["open_radius"]))
    if p["close_radius"]:
        bw = morphology.closing(bw, morphology.disk(p["close_radius"]))
    if p["fill_holes"]:
        bw = ndi.binary_fill_holes(bw)
    if p["min_area"]:
        bw = morphology.remove_small_objects(bw, max_size=p["min_area"] - 1)
    steps["binary"] = bw

    if p["use_watershed"]:
        lab, steps["distance"], steps["markers"] = split_watershed(bw, p)
        if p["min_area"]:   # watershed'in ürettiği küçük parçaları da aynı eşikle sil
            lab = morphology.remove_small_objects(lab, max_size=p["min_area"] - 1)
        lab = segmentation.relabel_sequential(lab)[0].astype(np.int32)
    else:
        lab = measure.label(bw, connectivity=p["connectivity"]).astype(np.int32)
    steps["labels"] = lab
    n = int(lab.max())
    return (lab, n, steps) if return_steps else (lab, n)
