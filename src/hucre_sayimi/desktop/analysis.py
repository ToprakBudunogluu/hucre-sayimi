from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage
from skimage.segmentation import find_boundaries

from ..pipeline import FINAL_PARAMS, pipeline
from .images import render_image


@dataclass(frozen=True)
class AnalysisResult:
    overlay: QImage
    detail: QImage | None
    count: int


PARAMETER_OVERRIDES = {
    "single": ({},),
    "watershed": ({}, {"use_watershed": False}),
    "threshold": ({"threshold": "otsu"}, {"threshold": "adaptive"}),
    "filter": ({"denoise": "gauss"}, {"denoise": "median"}),
}


class Analysis(QThread):
    result = Signal(object)
    failed = Signal(str)

    def __init__(self, image, preview, mode, parent):
        super().__init__(parent)
        self.image = image
        self.preview = preview
        self.mode = mode

    def run(self):
        try:
            results = []
            for overrides in PARAMETER_OVERRIDES[self.mode]:
                params = {**FINAL_PARAMS, **overrides}
                labels, count, steps = pipeline(self.image, params, return_steps=True)
                overlay = np.repeat(self.preview[..., None], 3, axis=2)
                overlay[find_boundaries(labels, mode="inner")] = (86, 235, 177)
                detail = None
                if self.mode == "threshold":
                    detail = render_image(steps["binary"].astype(np.uint8) * 255)
                elif self.mode == "filter":
                    detail = render_image(np.rint(steps["filtered"] * 255).astype(np.uint8))
                results.append(AnalysisResult(render_image(overlay), detail, count))
            self.result.emit(results)
        except Exception as error:
            self.failed.emit(str(error))
