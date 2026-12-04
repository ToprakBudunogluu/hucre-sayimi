import math

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from skimage.segmentation import find_boundaries

from .images import ImagePanel, render_image
from .workspace_ui import CANVAS_COLOR, MUTED_COLOR, MetricTile


class AreaHistogram(QWidget):
    def __init__(self, areas):
        super().__init__()
        self.setMinimumSize(260, 240)
        self.setAccessibleName("Nesne alanı histogramı")
        self.counts, self.edges = np.histogram(areas, bins=min(14, max(1, math.isqrt(areas.size))))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(CANVAS_COLOR))
        painter.setPen(QColor(MUTED_COLOR))
        top = 24
        bottom = self.height() - 46
        left = 42
        right = self.width() - 18
        maximum = max(int(self.counts.max()), 1)
        bar_width = (right - left) / len(self.counts)
        for index, count in enumerate(self.counts):
            height = (bottom - top) * int(count) / maximum
            painter.fillRect(QRectF(left + index * bar_width + 1, bottom - height,
                                    bar_width - 2, height), QColor("#a49a8d"))
        painter.drawLine(left, bottom, right, bottom)
        painter.drawLine(left, top, left, bottom)
        painter.drawText(left, 16, "Nesne sayısı")
        painter.drawText(6, top + 5, str(maximum))
        painter.drawText(6, bottom, "0")
        painter.drawText(left, bottom + 16, f"{self.edges[0]:g}")
        last_tick = f"{self.edges[-1]:g}"
        painter.drawText(right - painter.fontMetrics().horizontalAdvance(last_tick), bottom + 16, last_tick)
        painter.drawText(left, self.height() - 10, "Nesne alanı (piksel²)")


class AreaDistributionView(QWidget):
    def __init__(self, preview, result):
        super().__init__()
        self.preview = preview
        self.result = result
        self.areas = np.bincount(result.labels.ravel())
        self.areas[0] = 0
        foreground = self.areas[self.areas > 0]
        self.boundaries = find_boundaries(result.labels, mode="inner")

        threshold_label = QLabel("Büyük nesne eşiği (piksel²)")
        self.threshold = QSpinBox()
        self.threshold.setRange(1, int(result.labels.size * 2))
        threshold_label.setBuddy(self.threshold)
        self.total = MetricTile("Toplam nesne", str(result.count))
        self.highlighted = MetricTile("Eşiği aşan")
        metrics = QHBoxLayout()
        metrics.addWidget(self.total)
        metrics.addWidget(self.highlighted)
        metrics.addStretch()
        self.panel = ImagePanel("")
        self.panel.set_canvas_colors(CANVAS_COLOR, MUTED_COLOR)
        panels = QHBoxLayout()
        if foreground.size:
            lower, upper = np.percentile(foreground, (25, 75))
            self.threshold.setValue(math.floor(upper + 1.5 * (upper - lower)))
            panels.addWidget(AreaHistogram(foreground), 1)
        else:
            placeholder = ImagePanel("Ölçülecek nesne bulunamadı")
            placeholder.set_canvas_colors(CANVAS_COLOR, MUTED_COLOR)
            panels.addWidget(placeholder, 1)
            self.threshold.setEnabled(False)
        panels.addWidget(self.panel, 1)

        controls = QHBoxLayout()
        controls.addWidget(threshold_label)
        controls.addWidget(self.threshold)
        controls.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(metrics)
        layout.addLayout(controls)
        layout.addWidget(QLabel("Turuncu sınırlar, alanı seçilen eşiği aşan nesneleri gösterir."))
        layout.addLayout(panels, 1)

        self.threshold.valueChanged.connect(self.update_highlights)
        self.update_highlights(self.threshold.value())

    def update_highlights(self, threshold):
        large = self.areas > threshold
        self.highlighted.value.setText(str(int(large.sum())))
        overlay = np.repeat(self.preview[..., None], 3, axis=2)
        overlay[self.boundaries] = (86, 235, 177)
        overlay[self.boundaries & large[self.result.labels]] = (255, 166, 70)
        self.panel.set_image(render_image(overlay))
