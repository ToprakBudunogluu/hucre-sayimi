"""Değerlendirme metrikleri. Şimdilik yalnızca sayım düzeyi (IoU eşleştirme sonra)."""
import numpy as np


def count_metrics(n_ref, n_pred):
    """n_ref, n_pred: görüntü başına referans ve tahmin sayıları.

    Yüzdesel hata, referansı 0 olan görüntülerde tanımsız olduğu için onlar
    hariç hesaplanır; kaç görüntünün dışarıda kaldığı 'n_zero_ref' ile raporlanır.
    """
    ref = np.asarray(n_ref, dtype=float)
    pred = np.asarray(n_pred, dtype=float)
    err = pred - ref
    nz = ref > 0
    pct = 100 * np.abs(err[nz]) / ref[nz]
    r = np.corrcoef(ref, pred)[0, 1] if ref.std() > 0 and pred.std() > 0 else np.nan
    return {
        "n_images": len(ref),
        "MAE": np.abs(err).mean(),
        "mean_signed_error": err.mean(),          # >0: fazla sayım, <0: eksik sayım
        "MAPE_%": pct.mean() if nz.any() else np.nan,
        "median_APE_%": np.median(pct) if nz.any() else np.nan,
        "total_ref": int(ref.sum()),
        "total_pred": int(pred.sum()),
        "total_rel_error_%": 100 * (pred.sum() - ref.sum()) / ref.sum() if ref.sum() else np.nan,
        "pearson_r": r,
        "n_over": int((err > 0).sum()),
        "n_under": int((err < 0).sum()),
        "n_exact": int((err == 0).sum()),
        "n_zero_ref": int((~nz).sum()),
    }


def format_metrics(m):
    import pandas as pd

    return pd.Series(m).to_string(float_format=lambda x: f"{x:.3f}")
