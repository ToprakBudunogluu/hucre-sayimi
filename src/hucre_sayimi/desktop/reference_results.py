import math
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)
from skimage.io import imread

from ..evaluation.reference import decode
from ..evaluation.segmentation import THRESHOLDS, evaluate_image
from .images import ImagePanel, image_column, render_boundaries


class ReferenceAnalysis(QThread):
    result = Signal(object, object)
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
            metrics = evaluate_image(reference, self.prediction)
            self.result.emit(render_boundaries(self.preview, reference, (255, 166, 70)), metrics)
        except Exception as error:
            self.failed.emit(str(error))


class ReferenceResultsDialog(QDialog):
    def __init__(self, path, preview, prediction, parent):
        super().__init__(parent)
        self.setWindowTitle("Referans Değerlendirmesi")
        self.resize(900, 590)
        self.metrics = {}

        filename = QLabel(f"Referans maskesi · {Path(path).name}")
        filename.setTextFormat(Qt.TextFormat.PlainText)
        filename.setWordWrap(True)
        threshold_label = QLabel("IoU eşiği")
        self.threshold = QComboBox()
        for threshold in THRESHOLDS:
            self.threshold.addItem(str(threshold).replace(".", ","))
        threshold_label.setBuddy(self.threshold)
        self.threshold.setEnabled(False)
        self.threshold.currentIndexChanged.connect(self.show_metrics)

        header = QHBoxLayout()
        header.addWidget(filename, 1)
        header.addWidget(threshold_label)
        header.addWidget(self.threshold)

        self.summary = QLabel("Referans maskesi değerlendiriliyor…")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self.scores = QLabel()
        self.scores.setWordWrap(True)
        self.reference_panel = ImagePanel("Referans sınırları burada görünecek")
        predicted_panel = ImagePanel("")
        predicted_panel.set_image(prediction.overlay)
        panels = QHBoxLayout()
        panels.addWidget(image_column(QLabel("Referans sınırları"), self.reference_panel), 1)
        panels.addWidget(image_column(QLabel("Tahmin sınırları"), predicted_panel), 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.close_button = buttons.button(QDialogButtonBox.StandardButton.Close)
        self.close_button.setText("Kapat")
        self.close_button.setEnabled(False)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.summary)
        layout.addWidget(self.scores)
        layout.addLayout(panels, 1)
        layout.addWidget(buttons)

        self.worker = ReferenceAnalysis(path, preview, prediction.labels, self)
        self.worker.result.connect(self.show_result)
        self.worker.failed.connect(self.summary.setText)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def show_result(self, ref_image, metrics):
        self.metrics = metrics
        self.reference_panel.set_image(ref_image)
        self.threshold.setEnabled(True)
        self.show_metrics(self.threshold.currentIndex())

    def show_metrics(self, index):
        row = self.metrics[THRESHOLDS[index]]
        ref, pred = row["n_ref"], row["n_pred"]
        self.summary.setText(f"Referans {ref} · Tahmin {pred} · Fark (tahmin − referans) {pred - ref:+d}")

        f1 = row["f1"]
        formatted_f1 = f"{f1:.3f}".replace(".", ",") if math.isfinite(f1) else "Tanımsız"
        self.scores.setText(
            f"F1 {formatted_f1} · Eşleşen {row['tp']} · Fazla tespit {row['fp']} · Kaçırılan {row['fn']}"
        )

    def reject(self):
        if not self.worker.isRunning():
            super().reject()

    def finish(self):
        self.close_button.setEnabled(True)
