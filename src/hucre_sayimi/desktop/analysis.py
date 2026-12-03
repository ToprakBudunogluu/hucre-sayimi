from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from ..pipeline import FINAL_PARAMS, pipeline
from .images import render_boundaries, render_image
from .processing_steps import ProcessingStep, render_processing_steps


@dataclass(frozen=True)
class AnalysisResult:
    overlay: QImage
    detail: QImage | None
    count: int
    steps: tuple[ProcessingStep, ...] = ()
    labels: np.ndarray | None = None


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
                overlay_image = render_boundaries(self.preview, labels)
                detail = None
                processing_steps = ()
                prediction = None
                if self.mode == "threshold":
                    detail = render_image(steps["binary"].astype(np.uint8) * 255)
                elif self.mode == "filter":
                    detail = render_image(np.rint(steps["filtered"] * 255).astype(np.uint8))
                elif self.mode == "single":
                    processing_steps = render_processing_steps(self.preview, steps, overlay_image, count)
                    prediction = labels
                results.append(AnalysisResult(overlay_image, detail, count, processing_steps, prediction))
            self.result.emit(results)
        except Exception as error:
            self.failed.emit(str(error))
