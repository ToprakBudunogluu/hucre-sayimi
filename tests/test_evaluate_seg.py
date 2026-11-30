import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from evaluate_seg import aggregate, evaluate_image, iou_matrix, match, remove_small  # noqa: E402


def two_squares():
    a = np.zeros((30, 30), np.int32)
    a[2:12, 2:12] = 1
    a[15:25, 15:25] = 2
    return a


def test_perfect_overlap_f1_is_one():
    ref = two_squares()
    res = evaluate_image(ref, ref)
    for t in (0.5, 0.7, 0.9):
        assert (res[t]["tp"], res[t]["fp"], res[t]["fn"]) == (2, 0, 0)
        assert res[t]["f1"] == 1.0 and res[t]["mean_iou_tp"] == 1.0


def test_label_ids_do_not_matter():
    ref = two_squares()
    pred = np.where(ref == 1, 7, np.where(ref == 2, 3, 0))   # farklı ve ardışık olmayan
    assert evaluate_image(ref, pred)[0.9]["f1"] == 1.0


def test_disjoint_f1_is_zero():
    ref = np.zeros((20, 20), np.int32); ref[0:5, 0:5] = 1
    pred = np.zeros((20, 20), np.int32); pred[10:15, 10:15] = 1
    for r in evaluate_image(ref, pred).values():
        assert (r["tp"], r["fp"], r["fn"]) == (0, 1, 1)
        assert r["precision"] == 0 and r["recall"] == 0 and r["f1"] == 0


def test_split_one_object_into_two():
    ref = np.zeros((20, 20), np.int32); ref[0:10, 0:10] = 1
    pred = np.zeros((20, 20), np.int32)
    pred[0:10, 0:6] = 1          # IoU 0.6
    pred[0:10, 6:10] = 2         # IoU 0.4
    res = evaluate_image(ref, pred)
    assert (res[0.5]["tp"], res[0.5]["fp"], res[0.5]["fn"]) == (1, 1, 0)
    assert res[0.5]["mean_iou_tp"] == pytest.approx(0.6)
    assert (res[0.7]["tp"], res[0.7]["fp"], res[0.7]["fn"]) == (0, 2, 1)


def test_merge_two_objects_into_one():
    ref = np.zeros((20, 20), np.int32)
    ref[0:10, 0:6] = 1
    ref[0:10, 6:10] = 2
    pred = np.zeros((20, 20), np.int32); pred[0:10, 0:10] = 1
    res = evaluate_image(ref, pred)
    assert (res[0.5]["tp"], res[0.5]["fp"], res[0.5]["fn"]) == (1, 0, 1)
    assert res[0.5]["precision"] == 1.0 and res[0.5]["recall"] == 0.5
    assert (res[0.7]["tp"], res[0.7]["fp"], res[0.7]["fn"]) == (0, 1, 2)


def test_exact_half_tie_gives_single_match():
    # Eşit iki yarı: ikisinin de IoU'su tam 0.5. Bire bir eşleşme en fazla 1 TP vermeli.
    ref = np.zeros((10, 10), np.int32); ref[:, :] = 1
    pred = np.zeros((10, 10), np.int32); pred[:, :5] = 1; pred[:, 5:] = 2
    r = evaluate_image(ref, pred)[0.5]
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 0)


def test_hungarian_beats_greedy_below_half():
    # Açgözlü (en yüksek IoU önce) ref0-pred0'ı (0.5) seçer, ref1 eşsiz kalır -> 1 TP.
    # Optimal: ref0-pred1 (0.4) ve ref1-pred0 (0.45) -> 2 TP.
    iou = np.array([[0.50, 0.40],
                    [0.45, 0.00]])
    ri, pi = match(iou, 0.3)
    assert len(ri) == 2


def test_empty_reference_and_empty_prediction():
    z = np.zeros((10, 10), np.int32)
    with np.errstate(all="raise"):
        r = evaluate_image(z, z)[0.5]
    assert (r["tp"], r["fp"], r["fn"]) == (0, 0, 0)
    assert all(math.isnan(r[k]) for k in ("precision", "recall", "f1"))


def test_empty_reference_with_false_positives():
    z = np.zeros((10, 10), np.int32)
    pred = z.copy(); pred[2:5, 2:5] = 1
    with np.errstate(all="raise"):
        r = evaluate_image(z, pred)[0.5]
    assert (r["tp"], r["fp"], r["fn"]) == (0, 1, 0)
    assert r["precision"] == 0 and math.isnan(r["recall"]) and r["f1"] == 0


def test_empty_prediction_with_reference():
    ref = two_squares()
    r = evaluate_image(ref, np.zeros_like(ref))[0.5]
    assert (r["tp"], r["fp"], r["fn"]) == (0, 0, 2)
    assert math.isnan(r["precision"]) and r["recall"] == 0 and r["f1"] == 0


def test_min_ref_area_removes_small_from_both():
    ref = two_squares()                       # alan 100 ve 100
    ref[27:29, 27:29] = 3                     # alan 4, küçük referans nesnesi
    pred = ref.copy()
    pred[0:2, 27:29] = 9                      # alan 4, küçük sahte tahmin
    full = evaluate_image(ref, pred)[0.5]
    assert (full["tp"], full["fp"], full["fn"]) == (3, 1, 0)
    filt = evaluate_image(ref, pred, min_ref_area=5)[0.5]
    assert (filt["tp"], filt["fp"], filt["fn"]) == (2, 0, 0)
    assert filt["n_ref"] == 2 and filt["n_pred"] == 2


def test_remove_small_keeps_ids_and_input():
    lab = two_squares(); lab[28, 28] = 5
    out = remove_small(lab, 2)
    assert set(np.unique(out)) == {0, 1, 2} and lab[28, 28] == 5


def test_iou_matrix_values_and_shape_check():
    ref = np.zeros((10, 10), np.int32); ref[0:10, 0:10] = 4
    pred = np.zeros((10, 10), np.int32); pred[0:10, 0:5] = 2
    iou, rids, pids = iou_matrix(ref, pred)
    assert list(rids) == [4] and list(pids) == [2] and iou[0, 0] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        iou_matrix(ref, pred[:5])


def test_aggregate_micro_and_nan_handling():
    z = np.zeros((10, 10), np.int32)
    ref = two_squares()
    a = aggregate([evaluate_image(ref, ref), evaluate_image(z, z)])[0.5]
    assert (a["tp"], a["fp"], a["fn"]) == (2, 0, 0)
    assert a["f1"] == 1.0 and a["macro_f1"] == 1.0 and a["n_nan_f1"] == 1


def test_hungarian_maximizes_count_before_total_iou():
    # 2 yüksek çift (a-x, b-y = 0.95) toplam IoU'da önde, ama c'yi eşsiz bırakıyor.
    # 3 düşük çift (a-z, b-x, c-y = 0.25) bir eşleşme daha fazla TP verir.
    iou = np.array([[0.95, 0.00, 0.25],
                    [0.25, 0.95, 0.00],
                    [0.00, 0.25, 0.00]])
    ri, pi = match(iou, 0.2)
    assert len(ri) == 3
