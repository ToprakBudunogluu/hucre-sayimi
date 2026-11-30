import sys
sys.path.insert(0, "src")

import numpy as np
import pytest
from pipeline import pipeline, DEFAULT_PARAMS, FINAL_PARAMS


def disk_image(centers, r=12, shape=(120, 160), bg=130, fg=900, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    im = np.full(shape, bg, float)
    for cy, cx in centers:
        im[(yy - cy) ** 2 + (xx - cx) ** 2 <= r * r] = fg
    return (im + rng.normal(0, 5, shape)).clip(0, 4095).astype(np.uint16)


@pytest.mark.parametrize("params", [DEFAULT_PARAMS, FINAL_PARAMS])
def test_empty_image_gives_zero(params):
    im = (130 + np.random.default_rng(1).normal(0, 5, (120, 160))).astype(np.uint16)
    lab, n = pipeline(im, params)
    assert n == 0 and lab.max() == 0


@pytest.mark.parametrize("params", [DEFAULT_PARAMS, FINAL_PARAMS])
def test_separate_disks_counted(params):
    lab, n = pipeline(disk_image([(30, 30), (30, 120), (90, 70)]), params)
    assert n == 3 and lab.max() == 3


def test_watershed_splits_touching_pair():
    im = disk_image([(60, 65), (60, 90)], r=14)          # merkezler 25 px arada, r=14 -> örtüşen iki disk
    _, n_ws = pipeline(im, FINAL_PARAMS)
    _, n_no = pipeline(im, {**FINAL_PARAMS, "use_watershed": False})
    assert n_no == 1 and n_ws == 2


def test_return_steps_keys():
    _, _, steps = pipeline(disk_image([(60, 80)]), FINAL_PARAMS, return_steps=True)
    assert {"normalized", "filtered", "binary", "distance", "markers", "labels"} <= steps.keys()
