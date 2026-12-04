import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from scipy.ndimage import binary_dilation
from skimage.io import imread
from skimage.segmentation import find_boundaries

from ..evaluation.reference import decode
from ..evaluation.segmentation import THRESHOLDS, evaluate_image
from .images import ImagePanel, render_boundaries, render_image
from .workspace_ui import LEFT_COLOR, RIGHT_COLOR, ChoiceButtons, MetricTile, ToolWithInfo, accent, image_card


SUCCESS_COLOR = (183, 209, 170)
WARNING_COLOR = (232, 195, 115)


def render_match_overlay(preview, labels, matched_ids, color):
    overlay = np.repeat((preview // 2)[..., None], 3, axis=2)
    boundaries = find_boundaries(labels, mode="inner")
    unmatched = boundaries.copy()
    unmatched[boundaries] = ~np.isin(labels[boundaries], matched_ids)
    overlay[boundaries] = (126, 121, 114)
    overlay[binary_dilation(unmatched)] = color
    return render_image(overlay)


class CountStatus(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(23, 23)
        self.status = None

    def set_status(self, status, description=""):
        self.status = status
        self.setToolTip(description)
        self.setAccessibleName(description)
        self.update()

    def paintEvent(self, event):
        if self.status is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = SUCCESS_COLOR if self.status == "matched" else WARNING_COLOR
        painter.setPen(QPen(QColor(*color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self.status == "matched":
            painter.drawPolyline(QPolygonF([QPointF(4, 12), QPointF(9, 17), QPointF(19, 6)]))
        else:
            painter.drawPolygon(QPolygonF([QPointF(11.5, 3), QPointF(21, 20), QPointF(2, 20)]))
            painter.drawLine(QPointF(11.5, 9), QPointF(11.5, 13))
            painter.drawPoint(QPointF(11.5, 16.5))


class ReferenceAnalysis(QThread):
    result = Signal(object, object, object)
    failed = Signal(str)

    def __init__(self, path, preview, prediction, parent):
        super().__init__(parent)
        self.path = path
        self.preview = preview
        self.prediction = prediction

    def run(self):
        try:
            mask = imread(self.path)
            if mask.ndim != 2 and (mask.ndim != 3 or mask.shape[-1] not in (3, 4)):
                raise ValueError("Tek kanallı veya RGB/RGBA etiket maskesi seçin.")
            if mask.shape[:2] != self.prediction.shape:
                height, width = self.prediction.shape
                raise ValueError(f"Maske boyutu TIFF ile aynı olmalıdır ({width} × {height} piksel).")

            reference = decode(mask)
            metrics = evaluate_image(reference, self.prediction, include_matches=True)
            overlays = {
                threshold: (
                    render_match_overlay(self.preview, reference, row["matched_ref_ids"], LEFT_COLOR),
                    render_match_overlay(self.preview, self.prediction, row["matched_pred_ids"], RIGHT_COLOR),
                )
                for threshold, row in metrics.items()
            }
            self.result.emit(render_boundaries(self.preview, reference, LEFT_COLOR), metrics, overlays)
        except Exception as error:
            self.failed.emit(str(error))


class ReferenceResultsView(QWidget):
    def __init__(self, path, preview, prediction):
        super().__init__()
        self.metrics = {}
        self.overlays = {}

        filename = QLabel(Path(path).name)
        filename.setTextFormat(Qt.TextFormat.PlainText)
        filename.setWordWrap(True)
        filename.setProperty("muted", True)
        self.threshold = ChoiceButtons([str(iou).replace(".", ",") for iou in THRESHOLDS], "IoU eşiği")
        self.threshold.setEnabled(False)
        self.threshold.changed.connect(self.show_metrics)
        header = QHBoxLayout()
        header.addWidget(filename, 1)
        iou_label = QLabel("IoU eşiği")
        iou_label.setToolTip("Bir tahminin referansla eşleşmesi için gereken en düşük alan örtüşmesi.")
        header.addWidget(iou_label)
        header.addWidget(self.threshold)

        self.reference_count = MetricTile("Referans")
        self.prediction_count = MetricTile("Tahmin", str(prediction.count))
        self.prediction_count.layout().removeWidget(self.prediction_count.value)
        self.prediction_count.layout().removeWidget(self.prediction_count.caption)
        prediction_total = QHBoxLayout()
        prediction_total.setSpacing(9)
        prediction_total.addWidget(self.prediction_count.caption)
        prediction_total.addWidget(self.prediction_count.value)
        prediction_total.addStretch()
        self.prediction_count.layout().addLayout(prediction_total)

        counts = QHBoxLayout()
        self.match_counts = {}
        for key, caption, color in (
            ("tp", "Eşleşen", SUCCESS_COLOR),
            ("fp", "Fazla tespit", RIGHT_COLOR),
            ("fn", "Kaçırılan", LEFT_COLOR),
        ):
            value = QLabel("—")
            value.setObjectName("metric")
            accent(value, color)
            label = QLabel(caption)
            label.setWordWrap(True)
            column = QVBoxLayout()
            column.setSpacing(0)
            column.addWidget(value)
            column.addWidget(label)
            counts.addLayout(column, 1)
            self.match_counts[key] = value
        self.prediction_count.layout().addLayout(counts)

        self.difference = MetricTile("Sayım farkı")
        self.difference.layout().removeWidget(self.difference.value)
        self.count_status = CountStatus()
        difference_line = QHBoxLayout()
        difference_line.addWidget(self.difference.value)
        difference_line.addWidget(self.count_status)
        difference_line.addStretch()
        self.difference.layout().insertLayout(0, difference_line)
        self.f1 = MetricTile("F1")
        self.f1.setToolTip("F1, eşleşen, fazla tespit edilen ve kaçırılan nesneleri özetler.")
        accent(self.reference_count.value, LEFT_COLOR)
        accent(self.prediction_count.value, RIGHT_COLOR)
        metrics = QHBoxLayout()
        for tile in (self.reference_count, self.prediction_count, self.difference, self.f1):
            metrics.addWidget(tile, 4 if tile is self.prediction_count else 1)

        self.scores = QLabel("Referans maskesi değerlendiriliyor…")
        self.scores.setTextFormat(Qt.TextFormat.PlainText)
        self.scores.setWordWrap(True)
        self.scores.setProperty("muted", True)
        self.difference_toggle = QCheckBox("Farkları Göster")
        self.difference_toggle.setChecked(True)
        self.difference_toggle.toggled.connect(self.show_images)
        self.difference_toggle.setEnabled(False)
        display = QHBoxLayout()
        display.addWidget(self.scores, 1)
        display.addWidget(ToolWithInfo(
            self.difference_toggle,
            "Seçili IoU eşiğinde eşleşmeyen nesneleri renkle vurgula. Eşleşen sınırlar gri kalır.",
        ))
        self.reference_panel = ImagePanel("Referans sınırları burada görünecek")
        self.predicted_panel = ImagePanel("")
        self.prediction_image = render_boundaries(preview, prediction.labels, RIGHT_COLOR)
        self.predicted_panel.set_image(self.prediction_image)
        reference_title = QLabel("Referans sınırları")
        prediction_title = QLabel("Tahmin sınırları")
        accent(reference_title, LEFT_COLOR)
        accent(prediction_title, RIGHT_COLOR)
        panels = QHBoxLayout()
        panels.addWidget(image_card(reference_title, self.reference_panel), 1)
        panels.addWidget(image_card(prediction_title, self.predicted_panel), 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(header)
        layout.addLayout(metrics)
        layout.addLayout(display)
        layout.addLayout(panels, 1)

        self.worker = ReferenceAnalysis(path, preview, prediction.labels, self)
        self.worker.result.connect(self.show_result)
        self.worker.failed.connect(self.scores.setText)

    def show_result(self, ref_image, metrics, overlays):
        self.reference_image = ref_image
        self.metrics = metrics
        self.overlays = overlays
        self.threshold.setEnabled(True)
        self.difference_toggle.setEnabled(True)
        self.show_metrics(0)

    def show_metrics(self, index):
        iou = THRESHOLDS[index]
        self.current_iou = iou
        row = self.metrics[iou]
        ref, pred = row["n_ref"], row["n_pred"]
        difference = pred - ref
        self.reference_count.value.setText(str(ref))
        self.prediction_count.value.setText(str(pred))
        self.difference.value.setText(str(abs(difference)))
        for key, label in self.match_counts.items():
            label.setText(str(row[key]))

        if difference:
            self.difference.caption.setText("Eksik sayım" if difference < 0 else "Fazla sayım")
            self.count_status.set_status(None)
        else:
            self.difference.caption.setText("Sayım farkı")
            if row["fp"] or row["fn"]:
                self.count_status.set_status("warning", "Sayılar eşit, ancak eşleşmeyen nesneler var.")
            elif ref:
                self.count_status.set_status("matched", "Seçili IoU eşiğinde tüm nesneler eşleşti.")
            else:
                self.count_status.set_status(None)

        f1 = row["f1"]
        self.f1.value.setText(f"{f1:.3f}".replace(".", ",") if math.isfinite(f1) else "—")
        iou_text = str(iou).replace(".", ",")
        self.f1.caption.setText(f"F1 · IoU {iou_text}")
        self.show_images(self.difference_toggle.isChecked())

    def show_images(self, show_differences):
        if show_differences:
            reference, prediction = self.overlays[self.current_iou]
            message = "Renkli sınırlar eşleşmeyen nesneleri gösterir."
        else:
            reference, prediction = self.reference_image, self.prediction_image
            message = "Tüm nesnelerin sınırları gösteriliyor."
        self.reference_panel.set_image(reference)
        self.predicted_panel.set_image(prediction)
        self.scores.setText(message)
