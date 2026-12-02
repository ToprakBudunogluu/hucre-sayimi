import numpy as np
from PySide6.QtCore import QThread, Signal
from skimage.segmentation import find_boundaries

from ..pipeline import FINAL_PARAMS, pipeline
from .images import render_image


class Analysis(QThread):
    result = Signal(object)
    failed = Signal(str)

    def __init__(self, image, preview, compare, parent):
        super().__init__(parent)
        self.image = image
        self.preview = preview
        self.compare = compare

    def run(self):
        try:
            results = {}
            for use_watershed in ((True, False) if self.compare else (True,)):
                params = {**FINAL_PARAMS, "use_watershed": use_watershed}
                labels, count = pipeline(self.image, params)
                overlay = np.repeat(self.preview[..., None], 3, axis=2)
                overlay[find_boundaries(labels, mode="inner")] = (86, 235, 177)
                results[use_watershed] = (render_image(overlay), count)
            self.result.emit(results)
        except Exception as error:
            self.failed.emit(str(error))
