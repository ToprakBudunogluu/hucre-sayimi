from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
)

from ..evaluation.reported_results import IOU_THRESHOLDS, TEST_DATE, TEST_IMAGE_COUNT, TEST_RESULTS


class MetricChart(QGroupBox):
    def __init__(self, title, caption, maximum, decimals):
        super().__init__(title)
        self.maximum = maximum
        self.decimals = decimals
        self.rows = []

        layout = QGridLayout(self)
        layout.addWidget(QLabel(caption), 0, 0, 1, 3)
        layout.setColumnStretch(1, 1)
        for row, result in enumerate(TEST_RESULTS, start=1):
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setTextVisible(False)
            bar.setStyleSheet(
                "QProgressBar::chunk { background-color: "
                + ("#247c70" if row == 1 else "#567aab")
                + "; }"
            )
            bar.setAccessibleName(result.name)
            value = QLabel()
            layout.addWidget(QLabel(result.name), row, 0)
            layout.addWidget(bar, row, 1)
            layout.addWidget(value, row, 2)
            self.rows.append((bar, value))

    def show_values(self, values):
        for (bar, label), value in zip(self.rows, values, strict=True):
            text = f"{value:.{self.decimals}f}".replace(".", ",")
            bar.setValue(round(1000 * value / self.maximum))
            bar.setAccessibleDescription(text)
            label.setText(text)


class ExperimentResultsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Deney Sonuçları")
        self.resize(1020, 310)

        header = QHBoxLayout()
        header.addWidget(QLabel(f"BBBC039 test kümesi · {TEST_IMAGE_COUNT} görüntü"), 1)
        iou_label = QLabel("IoU eşiği")
        self.threshold = QComboBox()
        for iou in IOU_THRESHOLDS:
            self.threshold.addItem(str(iou).replace(".", ","))
        iou_label.setBuddy(self.threshold)
        header.addWidget(iou_label)
        header.addWidget(self.threshold)

        self.mae = MetricChart("Sayım hatası (MAE)", "0–30 çekirdek/görüntü · Düşük değer daha iyi", 30, 2)
        self.f1 = MetricChart("Segmentasyon (mikro F1)", "0–1 · Yüksek değer daha iyi", 1, 3)
        charts = QHBoxLayout()
        charts.addWidget(self.mae, 1)
        charts.addWidget(self.f1, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Kapat")
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addLayout(charts, 1)
        layout.addWidget(QLabel(f"Kaynak  CONTEXT.md §12.11 · Kayıtlı test özeti · {TEST_DATE}"))
        layout.addWidget(buttons)

        self.mae.show_values(result.mae for result in TEST_RESULTS)
        self.threshold.currentIndexChanged.connect(self.show_f1)
        self.show_f1(0)

    def show_f1(self, index):
        self.f1.show_values(result.f1[index] for result in TEST_RESULTS)
