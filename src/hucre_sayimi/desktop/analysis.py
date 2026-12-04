from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from ..pipeline import FINAL_PARAMS, pipeline
from .images import render_boundaries, render_image
from .processing_steps import ProcessingStep, render_processing_steps
from .workspace_ui import LEFT_COLOR, RIGHT_COLOR


@dataclass(frozen=True)
class AnalysisResult:
    overlay: QImage
    detail: QImage | None
    count: int
    steps: tuple[ProcessingStep, ...] = ()
    labels: np.ndarray | None = None


@dataclass(frozen=True)
class AnalysisOutcome:
    results: list[AnalysisResult]
    difference: QImage | None = None


def render_difference(preview, mode, left, right):
    image = np.repeat((preview // 2)[..., None], 3, axis=2)
    if mode == "threshold":
        image[left & ~right] = LEFT_COLOR
        image[right & ~left] = RIGHT_COLOR
    else:
        # Compare neighbors within each watershed-off object to isolate new separators.
        axes = ((left, right, image), (left.T, right.T, image.transpose(1, 0, 2)))
        for on, off, pixels in axes:
            split = (
                (on[:-1] != on[1:]) & (on[:-1] > 0) & (on[1:] > 0)
                & (off[:-1] == off[1:]) & (off[:-1] > 0)
            )
            pixels[:-1][split] = LEFT_COLOR
            pixels[1:][split] = LEFT_COLOR
    return render_image(image)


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
            difference_inputs = []
            for index, overrides in enumerate(PARAMETER_OVERRIDES[self.mode]):
                params = {**FINAL_PARAMS, **overrides}
                labels, count, steps = pipeline(self.image, params, return_steps=True)
                if self.mode == "single":
                    overlay_image = render_boundaries(self.preview, labels)
                else:
                    overlay_image = render_boundaries(self.preview, labels, (LEFT_COLOR, RIGHT_COLOR)[index])
                detail = None
                processing_steps = ()
                prediction = None
                if self.mode == "threshold":
                    detail = render_image(steps["binary"].astype(np.uint8) * 255)
                    difference_inputs.append(steps["binary"])
                elif self.mode == "filter":
                    detail = render_image(np.rint(steps["filtered"] * 255).astype(np.uint8))
                elif self.mode == "watershed":
                    difference_inputs.append(labels)
                elif self.mode == "single":
                    processing_steps = render_processing_steps(self.preview, steps, overlay_image, count)
                    prediction = labels
                results.append(AnalysisResult(overlay_image, detail, count, processing_steps, prediction))
            difference = render_difference(self.preview, self.mode, *difference_inputs) if difference_inputs else None
            self.result.emit(AnalysisOutcome(results, difference))
        except Exception as error:
            self.failed.emit(str(error))
